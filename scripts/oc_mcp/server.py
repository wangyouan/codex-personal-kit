"""Windows stdio MCP for scoped public OpenCode briefs and local checks."""
import os
import sys

# Reject unexpected names, including inherited API keys, before loading local code.
_ALLOWED = frozenset("APPDATA COMSPEC HOMEDRIVE HOMEPATH LOCALAPPDATA PATH PATHEXT PROGRAMDATA PROGRAMFILES SYSTEMDRIVE SYSTEMROOT TEMP TMP USERDOMAIN USERNAME USERPROFILE WINDIR".split())
_REQUIRED = {"SYSTEMROOT", "WINDIR", "USERPROFILE", "LOCALAPPDATA", "PROGRAMFILES", "TEMP", "TMP"}
if __name__ == "__main__":
    for name in set(os.environ) & {"PROGRAMFILES(X86)", "PROGRAMW6432", "SHELL", "TMPDIR"}:
        del os.environ[name]
    if not (os.name == "nt" and sys.flags.isolated and sys.flags.no_site and
            sys.dont_write_bytecode and len(sys.argv) == 1 and _REQUIRED <= set(os.environ) <= _ALLOWED):
        raise SystemExit(77)

import hashlib
import importlib.util
import json
from pathlib import Path
import queue
import threading

ROOT = Path(__file__).resolve().parent
VERSIONS = ("2025-11-25","2025-06-18")


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def emit(data):
    sys.stdout.buffer.write(json.dumps(data, ensure_ascii=True, allow_nan=False).encode("ascii")+b"\n")
    sys.stdout.buffer.flush()


def fingerprint(path):
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise ValueError
    return hashlib.sha256(path.read_bytes()).hexdigest()


class VerifiedSource:
    """Import the verified bytes, never path neighbours or cached bytecode."""
    def __init__(self):
        self.files = {}

    def add(self, path, digest):
        key = path.stem
        if path.is_symlink() or path.is_junction() or not path.is_file():
            raise ValueError
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError
        if key in self.files:
            if self.files[key] != (path, data):
                raise ValueError
        elif key in sys.modules or not key.isidentifier() or key in sys.stdlib_module_names:
            raise ValueError
        self.files[key] = (path, data)

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.files:
            return importlib.util.spec_from_loader(fullname, self)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        path, data = self.files[module.__name__]
        module.__file__ = str(path)
        exec(compile(data, str(path), "exec"), module.__dict__)


def load():
    if ROOT != Path.cwd() or ROOT.is_junction() or ROOT.is_symlink():
        raise ValueError
    host = json.loads((ROOT / "host.json").read_bytes(), object_pairs_hook=unique)
    if host["python"] != fingerprint(Path(sys.executable)) or host["profile"] != str(Path.home()):
        raise ValueError
    if fingerprint(ROOT/"server.py") != host["files"]["server.py"]:
        raise ValueError
    source = VerifiedSource()
    for f in ("service.py", "identity.py", "consent.py"):
        source.add(ROOT/f, host["files"][f])
    sys.meta_path.insert(0, source)
    import service
    return service.Broker(ROOT, host, source)


def parse(raw):
    msg = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    if (type(msg) is not dict or msg.get("jsonrpc") != "2.0"
            or set(msg)-{"jsonrpc","id","method","params"}):
        raise ValueError
    op = msg["method"]
    params = msg.get("params", {})
    if not isinstance(op,str) or type(params) is not dict or type(params.pop("_meta",{})) is not dict:
        raise ValueError
    rid = msg.get("id")
    if "id" in msg and (type(rid) is not int or not 0 <= rid < 2**31):
        raise ValueError
    return rid, op, params


class Session:
    def __init__(self, broker):
        self.broker = broker
        self.state = 0
        self.calls = set()

    def handle(self, msg, cancelled):
        rid, op, params = msg
        if rid is None:
            if op == "notifications/initialized" and self.state == 1 and not params:
                self.state = 2
            return
        if op == "initialize" and self.state == 0 and params.get("protocolVersion") in VERSIONS:
            self.state = 1
            return dict(protocolVersion=params["protocolVersion"], capabilities={"tools":{}},
                        serverInfo={"name":"oc-research","version":"0.2.0"})
        if op == "ping" and not params:
            return {}
        if self.state != 2:
            raise ValueError
        if op == "tools/list" and not params:
            return dict(tools=self.broker.tools())
        if op == "tools/call" and set(params) in ({"name"}, {"name","arguments"}):
            if rid in self.calls or len(self.calls)>=256 or type(params.get("arguments",{})) is not dict:
                raise ValueError
            self.calls.add(rid)
            report = self.broker.run(params["name"], params.get("arguments",{}), cancelled)
            return dict(content=[dict(type="text",text=json.dumps(report,ensure_ascii=False))],
                        isError=report["status"] not in ("success","verified","declined"))
        raise ValueError


def serve(broker):
    # A closed client or cancelled call must never release a pending approval.
    inbox = queue.Queue(maxsize=16)
    closed = threading.Event()
    abort = set()
    def receive():
        try:
            while True:
                raw = sys.stdin.buffer.readline(32769)
                if not raw or len(raw) > 32768 or not raw.endswith(b"\n"):
                    break
                msg = parse(raw)
                if msg[1]=="notifications/cancelled" and msg[0] is None:
                    abort.add(msg[2]["requestId"])
                    if len(abort)>128:
                        break
                else:
                    inbox.put_nowait(msg)
        except Exception:
            pass
        finally:
            closed.set()
    threading.Thread(target=receive,daemon=True).start()
    session = Session(broker)
    while not closed.is_set():
        try:
            msg = inbox.get(timeout=.25)
        except queue.Empty:
            continue
        rid = msg[0]
        try:
            data = session.handle(msg, lambda: closed.is_set() or rid in abort)
            if rid is not None:
                emit(dict(jsonrpc="2.0",id=rid,result=data))
        except Exception:
            if rid is not None:
                emit(dict(jsonrpc="2.0",id=rid,error={"code":-32601,"message":"blocked"}))


if __name__ == "__main__":
    try:
        serve(load())
    except Exception:
        os._exit(78)
    os._exit(0)
