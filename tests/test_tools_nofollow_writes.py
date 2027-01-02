"""Regression tests ensuring selected tools/*.py scripts use O_NOFOLLOW writes."""
from __future__ import annotations

import ast
import sys
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET_FILES = (
    ROOT / "tools" / "retrofit_independent_bundle_schema.py",
    ROOT / "tools" / "repair_all_feature_t012_baseline.py",
    ROOT / "tools" / "interop_wrappers.py",
    ROOT / "tools" / "regenerate_independent_http3_release_bundle.py",
)


class ToolsNoFollowWritesTest(unittest.TestCase):
    def test_no_direct_write_text_calls_in_targets(self) -> None:
        for path in TARGET_FILES:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            hits = [
                node.lineno
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "write_text"
            ]
            self.assertEqual(hits, [], f"Direct .write_text() found in {path}: lines {hits}")

    def test_write_text_nofollow_rejects_symlink_and_writes_regular_file(self) -> None:
        spec = importlib.util.spec_from_file_location(
            "interop_wrappers_nofollow_test",
            ROOT / "tools" / "interop_wrappers.py",
        )
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.modules.pop(spec.name, None)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            target = tmp_path / "target.txt"
            target.write_text("original", encoding="utf-8")
            link = tmp_path / "link.txt"
            link.symlink_to(target)

            with self.assertRaises(OSError):
                mod.write_wrapper_registry_json(link)
            self.assertEqual(target.read_text(encoding="utf-8"), "original")

            out = tmp_path / "registry.json"
            mod.write_wrapper_registry_json(out)
            self.assertIn("tools.interop_wrappers", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
