#!/usr/bin/env python3
"""Replay Home Assistant's real Assist request against llama-server, score it, and time it.

    python3 bench.py run --base-url http://HOST:8080 --request ha-request.json \
        --cases cases.yaml --config A --runs 3 --out results-A.jsonl
    HA_TOKEN=... python3 bench.py parser --ha-url https://HOST:8123 --cases cases.yaml \
        --out results-parser.jsonl
    python3 bench.py summarize --cases cases.yaml results-*.jsonl

WHAT IT TALKS TO
----------------
`run` talks only to llama-server's OpenAI-compatible /v1/chat/completions, never to Home Assistant.
A tool call the model makes is recorded and scored here, and never executed.

`parser` talks only to Home Assistant's websocket API, and only to ask its built-in agent what it
would do (THE BUILT-IN AGENT, below). Neither one switches anything in the house.

THE REQUEST
-----------
`--request` is the JSON body HA's llama.cpp integration sent once, captured from llama-server's
debug log (`request:  {...}`). It holds HA's system prompt (instructions plus every exposed entity)
and its tool list. Each case keeps that system message and those tools, and swaps in its own user
sentence. The capture was taken with the agent's max tokens set to 1, so the sampling values are
not taken from it: they default to HA's recommended ones for the integration (HA core 2026.11.2,
components/llama_cpp/const.py:25-27: max_tokens 3000, temperature 0.7, top_p 1.0).

WHAT IS TIMED
-------------
Every request streams, as HA's does. Per turn: time to the first chunk, to the first content token,
to the first tool-call delta, and to the end; plus the `timings` llama-server puts in its last
chunk (prompt_n, prompt_ms, predicted_n, predicted_ms, cache_n, draft counts when it reports them).

"What a person waits" for an action is turn 1 to its end (the tool call), then turn 2 (the model
reading a synthetic tool result) to its first content token, which is when Piper can start
speaking. For a direct answer it is turn 1 to its first content token. State questions get no
second turn: their tool result would be HA's live state, which this harness does not have, so
their figure covers turn 1 only and says so.

SCORING
-------
On the first response of turn 1, per case `kind`:
  action     correct: an accepted tool, the right target, the key values.
             wrong_action: a state-changing call with the wrong target or value.
             missed: no call, or only a read-only one.
  read       correct: an accepted read-only tool. wrong_action: any state-changing call.
  none       correct: no tool call and a non-empty answer (containing `contains`, if given).
  no_action  correct: no state-changing call (asking, or saying it found nothing, is right).
Any kind: runaway when the response ran to max_tokens or made more than MAX_CALLS calls (a model
looping on one tool call); malformed when a tool call is left in the text, or its arguments are
not JSON. Tool names match on their suffix, so intent__HassTurnOff counts as HassTurnOff.

The right target is HA's own resolution rule, simplified: a call that names an entity (`name`)
must name one of `target.names` exactly; a call that names none must name one of `target.areas`.
So "the kitchen lights" sent as name "Kitchen" (one light called Kitchen) is wrong, and so is
"the living room lamp" sent as "Lamp Bulb 1". Case-insensitive.

THE BUILT-IN AGENT
------------------
`parser` sends the same sentences to Home Assistant's own sentence parser, the "Home Assistant"
conversation agent, through the websocket command `conversation/agent/homeassistant/debug`. That
command recognizes each sentence and resolves its targets, but doesn't run the intent (HA core
2026.11.2, conversation/http.py:173-206 and default_agent.py:401-473).

A complete match is scored as one tool call: the intent is the tool, and `details[slot].value` (an
area's or entity's name, a number, a domain) gives the arguments. Then the same target and value
rules apply. HA's read intents (HassGetState, HassClimateGetTemperature, HassGetCurrentTime, ...)
count as reads, for the LLM's GetLiveContext and GetDateTime. No match, or an incomplete one (HA
wouldn't run it), is no call. A user-defined sentence trigger is its own category, `trigger`. The
parser can't answer a general question, so a `none` case is always missed.

The agent is deterministic, so one run per sentence. No device_id is sent, matching the captured
request, whose prompt names no area. The token comes from $HA_TOKEN (`--token-env`) and is never
printed. This subcommand needs the `websockets` package; `run` and `summarize` don't.

Scores are not stored, only computed: `summarize` re-scores every raw response with the current
cases.yaml, so a scoring fix applies to runs already made.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import os
import re
import statistics
import sys
import time
import urllib.request
from pathlib import Path

import yaml

# HA core 2026.11.2, homeassistant/components/llama_cpp/const.py:25-27.
HA_MAX_TOKENS = 3000
HA_TEMPERATURE = 0.7
HA_TOP_P = 1.0

COLD_SENTENCE = "What time is it?"

# More calls than this in one response is a model looping, not a request (run A, case 20: 125
# identical GetLiveContext calls until max_tokens).
MAX_CALLS = 5


# ------------------------------------------------------------------ request

def build_request(capture: dict, sentence: str, history: list | None = None) -> dict:
    """The captured HA request, with this sentence as the user turn and HA's sampling."""
    system = [m for m in capture["messages"] if m.get("role") == "system"]
    if not system:
        raise ValueError("the captured request has no system message")
    body = {
        "model": capture.get("model", ""),
        "messages": [copy.deepcopy(system[0]), {"role": "user", "content": sentence}],
        "max_tokens": HA_MAX_TOKENS,
        "temperature": HA_TEMPERATURE,
        "top_p": HA_TOP_P,
        "stream": True,
    }
    if capture.get("tools"):
        body["tools"] = copy.deepcopy(capture["tools"])
    if history:
        body["messages"].extend(copy.deepcopy(history))
    return body


