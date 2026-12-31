"""Tests for files/htpc-01/zinc/engine-bench.py, run as the playbook runs it: a program with the key in the environment."""
import json
import pathlib
import re
import subprocess
import sys
import threading

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stand_in_server  # noqa: E402

SCRIPT = HERE.parents[1] / "files" / "htpc-01" / "zinc" / "engine-bench.py"


@pytest.fixture
def run(tmp_path):
    servers = []

    def start(answer, *parts, key=stand_in_server.KEY):
        s = stand_in_server.server(0, answer, stand_in_server.KEY)
        servers.append(s)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        out = tmp_path / f"{len(servers)}.json"
        done = subprocess.run([sys.executable, str(SCRIPT), f"http://127.0.0.1:{s.server_port}", str(out), *parts], text=True,
                              capture_output=True, env={"API_KEY": key}, timeout=50)
        assert not s.seen or text(s.seen[0]) == "Say hello."            # so that no part measures the loading
        # Nor is the request that only counts a prompt's tokens one of the part's own. It is the one that doesn't stream.
        return done, [b for b in s.seen[1:] if b.get("stream")], json.loads(out.read_text()) if out.exists() else None

    yield start
    for s in servers:
        s.shutdown()


def talk(body):
    return "Let me think.", "Here it is.", []


def text(body):
    return "\n".join(m.get("content") or "" for m in body["messages"])


# ---- speed
def test_speed_sends_three_of_each_length_with_the_model_cards_sampling(run):
    done, seen, results = run(talk, "speed")
    assert done.returncode == 0, done.stderr
    assert len(seen) == 9
    for body in seen:
        assert (body["temperature"], body["top_p"], body["top_k"], body["max_tokens"]) == (1.0, 0.95, 20, 512)
    lengths = [len(text(b)) for b in seen]
    assert max(lengths[:3]) < 600 and all(14000 < n < 18000 for n in lengths[3:6]) and all(56000 < n < 68000 for n in lengths[6:])
    assert re.search(r"^speed, 16K prompt: reads [\d,]+ tok/s \([\d,]+-[\d,]+\), writes [\d.]+ tok/s \([\d.]+-[\d.]+\), first word after [\d.]+ s$",
                     done.stdout, re.M), done.stdout
    assert len(results["parts"]["speed"]["requests"]) == 9


def test_no_two_requests_start_alike(run):
    # An engine would answer a prompt that starts like an earlier one from its cache, and the reading speed would mean nothing.
    _, seen, _ = run(talk, "speed")
    assert len({text(b)[:40] for b in seen}) == 9


def test_two_runs_send_the_same_prompts_after_the_first_line(run):
    (_, a, _), (_, b, _) = run(talk, "speed", "session", "quality"), run(talk, "speed", "session", "quality")
    assert [text(x).split("\n", 1)[1] for x in a] == [text(x).split("\n", 1)[1] for x in b]


# ---- session
def test_a_session_has_ten_turns_that_build_on_each_other(run):
    done, seen, results = run(talk, "session")
    assert done.returncode == 0, done.stderr
    assert len(seen) == 10
    for before, after in zip(seen, seen[1:]):
        assert after["messages"][:len(before["messages"])] == before["messages"]
        assert [m["role"] for m in after["messages"][-2:]] == ["assistant", "user"]
    assert 190000 < len(text(seen[-1])) < 260000            # about 60,000 of Qwen's tokens
    assert re.search(r"^session: 10 turns, .* writes [\d.]+ tok/s", done.stdout, re.M), done.stdout


# ---- needles
def needle(body):
    place = re.search(r"access code of the (\w+)\?", text(body)).group(1)
    return "", re.search(rf"access code of the {place} is (\w+)", text(body)).group(1), []


def test_the_codes_are_at_10_50_and_90_percent(run):
    done, seen, results = run(needle, "needles=20000")
    assert done.returncode == 0, done.stderr
    assert len(seen) == 3
    prompt = text(seen[0])
    at = [m.start() / len(prompt) for m in re.finditer(r"The access code of the \w+ is", prompt)]
    assert [round(x, 1) for x in at] == [0.1, 0.5, 0.9]
    assert 19000 < stand_in_server.tokens(seen[0]["messages"]) < 21000
    assert "needles: found 3 of 3" in done.stdout


def test_the_three_questions_share_one_long_beginning(run):
    _, seen, _ = run(needle, "needles=20000")
    beginnings = {text(b).rsplit("\n", 1)[0] for b in seen}
    assert len(beginnings) == 1


def test_a_code_that_is_not_found_is_counted_and_exits_0(run):
    # What an engine gets wrong is a result. Only a request that fails is an error.
    done, _, _ = run(talk, "needles=20000")
    assert "needles: found 0 of 3" in done.stdout
    assert done.returncode == 0


# ---- quality
def test_quality_asks_40_questions_at_temperature_0(run):
    done, seen, results = run(talk, "quality")
    assert len(seen) == 40 and {b["temperature"] for b in seen} == {0}
    assert "quality: 0 of 40 right" in done.stdout
    kinds = [q["kind"] for q in results["parts"]["quality"]["questions"]]
    assert (kinds.count("arithmetic"), kinds.count("code"), kinds.count("facts")) == (14, 13, 13)


