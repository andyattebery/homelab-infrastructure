"""Measures an LLM server through its OpenAI API. On 2026-12-30, Strata, Radiance and ZINC got these same requests on htpc-01
(research/strata-host/qwen4-htpc-01.md), so new numbers can be compared with those.

    API_KEY=... python3 engine-bench.py <url> <results.json> <part>...

playbook-htpc-01-zinc-bench.yaml runs it on htpc-01. The parts, in the order given:

    speed            prompts of about 50, 4,000 and 16,000 tokens, three of each, 512 tokens of answer
    session          a coding chat of ten turns that grows to about 60,000 tokens
    needles[=N]      three codes hidden at 10, 50 and 90% of N tokens (900,000), asked for one after the other
    quality          40 questions with one right answer each, at temperature 0
    tools            two tool calls, each with its result and the answer to it
    soak=M           M minutes of mixed requests with pauses. Some are cut off, as by a closed browser tab
    idle=M           a request, M minutes without one, and another: what the engine holds meanwhile, and how fast it is back

Every engine gets the same words. Only the first line of a prompt is new each time, so that no cache holds the prompt already. The code
in the prompts is from Python's own library on the machine it runs on. No request says whether to think: that is the server's default.

Reading speed is the prompt's tokens by the time to the first word, writing speed the answer's tokens by the time after it, both as the
client sees them. The engine counts the tokens. A summary is printed, and every request is in the results file, with its answer. It
exits 1 if a request failed. A wrong answer is a result, not a failure. The key is never printed.
"""
import contextlib
import io
import json
import os
import pathlib
import random
import re
import secrets
import statistics
import sys
import sysconfig
import threading
import time
import urllib.error
import urllib.request

CARD_SAMPLING = {"temperature": 1.0, "top_p": 0.95, "top_k": 20}        # Qwen's own for Qwen4 with thinking
EXACT = {"temperature": 0}
SIZES = {"short": 0, "4K": 15500, "16K": 62000}                         # characters of code; a token is a bit under four
NAMES = {"short": "short prompt", "4K": "4K prompt", "16K": "16K prompt"}


class Failed(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------------- the engine

def ask(path, body=None):
    request = urllib.request.Request(URL + path, None if body is None else json.dumps(body).encode(),
                                     {"Authorization": "Bearer " + os.environ["API_KEY"], "Content-Type": "application/json"})
    try:
        return urllib.request.urlopen(request, timeout=1800)            # the longest silence: a very long prompt being read
    except urllib.error.HTTPError as e:
        raise Failed(f"{path} answered {e.code}: {e.read(300).decode(errors='replace')}") from None
    except OSError as e:
        raise Failed(f"no answer from {path}: {e}") from None


def chat(messages, max_tokens, cut_after=None, **more):
    """One request, streamed. With cut_after, the client hangs up after that many pieces of the answer."""
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}, **more}
    started, first, last, pieces = time.monotonic(), None, None, 0
    text, thinking, finish, usage, calls = "", "", None, None, {}
    try:
        with ask("/v1/chat/completions", body) as stream:
            for line in stream:
                if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
                    continue
                chunk = json.loads(line[6:])
                if chunk.get("error"):
                    raise Failed("the engine stopped the answer: " + str(chunk["error"].get("message", chunk["error"])))
                usage = chunk.get("usage") or usage
                for choice in chunk.get("choices") or []:
                    delta = choice.get("delta") or {}
                    finish = choice.get("finish_reason") or finish
                    for call in delta.get("tool_calls") or []:
                        kept = calls.setdefault(call.get("index", 0), {"id": "", "name": "", "arguments": ""})
                        kept["id"] = call.get("id") or kept["id"]
                        function = call.get("function") or {}
                        kept["name"] = function.get("name") or kept["name"]
                        kept["arguments"] += function.get("arguments") or ""
                    if delta.get("content") or delta.get("reasoning_content") or delta.get("tool_calls"):
                        last = time.monotonic() - started
                        first = last if first is None else first
                        pieces += 1
                        text += delta.get("content") or ""
                        thinking += delta.get("reasoning_content") or ""
                if cut_after and pieces >= cut_after:
                    return {"cut": True, "first": first}
    except (OSError, ValueError) as e:
        raise Failed(f"the answer broke off: {e}") from None
    if first is None or not usage:
        raise Failed("the answer ended without a word or without its token count")
    prompt, written = usage["prompt_tokens"], usage["completion_tokens"]
    return {"prompt": prompt, "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0, "written": written,
            "first": first, "total": last, "reads": prompt / first, "writes": (written - 1) / (last - first) if last > first else None,
            "finish": finish, "text": text, "thinking": thinking, "calls": [calls[i] for i in sorted(calls)]}


