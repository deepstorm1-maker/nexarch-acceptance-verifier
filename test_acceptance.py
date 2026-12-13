import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import ledger
import verify

ROOT = Path(__file__).resolve().parent
FIX = ROOT / "fixtures"


def cli(*args):
    p = subprocess.run([sys.executable, "-B", *map(str, args)], cwd=ROOT,
                       capture_output=True, text=True, check=False)
    return p.returncode, json.loads(p.stdout)


class AcceptanceTests(unittest.TestCase):
    def test_parser_passes_both_versions_of_book(self):
        for file in (FIX / "cash.csv", FIX / "book-clean.csv", FIX / "book-seeded.csv"):
            with self.subTest(file=file.name):
                parsed = ledger.load(file)
                self.assertEqual(len(parsed), 3)
                self.assertEqual(sum(parsed.values()), 2500)

    def test_seeded_user_entry_points(self):
        args = (FIX / "cash.csv", FIX / "book-seeded.csv")
        self.assertEqual(cli("defective.py", *args), (0, {"status": "match", "differences": []}))
        self.assertEqual(cli("control.py", *args), (1, {"status": "discrepancy", "differences": [
            {"receipt": "R01", "cash": 1200, "book": 1100},
            {"receipt": "R02", "cash": 800, "book": 900}]}))

    def test_verifier_cli_all_states(self):
        for name, code, state in [("control.py", 0, "PASS"), ("defective.py", 1, "FAIL"),
                                  ("absent.py", 2, "UNVERIFIED")]:
            with self.subTest(name=name):
                actual, report = cli("verify.py", name)
                self.assertEqual((actual, report["status"]), (code, state))
                self.assertEqual(set(report["checks"]), set(verify.CASES))
                if code == 1:
                    self.assertEqual([k for k, state in report["checks"].items() if state != "PASS"], ["seeded"])

    def test_invalid_exports(self):
        header = "shift,receipt,cents\n"
        rows = ["", "S01,R01,1200\nS01,R01,1200\n", "S01,R01,1200\n",
                "S01,R01,1200\nS02,R02,800\nS01,R03,500\n",
                "S01,R01,-1\n", "S01,R01,1.2\n", "S01,R01\n"]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "book.csv"
            for body in rows:
                with self.subTest(body=body):
                    path.write_text(header + body)
                    self.assertEqual(cli("control.py", FIX / "cash.csv", path), (2, {"status": "input_error"}))

    def test_fixture_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp) / "fixtures"
            shutil.copytree(FIX, local)
            shutil.copyfile(local / "book-clean.csv", local / "book-seeded.csv")
            code, report = cli("verify.py", "control.py", "--fixtures", local)
            self.assertEqual((code, report["checks"]["seeded"]), (2, "UNVERIFIED"))

    def test_expected_absence_is_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp) / "fixtures"
            shutil.copytree(FIX, local)
            (local / "missing.csv").touch()
            self.assertEqual(cli("verify.py", "control.py", "--fixtures", local)[0], 2)


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = cli("verify.py", "control.py")[1]["observations"]

    def test_no_attestation_shortcut(self):
        self.assertEqual(verify.verdict([{"case": "clean", "status": "PASS"}])["status"], "UNVERIFIED")

    def test_missing_or_repeated_run(self):
        for rows in [[], self.rows[:-1], self.rows + [self.rows[0]]]:
            self.assertEqual(verify.verdict(rows)["status"], "UNVERIFIED")

    def test_each_evidence_field_is_required(self):
        for key in ["command", "exit", "stdout", "stderr", "elapsed_ms", "sha256"]:
            with self.subTest(key=key):
                rows = copy.deepcopy(self.rows)
                rows[0].pop(key)
                self.assertEqual(verify.verdict(rows)["status"], "UNVERIFIED")

    def test_faults_in_evidence(self):
        for key, val in [("command", ["true"]), ("elapsed_ms", float("nan")),
                         ("stdout", "all done"), ("stdout", '{"status":"x","status":"match"}')]:
            rows = copy.deepcopy(self.rows)
            rows[0][key] = val
            self.assertEqual(verify.verdict(rows)["status"], "UNVERIFIED")

    def test_artifact_evidence(self):
        for key in ["candidate", "ledger.py", "cash.csv", "book-clean.csv"]:
            rows = copy.deepcopy(self.rows)
            del rows[0]["sha256"][key]
            self.assertEqual(verify.verdict(rows)["status"], "UNVERIFIED")
        rows = copy.deepcopy(self.rows)
        rows[0]["sha256"]["candidate"] = "f" * 64
        self.assertEqual(verify.verdict(rows)["status"], "UNVERIFIED")

    def test_known_failure_survives_missing_case(self):
        rows = copy.deepcopy(self.rows[:-1])
        rows[0]["exit"] = 7
        self.assertEqual(verify.verdict(rows)["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
