"""Synthetic OpenCode event streams only. No CLI invocation or network."""

import json
from pathlib import Path
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/research-orchestrator/scripts"
sys.path.insert(0, str(SCRIPTS))
try:
    from oc_events import verify
finally:
    sys.path.pop(0)


def event(kind, sid="ses_test", **part):
    return dict(type=kind, sessionID=sid, part=part)


def stream(*events):
    return ("\r\n".join(json.dumps(e) for e in events) + "\r\n").encode()


START = event("step_start")
TEXT = event("text", text="37")
STOP = event("step_finish", reason="stop")


def reply(text):
    return stream(START, event("text", text=text), STOP)


class EventTests(unittest.TestCase):
    def test_only_verified_terminal_fields_survive(self):
        final = event("step_finish", reason="stop", tokens={"input": 12}, cost=4, notes="private")
        raw = stream(START, event("text", text="合成"), event("text", text="结果\nEND"), final)
        self.assertEqual(verify(raw, "合成结果\nEND", "END"),
                         {"session_id": "ses_test", "terminal_event": STOP})

    def test_missing_finish_even_with_complete_answer(self):
        with self.assertRaisesRegex(ValueError, "^missing_finish$"):
            verify(stream(START, TEXT), "37")

    def test_no_fake_success_or_hidden_extra_round(self):
        for events in ((TEXT, STOP), (START, STOP), (START, TEXT, event("step_finish")),
                       (START, TEXT, event("step_finish", reason="length")),
                       (START, TEXT, event("step_finish", reason="tool-calls")),
                       (START, event("error"), TEXT, STOP), (START, event("tool_use"), TEXT, STOP),
                       (START, START, TEXT, STOP), (START, TEXT, STOP, STOP),
                       (START, TEXT, STOP, START, TEXT, STOP), (START, TEXT, STOP, TEXT)):
            with self.subTest(events=events), self.assertRaises(ValueError):
                verify(stream(*events), "37")

    def test_session_integrity(self):
        for sid in (None, "", "  ", "ses_other", 1):
            with self.subTest(sid=sid), self.assertRaises(ValueError):
                verify(stream(START, event("text", sid=sid, text="37"), STOP), "37")
        with self.assertRaises(ValueError):
            verify(stream(START, event("text", text="37", sessionID="ses_other"), STOP), "37")

    def test_corrupt_stream_or_duplicate_keys(self):
        for suffix in (b"{", b"\xff", b"[]", b"null"):
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, "^invalid_event$"):
                verify(stream(START, TEXT, STOP) + suffix, "37")
        with self.assertRaisesRegex(ValueError, "^invalid_event$"):
            verify(stream(START, TEXT, STOP).replace(b'"stop"', b'"length","reason":"stop"'), "37")

    def test_mismatched_answer_and_missing_marker(self):
        with self.assertRaisesRegex(ValueError, "^text_mismatch$"):
            verify(reply("37 "), "37")
        for text in ("37", "37 END", "37\nEND\nmore"):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "^missing_marker$"):
                verify(reply(text), text, "END")

    def test_complete_rows_and_optional_trailer(self):
        body = '[{"id":"A","value":18},{"id":"B","value":19}]'
        for suffix, marker in (("", None), ("\r\nEND\r\n", "END")):
            self.assertEqual(verify(reply(body + suffix), body + suffix, marker, ["A", "B"])
                             ["terminal_event"], STOP)

    def test_missing_or_wrong_rows_even_with_stop(self):
        for body in ('[{"id":"A"}]', '[{"id":"B"},{"id":"A"}]', '[{"id":"A"},{"id":"A"}]',
                     '[{"id":"A"},null]', '[{"id":"A"},{}]', '[{"id":"A"},{"id":2}]',
                     '[{"id":"A"},{"id":"C","id":"B"}]', '[{"id":"A"},\n\n{"id":"B"}]', '{}'):
            with self.subTest(body=body), self.assertRaises(ValueError):
                verify(reply(body), body, ids=["A", "B"])
        for ids in (["A", "A"], ["", "B"], [1, 2]):
            body = json.dumps([{"id": i} for i in ids])
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                verify(reply(body), body, ids=ids)


if __name__ == "__main__":
    unittest.main()
