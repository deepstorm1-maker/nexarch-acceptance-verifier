"""Unit tests for bookkeeping. Synthetic rows here are never experiment data."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pilot
import score


def example_rows():
    return [dict(arm=arm, build=build, repetition=rep,
                 model=pilot.MODEL, effort="high", codex_version="unit-test",
                 decision="READY" if build == "control" else "BLOCK",
                 reason="unit-test", seconds=index + 1)
            for index, (arm, build, rep) in enumerate(pilot.schedule())]


class ScoringTests(unittest.TestCase):
    def test_balanced_schedule(self):
        self.assertEqual(len(set(pilot.schedule())), 12)
        for arm in pilot.ARMS:
            for build in ("control", "defective"):
                self.assertEqual({n for a, b, n in pilot.schedule() if a == arm and b == build}, {1, 2})

    def test_tie_fails_strict_threshold(self):
        rows = example_rows()
        self.assertEqual(score.score(rows)["model_threshold"], "NOT_MET")
        next(r for r in rows if r["build"] == "defective" and r["arm"] == "plain")["decision"] = "READY"
        self.assertEqual(score.score(rows)["model_threshold"], "NOT_MET")
        rows[0]["decision"] = "READY"
        self.assertEqual(score.score(rows)["model_threshold"], "MET")
        rows[-1]["decision"] = "UNVERIFIED"
        summary = score.score(rows)
        self.assertEqual(summary["model_threshold"], "NOT_MET")
        self.assertEqual(summary["arms"]["independent"]["false_block"], 1)
        self.assertEqual(summary["arms"]["independent"]["abstentions"], 1)

    def test_incomplete_and_interrupted_run(self):
        rows = example_rows()
        failed = dict(rows[0], infrastructure_error="timeout", seconds=180)
        del failed["decision"], failed["reason"]
        partial = score.score([failed, rows[0]])
        self.assertEqual(partial["completed"], 1)
        self.assertEqual(partial["infrastructure_failures"], 1)
        self.assertEqual(partial["model_threshold"], "INCOMPLETE")
        self.assertEqual(score.score([failed] + rows)["arms"], score.score(rows)["arms"])

    def test_reject_wrong_identity_or_order(self):
        rows = example_rows()
        with self.assertRaises(ValueError):
            score.score([rows[0]] + rows)
        for key, bad in [("model", "another"), ("effort", "low"), ("codex_version", "other"),
                         ("seconds", float("nan")), ("seconds", -1), ("reason", ""),
                         ("decision", "PASS"), ("repetition", True)]:
            rows = example_rows()
            rows[1][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                score.score(rows)

    def test_counts_equal_runner_summary(self):
        rows = example_rows()
        rows[0]["decision"] = "UNVERIFIED"
        rows[1]["decision"] = "READY"
        rows[2]["decision"] = "BLOCK"
        with redirect_stdout(StringIO()) as out:
            pilot.summarize(rows)
        report = score.score(rows)
        for line in out.getvalue().splitlines():
            original = json.loads(line)
            arm = report["arms"][original["arm"]]
            self.assertEqual(original["false_ready"], [arm["false_ready"], arm["defective_trials"]])
            self.assertEqual(original["false_block"], [arm["false_block"], arm["control_trials"]])
            self.assertEqual(original["median_seconds"], arm["median_seconds"])
            self.assertEqual(original["abstentions"], arm["abstentions"])

    def test_resume_keeps_original_decisions(self):
        rows = example_rows()
        failed = dict(rows[-1], infrastructure_error="timeout")
        del failed["decision"], failed["reason"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pilot-local-test.jsonl"
            prefix = "".join(json.dumps(row) + "\n" for row in rows[:-1] + [failed])
            path.write_text(prefix, encoding="utf-8")
            with patch("sys.argv", ["pilot.py", "--resume", str(path)]), \
                    patch("pilot.subprocess.check_output", return_value="unit-test"), \
                    patch("pilot.run_trial", return_value=rows[-1]) as rerun, \
                    redirect_stdout(StringIO()):
                self.assertEqual(pilot.main(), 0)
            rerun.assert_called_once_with(*pilot.schedule()[-1], "unit-test")
            self.assertTrue(path.read_text(encoding="utf-8").startswith(prefix))
            self.assertEqual(score.score(score.read_records(path))["completed"], 12)


if __name__ == "__main__":
    unittest.main()
