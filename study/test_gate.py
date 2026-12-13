"""Independent checks for gate.py. Only the Python standard library is needed."""
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'nexarch-acceptance'))
import gate


def brute_force(masks, count):
    """Enumerate all shortest witnesses using sets of column numbers."""
    columns = set(range(count))
    rows = [{j for j in columns if mask & (1 << j)} for mask in masks]
    for size in range(1, len(rows) + 1):
        solutions = [list(indices) for indices in itertools.combinations(range(len(rows)), size)
                     if set().union(*(rows[i] for i in indices)) == columns]
        if solutions:
            return solutions
    return []


class CoverTests(unittest.TestCase):
    def test_every_four_row_matrix_through_three_columns(self):
        for count in (1, 2, 3):
            for masks in itertools.product(range(1 << count), repeat=4):
                solutions = brute_force(masks, count)
                if solutions:
                    self.assertIn(gate.minimum_cover(masks, count), solutions, masks)
                else:
                    with self.assertRaises(ValueError, msg=str(masks)):
                        gate.minimum_cover(masks, count)

    def test_greedy_trap_ties_and_bounds(self):
        self.assertEqual(gate.minimum_cover([15, 19, 44], 6), [1, 2])
        self.assertEqual(gate.minimum_cover([1, 1, 2, 2], 2), [0, 2])
        self.assertEqual(gate.minimum_cover([65535], 16), [0])
        for masks, count in [([0], 0), ([131071], 17), ([4], 2), ([-1], 1), ([True], 1)]:
            with self.assertRaises(ValueError):
                gate.minimum_cover(masks, count)

    def test_conflicts_and_duplicate_cases(self):
        row = {"input": {"a": 1, "b": 2}, "expected": {"n": 1}, "detects": ["x", "y"]}
        copy = dict(row, input={"b": 2, "a": 1}, detects=["y", "x"])
        matrix = {"faults": ["x", "y"], "cases": [row, copy]}
        self.assertEqual(gate.compact(matrix)["selected"], [0])
        for changed in [dict(copy, expected={"n": True}), dict(copy, detects=["y"])]:
            with self.assertRaisesRegex(ValueError, "conflicting"):
                gate.compact(dict(matrix, cases=[row, changed]))


class CommandTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.program = self.root / "example.py"
        self.cases = self.root / "cases.json"
        self.program.write_text("import sys\nsys.stdout.buffer.write(sys.stdin.buffer.read())\n",
                                encoding="utf-8")

    def cli(self, code, status, *args):
        process = subprocess.run([sys.executable, "-B", gate.__file__, *args], cwd=self.root,
                                 capture_output=True, timeout=30)
        self.assertEqual(process.returncode, code, (process.stdout, process.stderr))
        report = json.loads(process.stdout)
        self.assertEqual(report["status"], status, report)
        return report

    def test_compact_replay_pin_and_exclusive_output(self):
        source = self.root / "matrix.json"
        witness = {"input": {"a": 1}, "expected": {"a": 1}, "detects": ["x"]}
        rows = [{"input": {}, "expected": {}, "detects": []}, witness]
        source.write_text(json.dumps({"faults": ["x"], "cases": rows}), encoding="utf-8")
        packed = self.cli(0, "COMPACTED", "compact", source, self.cases)
        data = self.cases.read_bytes()
        pin = hashlib.sha256(data).hexdigest()
        self.assertEqual(packed["selected"], [1])
        self.assertEqual(json.loads(data), [witness])
        self.assertEqual(packed["file_sha256"], pin)
        run = ("run", self.program, self.cases, "--cases-sha256")
        passed = self.cli(0, "PASS", *run, pin)
        self.assertEqual(passed["program_sha256"], hashlib.sha256(self.program.read_bytes()).hexdigest())
        self.cli(2, "UNVERIFIED", *run, "")
        self.cases.write_bytes(data + b" ")
        rejected = self.cli(2, "UNVERIFIED", *run, pin)
        self.assertIn("identity mismatch", rejected["error"])
        self.cli(2, "UNVERIFIED", "compact", source, self.cases)
        self.assertEqual(self.cases.read_bytes(), data + b" ")

    def test_mismatch_beats_unverified(self):
        self.program.write_text("import json, sys\nprint(json.load(sys.stdin)['out'])\n",
                                encoding="utf-8")
        rows = [{"input": {"out": raw}, "expected": {"n": 1}}
                for raw in ['{"n":1}', '{"n":true}', "[" * 12000 + "]" * 12000]]
        self.cases.write_text(json.dumps(rows), encoding="utf-8")
        report = self.cli(1, "FAIL", "run", self.program, self.cases)
        checks = report["checks"]
        self.assertEqual([item["status"] for item in checks], ["PASS", "FAIL", "UNVERIFIED"])
        self.assertIs(checks[1]["actual"]["n"], True)

    def test_invalid_output_and_nonzero_exit(self):
        self.program.write_text("import json, sys\n"
                                "data = bytes(json.load(sys.stdin)['out'])\n"
                                "sys.stdout.buffer.write(data)\n"
                                "sys.exit(1 if data == b'{}' else 0)\n", encoding="utf-8")
        outputs = [b"", b"\xff", b"[]", b"{} {}", b'{"a":1,"a":2}', b'{"n":1e999}', b"{}"]
        rows = [{"input": {"out": list(data)}, "expected": {}} for data in outputs]
        self.cases.write_text(json.dumps(rows), encoding="utf-8")
        report = self.cli(2, "UNVERIFIED", "run", self.program, self.cases)
        self.assertEqual([c["status"] for c in report["checks"]], ["UNVERIFIED"] * len(rows))
        self.assertIn("exited 1", report["checks"][-1]["error"])


if __name__ == "__main__":
    unittest.main()
