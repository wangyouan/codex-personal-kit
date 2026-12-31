"""One ephemeral, authenticated loopback exchange for a private OpenCode process."""
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile
import time

from scnet_direct import unique
from scnet_guard import require

NAME = "cleared"
TOKEN = "OC_SINGLE_USE_TOKEN"


def config(port, mid):
    def rule(action, resource="*", effect="deny"):
        return dict(action=action, resource=resource, effect=effect)

    policies = [rule(action) for action in (
        "provider.use", "integration.connect", "integration.use", "tool.use", "mcp.use",
        "plugin.use", "skill.use", "websearch.use", "experimental.server.pair")]
    policies += [rule(action, NAME, "allow") for action in ("provider.use", "integration.use")]
    provider = {
        "name": "Controlled public brief", "env": [TOKEN],
        "package": "@opencode/ai/providers/openai-compatible",
        "settings": {"baseURL": f"http://127.0.0.1:{port}/v1", "encoding": "none",
                     "headerTimeout": 1260000, "chunkTimeout": 1260000},
        "models": {mid: {"name": mid, "capabilities": {"tools": False, "input": ["text"],
            "output": ["text"]}, "limit": {"context": 262144, "output": 65536}}}}
    return {"model": f"{NAME}/{mid}", "providers": {NAME: provider}, "update": "disable",
            "snapshots": False, "compaction": {"auto": False}, "warming": False,
            # 2 avoids a synthetic final-step assistant message. Bridge still admits one request.
            "agents": {"build": {"steps": 2}, "title": {"disabled": True}, "summary": {"disabled": True}},
            "policies": policies, "permissions": [rule("*")]}


def environment(root, bridge):
    # Allowlist, never inherit user tokens, model settings, proxies or actual HOME.
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT",
            "PROCESSOR_ARCHITECTURE", "OS", "NUMBER_OF_PROCESSORS") if k in os.environ}
    for name in ("home", "config", "data", "cache", "state", "tmp", "work", "local", "roaming"):
        (root / name).mkdir()
    env.update(HOME=str(root / "home"), USERPROFILE=str(root / "home"),
               TEMP=str(root / "tmp"), TMP=str(root / "tmp"), TMPDIR=str(root / "tmp"),
               LOCALAPPDATA=str(root / "local"), APPDATA=str(root / "roaming"),
               PATH=str(Path(env["SystemRoot"]) / "System32"),
               DO_NOT_TRACK="1", OPENCODE_LOG_LEVEL="none", NO_PROXY="127.0.0.1,localhost",
               HTTP_PROXY="http://127.0.0.1:0", HTTPS_PROXY="http://127.0.0.1:0")
    env[TOKEN] = bridge.token
    for name in ("config", "data", "cache", "state"):
        env[f"XDG_{name.upper()}_HOME"] = str(root / name)
    for flag in ("DISABLE_MODELS_FETCH", "DISABLE_AUTOUPDATE", "DISABLE_FREE_MODELS",
                 "DISABLE_CLAUDE_CODE", "CONFIG_PROJECT_DISABLE", "DISABLE_PROJECT_CONFIG",
                 "FILEWATCHER_DISABLE"):
        env["OPENCODE_" + flag] = "1"
    directory = root / "config/opencode"
    directory.mkdir()
    (directory / "opencode.json").write_text(json.dumps(config(bridge.server_port, bridge.mid)),
                                             encoding="utf-8")
    return env


def frames(mid, text):
    # This is a local rendering of an already verified answer. The upstream
    # receipt (including the real provider stop condition) is kept separately.
    events = []
    for delta, reason in (({"role": "assistant"}, None), ({"content": text}, None), ({}, "stop")):
        events.append("data: " + json.dumps(dict(id="chatcmpl-local", model=mid,
            object="chat.completion.chunk", created=int(time.time()),
            choices=[dict(index=0, delta=delta, finish_reason=reason)]), ensure_ascii=False) + "\n\n")
    return ("".join(events) + "data: [DONE]\n\n").encode()


def validate(body, mid, prompt):
    value = json.loads(body.decode("utf-8"), object_pairs_hook=unique)
    require(value["model"] == mid and value.get("stream") is True and not value.get("tools"), "wrong_route")
    messages = value["messages"]
    require(messages and all(m["role"] == "system" for m in messages[:-1])
            and messages[-1]["role"] == "user", "unexpected_history")
    content = messages[-1]["content"]
    if isinstance(content, list):
        require(all(p["type"] == "text" for p in content), "non_text")
        content = "".join(p["text"] for p in content)
    require(isinstance(content, str) and content.strip() == prompt, "prompt_mismatch")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        b = self.server
        host = f"127.0.0.1:{b.server_port}"
        if (self.path != "/v1/chat/completions" or self.client_address[0] != "127.0.0.1"
                or self.headers.get_all("Host") != [host] or self.headers.get("Origin")
                or len(self.headers.get_all("Authorization", [])) != 1
                or not hmac.compare_digest(self.headers["Authorization"].encode(), b.auth)):
            self.send_error(403)
            return
        if b.claimed:
            b.extra = True
            self.send_error(400)
            return
        b.claimed = True
        try:
            n = int(self.headers["Content-Length"])
            require(0 < n <= 2**21 and not self.headers.get("Transfer-Encoding")
                    and len(self.headers.get_all("Content-Length")) == 1, "bad_frame")
            validate(self.rfile.read(n), b.mid, b.prompt)
            # Only the immutable approved bytes, never client-supplied system
            # instructions, tool schemas, directory names or request options.
            result = b.invoke()
            require(result["status"] == "success", "controller_stop")
            raw = frames(b.mid, result["text"])
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            b.sent = True
        except Exception as exc:
            b.error = str(exc) if str(exc) in {"wrong_route", "prompt_mismatch", "unexpected_history",
                "non_text", "bad_frame", "controller_stop"} else "bridge_failed"
            self.send_error(400)


class Bridge(HTTPServer):
    allow_reuse_address = False

    def __init__(self, mid, prompt, invoke):
        self.mid, self.prompt, self.invoke = mid, prompt, invoke
        self.token = secrets.token_hex(32)
        self.auth = ("Bearer " + self.token).encode()
        self.claimed = self.sent = self.extra = False
        self.error = None
        super().__init__(("127.0.0.1", 0), Handler)
        self.timeout = 0.15

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(5)
        return conn, addr

    def handle_error(self, *args):
        self.error = self.error or "bridge_io"


def launch(exe, mid, prompt, invoke, events):
    with tempfile.TemporaryDirectory(prefix="oc-public-", ignore_cleanup_errors=True) as tmp, \
            Bridge(mid, prompt, invoke) as bridge:
        root = Path(tmp)
        env = environment(root, bridge)
        cmd = [str(exe), "run", "--standalone", "--format", "json", "--title",
               "Public brief", "--model", f"{NAME}/{mid}"]
        source = root / "brief"
        source.write_bytes(prompt.encode())
        deadline = time.monotonic() + 1320
        startup = time.monotonic() + 75
        with source.open("rb") as inp, events.open("xb") as out, (root / "err").open("wb") as err:
            proc = subprocess.Popen(cmd, cwd=root / "work", env=env, stdin=inp,
                                    stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                while proc.poll() is None:
                    require(time.monotonic() < (deadline if bridge.claimed else startup), "cli_timeout")
                    bridge.handle_request()
                    if bridge.error or bridge.extra:
                        break
                require(not bridge.extra, "duplicate_request")
                require(not bridge.error, bridge.error or "bridge_failed")
                require(bridge.sent and proc.returncode == 0, "cli_exit")
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait(timeout=10)