def test_the_right_answers_are_right(run):
    # The results name the wanted answer, so a second run can give exactly those. The arithmetic and the programs are worked out here again.
    _, seen, results = run(talk, "quality")
    wanted = {q["question"]: q["wanted"] for q in results["parts"]["quality"]["questions"]}
    checked = 0
    for question, answer in wanted.items():
        if m := re.search(r"What is (.+)\?", question):
            assert str(eval(m.group(1).replace("mod", "%"))) == answer
            checked += 1
        elif m := re.search(r"```python\n(.+?)```", question, re.S):
            ran = subprocess.run([sys.executable, "-c", m.group(1)], capture_output=True, text=True, check=True)
            assert ran.stdout.strip() == answer
            checked += 1
    assert checked == 27

    def right(body):
        return "", "Some words.\n\n**Answer: " + next(a for q, a in wanted.items() if q in text(body)) + "**", []
    done, _, _ = run(right, "quality")
    assert "quality: 40 of 40 right" in done.stdout


def test_a_wrong_answer_in_the_right_form_is_wrong(run):
    done, _, _ = run(lambda body: ("", "Answer: 12345", []), "quality")
    assert "quality: 0 of 40 right" in done.stdout


def test_the_facts_are_right(run):
    _, _, results = run(talk, "quality")
    for q in results["parts"]["quality"]["questions"]:
        if q["kind"] != "facts":
            continue
        rows = [dict(zip(("line", "place", "count", "thing", "who"), m)) for m in
                re.findall(r"^(\d+)\. To the (\w+): (\d+) (\w+)s, brought by (\w+)\.$", q["question"], re.M)]
        assert len(rows) == 80
        ask = q["question"].rsplit("\n", 1)[1]
        if m := re.search(r"How many (\w+)s went to the (\w+) in all", ask):
            got = sum(int(r["count"]) for r in rows if (r["thing"], r["place"]) == m.groups())
        elif m := re.search(r"How many deliveries did (\w+) bring to the (\w+)", ask):
            got = sum((r["who"], r["place"]) == m.groups() for r in rows)
        elif m := re.search(r"Who brought the largest single delivery to the (\w+)", ask):
            there = sorted((int(r["count"]), r["who"]) for r in rows if r["place"] == m.group(1))
            assert there[-1][0] > there[-2][0]              # one answer only
            got = there[-1][1]
        assert str(got) == q["wanted"], ask


# ---- tools
def caller(body):
    if body["messages"][-1]["role"] == "tool":
        return "", "It is " + body["messages"][-1]["content"], []
    if "Lisbon" in text(body):
        return "", "", [("get_weather", {"city": "Lisbon"})]
    return "", "", [("create_event", {"title": "Dentist", "date": "2027-03-14", "minutes": 45})]


def test_tool_calls_are_checked_and_answered(run):
    done, seen, _ = run(caller, "tools")
    assert "tools: 2 of 2 right" in done.stdout, done.stdout + done.stderr
    assert len(seen) == 4
    assert seen[1]["messages"][-1]["tool_call_id"] == seen[1]["messages"][-2]["tool_calls"][0]["id"]


@pytest.mark.parametrize("minutes", ["45", 30])
def test_a_wrong_argument_or_a_string_for_a_number_is_wrong(run, minutes):
    def bad(body):
        thought, said, calls = caller(body)
        return thought, said, [(n, {**a, "minutes": minutes} if "minutes" in a else a) for n, a in calls]
    done, _, _ = run(bad, "tools")
    assert "tools: 1 of 2 right" in done.stdout


def test_an_answer_in_words_is_no_tool_call(run):
    done, _, _ = run(talk, "tools")
    assert "tools: 0 of 2 right" in done.stdout


# ---- soak and idle
def test_a_soak_counts_requests_and_failures(run):
    done, seen, results = run(talk, "soak=0.05", "speed")
    assert done.returncode == 0, done.stderr
    m = re.search(r"^soak: (\d+) requests in [\d.]+ minutes, 0 failed", done.stdout, re.M)
    assert m and int(m.group(1)) >= 2, done.stdout


def test_a_soak_goes_on_after_a_failure_and_the_run_exits_1(run):
    done, seen, _ = run("error", "soak=0.05")
    m = re.search(r"^soak: (\d+) requests in [\d.]+ minutes, (\d+) failed", done.stdout, re.M)
    assert m and int(m.group(2)) >= 2, done.stdout
    assert done.returncode == 1
    assert "the engine stopped" in done.stdout


def test_idle_reports_the_next_first_word(run):
    done, seen, _ = run(talk, "idle=0.01")
    assert len(seen) == 2
    assert re.search(r"^idle: .* first word after [\d.]+ s$", done.stdout, re.M), done.stdout


# ---- what goes wrong
def test_a_failed_request_exits_1_says_why_and_keeps_the_results_so_far(run):
    done, _, results = run("error", "speed", "tools")
    assert done.returncode == 1
    assert "the engine stopped" in done.stdout
    assert results["parts"]["speed"]["failed"] and results["parts"]["tools"]["failed"]


@pytest.mark.parametrize("answer", [talk, "error"])
def test_the_key_is_never_printed_or_kept(run, answer):
    done, _, results = run(answer, "speed", "tools")
    assert stand_in_server.KEY[:6] not in done.stdout + done.stderr + json.dumps(results)


def test_a_refused_key_exits_1_without_printing_it(run):
    done, _, _ = run(talk, "speed", key="anotherkey9876543210")
    assert done.returncode == 1
    assert "401" in done.stdout + done.stderr
    assert "anotherkey" not in done.stdout + done.stderr


def test_an_unknown_part_is_refused_before_anything_is_sent(run):
    done, seen, _ = run(talk, "speed", "sped")
    assert done.returncode == 2 and not seen
