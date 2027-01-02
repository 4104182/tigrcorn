from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestWorkflowHardeningCodeqlDocs(unittest.TestCase):
    def test_codeql_and_docs_have_timeout_and_no_persist_credentials(self) -> None:
        for name in ("codeql.yml", "docs.yml"):
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("timeout-minutes:", text, f"{name} missing timeout-minutes")
            self.assertIn("persist-credentials: false", text, f"{name} missing persist-credentials: false")


if __name__ == "__main__":
    unittest.main()
