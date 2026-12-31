"""Local, one-shot public OpenCode tasks. Loaded only by the verified MCP host."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import unicodedata

import consent
from service import blocked, healthy, persist, when
import provider


# One synthetic question per source, independent of any project or prior request.
CHECKS = {
    "offline": (None, "offline", "Offline loopback check. Return LOCAL43.", "LOCAL43"),
    "gpt": ("openai-astra", "check", "Synthetic test. Compute 13 + 34. Reply only with the integer.", "47"),
    "xmu": ("xmu-m4", "check", "合成算术测试。计算 18 加 35，只答阿拉伯数字。", "53"),
    "scnet": ("scnet-max", "structure", "合成记录：A=61，B=23。只提取 A 的值，只答阿拉伯数字。", "61"),
}
ROUTES = {row[0]:name for name,row in CHECKS.items() if row[0]}
POLICY = {"offline":"仅本机回环，模拟回复，无外部请求", "gpt":"OpenAI 官方，仅赠额",
          "xmu":"厦大校内 API，仅指定模型", "scnet":"SCNet 仅免费，禁止付费回退"}
RESTRICTED = re.compile(
    r"(?i)(?:\\|(?:https?|file|ftp|mailto|data):|(?:^|[\s(:：=])[/~]|[A-Z]:/|\.\./|"
    r"\b[\w.+-]+@[\w.-]+|(?:\bsk[-_]|bearer\s|api[_ -]?key|access[_ -]?token|"
    r"password|secret|private[_ -]?key|凭据|口令|密钥)|[\w+/=-]{48,})",re.ASCII)
SLUG = re.compile(r"[a-zA-Z0-9_-]{1,48}")
PUBLIC_MODELS = {"openai-astra":"gpt-6.3-astra", "scnet-max":"SCNet-Max"}
# The caller must classify the material before submission. Reject common
# accidental disclosures even when the caller supplied an incorrect label.
PRIVATE = re.compile(
    r"(?i)(?:未公开|未发表|审稿件|涉密|保密|内部资料|仅限内部|受限数据库|身份证|学生名单|"
    r"confidential|not for distribution|\bunpublished\b|\bprivate draft\b|"
    r"(?<![0-9])(?:1[3-9][0-9]{9}|[0-9]{17}[0-9X])(?![0-9])|"
    r"\S+@\S+|://|[/\\](?:[\w.-]+[/\\])+[\w.-]+|"
    r"(?:^|[=:\s])(?:[\w.-]+/)+[\w.-]+\.[\w]{1,10}\b|"
    r"\.(?:pdf|docx?|xlsx?|pptx?|csv|zip|dta|parquet|pkl|rds|sqlite|pem|key)\b)"
)


def prepare_host(config):
    if os.name!="nt" or Path(os.environ["LOCALAPPDATA"]) != Path.home()/"AppData/Local":
        raise ValueError
    name, size=ctypes.create_unicode_buffer(256),ctypes.c_uint32(256)
    kernel=ctypes.WinDLL("kernel32.dll",winmode=0x800)
    if not kernel.GetComputerNameW(name,ctypes.byref(size)) or not name.value:
        raise ValueError
    os.environ["COMPUTERNAME"]=name.value
    pwsh=Path(config["pwsh"])
    system=Path(os.environ["SystemRoot"])/"System32"
    if (not pwsh.is_absolute() or pwsh.name.lower()!="pwsh.exe" or not healthy(pwsh)
            or not pwsh.resolve(strict=True).is_relative_to(Path(os.environ["ProgramFiles"]).resolve(strict=True))
            or hashlib.sha256(pwsh.read_bytes()).hexdigest()!=config["pwsh_sha256"]):
        raise ValueError
    os.environ["PATH"]=os.pathsep.join([str(pwsh.parent),str(system)])
    if Path(shutil.which("pwsh.exe",mode=os.F_OK) or "")!=pwsh:
        raise ValueError
    root=provider.oc.local(Path.home()/"AppData/Local/CodexResearch/oc-mcp")
    if not root.is_dir():
        raise ValueError
    return root


def token(s):
    return hashlib.sha256(s.encode()).hexdigest()


def standing(broker, config, p):
    """Only the owner-side policy can grant. No MCP argument changes it."""
    path = broker.root/"standing.json"
    if not os.path.lexists(path):
        return False
    if (not healthy(path) or not path.is_file() or path.stat().st_nlink!=1
            or path.stat().st_size>4096):
        raise ValueError
    policy = dict(version=1, tool="public_brief", materials=["public","synthetic"],
                  models=PUBLIC_MODELS, grant_only=True, scnet_free_only=True,
                  host=token(json.dumps(broker.host,sort_keys=True)),
                  runtime=token(json.dumps(config,sort_keys=True)))
    if (path.read_bytes()!=json.dumps(policy,sort_keys=True).encode()
            or p not in PUBLIC_MODELS or provider.MODELS.get(p)!=PUBLIC_MODELS[p]
            or config["tests"] or config["public"]!=list(PUBLIC_MODELS)):
        raise ValueError
    return True


def request(name, args):
    if type(args) is not dict or not all(type(v) is str for v in args.values()):
        raise ValueError
    if name=="synthetic_test" and set(args)=={"route"}:
        route=args["route"]
        p,task,body,expected=CHECKS[route]
        return route, "fixed-"+route,p,task,body,None,expected
    if (name!="public_brief" or set(args)-{"independent_of"}!={"job_id","provider","task","brief","material"}
            or args["material"] not in ("public","synthetic")
            or not SLUG.fullmatch(args["job_id"]) or args["job_id"].lower().startswith("fixed-")
            or not re.fullmatch("[a-z][a-z-]{0,15}",args["task"])):
        raise ValueError
    p,body,prior=args["provider"],args["brief"],args.get("independent_of")
    normalized=unicodedata.normalize("NFKC",body)
    if (p not in PUBLIC_MODELS or not 0<len(body)<=480 or body!=body.strip() or not consent._valid(body)
            or RESTRICTED.search(normalized) or PRIVATE.search(normalized) or len(body.splitlines())>8
            or any(unicodedata.bidirectional(c) in ("R","AL","AN") for c in body)
            or (prior is not None and not re.fullmatch("[a-zA-Z0-9_,-]{1,80}",prior))):
        raise ValueError
    return ROUTES[p],args["job_id"],p,args["task"],body,prior,None


def passed(broker,route):
    path=broker.state/("pass-"+route+".json")
    if not healthy(path) or not path.is_file():
        return False
    row=json.loads(path.read_bytes())
    return row==dict(binding=broker.binding,route=route,model=provider.MODELS.get(CHECKS[route][0]),
                     prompt=token(CHECKS[route][2]),local_finish="stop",
                     provider_finish={"offline":"not_applicable","gpt":"completed"}.get(route,"stop"))


def offline(job,body,authorized):
    oc=provider.oc
    job.mkdir()
    events=job/"events.partial.jsonl"
    try:
        exe=oc.executable()
        def respond():
            if not authorized():
                raise ValueError
            return dict(status="success",text=CHECKS["offline"][3])
        oc.oc_bridge.launch(exe,"mm-m4",body,respond,events)
        receipt=oc.oc_events.verify(events.read_bytes(),CHECKS["offline"][3])
        persist(job/"verified.json",receipt)
        return dict(status="success",provider_finish="not_applicable",local_finish="stop",
                    answer=CHECKS["offline"][3],delivery="not_sent")
    except Exception:
        denied=events.is_file() and oc.oc_events.loopback_denied(events)
        return blocked("loopback_access_denied" if denied else "offline_incomplete")

def dispatch(broker,config,name,args,cancelled):
    try:
        route,jid,p,task,body,prior,expected=request(name,args)
    except (TypeError,ValueError,KeyError):
        return blocked("invalid_or_restricted")
    try:
        if route!="offline" and not passed(broker,"offline"):
            return blocked("offline_test_required")
        if expected is not None:
            if route not in config["tests"] or passed(broker,route):
                return blocked("test_unavailable")
        elif p not in config["public"] or not passed(broker,route):
            return blocked("provider_unverified")
        ident=broker.state/("id-"+token(jid.lower())+".json")
        digest=token(unicodedata.normalize("NFKC"," ".join(body.split())))
        claim=broker.state/("claim-"+digest+".json")
        if any(os.path.lexists(path) for path in (ident,claim)):
            return blocked("already_claimed_do_not_resend")
        root=prepare_host(config)
        if p:
            info=provider.preview(p,task,body,prior)
            if info["status"]!="preview":
                return info
            model=info["model"]
        else:
            model="本机模拟"
        message=("OpenCode · "+("合成验收" if expected else "只允许公开或合成的材料")+
                 "\n"+POLICY[route]+"  |  "+model+"\n编号 "+jid+"  |  任务 "+task+
                 "\n下方为本次全部输入，请仔细检查。禁止私密或受限资料。\n\n"+
                 "\n".join("│ "+line for line in body.split("\n"))+
                 "\n\n确认仅执行本次操作？不允许换模型或重发。")
        if not consent._valid(message):
            return blocked("shorten_or_split_lines")
        automatic = name=="public_brief" and standing(broker,config,p)
        entry=dict(route=route,task=task,job_hash=token(jid.lower()),digest=digest,
                   material=args.get("material","synthetic"))
        def authorized():
            return (not cancelled() and broker.current()=="desktop_match" and broker.steps()==2
                    and json.loads((broker.root/"runtime.json").read_bytes())==config
                    and (not automatic or (standing(broker,config,p)
                                            and passed(broker,"offline") and passed(broker,route))))
        broker.audit("requested",**entry)
        choice="standing" if automatic else broker.ask(message,cancelled)
        broker.audit("decision",choice=choice,**entry)
        if not automatic and choice!="yes":
            return blocked("no_approval_"+choice)
        if not authorized():
            return blocked("cancelled_before_send")
        ref=secrets.token_hex(16)
        job=root/ref
        data=dict(entry,ref=ref,at=when())
        persist(ident,data)
        persist(claim,data)
    except Exception:
        return blocked("local_preflight")
    # Claims are permanent even after a crash. Never release or repeat a request.
    try:
        if not authorized():
            result=blocked("cancelled_before_send")
        elif p:
            result=provider.execute(p,task,body,job,prior,still_authorized=authorized)
        else:
            result=offline(job,body,authorized)
        if result["status"]=="success" and expected is not None:
            if (result["answer"].strip()!=expected or result["local_finish"]!="stop" or
                    result["provider_finish"]!={"offline":"not_applicable","gpt":"completed"}.get(route,"stop")):
                result=dict(status="stopped_do_not_resend",stage="receipt",code="unexpected_result",
                            delivery="response_received" if p else "not_sent")
            elif authorized():
                persist(broker.state/("pass-"+route+".json"),dict(binding=broker.binding,route=route,
                    model=provider.MODELS.get(p),prompt=token(body),
                    local_finish=result["local_finish"],provider_finish=result["provider_finish"]))
            else:
                result=dict(status="stopped_do_not_resend",stage="receipt",code="cancelled_after_start",
                            delivery="response_received" if p else "not_sent")
        if result["status"]=="success" and p:
            result["delivery"]="response_received"
        broker.audit("result",ref=ref,**{k:v for k,v in result.items() if k!="answer"})
        return dict(result,ref=ref,route=route)
    except Exception:
        return dict(status="unconfirmed",code="check_local_record_do_not_resend",ref=ref,
                    delivery="unknown" if p else "not_sent")
