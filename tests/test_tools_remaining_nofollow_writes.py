"""Regression test ensuring remaining top-level tools/*.py scripts avoid direct .write_text()."""
from __future__ import annotations

import ast
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET_FILES = (
    ROOT / "tools" / "build_intermediary_proxy_corpus.py",
    ROOT / "tools" / "build_phase3_transport_core_checkpoint.py",
    ROOT / "tools" / "build_phase4_advanced_protocol_delivery_checkpoint.py",
    ROOT / "tools" / "create_connect_relay_independent_closure_checkpoint.py",
    ROOT / "tools" / "create_content_coding_independent_closure_checkpoint.py",
    ROOT / "tools" / "create_independent_harness_foundation_checkpoint.py",
    ROOT / "tools" / "create_minimum_certified_flow_control_bundle.py",
    ROOT / "tools" / "create_minimum_certified_intermediary_proxy_corpus.py",
    ROOT / "tools" / "create_phase7_release_candidate.py",
    ROOT / "tools" / "create_phase8_promotion_target_status.py",
    ROOT / "tools" / "create_provisional_all_surfaces_gap_bundle.py",
    ROOT / "tools" / "create_provisional_flow_control_gap_bundle.py",
    ROOT / "tools" / "create_provisional_http3_gap_bundle.py",
    ROOT / "tools" / "create_strict_performance_checkpoint.py",
    ROOT / "tools" / "create_trailer_fields_independent_closure_checkpoint.py",
)


class ToolsRemainingNoFollowWritesTest(unittest.TestCase):
    def test_no_direct_write_text_calls_in_remaining_tools(self) -> None:
        violations: dict[str, list[int]] = {}
        for path in TARGET_FILES:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            hits = [
                node.lineno
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "write_text"
            ]
            if hits:
                violations[path.name] = hits
        self.assertEqual(violations, {}, f"Direct .write_text() calls remain: {violations}")

    def test_write_text_nofollow_rejects_symlink(self) -> None:
        ns: dict[str, object] = {}
        src = (ROOT / "tools" / "create_phase8_promotion_target_status.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        helper_nodes = [
            n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_write_text_nofollow"
        ]
        self.assertEqual(len(helper_nodes), 1, "_write_text_nofollow missing")
        code = compile(ast.Module(body=helper_nodes, type_ignores=[]), "<helper>", "exec")
        exec(code, {"Path": Path}, ns)
        fn = ns["_write_text_nofollow"]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target = tmp_path / "target.txt"
            target.write_text("safe", encoding="utf-8")
            link = tmp_path / "link.txt"
            link.symlink_to(target)
            with self.assertRaises(OSError):
                fn(link, "evil", encoding="utf-8")
            self.assertEqual(target.read_text(encoding="utf-8"), "safe")
            out = tmp_path / "ok.txt"
            fn(out, "hello", encoding="utf-8")
            self.assertEqual(out.read_text(encoding="utf-8"), "hello")


if __name__ == "__main__":
    unittest.main()
