"""Recompute Study 02 and the frozen follow-up. Standard library, Python 3.10+."""
import argparse
from copy import deepcopy
from importlib import import_module
from itertools import combinations
import json
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "nexarch-acceptance"))
import catalog as c
import gate


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def contract(task, d):
    def number(v, minimum=0):
        return type(v) is int and minimum <= v <= 10000

    def rows(key, cap=12, unique=True):
        items = d[key]
        require(isinstance(items, list) and len(items) <= cap, key)
        ids = [r[0] for r in items]
        require(all(isinstance(k, str) and k.isascii() and k.isalnum() for k in ids), ids)
        require(not unique or len(set(ids)) == len(ids), ids)
        return items

    if task == "invoice":
        require(set(d) == {"lines", "credit"} and d["lines"] and number(d["credit"]), d)
        for _, p, q, ok, rate in rows("lines"):
            require(number(p) and number(q, 1) and type(ok) is bool and number(rate), d)
    elif task == "calendar":
        require(set(d) == {"start", "end", "events", "limit"} and d["start"] < d["end"], d)
        require(all(number(d[k]) for k in ("start", "end", "limit")), d)
        for _, a, b, n in rows("events", 20, False):
            require(number(a) and number(b) and a < b and number(n, 1), d)
    else:
        require(set(d) == {"lots", "orders"}, d)
        for _, day, q in rows("lots"):
            require(number(day) and number(q, 1), d)
        for _, day, q, partial in rows("orders"):
            require(number(day) and number(q, 1) and type(partial) is bool, d)


def score(task, examples):
    faults = c.FAULTS[task]
    rows = []
    for example in examples:
        data = example["input"]
        contract(task, data)
        answer = gate.dump(c.expected(task, data))
        # Every submitted expectation must pass its correct control before scoring.
        require(gate.dump(example["expected"]) == answer, ("incorrect expectation", task, example))
        hits = [name for j, name in enumerate(faults, 1)
                if gate.dump(c.expected(task, data, j)) != answer]
        rows.append(dict(example, detects=hits))
    return {"faults": list(faults), "cases": rows}


def measured(task, program, inputs, live):
    path = HERE / f"{program}_{task}.py"
    solve = import_module(path.stem).solve
    cases = []
    for d in inputs:
        contract(task, d)
        value = gate.invoke(path, d) if live else solve(deepcopy(d))
        require(gate.dump(value) == gate.dump(c.expected(task, d)),
                ("reference disagreement", path.name, d, value, c.expected(task, d)))
        cases.append({"input": d, "expected": value})
    return cases


def hits(rows):
    return {name for row in rows for name in row["detects"]}


def later(task, variants, rows):
    caught = set()
    for row in rows:
        for j, name in enumerate(variants.NAMES):
            actual = variants.faulty(j, deepcopy(row["input"]), lambda d: c.expected(task, d))
            if gate.dump(actual) != gate.dump(row["expected"]):
                caught.add(name)
    return caught


