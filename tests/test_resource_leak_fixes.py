from __future__ import annotations

import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
for candidate in (REPO_ROOT, REPO_ROOT / "src", *sorted((REPO_ROOT / "pkgs").glob("*/src"))):
    text = str(candidate)
    if text not in sys.path:
        sys.path.insert(0, text)

from benchmarks import open_loop_common
from tigrcorn_certification.interop_runner.adapters import SubprocessPeerAdapter
from tigrcorn_certification.interop_runner.models import InteropProcessSpec
from tigrcorn_certification.interop_runner.proxies import (
    TCPRecordProxy,
    UDPRecordProxy,
    _PacketTraceWriter,
)


class _FakeHandle:
    def __init__(self) -> None:
        self.closed = False

    def __enter__(self) -> "_FakeHandle":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self.closed = True
        return False

    def close(self) -> None:
        self.closed = True


class _FakeSocket:
    def __init__(self, *, fail_bind: bool = False) -> None:
        self.closed = False
        self.fail_bind = fail_bind

    def setsockopt(self, *args, **kwargs) -> None:
        pass

    def bind(self, addr) -> None:
        if self.fail_bind:
            raise OSError("bind failed")

    def listen(self, backlog: int) -> None:
        pass

    def settimeout(self, timeout: float) -> None:
        pass

    def setblocking(self, flag: bool) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class ResourceLeakFixesTest(unittest.TestCase):
    def test_start_persistent_closes_stdout_when_stderr_open_fails(self) -> None:
        adapter = SubprocessPeerAdapter()
        spec = InteropProcessSpec(
            name="dummy",
            adapter="local",
            role="server",
            command=[sys.executable, "-c", "pass"],
        )
        stdout_handle = _FakeHandle()

        def fake_open(self_path: Path, *args, **kwargs):
            if self_path.name == "stdout.log":
                return stdout_handle
            raise OSError("stderr open failed")

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(Path, "open", fake_open):
                with self.assertRaises(OSError):
                    adapter.start_persistent(
                        spec,
                        env={},
                        cwd=None,
                        stdout_path=Path(tmp) / "stdout.log",
                        stderr_path=Path(tmp) / "stderr.log",
                    )
        self.assertTrue(stdout_handle.closed)

    def test_tcp_record_proxy_closes_socket_on_init_failure(self) -> None:
        fake_sock = _FakeSocket(fail_bind=True)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(socket, "socket", return_value=fake_sock):
                with self.assertRaises(OSError):
                    TCPRecordProxy(
                        listen_host="127.0.0.1",
                        listen_port=0,
                        target_host="127.0.0.1",
                        target_port=12345,
                        packet_trace_path=Path(tmp) / "trace.jsonl",
                    )
        self.assertTrue(fake_sock.closed)

    def test_udp_record_proxy_closes_sockets_on_init_failure(self) -> None:
        s1 = _FakeSocket(fail_bind=False)
        s2 = _FakeSocket(fail_bind=True)
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(socket, "socket", side_effect=[s1, s2]):
                with self.assertRaises(OSError):
                    UDPRecordProxy(
                        listen_host="127.0.0.1",
                        listen_port=0,
                        target_host="127.0.0.1",
                        target_port=12345,
                        packet_trace_path=Path(tmp) / "trace.jsonl",
                    )
        self.assertTrue(s1.closed)
        self.assertTrue(s2.closed)

    def test_packet_trace_writer_write_after_close_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            trace = Path(tmp) / "trace.jsonl"
            writer = _PacketTraceWriter(trace)
            writer.write(
                direction="client_to_server",
                transport="tcp",
                local=("127.0.0.1", 1),
                remote=("127.0.0.1", 2),
                payload=b"hi",
            )
            writer.close()
            # Must not raise ValueError on closed file and idempotent close
            writer.write(
                direction="client_to_server",
                transport="tcp",
                local=("127.0.0.1", 1),
                remote=("127.0.0.1", 2),
                payload=b"after",
            )
            writer.close()
            lines = trace.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)

    def test_local_http11_target_closes_pipes_on_exit(self) -> None:
        fake_stdout = _FakeHandle()
        fake_stderr = _FakeHandle()
        fake_proc = mock.Mock()
        fake_proc.stdout = fake_stdout
        fake_proc.stderr = fake_stderr
        fake_proc.wait.return_value = 0

        with mock.patch.object(open_loop_common, "find_free_port", return_value=54321):
            with mock.patch.object(open_loop_common, "wait_for_port"):
                with mock.patch.object(open_loop_common.subprocess, "Popen", return_value=fake_proc):
                    with open_loop_common.local_http11_target(REPO_ROOT) as url:
                        self.assertEqual(url, "http://127.0.0.1:54321/plain")

        self.assertTrue(fake_stdout.closed)
        self.assertTrue(fake_stderr.closed)


if __name__ == "__main__":
    unittest.main()
