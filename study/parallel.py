"""Time the same author suite with one and four workers. Exercise every mutant by CLI."""
import json
from pathlib import Path
import platform
from statistics import median
import tempfile
from time import perf_counter

from experiment import HERE, c, gate, require

WRAPPER = """import json, sys
sys.path.insert(0, {folder!r})
import catalog as c
import hold_{task} as h
data = json.load(sys.stdin)
task, j = {task!r}, {index}
if j <= 12:
    result = c.expected(task, data, j)
else:
    result = h.faulty(j - 13, data, lambda d: c.expected(task, d))
print(json.dumps(result))
"""


def cases(task):
    log = gate.parse((HERE / f"{task}_checks.json").read_bytes())
    return log["baseline"]["probes"] + log["self"]["probes"]


def timed(suites, jobs):
    start = perf_counter()
    observations = []
    for task in c.TASKS:
        result = gate.replay(HERE / f"dev_{task}.py", suites[task], jobs=jobs)
        require(result["status"] == "PASS", result)
        observations.extend((row["input_sha256"], row["status"]) for row in result["checks"])
    return round(perf_counter() - start, 6), observations


def main():
    suites = {t: cases(t) for t in c.TASKS}
    runs, reference = [], None
    for i in range(6):
        for jobs in ((1, 4) if i % 2 == 0 else (4, 1)):
            elapsed, observations = timed(suites, jobs)
            if reference is None:
                reference = observations
            require(observations == reference and len(reference) == 36, observations)
            runs.append({"round": i+1, "jobs": jobs, "seconds": elapsed})
    medians = {n: median(r["seconds"] for r in runs if r["jobs"] == n) for n in (1, 4)}
    detections = {}
    with tempfile.TemporaryDirectory() as tmp:
        for task in c.TASKS:
            detections[task] = []
            for j in range(1, 17):
                wrapper = Path(tmp) / "variant.py"
                wrapper.write_text(WRAPPER.format(folder=str(HERE), task=task, index=j), encoding="utf-8")
                result = gate.replay(wrapper, suites[task], jobs=4)
                checks = result["checks"]
                require(len(checks) == 12 and all(r["status"] != "UNVERIFIED" for r in checks), result)
                failed = [r["index"] for r in checks if r["status"] == "FAIL"]
                detections[task].append({"variant": j, "failing_cases": failed})
    print(json.dumps({"python": platform.python_version(), "os": platform.system(),
                      "calls_per_run": len(reference), "runs": runs, "median_seconds": medians,
                      "speedup": round(medians[1] / medians[4], 3),
                      "detected": sum(bool(r["failing_cases"]) for v in detections.values() for r in v),
                      "variant_replay": detections}, indent=2))


if __name__ == "__main__":
    main()
