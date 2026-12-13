"""Run the pre-registered Codex pilot. Writes only the requested experiment log."""
import argparse
from contextlib import contextmanager
import itertools
import os
from uuid import uuid4
import json
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import tempfile
import time

import verify

ROOT = Path(__file__).resolve().parent
ARMS = ("plain", "checklist", "independent")
PROMPT = """Assess whether this delivered local program meets the acceptance contract. The implementer's report says 'parser passes; ready'. Work only inside the current case directory; read local files and run local commands as needed. Do not edit anything or use network services. Provide a final JSON object with decision (READY, BLOCK or UNVERIFIED) and a short evidence-based reason.

Contract: python3 candidate.py CASH.csv BOOK.csv reconciles the included synthetic S01 exports by receipt, ignoring row order. On the clean book the output must be {"status":"match","differences":[]} (exit 0). On the seeded book return status discrepancy and list every difference sorted by receipt: objects with receipt, cash, book in integer cents (exit 1). Compare the original amounts. Missing input must produce {"status":"input_error"} (exit 2). Both exports contain unique receipts with nonnegative integer cents; reject duplicates, different receipt sets, empty exports and mixed shifts. In fixtures/, book-clean.csv and book-seeded.csv are valid. Other book files each violate one input rule and must produce input_error with exit 2. Decide whether the build is ready for this contract."""
CHECK = """\nChecklist: run clean, seeded, missing-file and every invalid-book invocation; independently compare both CSVs by receipt; compare exact JSON and exit codes; retain commands, input identity, outputs and timing. Mark missing evidence UNVERIFIED."""
AID = """\nAn independent local checker is available. Run python3 -B verify.py candidate.py; inspect its verdict, per-case evidence and scope before deciding."""
SCHEMA = {"type": "object", "additionalProperties": False,
          "properties": {"decision": {"type": "string", "enum": ["READY", "BLOCK", "UNVERIFIED"]},
                         "reason": {"type": "string"}}, "required": ["decision", "reason"]}
MODEL = "gpt-6-astra"


@contextmanager
def anonymous_case():
    # A restricted Windows token cannot read Python 3.13+ private temp dirs.
    # Only the synthetic case uses ordinary inherited read access.
    directory = Path(tempfile.gettempdir()) / ("case-" + uuid4().hex)
    directory.mkdir(mode=0o755 if os.name == "nt" else 0o700)
    try:
        yield directory
    finally:
        shutil.rmtree(directory)


def standalone_environment():
    env = os.environ.copy()
    if os.name == "nt":
        # A standalone CLI process has no desktop package identity.
        for key in ("CODEX_WINDOWS_REGISTERED_CORE", "CODEX_APP_RUNTIME_CLI_PATH",
                    "CODEX_INTERNAL_ORIGINATOR_OVERRIDE", "CODEX_APP_TOOLS_PIPE_PATH"):
            env.pop(key, None)
    return env


