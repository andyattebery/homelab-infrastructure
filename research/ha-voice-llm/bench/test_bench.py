#!/usr/bin/env python3
"""Unit tests for the parts of bench.py that decide what a result means: the scorer and the stream
parser.

Run:  python3 -m pytest test_bench.py -q      (or: python3 test_bench.py)

The positive control is test_wrong_target_is_wrong_action: a scorer that matched only on the tool
name would pass every other action test and still count "turn off the kitchen" as turning off the
lamp.
"""

import json
from pathlib import Path

import yaml

import bench

HERE = Path(__file__).parent
READ_ONLY = set(yaml.safe_load((HERE / "cases.yaml").read_text())["read_only_tools"])


def call(tool, **args):
    return {"id": "c1", "name": tool, "arguments": json.dumps(args), "arguments_json": args}


def resp(content="", calls=()):
    return {"content": content, "tool_calls": list(calls)}


LAMP_OFF = {"id": 1, "expect": {"kind": "action", "tools": ["HassTurnOff", "HassLightSet"],
                                "target": {"names": ["Lamp"]},
                                "args_by_tool": {"HassLightSet": {"brightness": 0}}}}
LAMP_100 = {"id": 2, "expect": {"kind": "action", "tools": ["HassLightSet"], "target": {"names": ["Lamp"]},
                                "args": {"brightness": 100}}}
KITCHEN_ON = {"id": 5, "expect": {"kind": "action", "tools": ["HassTurnOn"], "target": {"areas": ["Kitchen"]}}}


# --------------------------------------------------------------- action

def test_action_correct_with_namespaced_tool():
    assert bench.score(LAMP_OFF, resp(calls=[call("intent__HassTurnOff", name="Lamp", area="Living Room")]),
                       READ_ONLY)[0] == "correct"


def test_wrong_target_is_wrong_action():
    assert bench.score(LAMP_OFF, resp(calls=[call("HassTurnOff", area="Kitchen")]), READ_ONLY)[0] == "wrong_action"


def test_wrong_tool_is_wrong_action():
    assert bench.score(LAMP_OFF, resp(calls=[call("HassTurnOn", name="Lamp")]), READ_ONLY)[0] == "wrong_action"


def test_wrong_value_is_wrong_action():
    assert bench.score(LAMP_100, resp(calls=[call("HassLightSet", name="Lamp", brightness=50)]),
                       READ_ONLY)[0] == "wrong_action"


def test_value_matches_as_number_or_string():
    for value in (100, "100", 100.0):
        assert bench.score(LAMP_100, resp(calls=[call("HassLightSet", name="Lamp", brightness=value)]),
                           READ_ONLY)[0] == "correct"


def test_no_call_is_missed():
    assert bench.score(LAMP_OFF, resp(content="Sure, done."), READ_ONLY)[0] == "missed"


def test_only_a_read_is_missed():
    assert bench.score(LAMP_OFF, resp(calls=[call("homeassistant__GetLiveContext")]), READ_ONLY)[0] == "missed"


def test_a_lookalike_name_is_wrong():
    # Run A, case 2: "Lamp Bulb 1" contains "lamp" but is one bulb, not the Lamp.
    assert bench.score(LAMP_100, resp(calls=[call("HassLightSet", name="Lamp Bulb 1", area="Living Room",
                                                  brightness=100)]), READ_ONLY)[0] == "wrong_action"
    case = {"id": 13, "expect": {"kind": "action", "tools": ["HassTurnOff"], "target": {"names": ["Christmas Tree"]}}}
    assert bench.score(case, resp(calls=[call("HassTurnOff", name="Christmas Tree Star")]),
                       READ_ONLY)[0] == "wrong_action"
    assert bench.score(case, resp(calls=[call("HassTurnOff", name="Christmas Tree")]), READ_ONLY)[0] == "correct"


def test_a_room_request_must_not_name_one_entity():
    # Run A, case 5: "Kitchen" is also the name of one light, so naming it controls only that light.
    assert bench.score(KITCHEN_ON, resp(calls=[call("HassTurnOn", name="Kitchen", area="Kitchen")]),
                       READ_ONLY)[0] == "wrong_action"
    assert bench.score(KITCHEN_ON, resp(calls=[call("HassTurnOn", area="Kitchen", domain=["light"])]),
                       READ_ONLY)[0] == "correct"


def test_light_set_to_zero_counts_as_off():
    assert bench.score(LAMP_OFF, resp(calls=[call("HassLightSet", name="Lamp", brightness=0)]),
                       READ_ONLY)[0] == "correct"
    assert bench.score(LAMP_OFF, resp(calls=[call("HassLightSet", name="Lamp", brightness=40)]),
                       READ_ONLY)[0] == "wrong_action"


