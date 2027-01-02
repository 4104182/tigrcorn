from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tigrcorn_compat.interop_capture import _write_json

ROOT = Path(__file__).resolve().parents[1]


def _load_supervisor_module():
    stub_bootstrap = types.ModuleType("tigrcorn_runtime.server.bootstrap")
    stub_bootstrap.prebind_listener_sockets = lambda _cfg: []  # type: ignore[attr-defined]
    stub_bootstrap.run_worker_from_config_payload = lambda *_a, **_kw: None  # type: ignore[attr-defined]
    with mock.patch.dict(sys.modules, {"tigrcorn_runtime.server.bootstrap": stub_bootstrap}):
        path = ROOT / "pkgs" / "tigrcorn-runtime" / "src" / "tigrcorn_runtime" / "server" / "supervisor.py"
        spec = importlib.util.spec_from_file_location("supervisor_nofollow_test", path)
        module = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        sys.modules["supervisor_nofollow_test"] = module
        spec.loader.exec_module(module)
        return module


class TestSymlinkWriteGuards(unittest.TestCase):
    def test_interop_capture_refuses_symlink_tmp_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            victim = root / "victim.txt"
            victim.write_text("KEEP_ME", encoding="utf-8")
            target = root / "capture.json"
            tmp_link = root / "capture.json.tmp"
            tmp_link.symlink_to(victim)

            with self.assertRaises(OSError):
                _write_json(target, {"ok": True})

            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP_ME")

    def test_interop_capture_writes_regular_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "capture.json"
            _write_json(target, {"ok": True})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"ok": True})

    def test_supervisor_start_refuses_symlink_pid_file(self) -> None:
        mod = _load_supervisor_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            victim = root / "victim.txt"
            victim.write_text("KEEP_ME", encoding="utf-8")
            pid_link = root / "server.pid"
            pid_link.symlink_to(victim)

            cfg = types.SimpleNamespace(
                process=types.SimpleNamespace(pid_file=str(pid_link), worker_healthcheck_timeout=1.0)
            )
            sup = mod.ServerSupervisor.__new__(mod.ServerSupervisor)
            sup.started = False
            sup.config = cfg
            sup.bound_sockets = []

            with (
                mock.patch.object(mod, "prebind_listener_sockets", return_value=[]),
                mock.patch.object(mod.ServerSupervisor, "_build_workers"),
            ):
                with self.assertRaises(OSError):
                    sup.start()

            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP_ME")

    def test_supervisor_start_writes_regular_pid_file(self) -> None:
        mod = _load_supervisor_module()
        with tempfile.TemporaryDirectory() as tmp:
            pid_file = Path(tmp) / "server.pid"
            cfg = types.SimpleNamespace(
                process=types.SimpleNamespace(pid_file=str(pid_file), worker_healthcheck_timeout=1.0)
            )
            sup = mod.ServerSupervisor.__new__(mod.ServerSupervisor)
            sup.started = False
            sup.config = cfg
            sup.bound_sockets = []

            with (
                mock.patch.object(mod, "prebind_listener_sockets", return_value=[]),
                mock.patch.object(mod.ServerSupervisor, "_build_workers"),
            ):
                sup.start()

            self.assertEqual(pid_file.read_text(encoding="utf-8"), str(os.getpid()))


if __name__ == "__main__":
    unittest.main()
