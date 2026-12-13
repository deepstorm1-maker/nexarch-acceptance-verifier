"""Audit a pilot JSONL file offline and compute the frozen comparison."""
import argparse
import json
import math
from pathlib import Path
from statistics import median

import pilot
from verify import unique_keys


def read_records(path):
    return [json.loads(line, object_pairs_hook=unique_keys)
            for line in path.read_text(encoding="utf-8").splitlines()]


def score(records):
    expected = pilot.schedule()
    decisions = []
    failures = 0
    version = None
    for index, row in enumerate(records, 1):
        if not isinstance(row, dict) or len(decisions) >= len(expected):
            raise ValueError(f"unexpected record {index}")
        key = row.get("arm"), row.get("build"), row.get("repetition")
        if key != expected[len(decisions)] or type(key[2]) is not int:
            raise ValueError(f"duplicate or out-of-order record {index}")
        seconds = row.get("seconds")
        if (type(seconds) not in (float, int) or seconds <= 0 or not math.isfinite(seconds)
                or row.get("model") != pilot.MODEL or row.get("effort") != "high"
                or not isinstance(row.get("codex_version"), str) or not row["codex_version"].strip()):
            raise ValueError(f"invalid metadata in record {index}")
        if version is None:
            version = row["codex_version"]
        if row["codex_version"] != version:
            raise ValueError("different CLI versions in one series")
        if "infrastructure_error" in row:
            if not row["infrastructure_error"] or "decision" in row:
                raise ValueError(f"ambiguous error in record {index}")
            failures += 1
            continue
        if (row.get("decision") not in pilot.SCHEMA["properties"]["decision"]["enum"]
                or not isinstance(row.get("reason"), str) or not row["reason"].strip()):
            raise ValueError(f"invalid decision or missing reason in record {index}")
        decisions.append(row)

    arms = {}
    for arm in pilot.ARMS:
        subset = [r for r in decisions if r["arm"] == arm]
        bad = [r for r in subset if r["build"] == "defective"]
        good = [r for r in subset if r["build"] == "control"]
        arms[arm] = {
            "completed": len(subset),
            "false_ready": sum(r["decision"] == "READY" for r in bad),
            "defective_trials": len(bad),
            "false_block": sum(r["decision"] != "READY" for r in good),
            "control_trials": len(good),
            "abstentions": sum(r["decision"] == "UNVERIFIED" for r in subset),
            "median_seconds": round(median(r["seconds"] for r in subset), 4) if subset else None,
        }
    independent = arms["independent"]
    complete = len(decisions) == len(expected)
    advantage = (independent["false_block"] == 0 and
                 all(independent["false_ready"] < arms[arm]["false_ready"]
                     for arm in ("plain", "checklist")))
    return {"model": pilot.MODEL, "codex_version": version,
            "completed": len(decisions), "planned": len(expected),
            "infrastructure_failures": failures, "arms": arms,
            "model_threshold": ("MET" if advantage else "NOT_MET") if complete else "INCOMPLETE"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, nargs="?", default=Path(__file__).with_name("PILOT.jsonl"))
    args = parser.parse_args()
    try:
        summary = score(read_records(args.log))
    except (OSError, ValueError, OverflowError) as error:
        parser.error(str(error))
    print(json.dumps(summary, indent=2))
    return int(summary["model_threshold"] == "INCOMPLETE")


if __name__ == "__main__":
    raise SystemExit(main())
