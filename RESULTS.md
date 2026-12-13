# Experimental results

**All three review modes made four correct decisions out of four.** Plain Codex, Codex with a checklist, and Codex with the checklist and verifier each caught the defect twice and accepted the control twice. The verifier produced a repeatable evidence file, but this one task showed no improvement in decision accuracy.

**The original comparison returned `NOT_MET`.** The independent mode needed strictly fewer false approvals than each other mode and zero false blocks. There are only two judgments per build in each mode, all on the same task. These figures support no general estimate of model accuracy, market demand or the value of an autonomous reviewer.

## Model decisions

All three modes used `gpt-6-astra` with high reasoning effort and Codex CLI 0.177.4 on Windows.

| Review mode | Completed | False ready | False block | Abstained | Median time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Codex alone | 4/4 | 0/2 | 0/2 | 0 | 109.22 s |
| Codex + checklist | 4/4 | 0/2 | 0/2 | 0 | 119.27 s |
| Codex + checklist + verifier | 4/4 | 0/2 | 0/2 | 0 | 117.81 s |

Plain Codex had the lowest median wall time in this run. The two assisted modes differed by about 1.46 seconds. Each median covers four decisions and includes service latency. The four independent sessions each issued a command referencing `verify.py`.

## Release decision

The [original protocol](METHOD.md) tied public release to the model threshold. During the pilot, after seeing initial results and before finishing all 12 decisions, we changed the release policy to share a reproducible lab even if the comparison was negative. The recorded threshold, scoring rules and trial schedule remain intact. Publication itself carries no claim of superiority.

## What the software caught

The defective program returned `match`, exit 0, when both totals were 2,500 cents. The expected cash and book amounts were 1,200 and 1,100 for R01, then 800 and 900 for R02. The control returned both differences and exit 1. Both programs handled the reordered clean book and rejected invalid inputs.

| Candidate | Verdict | Checks passed | Elapsed |
| --- | --- | ---: | ---: |
| defective.py | FAIL | 8/9 | 407.06 ms |
| control.py | PASS | 9/9 | 411.50 ms |
| absent.py | UNVERIFIED | 0/9 | 72.49 ms |

These are single runs with Python 3.15.0 on Windows, including verifier startup. [EVIDENCE.json](EVIDENCE.json) records the underlying invocations with portable paths. Run `python3 -B demo.py` for fresh results. The units in this table are milliseconds. Model times above are seconds.

## What was held constant

The original [protocol](METHOD.md) has SHA-256 `270d7daf288dfdbc091cdbf01ea4c1128fc02638e1ac0dc8c252c97e3fa13353`. The earlier implementation expanded the three primary cases with six invalid exports before the first model decision. These cover empty data, duplicate receipts, different key sets, mixed shifts, a negative amount and a decimal amount. Every mode receives the same nine CSV files. The checklist names all nine invocations.

Each session sees one build as `candidate.py`, its `ledger.py` dependency, the same contract and a claim that the parser passed. The independent mode also receives the same checklist as the second mode and a local `verify.py`. The three modes use one model, high reasoning effort, a 180-second limit per attempt, read-only shell access and fresh directories. Order is sequential with shuffle seed 66201. The review aid is a deterministic program. No second model judges the first model.

The local runner separates synthetic files from private session state, starts a standalone CLI, disables apps and memories, and uses the model catalog bundled with that CLI. Each trial records wall time from process launch through response processing. This includes startup and service latency. A shell call is a completed command event. The checker flag reports whether a command mentioned `verify.py`. Neither field alone proves that a check succeeded.

## How to read the counts

- False ready counts `READY` on the defective build.
- False block counts both `BLOCK` and `UNVERIFIED` on the correct build.
- An abstention is any `UNVERIFIED` decision. Infrastructure errors with no decision are listed separately.
- Timing is the median over completed decisions in each mode. Lower time in this one series cannot establish a general speed advantage.

[score.py](score.py) checks the order, build, repetition, version, decision and timing metadata, then recomputes the comparison from [PILOT.jsonl](PILOT.jsonl). It checks internal consistency. It cannot authenticate the origin of a saved log.

## Attempts outside the comparison

The first environment could not start the model client on a read-only filesystem. Both attempts ended before a decision. An initial Windows series using CLI 0.163.0 lacked the shell access required by the protocol. Its first checklist trial on the defective build returned `UNVERIFIED` after 116.787 s. The next attempt was interrupted without a decision. These observations are separate from the complete series above. Environment probes used no study data.

After a successful file-read test through the CLI, the experiment started from the first cell in a fresh series. The log includes 1 interrupted attempt without a decision. A service error returned HTML in place of a model response. Network identifiers were removed. The runner retried interrupted cells in place and preserved all completed decisions. Their times exclude failed attempts and the pause before resumption. The reasons in the log are the models’ own responses. Counts such as “11 invocations” or “12 checks” in a reason describe that session’s reported work. The verifier has nine fixed cases. The experiment has twelve model decisions. References to transcripts concern ephemeral sessions. Raw transcripts are omitted.

## Reproducibility

The frozen candidates, common parser, verifier, runner and protocol used in the completed series have these SHA-256 digests.

| File | SHA-256 |
| --- | --- |
| METHOD.md | `270d7daf288dfdbc091cdbf01ea4c1128fc02638e1ac0dc8c252c97e3fa13353` |
| control.py | `f3b5b560d2254acea7cf16c0d5c53f418ee40ff5ddd56546076a592203f282b8` |
| defective.py | `8e965130e55dcb677bdea514a9056c3e5fc1fb971ba104c45494a1bf72edba75` |
| ledger.py | `0552ce4306b6fba9403e4a2fa88a37f51f934ca5d3292a657f681aa58cdbc201` |
| verify.py | `8f1b88beb2495597b991c6ad1d197b8d3abd8303ef23d0ce35c396c5b885e18f` |
| pilot.py | `879edad20400c45537290662c6405ec5f02f64be45ea80c3116d1cdd564a3288` |