def count_tokens(messages):
    """How many tokens a prompt has."""
    body = {"model": MODEL, "messages": messages}
    try:
        return json.load(ask("/v1/messages/count_tokens", body))["input_tokens"]
    except Failed as e:                                                 # ZINC doesn't know this one, but counts with each answer
        if "answered 404" not in str(e):
            raise
    return json.load(ask("/v1/chat/completions", {**body, "max_tokens": 1}))["usage"]["prompt_tokens"]


# ------------------------------------------------------------------------------------------------------- the PC, while it works

def card_memory_file():
    for device in pathlib.Path("/sys/bus/pci/devices").glob("*/device"):
        if device.read_text().strip() == "0x7550":                      # the RX 9070 XT, not the graphics in the CPU
            return device.parent / "mem_info_vram_used"


def memory():
    """The card's memory in use and the free RAM, in MiB. None where the machine has no such thing, as in the tests."""
    card = free = None
    if CARD:
        card = int(CARD.read_text()) >> 20
    with contextlib.suppress(OSError):
        free = int(re.search(r"^MemAvailable:\s+(\d+)", open("/proc/meminfo").read(), re.M).group(1)) >> 10
    return card, free


class Watch(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.over, self.seen = threading.Event(), [memory()]

    def run(self):
        while not self.over.wait(0.5):
            self.seen.append(memory())

    def result(self):
        self.over.set()
        cards, frees = ([x for x in column if x is not None] for column in zip(*self.seen))
        return {"card_most_mib": max(cards, default=None), "ram_free_least_mib": min(frees, default=None)}


# --------------------------------------------------------------------------------------------------------------- the prompts

def new_line():
    return f"Request {secrets.token_hex(8)}\n"


def code(module, start, length):
    source = (pathlib.Path(sysconfig.get_paths()["stdlib"]) / f"{module}.py").read_text(encoding="utf-8")
    if start + length > len(source):
        raise SystemExit(f"{module}.py has only {len(source)} characters here, and {start + length} are needed")
    return source[start:start + length]


def middle(values, form="{:,.0f}"):
    values = [v for v in values if v is not None]
    if not values:
        return "nothing measured"
    return "{} tok/s ({}-{})".format(*(form.format(v) for v in (statistics.median(values), min(values), max(values))))


# ----------------------------------------------------------------------------------------------------------------- the parts

SHORT = ["Explain how a hash table handles collisions. Compare chaining with open addressing for a cache with many deletions, and "
         "end with a short example in Python.",
         "Explain what happens between typing an address into a browser and seeing the page. Name each protocol, and say where the "
         "time usually goes.",
         "Write a Python function that merges overlapping intervals. Explain why it is correct, and how it behaves for a million "
         "intervals."]
REVIEW = "\n\nReview this code. Name the three most important problems, and show the corrected code for each."


def speed(keep):
    requests = keep["requests"] = []
    for size, length in SIZES.items():
        for i, module in enumerate(["argparse", "tarfile", "typing"]):
            prompt = SHORT[i] if not length else code(module, 0, length) + REVIEW
            answer = chat([{"role": "user", "content": new_line() + prompt}], 512, **CARD_SAMPLING)
            requests.append({"size": size, **answer})
        done = [r for r in requests if r["size"] == size]
        reads = f"reads {middle([r['reads'] for r in done])}, " if length else ""
        print(f"speed, {NAMES[size]}: {reads}writes {middle([r['writes'] for r in done], '{:.1f}')}, "
              f"first word after {statistics.median(r['first'] for r in done):.2f} s")


ASKS = ["Explain what this part does, and name anything that looks wrong.", "Add type hints to the functions in this part.",
        "Write tests for the edge cases of this part.", "How does this part depend on the parts before it?",
        "Find the slowest function here, and make it faster."]


def session(keep):
    turns = keep["turns"] = []
    messages, began = [], time.monotonic()
    for turn in range(10):
        part = code("_pydecimal", turn * 20000, 20000)
        start = new_line() if turn == 0 else ""
        messages.append({"role": "user", "content": f"{start}Part {turn + 1} of the module:\n```python\n{part}\n```\n{ASKS[turn % 5]}"})
        turns.append(chat(list(messages), 512, **CARD_SAMPLING))
        # The chat goes on with this reply and not with the engine's own, so that every engine reads the same ten turns.
        messages.append({"role": "assistant", "content": f"Here is the part that matters:\n```python\n{part[4000:5500]}\n```\nI would keep "
                                                         "the rest as it is, and cover this part with tests first."})
    keep["seconds"] = time.monotonic() - began
    writing = sum(t["total"] - t["first"] for t in turns)
    print(f"session: 10 turns, {turns[-1]['prompt']:,} tokens at the end, {keep['seconds']:.0f} s in all, "
          f"writes {sum(t['written'] for t in turns) / writing:.1f} tok/s, by turn {middle([t['writes'] for t in turns], '{:.1f}')}, "
          f"first word after {statistics.median(t['first'] for t in turns):.2f} s (at most {max(t['first'] for t in turns):.2f})")


THINGS = "lamp chair ladder bucket radio kettle basket clock mirror candle hammer blanket".split()
PLACES = "cellar attic garden hallway workshop kitchen stable library tower courtyard".split()


def needles(keep, wanted=900000):
    dice = random.Random(20261230)
    codes = {place: "%08X" % dice.getrandbits(32) for place in ("archive", "observatory", "lighthouse")}

    def haystack(count):
        lines = [f"{i:06d}. The {dice.choice(THINGS)} in the {dice.choice(PLACES)} was counted {dice.randint(2, 999)} times."
                 for i in range(count)]
        for part, (place, hidden) in zip((0.9, 0.5, 0.1), reversed(codes.items())):         # from the back, so that no place moves
            lines.insert(int(count * part), f"The access code of the {place} is {hidden}.")
        return "\n".join(lines)

    sample = [{"role": "user", "content": haystack(1000)}]
    text = new_line() + haystack(round(1000 * int(wanted) / count_tokens(sample)))
    asked = keep["asked"] = []
    for place, hidden in codes.items():
        question = f"\nWhat is the access code of the {place}? Reply with that code and nothing else."
        answer = chat([{"role": "user", "content": text + question}], 16384, **EXACT)
        asked.append({"place": place, "right": hidden in answer["text"], **answer})
        print(f"needles: {place}: {'found' if hidden in answer['text'] else 'NOT found'}, {answer['prompt']:,} tokens, "
              f"{answer['cached']:,} of them from the cache, first word after {answer['first']:.1f} s "
              f"({(answer['prompt'] - answer['cached']) / answer['first']:,.0f} tok/s)", flush=True)
    print(f"needles: found {sum(a['right'] for a in asked)} of 3")


def programs(dice, i):
    n = dice.randint
    word = "".join(dice.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(6))
    return [
        f"xs = {[n(2, 60) for _ in range(9)]}\nout = []\nfor i, x in enumerate(xs):\n    if x % 3 == i % 3:\n        out.append(x * i)\n"
        "    else:\n        out.insert(0, x - i)\nprint(sum(out[::2]) - sum(out[1::2]))\n",
        f"t = ''\nfor i, ch in enumerate('{word}' * 2):\n    t = ch + t if i * {n(3, 7)} % 4 < 2 else t + ch\nprint(t[{n(1, 3)}::2])\n",
        f"def f(n, k):\n    if n < k:\n        return n + k\n    return 2 * f(n - k, k + 1) - f(n // 2, k)\n\nprint(f({n(30, 60)}, {n(2, 4)}))\n",
        f"seen, x = [], {n(100, 999)}\nwhile x not in seen:\n    seen.append(x)\n    x = (x * {n(3, 9)} + {n(11, 99)}) % {n(37, 97)}\n"
        "print(len(seen), seen.index(x), x)\n",
    ][i % 4]


def output_of(source):
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        exec(source, {})
    return said.getvalue().strip()


def facts(dice, i):
    people = ["Ada", "Boris", "Chloe", "Dinesh", "Elena", "Farid"]
    while True:
        rows = [(dice.choice(PLACES[:5]), dice.randint(2, 99), dice.choice(THINGS[:6]), dice.choice(people)) for _ in range(80)]
        place, _, thing, who = dice.choice(rows)
        there = sorted((r[1], r[3]) for r in rows if r[0] == place)
        if there[-1][0] > there[-2][0]:                                 # one largest delivery, so one right answer
            break
    table = "\n".join(f"{n}. To the {r[0]}: {r[1]} {r[2]}s, brought by {r[3]}." for n, r in enumerate(rows, 1))
    question, wanted = [
        (f"How many {thing}s went to the {place} in all?", sum(r[1] for r in rows if (r[0], r[2]) == (place, thing))),
        (f"Who brought the largest single delivery to the {place}?", there[-1][1]),
        (f"How many deliveries did {who} bring to the {place}?", sum((r[0], r[3]) == (place, who) for r in rows)),
    ][i % 3]
    return f"{table}\n{question}", str(wanted)


def questions():
    dice, made = random.Random(20261230), []
    for i in range(14):
        a, b, c, d, m = (dice.randint(*size) for size in ((1000, 9999), (1000, 9999), (100, 999), (100, 999), (101, 997)))
        sum_ = f"{a} * {b} - {c} * {d}" if i % 2 else f"({a} * {b} + {c}) mod {m}"
        made.append(("arithmetic", f"What is {sum_}?", str(a * b - c * d if i % 2 else (a * b + c) % m)))
    for i in range(13):
        source = programs(dice, i)
        made.append(("code", f"What does this Python program print?\n```python\n{source}```", output_of(source)))
    return made + [("facts", *facts(dice, i)) for i in range(13)]


def plain(answer):
    return re.sub(r"[*`'\"\s,.$]", "", answer).lower()


def quality(keep):
    kept = keep["questions"] = []
    for kind, question, wanted in questions():
        rule = "Answer the question below. End with a line that says \"Answer: \" and the answer alone."
        answer = chat([{"role": "user", "content": f"{new_line()}{rule}\n\n{question}"}], 8192, **EXACT)
        said = re.findall(r"answer:(.*)", answer["text"], re.I)
        kept.append({"kind": kind, "question": question, "wanted": wanted, "said": said[-1].strip() if said else None,
                     "right": bool(said) and plain(said[-1]) == plain(wanted), **answer})
    by_kind = [f"{kind} {sum(q['right'] for q in kept if q['kind'] == kind)} of {sum(q['kind'] == kind for q in kept)}"
               for kind in ("arithmetic", "code", "facts")]
    print(f"quality: {sum(q['right'] for q in kept)} of 40 right ({', '.join(by_kind)}), {sum(q['finish'] == 'length' for q in kept)} ran "
          f"out of room, {sum(q['written'] for q in kept):,} tokens written")
    for q in kept:
        if not q["right"]:
            print(f"quality: wrong, {q['kind']}: {q['question'].splitlines()[-1][:90]!r} wanted {q['wanted']!r}, said {q['said']!r}")


def tool(name, about, **fields):
    return {"type": "function", "function": {"name": name, "description": about, "parameters": {
        "type": "object", "properties": {k: {"type": v} for k, v in fields.items()}, "required": list(fields)}}}


TOOLS = [tool("get_weather", "The weather in a city right now", city="string"),
         tool("create_event", "Puts an event into the calendar. The date is YYYY-MM-DD.", title="string", date="string", minutes="integer")]
TOOL_CASES = [("What is the weather in Lisbon right now?", "get_weather", {"city": "Lisbon"}, "18 degrees and raining", "18"),
              ("Put a 45 minute event called Dentist into my calendar on 14 March 2027.", "create_event",
               {"title": "Dentist", "date": "2027-03-14", "minutes": 45}, "event 7731 created", "")]


def tools(keep):
    kept = keep["calls"] = []
    for question, name, wanted, result, must_say in TOOL_CASES:
        messages = [{"role": "user", "content": new_line() + question}]
        call = chat(messages, 4096, tools=TOOLS, **EXACT)
        made = call["calls"][0] if len(call["calls"]) == 1 else None
        try:
            right = bool(made) and made["name"] == name and json.loads(made["arguments"]) == wanted
        except ValueError:
            right = False
        after = None
        if right:
            messages += [{"role": "assistant", "content": call["text"], "tool_calls": [
                {"id": made["id"], "type": "function", "function": {"name": name, "arguments": made["arguments"]}}]},
                {"role": "tool", "tool_call_id": made["id"], "content": result}]
            after = chat(messages, 4096, tools=TOOLS, **EXACT)
            right = bool(after["text"].strip()) and must_say in after["text"]
        kept.append({"question": question, "right": right, "call": call, "after": after})
        if not right:
            print(f"tools: wrong: {question!r} got {call['calls'] or call['text'][:120]!r}, then {after and after['text'][:120]!r}")
    print(f"tools: {sum(c['right'] for c in kept)} of 2 right")


def soak(keep, minutes):
    dice, kept = random.Random(7), []
    keep["requests"] = kept
    began, until, chat_so_far = time.monotonic(), time.monotonic() + 60 * float(minutes), []

    def once(kind, messages, **more):
        entry = {"kind": kind, "at": round(time.monotonic() - began, 1)}
        try:
            answer = chat(messages, 512, **more, **CARD_SAMPLING)
            entry |= {k: answer.get(k) for k in ("prompt", "cached", "written", "first", "writes", "cut")}
        except Failed as e:
            entry["failed"] = str(e)
        kept.append(entry)

    while time.monotonic() < until:
        kind = dice.choice(["short", "short", "short", "4K", "4K", "16K", "chat", "chat", "cut", "two at once"])
        module = dice.choice(["argparse", "tarfile", "typing", "_pydecimal", "inspect", "doctest"])
        short = [{"role": "user", "content": new_line() + dice.choice(SHORT)}]
        if kind in ("4K", "16K"):
            once(kind, [{"role": "user", "content": new_line() + code(module, 0, SIZES[kind]) + REVIEW}])
        elif kind == "chat":
            chat_so_far = [] if len(chat_so_far) > 16 else chat_so_far
            start = "" if chat_so_far else new_line()
            chat_so_far += [{"role": "user", "content": start + code(module, 1000 * len(chat_so_far), 9000) + "\n\n" + dice.choice(ASKS)}]
            once(kind, list(chat_so_far))
            chat_so_far.append({"role": "assistant", "content": "I would keep it as it is, and add tests first."})
        elif kind == "two at once":
            both = [threading.Thread(target=once, args=(kind, short)) for _ in range(2)]
            for t in both:
                t.start()
            for t in both:
                t.join()
        else:
            once(kind, short, cut_after=20 if kind == "cut" else None)
        pause = dice.uniform(0, 45) if float(minutes) >= 1 else 0.05        # the tests soak for seconds
        time.sleep(max(0.0, min(pause, until - time.monotonic())))

    failed = [r for r in kept if "failed" in r]
    writes = [r["writes"] for r in kept if r.get("writes")]
    third = max(1, len(writes) // 3)
    print(f"soak: {len(kept)} requests in {(time.monotonic() - began) / 60:.1f} minutes, {len(failed)} failed, "
          f"writes {middle(writes[:third], '{:.1f}')} in the first third and {middle(writes[-third:], '{:.1f}')} in the last")
    for r in failed[:5]:
        print(f"soak: failed at {r['at']} s, {r['kind']}: {r['failed']}")
    if failed:
        raise Failed(f"{len(failed)} requests of the soak failed")


def idle(keep, minutes):
    def hello():
        return chat([{"role": "user", "content": new_line() + "Say hello in five words."}], 512, **CARD_SAMPLING)

    warm, busy = hello(), memory()
    time.sleep(60 * float(minutes))
    quiet = memory()
    back = hello()
    keep |= {"warm": warm, "busy_mib": busy, "quiet_mib": quiet, "back": back}
    print(f"idle: with the model the card has {busy[0]} MiB in use and {busy[1]} MiB of RAM are free, after {minutes} minutes without a "
          f"request {quiet[0]} and {quiet[1]}. The next first word after {back['first']:.1f} s")


# --------------------------------------------------------------------------------------------------------------------- main

PARTS = {f.__name__: f for f in (speed, session, needles, quality, tools, soak, idle)}


def main(out, wanted):
    results, failed = {"model": MODEL, "began": time.strftime("%Y-%m-%d %H:%M:%S %Z"), "parts": {}}, False
    try:                                                                # it may have to load the model first, which no part should measure
        first = chat([{"role": "user", "content": "Say hello."}], 512)
    except Failed as e:
        sys.exit(f"The first request failed: {e}")
    print(f"ready: the first word came after {first['first']:.1f} s", flush=True)
    for part in wanted:
        name, _, value = part.partition("=")
        keep = results["parts"][name] = {}
        watch = Watch()
        watch.start()
        try:
            PARTS[name](keep, *([value] if value else []))
        except Failed as e:
            keep["failed"], failed = str(e), True
            print(f"{name}: FAILED: {e}")
        keep["memory"] = watch.result()
        print(f"{name}: at most {keep['memory']['card_most_mib']} MiB of the card in use, at least "
              f"{keep['memory']['ram_free_least_mib']} MiB of RAM free", flush=True)
        out.write_text(json.dumps(results, indent=1))
    return failed


if __name__ == "__main__":
    if len(sys.argv) < 4 or any(p.partition("=")[0] not in PARTS for p in sys.argv[3:]):
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    URL, CARD = sys.argv[1], card_memory_file()
    try:
        MODEL = json.load(ask("/v1/models"))["data"][0]["id"]
    except Failed as e:
        sys.exit(f"The engine doesn't answer: {e}")
    sys.exit(main(pathlib.Path(sys.argv[2]), sys.argv[3:]))
