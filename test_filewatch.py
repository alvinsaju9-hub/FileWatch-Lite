import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch
import filewatch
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

    def test_snapshot_at_byte_limit_is_accepted(self):
        with redirect_stdout(StringIO()):
            run("save", self.root, self.base)
            size = len(self.base.read_bytes())
            with patch.object(filewatch, "MAX_SNAPSHOT_BYTES", size):
                self.assertEqual(run("check", self.root, self.base), 0)

    def test_oversized_snapshot_rejected_before_scan(self):
        self.base.write_bytes(b" " * 33)
        with patch.object(filewatch, "MAX_SNAPSHOT_BYTES", 32):
            with patch.object(filewatch, "scan") as folder_scan:
                with self.assertRaisesRegex(ValueError, "size limit"):
                    run("check", self.root, self.base)
                folder_scan.assert_not_called()

    def test_oversized_save_does_not_create_snapshot(self):
        with patch.object(filewatch, "MAX_SNAPSHOT_BYTES", 32):
            with self.assertRaisesRegex(ValueError, "size limit"):
                run("save", self.root, self.base)
        self.assertFalse(self.base.exists())

    def test_save_at_byte_limit_round_trips(self):
        with redirect_stdout(StringIO()):
            run("save", self.root, self.base)
            size = self.base.stat().st_size
            self.base.unlink()
            with patch.object(filewatch, "MAX_SNAPSHOT_BYTES", size):
                self.assertEqual(run("save", self.root, self.base), 0)
                self.assertEqual(self.base.stat().st_size, size)
                self.assertEqual(run("check", self.root, self.base), 0)

    def test_directory_snapshot_is_rejected(self):
        self.base.mkdir()
        with self.assertRaisesRegex(ValueError, "regular file"):
            run("check", self.root, self.base)

    def test_invalid_utf8_is_rejected(self):
        self.base.write_bytes(b"\xff")
        with self.assertRaisesRegex(ValueError, "UTF-8 JSON object"):
            run("check", self.root, self.base)

    def test_deeply_nested_json_fails_with_cli_exit_two(self):
        import sys
        depth = sys.getrecursionlimit() + 100
        self.base.write_text("[" * depth + "0" + "]" * depth, encoding="utf-8")
        errors = StringIO()
        output = StringIO()
        with patch.object(sys, "argv", ["filewatch.py", "check", str(self.root),
                                       str(self.base), "--json"]):
            with redirect_stderr(errors), redirect_stdout(output):
                self.assertEqual(filewatch.main(), 2)
        self.assertIn("Invalid snapshot", errors.getvalue())
        self.assertNotIn("Traceback", errors.getvalue())
        self.assertEqual(output.getvalue(), "")
