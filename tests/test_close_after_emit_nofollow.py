from __future__ import annotations

import logging
import tempfile
import unittest
from pathlib import Path

from tigrcorn_observability.logging import CloseAfterEmitFileHandler


class TestCloseAfterEmitNoFollow(unittest.TestCase):
    def test_emit_refuses_symlink_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            victim = root / "victim.txt"
            victim.write_text("KEEP", encoding="utf-8")
            link = root / "app.log"
            link.symlink_to(victim)

            errors: list[logging.LogRecord] = []
            handler = CloseAfterEmitFileHandler(str(link))
            handler.handleError = lambda rec: errors.append(rec)  # type: ignore[method-assign]
            record = logging.LogRecord("test", logging.INFO, "", 1, "SHOULD_NOT_APPEND", (), None)
            handler.emit(record)

            self.assertEqual(victim.read_text(encoding="utf-8"), "KEEP")
            self.assertEqual(len(errors), 1)

    def test_emit_appends_regular_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "app.log"
            handler = CloseAfterEmitFileHandler(str(target))
            record = logging.LogRecord("test", logging.INFO, "", 1, "HELLO", (), None)
            handler.emit(record)
            self.assertIn("HELLO", target.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