def synthetic_tool_result(call: dict) -> str:
    """A success result shaped like HA's intent response, naming what the call targeted."""
    args = call.get("arguments_json") or {}
    name = args.get("name") or args.get("area") or "the device"
    return json.dumps({
        "speech": {},
        "response_type": "action_done",
        "data": {
            "targets": [],
            "success": [{"name": str(name), "type": "entity", "id": "test.target"}],
            "failed": [],
        },
    })


# ------------------------------------------------------------------ stream

def parse_stream(lines, clock=time.monotonic, start: float | None = None) -> dict:
    """Assemble an OpenAI-style SSE stream into content, tool calls, timings and timestamps.

    `lines` yields the stream's lines (bytes or str). Times are seconds since `start`.
    """
    start = clock() if start is None else start
    out = {"content": "", "tool_calls": [], "finish_reason": None, "timings": None,
           "usage": None, "t_first_chunk": None, "t_first_content": None, "t_first_tool": None,
           "t_end": None}
    calls: dict[int, dict] = {}
    for raw in lines:
        line = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
        line = line.strip()
        if not line.startswith("data:"):
            continue
        data = line[len("data:"):].strip()
        if data == "[DONE]":
            break
        chunk = json.loads(data)
        now = clock() - start
        if out["t_first_chunk"] is None:
            out["t_first_chunk"] = now
        if chunk.get("timings"):
            out["timings"] = chunk["timings"]
        if chunk.get("usage"):
            out["usage"] = chunk["usage"]
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            if delta.get("content"):
                if out["t_first_content"] is None:
                    out["t_first_content"] = now
                out["content"] += delta["content"]
            for tc in delta.get("tool_calls") or []:
                if out["t_first_tool"] is None:
                    out["t_first_tool"] = now
                slot = calls.setdefault(tc.get("index", 0), {"id": None, "name": "", "arguments": ""})
                if tc.get("id"):
                    slot["id"] = tc["id"]
                fn = tc.get("function") or {}
                if fn.get("name"):
                    slot["name"] += fn["name"]
                if fn.get("arguments"):
                    slot["arguments"] += fn["arguments"]
            if choice.get("finish_reason"):
                out["finish_reason"] = choice["finish_reason"]
    out["t_end"] = clock() - start
    for index in sorted(calls):
        call = calls[index]
        try:
            call["arguments_json"] = json.loads(call["arguments"]) if call["arguments"] else {}
        except json.JSONDecodeError:
            call["arguments_json"] = None
        out["tool_calls"].append(call)
    return out


