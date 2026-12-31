"""A stand-in for ZINC's server: only what llama-swap, gpu-mode and the benchmark client ask it for.

    python3 stand_in_server.py <port> [right|error]

"right" answers with the code that the prompt hides, and "error" fails after the stream has started, the way ZINC reports a dead engine. As
ZINC 0.7.0 does, it has no key, no /v1/messages/count_tokens, wants its own name for the model, and answers in one piece if a request doesn't ask
for a stream. Each request's settings go to $SEEN.

The tests of engine-bench.py give server() a function in place of the word. It gets the request, and returns the thinking, the answer
and the tool calls. With `key`, it refuses requests without it, as llama-swap does in front of ZINC.
"""
import json
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "fixturekey0123456789"
MODEL = "qwen4-35b-a3b-q4k-m"


def tokens(messages):
    return sum(len(re.findall(r"\w|[^\w\s]", m.get("content") or "")) for m in messages)     # not Qwen's count, but it grows with the text


def find_code(answer):
    def reply(body):
        code = re.search(r"access code of the archive is (\w+)", body["messages"][0]["content"])
        return "Let me look.", code.group(1) if code else "NONE", []
    return reply


def server(port, answer="right", key=None):
    reply_to = answer if callable(answer) else find_code(answer)

    class Handler(BaseHTTPRequestHandler):
        seen = []           # every chat request's body

        def log_message(self, *args):
            pass

        def reply(self, code, body):
            data = json.dumps(body, separators=(",", ":")).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def refused(self):
            if not key or self.headers.get("Authorization") == f"Bearer {key}":
                return False
            self.reply(401, {"error": {"message": "missing or wrong API key"}})
            return True

        def do_GET(self):
            if self.path == "/health":
                self.reply(200, {"status": "ok", "active_model": MODEL, "context_length": 1048576})
            elif not self.refused():
                self.reply(200, {"data": [{"id": MODEL}]})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.refused():
                return
            if self.path != "/v1/chat/completions":
                self.reply(404, {"error": {"message": "unknown route"}})
                return
            if body["model"] != MODEL:
                self.reply(409, {"error": {"message": "that isn't the active model"}})
                return
            effort = body.get("reasoning_effort")
            thinks = body.get("enable_thinking", (body.get("chat_template_kwargs") or {}).get("enable_thinking"))
            if None not in (effort, thinks) and thinks != (effort != "none"):
                self.reply(400, {"error": {"message": "reasoning_effort conflicts with enable_thinking"}})
                return
            if os.environ.get("SEEN"):
                with open(os.environ["SEEN"], "a") as f:
                    f.write(json.dumps({k: v for k, v in body.items() if k != "messages"}) + "\n")
            count = tokens(body["messages"])
            Handler.seen.append(body)
            hello = body["messages"][0]["content"] == "Say hello."         # the client's first request, which always goes right
            if not body.get("stream"):
                self.reply(200, {"choices": [{"message": {"content": "A"}}], "usage": {"prompt_tokens": count, "completion_tokens": 1}})
                return
            thought, said, calls = ("", "Hello.", []) if hello else reply_to(body)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            self.wfile.write(b": keep-alive\n\n")
            chunks = [{"choices": [{"delta": {"role": "assistant"}}]},
                      {"choices": [{"delta": {"reasoning_content": thought}}]}]
            if answer == "error" and not hello:
                chunks.append({"error": {"type": "server_error", "message": "the engine stopped"}})
            else:
                chunks += [{"choices": [{"delta": {"content": said}}]}] if said else []
                # A call's arguments arrive in pieces.
                for i, (name, arguments) in enumerate(calls):
                    text = json.dumps(arguments)
                    chunks += [{"choices": [{"delta": {"tool_calls": [{"index": i, "id": f"call{i}", "function": {"name": name, "arguments": text[:4]}}]}}]},
                               {"choices": [{"delta": {"tool_calls": [{"index": i, "function": {"arguments": text[4:]}}]}}]}]
                chunks += [{"choices": [{"delta": {}, "finish_reason": "tool_calls" if calls else "stop"}],
                            "usage": {"prompt_tokens": count, "completion_tokens": 9, "prompt_tokens_details": {"cached_tokens": 0}}}]
            try:
                for c in chunks:
                    self.wfile.write(b"data: " + json.dumps(c).encode() + b"\n\n")
                    self.wfile.flush()
                    time.sleep(0.002)       # so that the writing takes a time that can be measured
                self.wfile.write(b"data: [DONE]\n\n")
            except (BrokenPipeError, ConnectionResetError):
                pass                        # the client hung up, which engine-bench.py does on purpose

    made = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    made.seen = Handler.seen
    return made


if __name__ == "__main__":
    server(int(sys.argv[1]), *sys.argv[2:3]).serve_forever()