def study(task, live):
    protocol = (HERE.parent / "STUDY02.md").read_text(encoding="utf-8")
    for file in [task + ".md", "catalog.py"]:
        require(f"| {file} | {gate.digest((HERE / file).read_bytes())} |" in protocol, file)
    log = gate.parse((HERE / f"{task}_checks.json").read_bytes())
    saved = {}
    for stage in ("baseline", "self", "fresh"):
        probes = log[stage]["probes"]
        require(len(probes) == 6, stage)
        saved[stage] = score(task, probes)["cases"]
    base, repeat, other = saved["baseline"], saved["self"], saved["fresh"]
    author, fresh = base + repeat, base + other
    pool = c.inputs(task)
    require(len(pool) == 128, task)
    submitted = [row["input"] for rows in saved.values() for row in rows]
    measured(task, "dev", pool + submitted, live)
    matched = score(task, measured(task, "ref", submitted, live))["cases"]

    start = perf_counter()
    matrix = score(task, measured(task, "ref", pool, live))
    compact = gate.compact(matrix)
    seconds = perf_counter() - start
    full = matrix["cases"]
    upper = score(task, [{"input": d, "expected": c.expected(task, d)} for d in pool])["cases"]
    author_min = gate.compact(dict(matrix, cases=author))
    k = compact["count"]
    maximum = max(len(hits(group)) for group in combinations(author, k))
    suites = {"baseline": base, "self_only": repeat, "fresh_only": other,
              "author": author, "fresh": fresh, "calculator": full, "base_calculator": base + full,
              "ref_author_inputs": matched[:12], "ref_fresh_inputs": matched[:6] + matched[12:],
              "stress_upper": upper, "author_min": author_min["cases"], "compact": compact["cases"]}
    variants = import_module("hold_" + task)
    require(len(variants.NAMES) == len(variants.WITNESSES) == len(set(variants.NAMES)) == 4, task)
    for name, d in zip(variants.NAMES, variants.WITNESSES):
        contract(task, d)
        require(name in later(task, variants, [{"input": d, "expected": c.expected(task, d)}]), name)
    summary = {}
    for name, rows in suites.items():
        detected = hits(rows)
        unseen = later(task, variants, rows)
        summary[name] = {
            "calls": len(rows), "caught": len(detected), "holdout": len(unseen),
            "missed": [i for i, f in enumerate(matrix["faults"], 1) if f not in detected],
            "holdout_missed": [i for i, f in enumerate(variants.NAMES, 1) if f not in unseen],
            "gain_vs_author": sorted(detected - hits(author)),
            "loss_vs_author": sorted(hits(author) - detected)}
    report = {"decisions": {k: log[k]["decision"] for k in saved}, "dev_disagreements": 0,
              "ref_disagreements": 0, "incorrect_expectations": 0,
              "selection": compact["selected"], "author_selection": author_min["selected"],
              "best_author_same_budget": maximum, "scores": summary}
    return report, suites, matrix, seconds


def timing(all_suites, setup):
    labels = ["author", "author_min", "compact", "calculator"]
    runs = []
    for offset in range(3):
        for name in labels[offset:] + labels[:offset]:
            start = perf_counter()
            calls = 0
            for task in c.TASKS:
                result = gate.replay(HERE / f"dev_{task}.py", all_suites[task][name])
                require(result["status"] == "PASS", result)
                calls += len(result["checks"])
            runs.append({"round": offset + 1, "suite": name, "calls": calls,
                         "seconds": round(perf_counter() - start, 6)})
    return {"python": platform.python_version(), "os": platform.system(),
            "prepare_seconds": round(setup, 6), "runs": runs,
            "median_seconds": {label: median(r["seconds"] for r in runs if r["suite"] == label)
                               for label in labels}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--live", action="store_true", help="call both CLIs on all 438 records each")
    p.add_argument("--benchmark", action="store_true", help="include --live and 3 timed cycles")
    p.add_argument("--export", type=Path, help="write matrices, full author and compact inputs to a new folder")
    p.add_argument("--witness", nargs=2, metavar=("TASK", "FAULT"), help="one-based registered fault")
    args = p.parse_args()
    reports, suites, matrices = {}, {}, {}
    setup = 0
    for task in c.TASKS:
        reports[task], suites[task], matrices[task], duration = study(task, args.live or args.benchmark)
        setup += duration
    if args.export:
        args.export.mkdir()
        for task in c.TASKS:
            for name, data in [("matrix", matrices[task]), ("quick", suites[task]["compact"]),
                               ("author", suites[task]["author"]), ("stress", suites[task]["calculator"])]:
                (args.export / f"{task}_{name}.json").write_text(
                    json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    if args.witness:
        task, number = args.witness
        j = int(number)
        require(task in c.TASKS and 1 <= j <= 12, "choose a task and a number from 1 to 12")
        label = c.FAULTS[task][j - 1]
        row = next(r for r in suites[task]["compact"] if label in r["detects"])
        print(json.dumps({"fault": label, "input": row["input"], "expected": row["expected"],
                          "actual": c.expected(task, row["input"], j)}, indent=2))
        return
    totals = {k: {metric: sum(r["scores"][k][metric] for r in reports.values())
                  for metric in ("calls", "caught", "holdout")} for k in reports[c.TASKS[0]]["scores"]}
    out = {"mode": "cli" if args.live or args.benchmark else "in-process", "totals": totals,
           "tasks": reports}
    if args.benchmark:
        out["timing"] = timing(suites, setup)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