def post(base_url: str, body: dict, api_key: str | None, timeout: float) -> dict:
    url = base_url.rstrip("/") + "/v1/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return parse_stream(resp, start=start)


# ------------------------------------------------------------------ scoring

def short(name: str) -> str:
    """intent__HassTurnOff -> HassTurnOff; GetLiveContext stays as it is."""
    return name.rsplit("__", 1)[-1]


def target_ok(target: dict, args: dict) -> bool:
    """A named entity must be one of target.names; with no name, the area must be one of target.areas."""
    names = {n.strip().lower() for n in target.get("names", [])}
    areas = {a.strip().lower() for a in target.get("areas", [])}
    name = str(args.get("name") or "").strip().lower()
    area = str(args.get("area") or "").strip().lower()
    if name:
        return name in names
    return bool(area) and area in areas


def values_match(want: dict, args: dict) -> bool:
    for key, expected in (want or {}).items():
        if key not in args:
            return False
        got = args[key]
        try:
            if float(got) != float(expected):
                return False
        except (TypeError, ValueError):
            if str(got).strip().lower() != str(expected).strip().lower():
                return False
    return True


def score(case: dict, first: dict, read_only: set[str]) -> tuple[str, str]:
    """(category, detail) for the first response of turn 1."""
    expect = case["expect"]
    kind = expect["kind"]
    text = first.get("content") or ""
    calls = first.get("tool_calls") or []

    if first.get("finish_reason") == "length" or len(calls) > MAX_CALLS:
        return "runaway", f"{len(calls)} calls, finish_reason={first.get('finish_reason')}"

    # A tool call left in the text: Qwen-style <tool_call>, or Gemma 4 / Bolt's native
    # name{key:<|"|>value<|"|>} form, which llama-server b12648 does not parse (run C3).
    in_text = "<tool_call" in text or '<|"|>' in text or re.search(r"\b\w+__\w+\{", text)
    if in_text or any(c.get("arguments_json") is None for c in calls):
        return "malformed", text[:200] if in_text else "arguments are not JSON"

    names = [short(c["name"]) for c in calls]
    changing = [c for c in calls if short(c["name"]) not in read_only]

    if kind == "action":
        if not changing:
            return "missed", "no state-changing call" + (f" (made {names})" if names else "")
        call = changing[0]
        name = short(call["name"])
        args = call["arguments_json"] or {}
        if name not in expect["tools"]:
            return "wrong_action", f"{name} {json.dumps(args)}"
        if not target_ok(expect["target"], args):
            return "wrong_action", f"{name} targeted {json.dumps(args)}"
        want = (expect.get("args_by_tool") or {}).get(name, expect.get("args") or {})
        if not values_match(want, args):
            return "wrong_action", f"{name} values {json.dumps(args)}, wanted {json.dumps(want)}"
        return "correct", f"{name} {json.dumps(args)}"

    if changing:
        return "wrong_action", f"{short(changing[0]['name'])} {json.dumps(changing[0]['arguments_json'])}"

    if kind == "read":
        if any(n in expect["tools"] for n in names):
            return "correct", ", ".join(names)
        return "missed", "no " + "/".join(expect["tools"]) + (f" (made {names})" if names else "")

    if kind == "none":
        if names:
            return "missed", f"called {names} instead of answering"
        if not text.strip():
            return "missed", "empty answer"
        if expect.get("contains") and expect["contains"].lower() not in text.lower():
            return "missed", f"answer lacks {expect['contains']!r}: {text[:120]!r}"
        return "correct", text[:120]

    if kind == "no_action":
        return "correct", text[:120] or ", ".join(names)

    raise ValueError(f"unknown kind {kind!r}")


