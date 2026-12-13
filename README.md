# NEXARCH Acceptance Verifier

**Two exports balance at 2,500 cents. Two receipts are wrong.** This small Python lab catches the false match by checking a delivered command against known answers, one receipt at a time.

| Receipt | Cash in cents | Book in cents | Cash minus book |
| --- | ---: | ---: | ---: |
| R01 | 1,200 | 1,100 | +100 |
| R02 | 800 | 900 | -100 |
| R03 | 500 | 500 | 0 |
| **Total** | **2,500** | **2,500** | **0** |

## Try the lab

Use Python 3.9 or later with the standard library. From the repository root, run the following commands. On Windows, `py -3` also works in place of `python3` for these offline steps.

```sh
python3 -B demo.py
python3 -B -m unittest -v
python3 -B score.py
```

The demo exits successfully when it reproduces all three expected verdicts. Add `--save evidence-local.json` to write a new portable report. The scoring command reads the recorded model decisions offline.

| Run the verifier directly | What the verifier observes | Verdict | Exit |
| --- | --- | --- | ---: |
| `python3 -B verify.py defective.py` | The program accepts the seeded book as a match. Eight checks pass. | FAIL | 1 |
| `python3 -B verify.py control.py` | The program returns both incorrect receipts, with the right amounts. All nine checks pass. | PASS | 0 |
| `python3 -B verify.py absent.py` | The program is missing. No check can be confirmed. | UNVERIFIED | 2 |

The two programs also have their own exit codes. Try each line separately.

```sh
python3 -B defective.py fixtures/cash.csv fixtures/book-seeded.csv
python3 -B control.py fixtures/cash.csv fixtures/book-seeded.csv
```

Here the correct program **exits 1** because the two exports disagree. The verifier **exits 0** when it sees this expected behavior. The defect is an early return on equal totals in [defective.py](defective.py).

## What counts as evidence

[verify.py](verify.py) runs fresh processes. It checks a reordered match, offsetting errors, a missing file and six invalid exports. It compares the exact JSON values and exit codes with independent expectations. Each observation includes the command, SHA-256 hashes, output streams and elapsed time. The reviewer owns the expected answers and fixture hashes. [EVIDENCE.json](EVIDENCE.json) is a portable example. Editing it cannot change a fresh verdict.

Run trusted local candidates only. They execute with the caller's permissions. The supplied data are synthetic, cover one shift and use integer cents. This is a scoped acceptance test with no connection to a live accounting system. The verifier never repairs a candidate or publishes anything.

## Codex review pilot

**All three review modes made four correct decisions out of four.** Plain Codex, Codex with a checklist, and Codex with the checklist and verifier each caught the defect twice and accepted the control twice. The verifier produced a repeatable evidence file, but this one task showed no improvement in decision accuracy.

Read [the measured results](RESULTS.md), [the frozen protocol](METHOD.md) and [the decision records](PILOT.jsonl). The optional pilot uses an authenticated Codex CLI and can consume account usage. It requires the pinned model, a working read-only shell and a `python3` command on the shell path. The lab itself works offline.

```sh
python3 -B pilot.py ../pilot-local.jsonl
python3 -B score.py ../pilot-local.jsonl
```

Use a new filename. If the runner stops on an infrastructure error, resolve the cause and add `--resume` to the first command with the same filename and CLI version. Keep local logs private. They may contain machine-specific error messages.

Developed with OpenAI Codex for NEXARCH.
