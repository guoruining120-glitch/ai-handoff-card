import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


BASE = Path(__file__).resolve().parents[1]


class CardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "demo"
        shutil.copytree(BASE / "examples", self.root)
        self.brief = self.root / "brief.json"
        self.doc = json.loads(self.brief.read_text(encoding="utf-8"))

    def call(self, *args, code=0):
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(BASE / "scripts" / "card.py"),
             "brief.json", *args],
            cwd=self.root, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
        return proc.stdout

    def save(self):
        self.brief.write_text(json.dumps(self.doc), encoding="utf-8")

    def test_repeatable(self):
        preview = self.call()
        self.assertNotIn("leaflet.txt", preview)
        self.assertNotIn("周末特展", preview)
        self.assertIn(self.doc["边界"], preview)
        self.call("--save", "first.md")
        self.call("--check", "first.md")
        self.assertEqual((self.root / "first.md").read_text(encoding="utf-8"), preview)

    def test_edited_file(self):
        self.call("--save", "a.md")
        path = self.root / "leaflet.txt"
        path.write_bytes(path.read_bytes().replace("九点".encode(), "十点".encode()))
        self.call("--check", "a.md", code=1)

    def test_updated_boundary(self):
        self.call("--save", "b.md")
        self.doc["边界"] = "只保留第二版"
        self.save()
        self.call("--check", "b.md", code=1)

    def test_missing_file(self):
        self.doc["文件"] = {"A": "missing.txt"}
        self.save()
        self.call(code=2)

    def test_no_overwrite(self):
        file = self.root / "taken.md"
        file.write_bytes(b"original")
        self.call("--save", "taken.md", code=2)
        self.assertEqual(file.read_bytes(), b"original")

    def test_escape(self):
        (self.root.parent / "outside.txt").write_bytes(b"private")
        self.doc["文件"] = {"B": "../outside.txt"}
        self.save()
        self.call(code=2)

    def test_unverified(self):
        self.doc.update({"已验证": [], "文件": {}})
        self.save()
        out = self.call()
        self.assertIn("暂无记录", out)
        self.assertNotIn("SHA-256", out)

    def test_duplicate(self):
        self.brief.write_text('{"边界":"a","边界":"b"}', encoding="utf-8")
        self.call(code=2)


if __name__ == "__main__":
    unittest.main()