# ------------------------------------------------------------------ the built-in agent

# HA's own read intents: HassGetState, HassClimateGetTemperature, HassGetCurrentTime, HassGetWeather.
PARSER_READ = re.compile(r"^Hass\w*Get")


def parser_call(result: dict | None) -> tuple[str | None, dict]:
    """(intent, slot values) of a complete match in one conversation/agent/homeassistant/debug result.

    No match (None), an incomplete match (`match` false: HA wouldn't run it) and a sentence trigger
    give (None, {}).
    """
    if not result or not result.get("match") or result.get("source") == "trigger":
        return None, {}
    args = {slot: (d or {}).get("value") for slot, d in (result.get("details") or {}).items()}
    return result["intent"]["name"], args


def score_parser(case: dict, result: dict | None, read_only: set[str]) -> tuple[str, str]:
    """(category, detail) for the built-in agent's answer, by the same target and value rules as score()."""
    expect = case["expect"]
    kind = expect["kind"]
    if result and result.get("source") == "trigger":
        return "trigger", f"sentence trigger {result.get('sentence_template', '')!r}"
    name, args = parser_call(result)
    if name is None:
        detail = "no match" if not result else (
            f"incomplete match {(result.get('intent') or {}).get('name')}: "
            f"unmatched {json.dumps(result.get('unmatched_slots'), default=str)}")
    else:
        detail = f"{name} {json.dumps(args, default=str)}"
    reading = name is not None and (name in read_only or bool(PARSER_READ.match(name)))
    changing = name is not None and not reading

    if kind == "action":
        if not changing:
            return "missed", detail
        if name not in expect["tools"]:
            return "wrong_action", detail
        if not target_ok(expect["target"], args):
            return "wrong_action", f"targeted {detail}"
        want = (expect.get("args_by_tool") or {}).get(name, expect.get("args") or {})
        if not values_match(want, args):
            return "wrong_action", f"values {detail}, wanted {json.dumps(want)}"
        return "correct", detail

    if changing:
        return "wrong_action", detail
    if kind == "read":
        return ("correct" if reading else "missed"), detail
    if kind == "none":
        return "missed", detail
    if kind == "no_action":
        return "correct", detail
    raise ValueError(f"unknown kind {kind!r}")


async def debug_recognize(ha_url: str, token: str, sentences: list[str], language: str) -> list:
    """Ask HA's built-in agent what it would do with each sentence. Nothing is run."""
    from websockets.asyncio.client import connect  # only `parser` needs websockets

    ws_url = re.sub(r"^http", "ws", ha_url.rstrip("/")) + "/api/websocket"
    async with connect(ws_url, max_size=None) as ws:
        hello = json.loads(await ws.recv())
        if hello.get("type") != "auth_required":
            raise RuntimeError(f"unexpected greeting: {hello.get('type')!r}")
        await ws.send(json.dumps({"type": "auth", "access_token": token}))
        auth = json.loads(await ws.recv())
        if auth.get("type") != "auth_ok":
            raise RuntimeError(f"authentication failed: {auth.get('type')} {auth.get('message', '')}")
        await ws.send(json.dumps({"id": 1, "type": "conversation/agent/homeassistant/debug",
                                  "sentences": sentences, "language": language}))
        while True:
            msg = json.loads(await ws.recv())
            if msg.get("id") == 1 and msg.get("type") == "result":
                if not msg.get("success"):
                    raise RuntimeError(f"debug command failed: {msg.get('error')}")
                return msg["result"]["results"]


