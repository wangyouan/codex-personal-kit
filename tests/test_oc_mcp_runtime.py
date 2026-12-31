"""One-shot policy tests with fake Windows decisions, no CLI, key, socket or API."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys,"path",[str(ROOT/"scripts/oc_mcp"),str(ROOT/"skills/research-orchestrator/scripts"),*sys.path]):
    import runtime as rt
    import service


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root/"state").mkdir()
        self.b=service.Broker(self.root,{"owner":"mock"})
        self.enterContext(patch.object(self.b,"current",return_value="desktop_match"))
        self.ask=self.enterContext(patch.object(self.b,"ask",side_effect=["no","yes"]))
        self.b.proof(lambda:False)
        self.b.proof(lambda:False)
        self.ask.side_effect=None
        self.ask.return_value="yes"
        self.ask.reset_mock()
        self.cfg=dict(tests=list(rt.CHECKS),public=list(rt.ROUTES))
        self.save()
        self.enterContext(patch.object(rt,"prepare_host",return_value=self.root))
        self.enterContext(patch.object(rt.provider.oc.delegate,"_preferences",return_value=({},set())))
        self.exec=self.enterContext(patch.object(rt.provider,"execute",side_effect=self.fake))
        self.enterContext(patch.object(rt.provider.oc,"executable",return_value="stub"))
        self.cli=self.enterContext(patch.object(rt.provider.oc.oc_bridge,"launch",side_effect=self.launch))
        self.public=dict(job_id="alpha",provider="openai-astra",task="check",material="public",brief="Public test 1+1?")

    def save(self):
        (self.root/"runtime.json").write_text(json.dumps(self.cfg),"utf8")

    def launch(self,exe,model,prompt,respond,events):
        self.assertEqual(exe,"stub")
        frames=[("step_start",{}),("text",dict(text=respond()["text"])),("step_finish",dict(reason="stop"))]
        events.write_bytes(b"".join(json.dumps(dict(type=k,sessionID="test",part=p)).encode()+b"\n" for k,p in frames))

    def fake(self,p,task,body,job,prior,*,still_authorized):
        assert still_authorized()
        route=rt.ROUTES[p]
        return dict(status="success",model=rt.provider.MODELS[p],provider=p,local_finish="stop",
                    answer=rt.CHECKS[route][3],provider_finish="completed" if route=="gpt" else "stop")

    def call(self,route):
        name,args=("public_brief",route) if isinstance(route,dict) else ("synthetic_test",{"route":route})
        return rt.dispatch(self.b,self.cfg,name,args,lambda:False)

    def test_required_stages_and_fresh_decision(self):
        self.assertEqual(self.call("gpt")["code"],"offline_test_required")
        self.assertEqual(self.call("offline")["status"],"success")
        self.assertEqual(self.call(self.public)["code"],"provider_unverified")
        for r in ("gpt","scnet"):
            self.assertEqual(self.call(r)["status"],"success")
            self.assertTrue(rt.passed(self.b,r))
            self.assertEqual(self.call(r)["status"],"blocked")
        self.assertEqual(self.call(self.public)["status"],"success")
        self.assertIn(self.public["brief"],self.ask.call_args.args[0])
        self.assertEqual(self.exec.call_count,3)
        self.assertEqual(self.ask.call_count,4)
        self.assertEqual(self.cli.call_count,1)

    def test_denied_or_changed_policy(self):
        self.ask.return_value="no"
        self.assertEqual(self.call("offline")["code"],"no_approval_no")
        self.ask.return_value="yes"
        (self.root/"runtime.json").write_text("{}","utf8")
        self.assertEqual(self.call("offline")["code"],"cancelled_before_send")
        self.cli.assert_not_called()
        self.exec.assert_not_called()

    def test_repeated_failures_blocked_even_if_renamed(self):
        self.call("offline")
        self.call("gpt")
        self.exec.side_effect=TimeoutError
        self.assertEqual(self.call(self.public)["status"],"unconfirmed")
        for param in (dict(job_id="beta"),dict(job_id="ALPHA",brief="another"),dict(brief="Public   test 1+1?")):
            self.assertEqual(self.call(self.public | param)["code"],"already_claimed_do_not_resend")
        self.assertEqual(self.exec.call_count,2)

    def test_unverified_result_and_public_disabled(self):
        self.call("offline")
        self.cfg["public"]=[]
        self.save()
        self.call("gpt")
        self.assertEqual(self.call(self.public)["code"],"provider_unverified")
        self.exec.side_effect=None
        self.exec.return_value=dict(status="success",answer="61",local_finish="missing",provider_finish="stop")
        self.assertEqual(self.call("scnet")["code"],"unexpected_result")
        self.assertFalse(rt.passed(self.b,"scnet"))

    def test_restricted_inputs(self):
        for body in ("https://invalid.example",r"C:\test\a","/home/a","abc\u202e","a\n"*10,
                     "a@private.test","sk-dummy-value", "x"*481,"学生名单","未公开草稿","file.pdf",
                     "confidential","src/file.py","路径 /tmp/key","资料.xlsx","读：Ｃ：／测试","13900000000"):
            self.assertEqual(self.call(self.public|dict(brief=body))["code"],"invalid_or_restricted")
        for param in (dict(job_id="../a"),dict(approved=True),dict(provider="external"),dict(url="x")):
            self.assertEqual(self.call(self.public|param)["code"],"invalid_or_restricted")
        self.ask.assert_not_called()
        self.exec.assert_not_called()

    def enroll(self):
        # Entirely synthetic fixtures. No references to production files.
        for name in ("offline","gpt","scnet"):
            self.assertEqual(self.call(name)["status"],"success")
        self.ask.reset_mock()
        self.exec.reset_mock()
        self.cfg.update(tests=[],public=["openai-astra","scnet-max"])
        self.save()
        self.policy=self.root/'standing.json'
        service.persist(self.policy,dict(version=1,tool="public_brief",materials=["public","synthetic"],
            models={"openai-astra":"gpt-6.3-astra","scnet-max":"SCNet-Max"},grant_only=True,scnet_free_only=True,
            host=rt.token(json.dumps(self.b.host,sort_keys=True)),runtime=rt.token(json.dumps(self.cfg,sort_keys=True))))

    def test_standing_scope_and_revocation(self):
        self.enroll()
        self.assertEqual(self.call(self.public)["status"],"success")
        next_job=dict(job_id="beta",provider="scnet-max",task="structure",material="synthetic",brief="2+7?")
        self.assertEqual(self.call(next_job)["status"],"success")
        self.assertEqual(self.call(next_job)["code"],"already_claimed_do_not_resend")
        self.exec.assert_called()
        self.assertEqual(self.exec.call_count,2)
        self.ask.assert_not_called()
        self.policy.rename(self.root/"standing.disabled")
        self.ask.return_value="no"
        self.assertEqual(self.call(self.public|dict(job_id="third",brief="11?"))["code"],"no_approval_no")
        self.ask.assert_called_once()
        self.assertEqual(self.exec.call_count,2)

    def test_false_labels_or_out_of_scope_blocked(self):
        self.enroll()
        for extra in (dict(provider="xmu-m4"),dict(provider="openai-terra"),dict(material="private"),
                      dict(auto=True),dict(approved=True),dict(brief="未发表原稿"),dict(brief="C:/a.txt")):
            self.assertEqual(self.call(self.public|extra)["status"],"blocked")
        self.assertEqual(self.call({k:v for k,v in self.public.items() if k!="material"})["status"],"blocked")
        self.assertEqual(self.call("gpt")["status"],"blocked")
        self.ask.assert_not_called()
        self.exec.assert_not_called()

    def test_bad_policy_and_stale_config(self):
        self.enroll()
        data=self.policy.read_bytes()
        self.policy.write_bytes(data.replace(b"true",b"false"))
        self.assertEqual(self.call(self.public)["status"],"blocked")
        self.policy.write_bytes(data)
        self.cfg["extra"]="changed"
        self.save()
        self.assertEqual(self.call(self.public)["status"],"blocked")
        self.exec.assert_not_called()

    def test_revocation_while_cli_starting(self):
        self.enroll()
        def cut_off(*args,still_authorized):
            self.assertTrue(still_authorized())
            self.policy.rename(self.root/"standing.disabled")
            self.assertFalse(still_authorized())
            return service.blocked("cancelled_before_send")
        self.exec.side_effect=cut_off
        self.assertEqual(self.call(self.public)["code"],"cancelled_before_send")
        self.assertEqual(self.call(self.public)["code"],"already_claimed_do_not_resend")
        self.ask.assert_not_called()
