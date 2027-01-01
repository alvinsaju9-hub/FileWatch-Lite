import tempfile
import unittest
from pathlib import Path
from filewatch import compare, run, scan


class InventoryTests(unittest.TestCase):
    def setUp(self):
        parent = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = parent / "demo"
        self.root.mkdir()
        self.base = parent / "snapshot.json"
        self.file = self.root / "notes.txt"
        self.file.write_bytes(b"one")

    def test_same_size_edit(self):
        run("save", self.root, self.base)
        self.assertEqual(run("check", self.root, self.base), 0)
        self.file.write_bytes(b"two")
        self.assertEqual(run("check", self.root, self.base), 1)

    def test_add_and_remove(self):
        before = scan(self.root)
        self.file.rename(self.root / "a.txt")
        self.assertEqual(list(compare(before, scan(self.root))),
                         [("NEW", "a.txt"), ("MISSING", "notes.txt")])

    def test_nested_unicode(self):
        sub = self.root / "जयपुर"
        sub.mkdir()
        (sub / "empty").touch()
        self.assertIn("जयपुर/empty", scan(self.root))

    def test_no_overwrite(self):
        run("save", self.root, self.base)
        with self.assertRaises(FileExistsError):
            run("save", self.root, self.base)

    def test_baseline_outside(self):
        with self.assertRaises(ValueError):
            run("save", self.root, self.root / "inventory.json")

    def test_invalid_snapshot(self):
        self.base.write_text("[]")
        with self.assertRaises(ValueError):
            run("check", self.root, self.base)

    def test_conflicting_paths_cannot_hide_an_edit(self):
        before = scan(self.root)["notes.txt"]
        self.file.write_bytes(b"two")
        after = scan(self.root)["notes.txt"]
        # The last value matches the current file. A normal dict loses the first.
        self.base.write_text(
            f'{{"notes.txt": "{before}", "notes.txt": "{after}"}}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate path"):
            run("check", self.root, self.base)

    def test_repeated_path_with_json_escape(self):
        digest = scan(self.root)["notes.txt"]
        self.base.write_text(
            rf'{{"notes.txt": "{digest}", "\u006eotes.txt": "{digest}"}}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate path"):
            run("check", self.root, self.base)

    
    def test_compare_can_include_unchanged_without_changing_default(self):
        old = {"same.txt": "a" * 64}
        self.assertEqual(list(compare(old, old)), [])
        self.assertEqual(
            list(compare(old, old, include_unchanged=True)),
            [("UNCHANGED", "same.txt")],
        )

    def test_show_unchanged_does_not_change_exit_status(self):
        run("save", self.root, self.base)
        from contextlib import redirect_stdout
        from io import StringIO
        output = StringIO()
        with redirect_stdout(output):
            status = run("check", self.root, self.base, show_unchanged=True)
        self.assertEqual(status, 0)
        self.assertIn("UNCHANGED 'notes.txt'", output.getvalue())

    def test_changed_exit_status_stays_one_with_show_unchanged(self):
        run("save", self.root, self.base)
        self.file.write_bytes(b"two")
        self.assertEqual(run("check", self.root, self.base, show_unchanged=True), 1)

    
    def test_json_report_is_machine_readable(self):
        run("save", self.root, self.base)
        from contextlib import redirect_stdout
        from io import StringIO
        import json
        output = StringIO()
        with redirect_stdout(output):
            status = run("check", self.root, self.base,
                         show_unchanged=True, json_output=True)
        self.assertEqual(status, 0)
        self.assertEqual(
            json.loads(output.getvalue()),
            [{"status": "UNCHANGED", "path": "notes.txt"}],
        )

    def test_json_report_keeps_changed_exit_status(self):
        run("save", self.root, self.base)
        self.file.write_bytes(b"two")
        from contextlib import redirect_stdout
        from io import StringIO
        import json
        output = StringIO()
        with redirect_stdout(output):
            status = run("check", self.root, self.base, json_output=True)
        self.assertEqual(status, 1)
        self.assertEqual(
            json.loads(output.getvalue()),
            [{"status": "CHANGED", "path": "notes.txt"}],
        )
