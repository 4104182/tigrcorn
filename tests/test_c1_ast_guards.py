"""Permanent AST security guards for tigrcorn (C1)."""
import ast
import json
from pathlib import Path
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent

HARDENED_JSON_FILES = (
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/perf_runner/runner.py",
    "src/tigrcorn/ssot_baseline.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/aioquic_preflight/helpers.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/artifacts.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/interop_runner/helpers.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/interop_runner/matrix.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/interop_runner/qlog.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/perf_runner/matrix.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/perf_runner/metrics.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/perf_runner/profile_worker.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/perf_runner/validation.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/release_gates/contract_registry.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/release_gates/independent.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/release_gates/loaders.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/release_gates/promotion.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/release_gates/promotion_sections.py",
    "pkgs/tigrcorn-certification/src/tigrcorn_certification/supply_chain.py",
    "benchmarks/drivers_vegeta.py",
    "examples/http2_asgi3_demo/client_server.py",
    "examples/websocket_uix_demo/app.py",
    "pkgs/tigrcorn-compat/src/tigrcorn_compat/interop.py",
    "pkgs/tigrcorn-config/src/tigrcorn_config/cli_common.py",
    "pkgs/tigrcorn-config/src/tigrcorn_config/env.py",
    "pkgs/tigrcorn-config/src/tigrcorn_config/files.py",
    "pkgs/tigrcorn-security/src/tigrcorn_security/tls13/handshake/models.py",
    "pkgs/tigrcorn-security/src/tigrcorn_security/tls13/handshake/tickets.py",
    "pkgs/tigrcorn-transports/src/tigrcorn_transports/quic/security/helpers.py",
    "pkgs/tigrcorn-transports/src/tigrcorn_transports/quic/security/runtime.py",
    "pkgs/tigrcorn-transports/src/tigrcorn_transports/registry.py",
    "src/tigrcorn/capabilities/schema/__init__.py",
)


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parts = [node.attr]
        cur = node.value
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


def _has_kw(node: ast.Call, kw: str) -> bool:
    return any(k.arg == kw for k in node.keywords)


def _active_non_test_py_files():
    return sorted(
        p for p in REPO_ROOT.rglob("*.py")
        if ".git" not in p.parts
        and "tests" not in p.parts
        and not p.name.startswith("test_")
        and p.name != "conftest.py"
    )


class TestC1AstSecurityGuards(unittest.TestCase):
    def test_no_http_calls_without_timeout_repo_wide(self):
        violations = []
        for path in _active_non_test_py_files():
            rel = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=rel)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = _call_name(node.func)
                short = name.split(".")[-1]
                if short == "urlopen" or (
                    name.startswith("requests.")
                    and name not in (
                        "requests.Session",
                        "requests.adapters",
                        "requests.utils",
                        "requests.exceptions",
                    )
                ):
                    if not _has_kw(node, "timeout"):
                        violations.append(f"{rel}:{node.lineno}: {name} missing timeout=")
        self.assertEqual(violations, [], "HTTP timeout violations:\n" + "\n".join(violations))

    def test_no_subprocess_without_timeout_repo_wide(self):
        violations = []
        for path in _active_non_test_py_files():
            rel = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=rel)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = _call_name(node.func)
                if name in ("subprocess.run", "subprocess.check_output", "subprocess.check_call"):
                    if not _has_kw(node, "timeout"):
                        violations.append(f"{rel}:{node.lineno}: {name} missing timeout=")
        self.assertEqual(violations, [], "Subprocess timeout violations:\n" + "\n".join(violations))

    def test_all_active_files_require_json_parse_constant_repo_wide(self):
        violations = []
        for path in _active_non_test_py_files():
            rel = path.relative_to(REPO_ROOT).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"), filename=rel)
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = _call_name(node.func)
                if name in ("json.loads", "json.load") and not _has_kw(node, "parse_constant"):
                    violations.append(f"{rel}:{node.lineno}: {name} missing parse_constant=")
        self.assertEqual(violations, [], "JSON parse_constant violations:\n" + "\n".join(violations))

    def test_ssot_baseline_rejects_non_finite_json(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "tigrcorn_ssot_baseline_c1", REPO_ROOT / "src" / "tigrcorn" / "ssot_baseline.py"
        )
        import sys
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        with self.assertRaises(ValueError):
            json.loads('{"x": NaN}', parse_constant=mod._reject_json_constant)
        with self.assertRaises(ValueError):
            json.loads('{"x": Infinity}', parse_constant=mod._reject_json_constant)


if __name__ == "__main__":
    unittest.main()