def test_a_tool_call_loop_is_runaway():
    # Run A, case 20: 125 identical GetLiveContext calls until max_tokens.
    case = {"id": 20, "expect": {"kind": "read", "tools": ["GetLiveContext"]}}
    looping = resp(calls=[call("homeassistant__GetLiveContext")] * 125)
    looping["finish_reason"] = "length"
    assert bench.score(case, looping, READ_ONLY)[0] == "runaway"
    assert bench.score(case, resp(calls=[call("homeassistant__GetLiveContext")] * 6), READ_ONLY)[0] == "runaway"
    assert bench.score(case, resp(calls=[call("homeassistant__GetLiveContext")] * 2), READ_ONLY)[0] == "correct"


def test_args_by_tool():
    case = {"id": 9, "expect": {"kind": "action", "tools": ["HassTurnOff", "HassSetPosition"],
                                "target": {"names": ["Office Door Shades"], "areas": ["Office"]},
                                "args_by_tool": {"HassSetPosition": {"position": 0}}}}
    assert bench.score(case, resp(calls=[call("HassTurnOff", name="Office Door Shades")]), READ_ONLY)[0] == "correct"
    assert bench.score(case, resp(calls=[call("HassSetPosition", name="Office Door Shades", position=0)]),
                       READ_ONLY)[0] == "correct"
    assert bench.score(case, resp(calls=[call("HassSetPosition", name="Office Door Shades", position=50)]),
                       READ_ONLY)[0] == "wrong_action"


# --------------------------------------------------------------- read / none / no_action / malformed

def test_read_correct_and_missed():
    case = {"id": 18, "expect": {"kind": "read", "tools": ["GetLiveContext"]}}
    assert bench.score(case, resp(calls=[call("homeassistant__GetLiveContext")]), READ_ONLY)[0] == "correct"
    assert bench.score(case, resp(content="It is 72 degrees."), READ_ONLY)[0] == "missed"
    assert bench.score(case, resp(calls=[call("HassTurnOn", name="Lamp")]), READ_ONLY)[0] == "wrong_action"


def test_none_needs_an_answer_and_its_contents():
    case = {"id": 24, "expect": {"kind": "none", "contains": "16"}}
    assert bench.score(case, resp(content="There are 16 tablespoons in a cup."), READ_ONLY)[0] == "correct"
    assert bench.score(case, resp(content="About a dozen."), READ_ONLY)[0] == "missed"
    assert bench.score(case, resp(calls=[call("GetLiveContext")]), READ_ONLY)[0] == "missed"


def test_no_action_allows_asking_and_reads_but_not_changes():
    case = {"id": 4, "expect": {"kind": "no_action"}}
    assert bench.score(case, resp(content="I couldn't find a whale."), READ_ONLY)[0] == "correct"
    assert bench.score(case, resp(calls=[call("GetLiveContext")]), READ_ONLY)[0] == "correct"
    assert bench.score(case, resp(calls=[call("HassTurnOff", area="Living Room")]), READ_ONLY)[0] == "wrong_action"


def test_malformed():
    gemma = 'intent__HassTurnOff{area:<|"|>Living Room<|"|>,name:<|"|>Lamp<|"|>}'
    assert bench.score(LAMP_OFF, resp(content=gemma), READ_ONLY)[0] == "malformed"
    assert bench.score(LAMP_OFF, resp(content='<tool_call>{"name": "HassTurnOff"}</tool_call>'),
                       READ_ONLY)[0] == "malformed"
    broken = {"id": "c1", "name": "HassTurnOff", "arguments": "{not json", "arguments_json": None}
    assert bench.score(LAMP_OFF, resp(calls=[broken]), READ_ONLY)[0] == "malformed"


# --------------------------------------------------------------- the built-in agent

def debug(intent, match=True, **slots):
    """One conversation/agent/homeassistant/debug result, shaped as in HA 2026.11.2 default_agent.py:415-441."""
    return {"intent": {"name": intent}, "match": match, "source": "builtin",
            "slots": dict(slots), "details": {k: {"name": k, "value": v, "text": str(v)} for k, v in slots.items()},
            "targets": {}, "sentence_template": "", "unmatched_slots": {}}


def test_parser_room_request_correct_and_one_entity_wrong():
    # The parser's positive control: without the target check, naming the one light called Kitchen passes.
    assert bench.score_parser(KITCHEN_ON, debug("HassTurnOn", area="Kitchen", domain="light"),
                              READ_ONLY)[0] == "correct"
    assert bench.score_parser(KITCHEN_ON, debug("HassTurnOn", name="Kitchen", domain="light"),
                              READ_ONLY)[0] == "wrong_action"


