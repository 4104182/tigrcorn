from __future__ import annotations

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


class TestWorkflowHardeningRemaining(unittest.TestCase):
    def test_non_reusable_jobs_have_timeout_minutes(self) -> None:
        targets = (
            "certification-release.yml",
            "publish-all-packages.yml",
            "_reusable-ci.yml",
            "ci.yml",
            "publish-native.yml",
        )
        missing: list[str] = []
        for name in targets:
            data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
            for jname, job in (data.get("jobs") or {}).items():
                if not isinstance(job, dict) or "uses" in job:
                    continue
                if "timeout-minutes" not in job:
                    missing.append(f"{name}:{jname}")
        self.assertEqual(missing, [], f"Jobs missing timeout-minutes: {missing}")

    def test_read_only_checkouts_disable_persist_credentials(self) -> None:
        targets = (
            "certification-release.yml",
            "publish-all-packages.yml",
            "_reusable-ci.yml",
            "ci.yml",
            "publish-native.yml",
        )
        missing: list[str] = []
        for name in targets:
            data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
            for jname, job in (data.get("jobs") or {}).items():
                if not isinstance(job, dict):
                    continue
                if jname in ("prepare-release", "create-github-tags"):
                    continue
                for step in job.get("steps") or []:
                    if isinstance(step, dict) and str(step.get("uses", "")).startswith("actions/checkout@"):
                        if (step.get("with") or {}).get("persist-credentials") is not False:
                            missing.append(f"{name}:{jname}")
        self.assertEqual(missing, [], f"Read-only checkouts missing persist-credentials: false: {missing}")


if __name__ == "__main__":
    unittest.main()
