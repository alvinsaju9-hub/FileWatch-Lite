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