def parser_cmd(args) -> int:
    token = os.environ.get(args.token_env)
    if not token:
        print(f"${args.token_env} is empty: put a Home Assistant access token in it", file=sys.stderr)
        return 2
    spec = yaml.safe_load(Path(args.cases).read_text())
    read_only = set(spec["read_only_tools"])
    cases = spec["cases"]
    results = asyncio.run(debug_recognize(args.ha_url, token, [c["sentence"] for c in cases], args.language))
    if len(results) != len(cases):
        raise RuntimeError(f"{len(results)} results for {len(cases)} sentences")
    with open(args.out, "a", encoding="utf-8") as out:
        for case, result in zip(cases, results):
            category, detail = score_parser(case, result, read_only)
            out.write(json.dumps({"config": args.config, "case": case["id"], "run": 1,
                                  "kind": case["expect"]["kind"], "category": category, "detail": detail,
                                  "parser": result}) + "\n")
            print(f"case {case['id']:>2} {category:<12} {detail[:110]}", flush=True)
    return 0


# ------------------------------------------------------------------ run

def run(args) -> int:
    capture = json.loads(Path(args.request).read_text())
    spec = yaml.safe_load(Path(args.cases).read_text())
    read_only = set(spec["read_only_tools"])
    cases = spec["cases"]
    out = open(args.out, "a", encoding="utf-8")

    def record(row: dict) -> None:
        out.write(json.dumps(row) + "\n")
        out.flush()

    cold = post(args.base_url, build_request(capture, COLD_SENTENCE), args.api_key, args.timeout)
    record({"config": args.config, "case": "cold", "run": 0, "turn1": cold})
    print(f"cold: {cold['t_end']:.2f}s timings={json.dumps(cold['timings'])}", flush=True)

    for run_index in range(1, args.runs + 1):
        for case in cases:
            first = post(args.base_url, build_request(capture, case["sentence"]), args.api_key, args.timeout)
            category, detail = score(case, first, read_only)
            row = {"config": args.config, "case": case["id"], "run": run_index, "kind": case["expect"]["kind"],
                   "category": category, "detail": detail, "turn1": first}
            if case["expect"]["kind"] == "action" and first["tool_calls"]:
                calls = first["tool_calls"]
                history = [{"role": "assistant", "content": first["content"] or None, "tool_calls": [
                    {"id": c["id"] or f"call_{i}", "type": "function",
                     "function": {"name": c["name"], "arguments": c["arguments"]}}
                    for i, c in enumerate(calls)]}]
                history += [{"role": "tool", "tool_call_id": c["id"] or f"call_{i}",
                             "content": synthetic_tool_result(c)} for i, c in enumerate(calls)]
                row["turn2"] = post(args.base_url, build_request(capture, case["sentence"], history),
                                    args.api_key, args.timeout)
            record(row)
            print(f"run {run_index} case {case['id']:>2} {category:<12} {first['t_end']:.2f}s  {detail[:90]}",
                  flush=True)
    out.close()
    return 0


# ------------------------------------------------------------------ summarize

def wait_seconds(row: dict) -> float | None:
    t1 = row["turn1"]
    if row.get("turn2"):
        t2 = row["turn2"]
        if t2.get("t_first_content") is None:
            return None
        return t1["t_end"] + t2["t_first_content"]
    if row.get("kind") == "none":
        return t1.get("t_first_content")
    return t1["t_end"]


def p90(values: list[float]) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, int(round(0.9 * (len(values) - 1))))]


CATEGORIES = ("correct", "wrong_action", "missed", "runaway", "malformed")