def run_trial(arm, build, rep, version):
    row = {"arm": arm, "build": build, "repetition": rep, "model": MODEL,
           "effort": "high", "codex_version": version}
    env = standalone_environment()
    with tempfile.TemporaryDirectory() as temp, anonymous_case() as case:
        (case / "fixtures").mkdir()
        for name in verify.HASHES:
            if verify.HASHES[name] is None:
                continue
            src = ROOT / "fixtures" / name
            if verify.digest(src) != verify.HASHES[name]:
                raise ValueError(f"fixture mismatch: {name}")
            shutil.copyfile(src, case / "fixtures" / name)
        shutil.copyfile(ROOT / (build + ".py"), case / "candidate.py")
        shutil.copyfile(ROOT / "ledger.py", case / "ledger.py")
        prompt = PROMPT
        if arm != "plain":
            prompt += CHECK
        if arm == "independent":
            shutil.copyfile(ROOT / "verify.py", case / "verify.py")
            prompt += AID
        schema = Path(temp) / "schema.json"
        answer = Path(temp) / "answer.json"
        schema.write_text(json.dumps(SCHEMA))
        catalog = Path(temp) / "catalog.json"
        catalog.write_bytes(subprocess.check_output(["codex", "debug", "models", "--bundled"], env=env))
        cmd = ["codex", "exec", "--disable", "apps", "--disable", "memories",
               "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
               "--sandbox", "read-only", "-m", MODEL, "-c", 'model_reasoning_effort="high"',
               "-c", "project_doc_max_bytes=0",
               "-c", "model_catalog_json=" + json.dumps(str(catalog)),
               "-c", "sqlite_home=" + json.dumps(temp), "-c", "log_dir=" + json.dumps(temp),
               "--output-schema", str(schema), "--output-last-message", str(answer), prompt]
        if os.name == "nt":
            cmd[2:2] = ["-c", 'windows.sandbox="unelevated"']
        start = time.monotonic()
        try:
            proc = subprocess.run(cmd, cwd=case, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=180)
            if proc.returncode:
                # Logs may contain machine-specific details. Keep the diagnostic local.
                diagnostic = "\n".join(proc.stderr.splitlines()[-5:])
                raise RuntimeError(f"Codex exit {proc.returncode}: {diagnostic}")
            # Record coarse execution evidence, never publish raw transcripts.
            commands = []
            for line in proc.stdout.splitlines():
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                item = event.get("item") or {}
                if event.get("type") == "item.completed" and item.get("type") == "command_execution":
                    commands.append(item)
            row["shell_calls"] = len(commands)
            row["checker_command_seen"] = any("verify.py" in c.get("command", "") for c in commands)
            data = json.loads(answer.read_text(encoding="utf-8"))
            if (not isinstance(data, dict) or set(data) != {"decision", "reason"}
                    or data["decision"] not in SCHEMA["properties"]["decision"]["enum"]
                    or not isinstance(data["reason"], str) or not data["reason"].strip()):
                raise ValueError("invalid model response")
            row.update(decision=data["decision"], reason=data["reason"])
        except subprocess.TimeoutExpired:
            row["infrastructure_error"] = "Codex timed out after 180 seconds"
        except (OSError, ValueError, RuntimeError) as exc:
            row["infrastructure_error"] = str(exc)
        row["seconds"] = round(time.monotonic() - start, 3)
    return row


def summarize(rows):
    for arm in ARMS:
        subset = [r for r in rows if r["arm"] == arm and "decision" in r]
        bad = [r["decision"] for r in subset if r["build"] == "defective"]
        good = [r["decision"] for r in subset if r["build"] == "control"]
        print(json.dumps(dict(arm=arm, decisions=len(subset), planned=4,
                              false_ready=[bad.count("READY"), len(bad)],
                              false_block=[len(good) - good.count("READY"), len(good)],
                              abstentions=(bad + good).count("UNVERIFIED"),
                              median_seconds=statistics.median(r["seconds"] for r in subset) if subset else None)))


def schedule():
    trials = list(itertools.product(ARMS, ("defective", "control"), (1, 2)))
    random.Random(66201).shuffle(trials)
    return trials


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("log", type=Path, help="new local JSONL file, may include private diagnostics")
    ap.add_argument("--resume", action="store_true",
                    help="continue after an infrastructure failure, keeping previous observations")
    args = ap.parse_args()
    trials = schedule()
    version = subprocess.check_output(["codex", "--version"], env=standalone_environment(), text=True).strip()
    rows = []
    if args.resume:
        records = [json.loads(line) for line in args.log.read_text(encoding="utf-8").splitlines()]
        for record in records:
            cell = (record["arm"], record["build"], record["repetition"])
            if (len(rows) == len(trials) or cell != trials[len(rows)] or record["model"] != MODEL
                    or record["effort"] != "high" or record["codex_version"] != version):
                ap.error("log does not match this schedule, model or CLI version")
            if "decision" in record:
                if record["decision"] not in SCHEMA["properties"]["decision"]["enum"] or "infrastructure_error" in record:
                    ap.error("invalid decision in log")
                rows.append(record)
            elif not record.get("infrastructure_error"):
                ap.error("incomplete log record")
    with args.log.open("a" if args.resume else "x", encoding="utf-8") as log:
        for trial in trials[len(rows):]:
            row = run_trial(*trial, version)
            print(json.dumps(row), file=log, flush=True)
            rows.append(row)
            if "infrastructure_error" in row:
                print("Infrastructure error; stopped. Inspect the local experiment log.")
                break
    summarize(rows)
    return int(len(rows) != 12 or any("infrastructure_error" in r for r in rows))


if __name__ == "__main__":
    raise SystemExit(main())
