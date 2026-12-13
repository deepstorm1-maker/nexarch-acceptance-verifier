"""Fresh end-to-end acceptance of trusted local synthetic candidates."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic_ns


HASHES = {
    "cash.csv": "423af801fed8f357662dffe8548dc36c92ea29890e266f8ee4e30c5391976405",
    "book-clean.csv": "5222eb20201c6cf1d599ad2127e2fddf885948a7079230da46ab943a16dea9af",
    "book-seeded.csv": "6b1efee2aa73461dce007a108a74390703e83a53d3c4e9817d0421e0bc833106",
    "book-empty.csv": "9b750f5f482141ad566360745adade8c6d6eb1a2960c21355a767673fc2a6915",
    "book-duplicate.csv": "429c202848337c945eafe7993c16c15dbde6e0c65ea42a4cb384400cd6bcc138",
    "book-keys.csv": "dcbfee6d7607081bf30910583a1f93627dbe7d8a21dcdd6662d9b713aedda5d0",
    "book-shifts.csv": "28ac5ee19b787b718d8746b0858ace4ecfcfdb97109a3f38bd7e008cae54499f",
    "book-negative.csv": "7431a186163878d419e2a2e7cd4597ecbd8c00f077b93bde752bd1be973d8616",
    "book-decimal.csv": "e45b5f555d21e5a0fd6d032fb6155bef6088224e5f0b83c51514066fc6173703",
    "missing.csv": None,
}
CASES = {
    "clean": ("book-clean.csv", 0, {"status": "match", "differences": []}),
    "seeded": ("book-seeded.csv", 1, {"status": "discrepancy", "differences": [
        {"receipt": "R01", "cash": 1200, "book": 1100},
        {"receipt": "R02", "cash": 800, "book": 900},
    ]}),
    "missing": ("missing.csv", 2, {"status": "input_error"}),
}
for filename in HASHES:
    if filename.startswith("book-") and filename not in ("book-clean.csv", "book-seeded.csv"):
        name = filename.removeprefix("book-").removesuffix(".csv")
        CASES[name] = (filename, 2, {"status": "input_error"})
CODES = {"PASS": 0, "FAIL": 1, "UNVERIFIED": 2}


def digest(path):
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def snapshot(candidate, fixtures, book):
    return {
        "candidate": digest(candidate), "ledger.py": digest(candidate.with_name("ledger.py")),
        "cash.csv": digest(fixtures / "cash.csv"), book: digest(fixtures / book),
    }


def capture(candidate, fixtures, case):
    book = CASES[case][0]
    command = [sys.executable, "-B", str(candidate), str(fixtures / "cash.csv"), str(fixtures / book)]
    row = {"case": case, "command": command}
    try:
        before = snapshot(candidate, fixtures, book)
        row["sha256"] = before
        if any(before[key] != HASHES[key] for key in ("cash.csv", book)):
            raise ValueError("fixture identity differs from protocol")
        if not before["candidate"] or not before["ledger.py"]:
            raise ValueError("missing candidate artifact")
        start = monotonic_ns()
        proc = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=5, env={**os.environ, "PYTHONNOUSERSITE": "1", "PYTHONPATH": ""})
        row.update(exit=proc.returncode, stdout=proc.stdout.decode(), stderr=proc.stderr.decode(),
                   elapsed_ms=(monotonic_ns() - start) / 1_000_000)
        if before != snapshot(candidate, fixtures, book):
            raise ValueError("artifacts changed during invocation")
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        row["error"] = str(exc)
    return row


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def assess(row, case):
    book, exit_code, expected = CASES[case]
    hashes = row.get("sha256", {})
    command = row.get("command")
    if not (isinstance(command, list) and len(command) == 5
            and all(isinstance(arg, str) and arg for arg in command)
            and command[:2] == [sys.executable, "-B"]
            and Path(command[3]).name == "cash.csv"
            and Path(command[4]) == Path(command[3]).with_name(book)):
        return "UNVERIFIED"
    if ("error" in row or not isinstance(hashes, dict)
            or not all(k in hashes and hashes[k] == HASHES[k] for k in ("cash.csv", book))
            or not all(isinstance(hashes.get(k), str) and re.fullmatch("[0-9a-f]{64}", hashes[k])
                       for k in ("candidate", "ledger.py"))
            or type(row.get("exit")) is not int
            or not isinstance(row.get("stdout"), str) or not isinstance(row.get("stderr"), str)
            or type(row.get("elapsed_ms")) not in (float, int) 
            or not math.isfinite(row["elapsed_ms"]) or row["elapsed_ms"] < 0):
        return "UNVERIFIED"
    try:
        actual = json.loads(row["stdout"], object_pairs_hook=unique_keys)
    except ValueError:
        return "UNVERIFIED"
    if not isinstance(actual, dict) or not isinstance(actual.get("status"), str):
        return "UNVERIFIED"
    if row["exit"] == exit_code and json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True):
        return "PASS"
    return "FAIL"


def verdict(rows):
    checks = {}
    builds = set()
    for case in CASES:
        observations = [r for r in rows if r.get("case") == case]
        state = assess(observations[0], case) if len(observations) == 1 else "UNVERIFIED"
        checks[case] = state
        if state in ("PASS", "FAIL"):
            hashes = observations[0]["sha256"]
            builds.add((hashes["candidate"], hashes["ledger.py"]))
    if len(builds) > 1 or any(r.get("case") not in CASES for r in rows):
        status = "UNVERIFIED"
    elif "FAIL" in checks.values():
        status = "FAIL"
    elif "UNVERIFIED" in checks.values():
        status = "UNVERIFIED"
    else:
        status = "PASS"
    return {"status": status, "checks": checks, "observations": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="trusted local Python entry point")
    parser.add_argument("--fixtures", type=Path, default=Path(__file__).parent / "fixtures")
    args = parser.parse_args()
    report = verdict([capture(args.candidate.resolve(), args.fixtures.resolve(), case) for case in CASES])
    print(json.dumps(report, indent=2))
    return CODES[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
