"""Approval policy. No controller code or provider credentials in the proof stage."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets

import consent
import identity


def blocked(code):
    return dict(status="blocked",code=code,delivery="not_sent")


def persist(path, data):
    with path.open("xb") as out:
        out.write(json.dumps(data,ensure_ascii=True,sort_keys=True).encode())
        out.flush()
        os.fsync(out.fileno())


def when():
    return datetime.now(timezone.utc).isoformat()


def declaration(name, desc, properties, required):
    return dict(name=name,description=desc,inputSchema=dict(
        type="object",properties=properties,required=required,additionalProperties=False))


def healthy(path):
    return not path.is_symlink() and not path.is_junction()


class Broker:
    def __init__(self, root, host, source=None):
        self.root = root
        self.host = host
        self.source = source
        # Keep the original human receipts intact across a reviewed local
        # upgrade. Only the code digests can differ, never owner/profile/Python.
        proof = dict(host)
        if "proof_files" in proof:
            proof["files"] = proof.pop("proof_files")
        self.binding = hashlib.sha256(json.dumps(proof,sort_keys=True).encode()).hexdigest()
        self.state = root/"state"
        if not healthy(self.state) or not self.state.is_dir():
            raise ValueError

    def tools(self):
        return [
            declaration("approval_test","Zero-network test only. Human must decide in the local OpenCode window. First decline, then accept a separate test. No API keys.",{},[]),
            declaration("synthetic_test","Only after identity and approval verification and explicit local enrollment. One fixed synthetic OpenCode check, requires a local human decision.",
                        {"route":dict(type="string",enum=["offline","gpt","xmu","scnet"])},["route"]),
            declaration("public_brief","Submit ONE reviewed public or synthetic short text to the named model. May send immediately under standing approval. Classify material first. Never send private, unpublished or restricted data, attachments, paths, secrets, or prior attempts. Use openai-astra for check/review/code, scnet-max for structure/code/test. No fallback.",
                        {"job_id":dict(type="string",pattern="^[a-zA-Z0-9_-]{1,48}$"),
                         "provider":dict(type="string",enum=["openai-astra","scnet-max"]),
                         "material":dict(type="string",enum=["public","synthetic"]),
                         "task":dict(type="string",maxLength=16),
                         "brief":dict(type="string",maxLength=480),
                         "independent_of":dict(type="string",maxLength=80)},
                        ["job_id","provider","task","brief","material"])
        ]

    @contextmanager
    def lock(self):
        import msvcrt
        path = self.state/"control.lock"
        if not healthy(path):
            raise ValueError
        with path.open("a+b") as file:
            file.seek(0)
            msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
            try:
                yield
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)

    def current(self):
        return identity.classify(self.host["owner"])

    def ask(self, message, cancelled):
        if cancelled() or self.current()!="desktop_match":
            return "unavailable"
        result = consent.isolated_confirm(message,cancelled,self.host["files"]["consent.py"])
        if result=="timeout" or cancelled():
            return "timeout" if result=="timeout" else "cancelled"
        return result if result in ("yes","no") and self.current()=="desktop_match" else "unavailable"

    def audit(self, kind, **fields):
        persist(self.state/("event-"+secrets.token_hex(12)+".json"),dict(at=when(),event=kind,**fields))

    def steps(self):
        previous = None
        count = 0
        for i, (name, choice) in enumerate((("denied","no"),("accepted","yes")), 1):
            f = self.state/(name+".json")
            if not os.path.lexists(f):
                continue
            if not healthy(f) or not f.is_file() or count != i-1:
                raise ValueError
            raw = f.read_bytes()
            row = json.loads(raw)
            if type(row) is not dict or type(row.get("at")) is not str:
                raise ValueError
            stamp = datetime.fromisoformat(row["at"])
            expected = dict(step=i,choice=choice,at=stamp.isoformat(),binding=self.binding)
            if (stamp.tzinfo != timezone.utc or (previous and stamp <= previous)
                    or raw != json.dumps(expected,sort_keys=True).encode()):
                raise ValueError
            previous, count = stamp, i
        return count

    def proof(self, cancelled):
        decline = self.state/"denied.json"
        accept = self.state/"accepted.json"
        count = self.steps()
        if count == 2:
            return blocked("approval_tests_complete")
        step = count+1
        label = "拒绝测试，请选择「否」" if step==1 else "仅本次允许，请选择「是」"
        message = ("OpenCode 本机审批验收  "+str(step)+"/2\n\n"+label+
                   "\n\n仅测试人工决定，不发送数据，不连接任何模型。\n身份已匹配本机安装者，未提权。"
                   "\n此操作不授予以后的调用权限。")
        self.audit("proof_requested",step=step)
        choice = self.ask(message,cancelled)
        self.audit("proof_decision",step=step,choice=choice)
        if choice!=("no" if step==1 else "yes"):
            return blocked("no_approval_"+choice)
        if cancelled():
            return blocked("cancelled")
        persist(decline if step==1 else accept,dict(step=step,choice=choice,at=when(),binding=self.binding))
        if self.steps()!=step:
            return blocked("invalid_proof")
        return dict(status="declined" if step==1 else "verified",identity="desktop_match",
                    stage="human_decision",step=step,delivery="not_sent",provider_enabled=False)

    def run(self, name, args, cancelled):
        if type(args) is not dict or name not in ("approval_test","synthetic_test","public_brief"):
            return blocked("invalid_request")
        if cancelled():
            return blocked("cancelled")
        try:
            kind=self.current()
            if kind!="desktop_match":
                return dict(blocked("execution_identity"),identity=kind)
            with self.lock():
                try:
                    self.steps()
                except (ValueError, OSError):
                    return blocked("invalid_proof")
                if name=="approval_test":
                    return blocked("no_arguments") if args else self.proof(cancelled)
                return self.route(name,args,cancelled)
        except Exception:
            return dict(status="unconfirmed",code="check_local_record",delivery="unknown")

    def route(self,name,args,cancelled):
        # The broker has no link to controllers until a local operator installs
        # a separate verified runtime. This file cannot be supplied by the client.
        grant=self.root/"runtime.json"
        if not grant.is_file() or not healthy(grant):
            return blocked("runtime_not_enrolled")
        if self.steps()!=2 or self.source is None:
            return blocked("approval_incomplete")
        config=json.loads(grant.read_bytes())
        if (config["binding"]!=self.binding or
                Path(config["controllers"]) != Path.home()/".codex/skills/research-orchestrator/scripts"
                or any(config["files"].get(k)!=v for k,v in self.host["files"].items())):
            return blocked("binding_mismatch")
        for directory, hashes in ((self.root,config["files"]),(Path(config["controllers"]),config["controller_files"])):
            if not directory.is_absolute() or not healthy(directory):
                return blocked("integrity")
            if set(hashes)!={p.name for p in directory.glob("*.py")}:
                return blocked("integrity")
            for file,digest in hashes.items():
                if directory==self.root and file=="server.py":
                    if hashlib.sha256((directory/file).read_bytes()).hexdigest()!=digest:
                        return blocked("integrity")
                else:
                    self.source.add(directory/file,digest)
        import runtime
        return runtime.dispatch(self,config,name,args,cancelled)
