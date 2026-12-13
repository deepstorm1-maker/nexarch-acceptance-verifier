"""Verify the stored measurements against the fixed inputs, without rerunning timings."""
import itertools
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import experiment as e


def read(name):
    return e.gate.parse((e.HERE / name).read_bytes())


class StudyTests(unittest.TestCase):
    def test_artifacts_match_frozen_inputs(self):
        results = read("observed.json")
        parallel = read("parallel_results.json")
        self.assertEqual(results["mode"], "cli")
        self.assertEqual(parallel["detected"], 48)
        for task in e.c.TASKS:
            report, suites, matrix, _ = e.study(task, live=False)
            self.assertEqual(report, results["tasks"][task])
            self.assertEqual(suites["compact"], read(task + "_quick.json"))
            for group in ("calculator", "author"):
                rows = suites[group]
                size = report["scores"]["compact" if group == "calculator" else "author_min"]["calls"]
                # If any smaller subset worked, it could be extended to size-1.
                self.assertFalse(any(len(e.hits(part)) == 12
                                     for part in itertools.combinations(rows, size - 1)))
            variants = e.import_module("hold_" + task)
            for j, entry in enumerate(parallel["variant_replay"][task], 1):
                self.assertEqual(j, entry["variant"])
                indices = []
                for i, row in enumerate(suites["author"]):
                    if j <= 12:
                        detected = matrix["faults"][j - 1] in row["detects"]
                    else:
                        detected = variants.NAMES[j - 13] in e.later(task, variants, [row])
                    if detected:
                        indices.append(i)
                self.assertTrue(indices)
                self.assertEqual(indices, entry["failing_cases"])
            self.assertEqual(len(parallel["variant_replay"][task]), 16)
        for name, metrics in results["totals"].items():
            for field, value in metrics.items():
                self.assertEqual(sum(r["scores"][name][field] for r in results["tasks"].values()), value)
        for jobs in (1, 4):
            times = [r["seconds"] for r in parallel["runs"] if r["jobs"] == jobs]
            self.assertEqual(len(times), 6)
            self.assertAlmostEqual(e.median(times), parallel["median_seconds"][str(jobs)])

    def test_parallel_replay_keeps_full_order_and_failure(self):
        cases = read("invoice_quick.json")
        cases[1]["expected"]["due"] += 1
        for jobs in (1, 4):
            result = e.gate.replay(e.HERE / "dev_invoice.py", cases, jobs=jobs)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual([r["status"] for r in result["checks"]], ["PASS", "FAIL", "PASS"])
            self.assertEqual([r["index"] for r in result["checks"]], [0, 1, 2])
        for jobs in (-1, 0, 9):
            with self.assertRaises(ValueError):
                e.gate.replay(e.HERE / "dev_invoice.py", cases, jobs=jobs)


if __name__ == "__main__":
    unittest.main()
