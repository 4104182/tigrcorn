from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from tigrcorn_certification._fs import write_text_nofollow

ROOT = Path(__file__).resolve().parents[1]


class TestCertificationNoFollowWrites(unittest.TestCase):
    def test_write_text_nofollow_refuses_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            victim = root / "victim.txt"
            victim.write_text("KEEP_ME", encoding="utf-8")
            link = root / "out.json"
            link.symlink_to(victim)

            with self.assertRaises(OSError):
                write_text_nofollow(link, '{"ok": true}\n')

            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP_ME")

    def test_write_text_nofollow_writes_regular_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.json"
            write_text_nofollow(out, '{"ok": true}\n', newline="\n")
            self.assertEqual(out.read_text(encoding="utf-8"), '{"ok": true}\n')

    def test_no_direct_write_text_in_certification_src(self) -> None:
        cert_src = ROOT / "pkgs" / "tigrcorn-certification" / "src"
        hits = []
        for py in sorted(cert_src.rglob("*.py")):
            tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "write_text"
                ):
                    hits.append(f"{py.relative_to(ROOT)}:{node.lineno}")
        self.assertEqual(hits, [], f"Direct .write_text() calls remain: {hits}")


if __name__ == "__main__":
    unittest.main()
