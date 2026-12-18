"""命令均由测试替身提供，不依赖安装 Codex 或连接网络。"""

import io
import json
import runpy
import subprocess
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


main = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools/check_codex.py"))["main"]
PRIVATE = "TEST_PRIVATE_SENTINEL"


def result(data, code=0):
    raw = data if isinstance(data, str) else json.dumps(data)
    return subprocess.CompletedProcess([], code, raw.encode(), stderr=PRIVATE.encode())


CLI = result("codex-cli 0.178.0-alpha.5\n")
OK = result({"overallStatus": "ok", "checks": {PRIVATE: {"status": "ok", "details": PRIVATE}}})
RUNNING = result({"status": "running", "managedCodexPath": PRIVATE})


class ProbeTest(unittest.TestCase):
    def invoke(self, *args, cli=CLI, doctor=OK, daemon=RUNNING):
        output = io.StringIO()
        with patch("subprocess.run", side_effect=[cli, doctor, daemon]) as run, redirect_stdout(output):
            code = main(list(args))
        self.assertEqual([c.args[0] for c in run.call_args_list], [
            ["codex", "--version"], ["codex", "doctor", "--json"],
            ["codex", "app-server", "daemon", "version"],
        ])
        self.assertNotIn(PRIVATE, output.getvalue())
        return code, json.loads(output.getvalue()) if "--json" in args else output.getvalue()

    def test_no_ui_inference(self):
        for state, code in (("unknown", 0), ("connected", 0), ("disconnected", 1)):
            with self.subTest(ui=state):
                extra = [] if state == "unknown" else ["--ui", state]
                actual, report = self.invoke("--json", *extra)
                self.assertEqual(actual, code)
                self.assertEqual(report["ui"], state)
                self.assertEqual(report["daemon"], {"status": "running"})
                self.assertEqual(report["doctor"]["counts"], {"ok": 1, "warning": 0, "fail": 0})
        self.assertIn("/daemon", self.invoke()[1])
        self.assertIn("/warnings", self.invoke("--ui", "disconnected")[1])

    def test_reports_doctor_failure_even_with_nonzero_exit(self):
        for level, code in (("warning", 0), ("fail", 1)):
            failed = result({"overallStatus": level, "checks": {"a": {"status": level}}}, code)
            outcome, report = self.invoke("--json", doctor=failed)
            self.assertEqual(outcome, 1)
            self.assertEqual(report["doctor"]["counts"][level], 1)

    def test_daemon_failure_does_not_imply_a_stopped_service(self):
        for failure, status in (
            (subprocess.TimeoutExpired(PRIVATE, timeout=2, output=PRIVATE), "timeout"),
            (FileNotFoundError(PRIVATE), "missing"),
            (result({"status": "running"}, 1), "unavailable"),
            (result({"status": PRIVATE}), "invalid"),
        ):
            code, report = self.invoke("--json", "--ui", "connected", daemon=failure)
            self.assertEqual(code, 2)
            self.assertEqual(report["daemon"]["status"], status)
            self.assertEqual(report["ui"], "connected")

    def test_invalid_output_is_never_silently_healthy(self):
        for data in (
            PRIVATE, [], {"overallStatus": "ok", "checks": {}},
            {"overallStatus": "ok", "checks": {"a": {"status": "fail"}}},
            {"overallStatus": "ok", "checks": {"a": {"status": PRIVATE}}},
        ):
            code, report = self.invoke("--json", doctor=result(data), cli=result("codex-cli 1.2.3 " + PRIVATE))
            self.assertEqual(code, 2)
            self.assertEqual(report["doctor"]["status"], "invalid")
            self.assertEqual(report["cli"]["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
