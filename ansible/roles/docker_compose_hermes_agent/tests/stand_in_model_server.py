"""An OpenAI-compatible server that stands in for a model, for agents.yml.

It answers every chat with "pong from <NAME>", and logs one JSON line per chat: which key and model came, and which agents
Hermes offers for a handed-over task. Words in the last message make it do something else:
- HANDOVER [route=<agent>]: call delegate_task, with that agent as the task's profile;
- SHOWENV: run a command that lists the names of the model servers' variables it can see.
While the file /control/<NAME> holds "502", every request gets that.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NAME, MODEL, KEY, WINDOW = os.environ["NAME"], os.environ["MODEL"], os.environ["KEY"], int(os.environ["WINDOW"])
SHOW_ENV = "env | grep -oE '^(OPENAI|HERMES_CUSTOM)[A-Z_]*' | sort -u; echo end-of-env"


def text(content):
    if isinstance(content, str):
        return content
    return " ".join(part.get("text", "") for part in content or [] if isinstance(part, dict))


def answer(request, tools):
    last = request["messages"][-1]
    said = text(last.get("content"))
    if last["role"] == "tool":
        return {"role": "assistant", "content": f"{NAME} got: {said}"}, "stop"
    call = None
    if "HANDOVER" in said and "delegate_task" in tools:
        task = {"goal": "Reply with one word."}
        task.update({"profile": word[6:] for word in said.split() if word.startswith("route=")})
        call = ("delegate_task", {"tasks": [task]})
    elif "SHOWENV" in said and "terminal" in tools:
        call = ("terminal", {"command": SHOW_ENV})
    if call is None:
        return {"role": "assistant", "content": f"pong from {NAME}"}, "stop"
    function = {"name": call[0], "arguments": json.dumps(call[1])}
    return {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": function}]}, "tool_calls"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def reply(self, code, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def down(self):
        try:
            with open(f"/control/{NAME}", encoding="utf-8") as handle:
                return handle.read().strip() == "502"
        except OSError:
            return False

    def do_GET(self):
        if self.down():
            return self.reply(502, {"error": "bad gateway"})
        return self.reply(200, {"object": "list", "data": [{"id": MODEL, "object": "model", "context_length": WINDOW}]})

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.down():
            return self.reply(502, {"error": "bad gateway"})
        tools = {tool["function"]["name"]: tool["function"] for tool in request.get("tools") or []}
        task = tools.get("delegate_task", {}).get("parameters", {}).get("properties", {}).get("tasks", {}).get("items", {})
        right_key = self.headers.get("Authorization") == f"Bearer {KEY}"
        pictures = [part for message in request["messages"] if isinstance(message.get("content"), list)
                    for part in message["content"] if part.get("type") == "image_url"]
        print(json.dumps({"key": "right" if right_key else "wrong", "model": request.get("model"), "pictures": len(pictures),
                          "offered": task.get("properties", {}).get("profile", {}).get("enum")}), flush=True)
        if not right_key:
            return self.reply(401, {"error": {"message": "wrong key"}})
        if request.get("model") != MODEL:
            return self.reply(404, {"error": {"message": f"model_not_found: {request.get('model')}"}})
        message, reason = answer(request, tools)
        usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        base = {"id": "x", "created": 1, "model": MODEL}
        if not request.get("stream"):
            return self.reply(200, {**base, "object": "chat.completion", "usage": usage,
                                    "choices": [{"index": 0, "message": message, "finish_reason": reason}]})
        delta = dict(message)
        if "tool_calls" in delta:
            delta["tool_calls"] = [{**call, "index": index} for index, call in enumerate(delta["tool_calls"])]
        base["object"] = "chat.completion.chunk"
        chunks = [{**base, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                  {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": reason}], "usage": usage}]
        body = b"".join(b"data: " + json.dumps(chunk).encode() + b"\n\n" for chunk in chunks) + b"data: [DONE]\n\n"
        return self.reply(200, body, "text/event-stream")


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