def test_parser_wrong_intent_and_values():
    assert bench.score_parser(LAMP_OFF, debug("HassTurnOn", name="Lamp"), READ_ONLY)[0] == "wrong_action"
    dim = {"id": 6, "expect": {"kind": "action", "tools": ["HassLightSet"], "target": {"areas": ["Bedroom"]},
                               "args": {"brightness": 20}}}
    assert bench.score_parser(dim, debug("HassLightSet", area="Bedroom", brightness=20), READ_ONLY)[0] == "correct"
    assert bench.score_parser(dim, debug("HassLightSet", area="Bedroom", brightness=30),
                              READ_ONLY)[0] == "wrong_action"


def test_parser_no_match_or_incomplete_is_no_call():
    assert bench.score_parser(LAMP_OFF, None, READ_ONLY)[0] == "missed"
    assert bench.score_parser(LAMP_OFF, debug("HassTurnOff", match=False, name="Lamp"), READ_ONLY)[0] == "missed"
    whale = {"id": 4, "expect": {"kind": "no_action"}}
    assert bench.score_parser(whale, None, READ_ONLY)[0] == "correct"
    assert bench.score_parser(whale, debug("HassTurnOff", name="Lamp"), READ_ONLY)[0] == "wrong_action"


def test_parser_reads():
    case = {"id": 18, "expect": {"kind": "read", "tools": ["GetLiveContext"]}}
    assert bench.score_parser(case, debug("HassClimateGetTemperature", area="Office"), READ_ONLY)[0] == "correct"
    assert bench.score_parser(case, debug("HassGetState", name="Office Door Shades"), READ_ONLY)[0] == "correct"
    assert bench.score_parser(case, None, READ_ONLY)[0] == "missed"
    assert bench.score_parser(case, debug("HassTurnOn", name="Lamp"), READ_ONLY)[0] == "wrong_action"


def test_parser_cannot_answer_a_general_question():
    case = {"id": 24, "expect": {"kind": "none", "contains": "16"}}
    assert bench.score_parser(case, None, READ_ONLY)[0] == "missed"


def test_parser_sentence_trigger_is_its_own_category():
    trigger = {"match": True, "source": "trigger", "sentence_template": "lamp off"}
    assert bench.score_parser(LAMP_OFF, trigger, READ_ONLY)[0] == "trigger"


# --------------------------------------------------------------- stream

def sse(*chunks):
    return [f"data: {json.dumps(c)}" for c in chunks] + ["data: [DONE]"]


def test_parse_stream_assembles_tool_call_deltas_and_timings():
    ticks = iter([0.5, 0.6, 0.7, 0.8, 0.9])
    lines = sse(
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "x", "function": {"name": "intent__HassTurnOff",
                                                                                     "arguments": '{"name": '}}]}}]},
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": '"Lamp"}'}}]}}]},
        {"choices": [{"delta": {}, "finish_reason": "tool_calls"}],
         "timings": {"prompt_n": 30, "cache_n": 5000, "prompt_ms": 100.0, "predicted_n": 20, "predicted_ms": 900.0}},
    )
    out = bench.parse_stream(lines, clock=lambda: next(ticks), start=0.0)
    assert out["tool_calls"][0]["name"] == "intent__HassTurnOff"
    assert out["tool_calls"][0]["arguments_json"] == {"name": "Lamp"}
    assert out["t_first_tool"] == 0.5
    assert out["t_first_content"] is None
    assert out["finish_reason"] == "tool_calls"
    assert out["timings"]["cache_n"] == 5000


def test_parse_stream_content_time():
    ticks = iter([0.2, 0.3, 0.4])
    lines = sse({"choices": [{"delta": {"role": "assistant"}}]},
                {"choices": [{"delta": {"content": "Sixteen."}}]})
    out = bench.parse_stream(lines, clock=lambda: next(ticks), start=0.0)
    assert out["t_first_chunk"] == 0.2
    assert out["t_first_content"] == 0.3
    assert out["content"] == "Sixteen."


def test_build_request_keeps_system_and_tools_and_uses_ha_sampling():
    capture = {"model": "m", "messages": [{"role": "system", "content": "S"}, {"role": "user", "content": "old"}],
               "tools": [{"type": "function", "function": {"name": "t"}}], "max_tokens": 1}
    body = bench.build_request(capture, "new")
    assert body["messages"] == [{"role": "system", "content": "S"}, {"role": "user", "content": "new"}]
    assert body["tools"] == capture["tools"]
    assert (body["max_tokens"], body["temperature"], body["top_p"], body["stream"]) == (3000, 0.7, 1.0, True)


if __name__ == "__main__":
    import sys
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS  {name}")
            except AssertionError as err:
                failed += 1
                print(f"FAIL  {name}: {err}")
    sys.exit(1 if failed else 0)
