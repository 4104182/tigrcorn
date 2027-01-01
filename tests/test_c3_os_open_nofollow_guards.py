import ast
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}


def _is_test_path(p: Path) -> bool:
    parts = [s.lower() for s in p.parts]
    name = p.name.lower()
    if any(s in ("tests", "test", "__tests__") for s in parts[:-1]):
        return True
    if name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py":
        return True
    return False


def _expr_has_flag(node: ast.AST, flag: str) -> bool:
    return flag in ast.dump(node)


class OsOpenNoFollowGuardTest(unittest.TestCase):
    def test_all_non_test_os_open_calls_use_nofollow_or_directory(self):
        hits = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fn in sorted(filenames):
                if not fn.endswith(".py"):
                    continue
                full = Path(dirpath) / fn
                rel = full.relative_to(ROOT)
                if _is_test_path(rel):
                    continue
                src = full.read_text(encoding="utf-8", errors="replace")
                tree = ast.parse(src, filename=str(rel))
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call):
                        continue
                    f = node.func
                    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name):
                        if f.value.id == "os" and f.attr == "open":
                            flags = (
                                node.args[1]
                                if len(node.args) >= 2
                                else next((kw.value for kw in node.keywords if kw.arg == "flags"), None)
                            )
                            if flags is None or not (
                                _expr_has_flag(flags, "O_NOFOLLOW")
                                or _expr_has_flag(flags, "O_DIRECTORY")
                            ):
                                hits.append(f"{rel}:{node.lineno}")
        self.assertEqual(hits, [], f"os.open() calls without O_NOFOLLOW/O_DIRECTORY: {hits}")


if __name__ == "__main__":
    unittest.main()
