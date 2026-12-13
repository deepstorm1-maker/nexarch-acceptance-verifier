"""Reproduce the expected failure, pass and unknown via the delivered CLI."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import verify


ROOT = Path(__file__).resolve().parent
EXPECTED = (("defective.py", "FAIL"), ("control.py", "PASS"), ("absent.py", "UNVERIFIED"))


def invoke(candidate):
    start = perf_counter()
    run = subprocess.run([sys.executable, "-B", "verify.py", candidate],
                         cwd=ROOT, capture_output=True, check=False, timeout=65)
    elapsed = round((perf_counter() - start) * 1000, 2)
    if run.stderr:
        raise ValueError("unexpected verifier diagnostics")
    report = json.loads(run.stdout, object_pairs_hook=verify.unique_keys)
    entries = report["observations"]
    if report != verify.verdict(entries):
        raise ValueError("inconsistent observation summary")
    for obs in entries:
        _, flag, script, cash, book = obs["command"]
        relative = [Path(path).relative_to(ROOT).as_posix() for path in (script, cash, book)]
        obs["command"] = ["python3", flag, *relative]
    return {"candidate": candidate, "exit": run.returncode,
            "elapsed_ms": elapsed, "report": report}


def reproduce():
    runs = []
    for candidate, expected in EXPECTED:
        record = invoke(candidate)
        report = record["report"]
        checks = {case: "PASS" for case in verify.CASES}
        if expected == "FAIL":
            checks["seeded"] = "FAIL"
        elif expected == "UNVERIFIED":
            checks = {case: "UNVERIFIED" for case in checks}
        if (report["status"] != expected or record["exit"] != verify.CODES[expected]
                or report["checks"] != checks):
            raise ValueError(f"{candidate} did not reproduce the expected result")
        seeded = next(r for r in report["observations"] if r["case"] == "seeded")
        if candidate == "defective.py":
            if seeded["exit"] != 0 or json.loads(seeded["stdout"]) != verify.CASES["clean"][2]:
                raise ValueError("the demonstration requires a false match on the seeded book")
        count = sum(state == "PASS" for state in checks.values())
        print(f"{candidate:14} {expected:11} {count}/{len(checks)} passed  {record['elapsed_ms']:.2f} ms")
        runs.append(record)
    print("\nReceipt     Cash     Book     Cash - book")
    for item in json.loads(next(obs["stdout"] for obs in runs[1]["report"]["observations"]
                                if obs["case"] == "seeded"))["differences"]:
        print(f"{item['receipt']:7} {item['cash']:8} {item['book']:8} {item['cash'] - item['book']:+15}")
    return {"path_format": "portable relative paths and python3", "runs": runs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, help="write a new portable evidence file")
    args = parser.parse_args()
    try:
        evidence = reproduce()
        if args.save:
            with args.save.open("x", encoding="utf-8", newline="\n") as out:
                print(json.dumps(evidence, indent=2), file=out)
    except (KeyError, OSError, TypeError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Could not reproduce this lab. {exc}\n")


if __name__ == "__main__":
    main()
