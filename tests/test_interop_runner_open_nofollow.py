"""Regression tests for O_NOFOLLOW|O_CLOEXEC writes in interop_runner proxies & adapters."""
from __future__ import annotations

import ast
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTEROP_DIR = ROOT / "pkgs" / "tigrcorn-certification" / "src" / "tigrcorn_certification" / "interop_runner"
TARGETS = (
    INTEROP_DIR / "proxies.py",
    INTEROP_DIR / "adapters.py",
)

for pkg_src in sorted((ROOT / "pkgs").glob("*/src")):
    if str(pkg_src) not in sys.path:
        sys.path.insert(0, str(pkg_src))


class InteropRunnerOpenNoFollowTest(unittest.TestCase):
    def test_no_direct_path_open_write_calls(self) -> None:
        for path in TARGETS:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            hits = []
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "open"
                    and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)
                    and any(ch in node.args[0].value for ch in ("w", "a", "x", "+"))
                ):
                    hits.append(node.lineno)
            self.assertEqual(hits, [], f"Direct .open('w/a/x/+') found in {path}: lines {hits}")

    def test_packet_trace_writer_rejects_symlink(self) -> None:
        from tigrcorn_certification.interop_runner.proxies import _PacketTraceWriter

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target = tmp_path / "target.log"
            target.write_text("keep", encoding="utf-8")
            link = tmp_path / "trace.jsonl"
            link.symlink_to(target)

            with self.assertRaises(OSError):
                _PacketTraceWriter(link)
            self.assertEqual(target.read_text(encoding="utf-8"), "keep")

            out = tmp_path / "ok.jsonl"
            writer = _PacketTraceWriter(out)
            try:
                writer.write(
                    direction="tx",
                    transport="udp",
                    local=("127.0.0.1", 1000),
                    remote=("127.0.0.1", 2000),
                    payload=b"hi",
                )
            finally:
                writer.close()
            self.assertIn("6869", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
