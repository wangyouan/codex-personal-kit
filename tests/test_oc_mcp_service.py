"""Local policy tests. No real approvals, providers or user configuration."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1]/'scripts'/'oc_mcp'),*sys.path]):
    import service
    import server


class ServiceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'state').mkdir()
        self.b = service.Broker(self.root,dict(owner='mock',files={'consent.py':'mock'}))
        self.identity = self.enterContext(patch.object(service.identity,'classify',return_value='desktop_match'))
        self.ui = self.enterContext(patch.object(service.consent,'isolated_confirm',side_effect=['no','yes']))

    def call(self,args=None):
        return self.b.run('approval_test',args or {},lambda:False)

    def test_proof_never_grants_model_access(self):
        self.assertEqual(self.call()['status'],'declined')
        self.assertEqual(self.call()['status'],'verified')
        self.assertEqual(self.call()['code'],'approval_tests_complete')
        for name in ('synthetic_test','public_brief'):
            self.assertEqual(self.b.run(name,{},lambda:False)['code'],'runtime_not_enrolled')
        self.assertEqual(self.ui.call_count,2)

    def test_wrong_owner(self):
        for result in ('elevated','isolated_or_other','unknown'):
            self.identity.return_value=result
            self.assertEqual(self.call()['code'],'execution_identity')
        self.ui.assert_not_called()

    def test_proof_corruption_or_wrong_installation(self):
        self.call()
        self.call()
        second = self.b.state/'accepted.json'
        raw = second.read_bytes()
        other = service.Broker(self.root,dict(owner="another"))
        with self.assertRaises(ValueError):
            other.steps()
        for corrupt in (b'',b'{}',raw.replace(b'"yes"',b'"no"')):
            second.write_bytes(corrupt)
            with self.assertRaises(ValueError):
                self.b.steps()
        second.write_bytes(raw)
        (self.b.state/'denied.json').unlink()
        with self.assertRaises(ValueError):
            self.b.steps()

    def test_source_pin_and_no_replacement(self):
        loader=server.VerifiedSource()
        p=self.root/'test_only.py'
        p.write_bytes(b'value=1')
        digest=server.fingerprint(p)
        loader.add(p,digest)
        p.write_bytes(b'value=2')
        module=server.importlib.util.module_from_spec(loader.find_spec(p.stem))
        loader.exec_module(module)
        self.assertEqual(module.value,1)
        with self.assertRaises(ValueError):
            loader.add(p,server.fingerprint(p))

    def test_no_early_approval(self):
        self.ui.side_effect=['yes','no','no']
        self.assertEqual(self.call()['status'],'blocked')
        self.assertEqual(self.call()['status'],'declined')
        self.assertEqual(self.call()['status'],'blocked')
        self.assertFalse((self.b.state/'accepted.json').exists())

    def test_timeout_and_cancellation(self):
        self.ui.side_effect=['timeout','no']
        self.assertEqual(self.b.run('approval_test',{},lambda:True)['code'],'cancelled')
        self.ui.assert_not_called()
        self.assertEqual(self.call()['code'],'no_approval_timeout')
        self.assertFalse((self.b.state/'denied.json').exists())
        self.assertEqual(self.call()['status'],'declined')

    def test_old_proof_keeps_owner_and_profile(self):
        self.call()
        self.call()
        new_host = dict(self.b.host,proof_files=self.b.host["files"],files={"consent.py":"updated"})
        self.assertEqual(service.Broker(self.root,new_host).steps(),2)
        with self.assertRaises(ValueError):
            service.Broker(self.root,dict(new_host,owner='other')).steps()

    def test_no_injected_parameters(self):
        for param in ('approved','command','path','env','key'):
            self.assertEqual(self.call({param:'yes'})['code'],'no_arguments')
        self.ui.assert_not_called()
        with self.assertRaises(ValueError):
            server.parse(b'{"jsonrpc":"2.0","id":1,"id":2,"method":"tools/call"}')

    @unittest.skipUnless(os.name=="nt", "Windows subprocess isolation")
    def test_timeout_keeps_same_stdio_session(self):
        # A fake window process only sleeps. It cannot interact with a desktop,
        # approve anything, access a provider or touch the installed MCP.
        child = self.root/"consent.py"
        child.write_text("import time\ntime.sleep(15)\n","utf8")
        digest = hashlib.sha256(child.read_bytes()).hexdigest()
        runner = self.root/"test_host.py"
        runner.write_text("""
import os, sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import server, service, consent
root=Path.cwd()
consent.__file__=str(root/'consent.py')
real=consent.isolated_confirm
consent.isolated_confirm=lambda msg,stop,h:real(msg,stop,h,1)
b=service.Broker(root,dict(owner="fixture",files={"consent.py":sys.argv[2]}))
b.current=lambda:"desktop_match"
server.serve(b)
os._exit(0)
""","utf8")
        requests=[
            dict(id=1,method="initialize",params={"protocolVersion":"2025-06-18"}),
            dict(method="notifications/initialized"),
            dict(id=2,method="tools/call",params={"name":"approval_test","arguments":{}}),
            dict(id=3,method="ping"),
            dict(id=4,method="tools/list")]
        with subprocess.Popen([sys.executable,"-I","-S","-B",str(runner),
                               str(Path(server.__file__).parent),digest],
                              cwd=self.root,env={"SYSTEMROOT":os.environ["SYSTEMROOT"]},
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              creationflags=subprocess.CREATE_NO_WINDOW) as proc:
            import threading
            watchdog=threading.Timer(10,proc.kill)
            watchdog.start()
            try:
                replies=[]
                for msg in requests:
                    proc.stdin.write(json.dumps(dict(jsonrpc="2.0",**msg)).encode()+b"\n")
                    proc.stdin.flush()
                    if "id" in msg:
                        replies.append(json.loads(proc.stdout.readline()))
                self.assertIsNone(proc.poll())
                self.assertEqual([x["id"] for x in replies],[1,2,3,4])
                self.assertEqual(json.loads(replies[1]["result"]["content"][0]["text"])["code"],
                                 "no_approval_timeout")
                self.assertEqual(replies[2]["result"],{})
                self.assertEqual(len(replies[3]["result"]["tools"]),3)
                self.assertFalse((self.b.state/"denied.json").exists())
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=3),0)
            finally:
                watchdog.cancel()
                if proc.poll() is None:
                    proc.kill()

    def test_duplicate_request(self):
        session=server.Session(self.b)
        call=(3,'tools/call',{'name':'approval_test','arguments':{}})
        with self.assertRaises(ValueError):
            session.handle(call,lambda:False)
        session.handle((1,'initialize',dict(protocolVersion="2025-06-18")),lambda:False)
        session.handle((None,'notifications/initialized',{}),lambda:False)
        self.assertEqual(len(session.handle((2,'tools/list',{}),lambda:False)['tools']),3)
        session.handle(call,lambda:False)
        with self.assertRaises(ValueError):
            session.handle(call,lambda:False)
        self.ui.assert_called_once()
