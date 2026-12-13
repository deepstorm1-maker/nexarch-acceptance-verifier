"""Replay trusted JSON commands or minimize a measured regression suite."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def parse(data):
    value = json.loads(data, object_pairs_hook=unique)
    dump(value)  # Reject non-finite numbers, including overflowing exponents.
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_cases(cases):
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected a nonempty array of cases")
    for row in cases:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), dict) for k in ("input", "expected")):
            raise ValueError("each case needs input and expected objects")
    dump(cases)


def minimum_cover(masks, count):
    """Minimum cardinality, stable on ties. The bound is exponential in count."""
    if type(count) is not int or not 1 <= count <= 16:
        raise ValueError("use 1 to 16 distinct faults per component")
    goal = (1 << count) - 1
    best = {0: ()}
    for i, mask in enumerate(masks):
        if type(mask) is not int or not 0 <= mask <= goal:
            raise ValueError("invalid coverage mask")
        for prior, chosen in list(best.items()):
            union = prior | mask
            if union not in best or len(best[union]) > len(chosen) + 1:
                best[union] = chosen + (i,)
    if goal not in best:
        raise ValueError("at least one required fault has no witness")
    return list(best[goal])


def compact(matrix):
    if not isinstance(matrix, dict):
        raise ValueError("expected an object with faults and cases")
    faults, rows = matrix.get("faults"), matrix.get("cases")
    check_cases(rows)
    if (not isinstance(faults, list) or not all(isinstance(f, str) and f.strip() for f in faults)
            or len(set(faults)) != len(faults)):
        raise ValueError("use unique nonempty fault labels")
    masks, seen = [], {}
    for row in rows:
        names = row.get("detects")
        if not isinstance(names, list) or any(f not in faults for f in names):
            raise ValueError("unknown or missing detection labels")
        signature = (dump(row["expected"]), sorted(set(names)))
        if seen.setdefault(dump(row["input"]), signature) != signature:
            raise ValueError("conflicting outcomes for one input")
        masks.append(sum(1 << faults.index(f) for f in set(names)))
    selected = minimum_cover(masks, len(faults))
    return {"selected": selected, "count": len(selected), "source_count": len(rows),
            "faults": faults, "cases": [rows[i] for i in selected]}


def invoke(program, payload, timeout=5.0):
    program = Path(program).resolve()
    p = subprocess.run([sys.executable, "-B", str(program)], cwd=program.parent,
                       input=(dump(payload) + "\n").encode(), capture_output=True, timeout=timeout)
    if p.returncode != 0:
        raise ValueError(f"program exited {p.returncode}")
    result = parse(p.stdout.decode("utf-8"))
    if not isinstance(result, dict):
        raise ValueError("the command must return one JSON object")
    return result


def replay(program, cases, timeout=5.0, jobs=1):
    if type(jobs) is not int or not 1 <= jobs <= 8:
        raise ValueError("use 1 to 8 workers")
    check_cases(cases)
    program = Path(program).resolve()
    before = digest(program.read_bytes())

    def run_one(pair):
        i, example = pair
        record = {"index": i, "input_sha256": digest(dump(example["input"]).encode())}
        start = time.perf_counter()
        try:
            actual = invoke(program, example["input"], timeout)
            if dump(actual) == dump(example["expected"]):
                record["status"] = "PASS"
            else:
                record.update(status="FAIL", input=example["input"], expected=example["expected"], actual=actual)
        except (OSError, ValueError, OverflowError, RecursionError, subprocess.TimeoutExpired) as exc:
            detail = "timeout" if isinstance(exc, subprocess.TimeoutExpired) else str(exc)
            record.update(status="UNVERIFIED", error=detail)
        record["ms"] = round((time.perf_counter() - start) * 1000, 3)
        return record

    if jobs == 1:
        checks = list(map(run_one, enumerate(cases)))
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            checks = list(pool.map(run_one, enumerate(cases)))
    if digest(program.read_bytes()) != before:
        raise ValueError("program changed during replay")
    states = {c["status"] for c in checks}
    verdict = "FAIL" if "FAIL" in states else "UNVERIFIED" if "UNVERIFIED" in states else "PASS"
    return {"status": verdict, "program": program.name, "program_sha256": before,
            "cases_sha256": digest(dump(cases).encode()), "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="action", required=True)
    pack = modes.add_parser("compact", help="select the smallest set covering every named fault")
    pack.add_argument("matrix", type=Path)
    pack.add_argument("output", type=Path, help="new cases file")
    run = modes.add_parser("run", help="test a trusted Python CLI with reviewed expected answers")
    run.add_argument("program", type=Path)
    run.add_argument("cases", type=Path)
    run.add_argument("--cases-sha256", help="optional SHA-256 pin for the input file bytes")
    run.add_argument("--jobs", type=int, default=1, help="1-8 workers for independent commands")
    args = parser.parse_args()
    try:
        if args.action == "compact":
            result = compact(parse(args.matrix.read_bytes()))
            cases = result.pop("cases")
            with args.output.open("x", encoding="utf-8", newline="\n") as out:
                print(json.dumps(cases, indent=2, allow_nan=False), file=out)
            result.update(status="COMPACTED", file_sha256=digest(args.output.read_bytes()))
        else:
            data = args.cases.read_bytes()
            if args.cases_sha256 is not None and args.cases_sha256.lower() != digest(data):
                raise ValueError("cases file identity mismatch")
            result = replay(args.program, parse(data), jobs=args.jobs)
            result["jobs"] = args.jobs
            result["file_sha256"] = digest(data)
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        result = {"status": "UNVERIFIED", "error": str(exc)}
    print(json.dumps(result, indent=2))
    return {"PASS": 0, "COMPACTED": 0, "FAIL": 1, "UNVERIFIED": 2}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
