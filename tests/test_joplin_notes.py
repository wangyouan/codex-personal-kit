"""Exercise CLI routing against disposable profiles and an in-memory Web Clipper stub."""

import importlib.util
import io
import json
import sqlite3
import tempfile
import unittest
import urllib.error
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().parents[1] / "skills/joplin-notes/scripts/joplin_notes.py"
spec = importlib.util.spec_from_file_location("joplin_notes", SCRIPT)
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)


class JoplinRoutingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.default = self.make_db(root / "default", "original")
        self.other = self.make_db(root / "第二个 # profile", "other")
        self.profile = ["--profile", str(self.other.parent)]
        self.direct = ["--backend", "sqlite", "--db", str(self.other)]
        body = root / "input.md"
        body.write_text("追加", encoding="utf-8")
        self.target = ["--title", "same", "--body-file", str(body)]

        self.env = {}
        self.fake_token = "dummy"
        self.enterContext(patch.object(notes, "os", SimpleNamespace(environ=self.env)))
        self.enterContext(patch.object(notes, "DEFAULT_PROFILE", self.default.parent))
        self.enterContext(patch.object(notes, "DEFAULT_DB", self.default))
        self.output = self.enterContext(patch.object(notes, "print_json"))
        self.http = self.enterContext(patch.object(
            notes.urllib.request, "urlopen", side_effect=AssertionError("Unexpected API request")
        ))

    @staticmethod
    def make_db(profile, body):
        profile.mkdir()
        db = profile / "database.sqlite"
        with closing(sqlite3.connect(db)) as con, con:
            con.execute("""CREATE TABLE notes (
                id TEXT PRIMARY KEY, title TEXT, body TEXT, parent_id TEXT,
                updated_time INTEGER, user_updated_time INTEGER,
                is_conflict INTEGER DEFAULT 0, deleted_time INTEGER DEFAULT 0)""")
            con.execute("INSERT INTO notes (id,title,body) VALUES ('n','same',?)", (body,))
        return db

    @staticmethod
    def body(db):
        with closing(sqlite3.connect(db)) as con:
            return con.execute("SELECT body FROM notes WHERE id='n'").fetchone()[0]

    def assert_unchanged(self):
        self.assertEqual(self.body(self.default), "original")
        self.assertEqual(self.body(self.other), "other")

    def test_auto_writes_require_api_even_without_credentials(self):
        for cmd in ("append-title", "update-title", "create-note", "create-notebook"):
            target = ["--title", "new"] if cmd == "create-notebook" else self.target
            with self.subTest(cmd=cmd), self.assertRaisesRegex(SystemExit, "API token"):
                notes.main([cmd, *target])
        self.http.assert_not_called()
        self.assert_unchanged()

    def test_missing_port_or_failed_put_never_falls_back(self):
        self.env.update(JOPLIN_TOKEN=self.fake_token)
        with patch.object(notes, "resolve_port", return_value=None), self.assertRaisesRegex(SystemExit, "unavailable"):
            notes.main(["append-title", *self.target])
        self.env.update(JOPLIN_PORT="41184")
        self.http.side_effect = [
            io.BytesIO(b'{"items":[{"id":"n","title":"same"}]}'),
            urllib.error.URLError("dummy"),
        ]
        with self.assertRaisesRegex(SystemExit, "API PUT failed") as failure:
            notes.main(["update-title", *self.target])
        self.assertNotIn("dummy", str(failure.exception))
        self.assertEqual(self.http.call_count, 2)
        self.assert_unchanged()

    def test_auto_append_uses_selected_profile_api(self):
        self.env.update(JOPLIN_TOKEN=self.fake_token, JOPLIN_PORT="41184")
        (self.other.parent / "settings.json").write_text('{"api.token":"selected"}', encoding="utf-8")
        self.http.side_effect = [
            io.BytesIO(b'{"items":[{"id":"n","title":"same"}]}'),
            io.BytesIO(b'{"id":"n","title":"same","body":"before"}'),
            io.BytesIO(b'{"id":"n","title":"same"}'),
        ]
        notes.main([*self.profile, "append-title", *self.target])
        requests = [call.args[0] for call in self.http.call_args_list]
        self.assertEqual([req.get_method() for req in requests], ["GET", "GET", "PUT"])
        self.assertTrue(all("token=selected" in req.full_url for req in requests))
        self.assertEqual(json.loads(requests[-1].data)["body"], "before\n\n追加\n")
        self.assert_unchanged()

    def test_profile_does_not_inherit_unrelated_credentials_or_database(self):
        self.env.update(JOPLIN_TOKEN=self.fake_token, JOPLIN_PORT="41184")
        with self.assertRaisesRegex(SystemExit, "API token"):
            notes.main([*self.profile, "update-title", *self.target])
        with self.assertRaisesRegex(SystemExit, "--token"):
            notes.main([*self.profile, "--token", "wrong", "append-title", *self.target])
        notes.main([*self.profile, "read-title", "--title", "same"])
        self.assertEqual(self.output.call_args.args[0]["body"], "other")
        self.http.assert_not_called()
        self.assert_unchanged()

    def test_explicit_db_for_reads_never_switches_to_another_profile(self):
        self.env.update(JOPLIN_TOKEN=self.fake_token, JOPLIN_PORT="41184")
        read = ["read-title", "--title", "same"]
        notes.main(["--db", str(self.other), *read])
        self.assertEqual(self.output.call_args.args[0]["body"], "other")
        for options in (
            ["--backend", "api", "--db", str(self.other)],
            ["--db", ""],
            ["--db", str(self.default), *self.profile],
        ):
            with self.subTest(options=options), self.assertRaisesRegex(SystemExit, "--db"):
                notes.main([*options, *read])
        self.http.assert_not_called()
        self.assert_unchanged()

    def test_sqlite_writes_require_both_flags_and_consistent_existing_target(self):
        missing = self.other.parent / "missing.sqlite"
        for options in (
            ["--backend", "sqlite"],
            ["--backend", "sqlite", *self.profile],
            ["--db", str(self.other)],
            ["--backend", "api", "--db", str(self.other)],
            ["--backend", "sqlite", "--db", str(missing)],
            ["--backend", "sqlite", "--db", str(self.default), *self.profile],
        ):
            with self.subTest(options=options), self.assertRaisesRegex(SystemExit, "--db|database not found"):
                notes.main([*options, "update-title", *self.target])
        self.assertFalse(missing.exists())
        self.assert_unchanged()

    def test_explicit_sqlite_edits_only_selected_database(self):
        notes.main([*self.direct, *self.profile, "append-title", *self.target])
        self.assertEqual(self.body(self.other), "other\n\n追加\n")
        notes.main([*self.direct, "update-title", *self.target])
        self.assertEqual(self.body(self.other), "追加")
        self.assertEqual(self.body(self.default), "original")
        self.http.assert_not_called()

    def test_explicit_sqlite_rejects_conflict_or_ambiguous_title(self):
        with closing(sqlite3.connect(self.other)) as con, con:
            con.execute("UPDATE notes SET is_conflict=1")
        with self.assertRaisesRegex(SystemExit, "conflict"):
            notes.main([*self.direct, "update-title", *self.target])
        with closing(sqlite3.connect(self.other)) as con, con:
            con.execute("INSERT INTO notes (id,title,body) VALUES ('n2','same','duplicate')")
        with self.assertRaisesRegex(SystemExit, "exactly one"):
            notes.main([*self.direct, "append-title", *self.target])
        self.assert_unchanged()


if __name__ == "__main__":
    unittest.main()