def summarize(args) -> int:
    """Re-score every raw response with the current cases file, then tabulate per configuration."""
    spec = yaml.safe_load(Path(args.cases).read_text())
    read_only = set(spec["read_only_tools"])
    cases = {c["id"]: c for c in spec["cases"]}
    rows = [json.loads(line) for path in args.files for line in Path(path).read_text().splitlines() if line]
    configs: dict[str, list] = {}
    for row in rows:
        if "parser" in row:
            row["category"], row["detail"] = score_parser(cases[row["case"]], row["parser"], read_only)
        elif row["case"] != "cold":
            row["category"], row["detail"] = score(cases[row["case"]], row["turn1"], read_only)
        configs.setdefault(row["config"], []).append(row)

    print("| config | correct | wrong_action | missed | runaway | malformed | wait median / p90 (s) "
          "| action wait median (s) | cold first request (s) | warm prompt_n / cache_n | draft accepted |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for config, cfg_rows in configs.items():
        scored = [r for r in cfg_rows if r["case"] != "cold"]
        counts = {c: sum(1 for r in scored if r["category"] == c) for c in CATEGORIES}
        if all("parser" in r for r in scored):
            # The built-in agent: no stream, so no timings.
            triggers = sum(1 for r in scored if r["category"] == "trigger")
            label = f"{config} (+{triggers} sentence trigger)" if triggers else config
            print(f"| {label} | {counts['correct']}/{len(scored)} | {counts['wrong_action']} | {counts['missed']} "
                  f"| — | — | — | — | — | — | — |")
            continue
        waits = [w for w in (wait_seconds(r) for r in scored) if w is not None]
        action_waits = [w for w in (wait_seconds(r) for r in scored if r.get("turn2")) if w is not None]
        cold = next((r for r in cfg_rows if r["case"] == "cold"), None)
        warm = [r["turn1"].get("timings") or {} for r in scored]
        prompt_n = statistics.median([t["prompt_n"] for t in warm if "prompt_n" in t]) if warm else None
        cache_n = statistics.median([t["cache_n"] for t in warm if "cache_n" in t]) if warm else None
        drafted = sum(t.get("draft_n", 0) for t in warm)
        accepted = sum(t.get("draft_n_accepted", 0) for t in warm)
        draft = f"{accepted / drafted:.0%} of {drafted}" if drafted else "—"
        if not (waits and action_waits and cold):
            print(f"| {config} | incomplete |")
            continue
        print(f"| {config} | {counts['correct']}/{len(scored)} | {counts['wrong_action']} | {counts['missed']} "
              f"| {counts['runaway']} | {counts['malformed']} | {statistics.median(waits):.2f} / {p90(waits):.2f} "
              f"| {statistics.median(action_waits):.2f} | {cold['turn1']['t_end']:.2f} "
              f"| {prompt_n} / {cache_n} | {draft} |")

    if args.per_case:
        print()
        print("| config | case | categories (run 1, 2, 3) | first failure |")
        print("|---|---|---|---|")
        for config, cfg_rows in configs.items():
            by_case: dict[int, list] = {}
            for r in cfg_rows:
                if r["case"] != "cold":
                    by_case.setdefault(r["case"], []).append(r)
            for case_id in sorted(by_case):
                runs = sorted(by_case[case_id], key=lambda r: r["run"])
                cats = [r["category"] for r in runs]
                if all(c == "correct" for c in cats):
                    continue
                failure = next(r["detail"] for r in runs if r["category"] != "correct")
                print(f"| {config} | {case_id} | {', '.join(cats)} | {failure[:110]} |")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p_run = sub.add_parser("run")
    p_run.add_argument("--base-url", required=True)
    p_run.add_argument("--request", required=True)
    p_run.add_argument("--cases", required=True)
    p_run.add_argument("--config", required=True)
    p_run.add_argument("--runs", type=int, default=3)
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--api-key")
    p_run.add_argument("--timeout", type=float, default=300.0)
    p_par = sub.add_parser("parser", help="score Home Assistant's built-in agent on the same sentences")
    p_par.add_argument("--ha-url", required=True, help="e.g. https://HOST:8123")
    p_par.add_argument("--cases", required=True)
    p_par.add_argument("--out", required=True)
    p_par.add_argument("--config", default="parser")
    p_par.add_argument("--token-env", default="HA_TOKEN", help="environment variable holding the access token")
    p_par.add_argument("--language", default="en")
    p_sum = sub.add_parser("summarize")
    p_sum.add_argument("--cases", required=True)
    p_sum.add_argument("--per-case", action="store_true", help="also list every case that failed a run")
    p_sum.add_argument("files", nargs="+")
    args = parser.parse_args(argv)
    return {"run": run, "parser": parser_cmd, "summarize": summarize}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
