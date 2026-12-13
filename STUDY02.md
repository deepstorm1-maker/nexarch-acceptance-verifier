# NEXARCH study 02 | Protocol before development

## Question

Does a second Codex reviewer catch defects that the original developer misses? Separately, can an independent executable calculation and a broader input set improve regression detection? Publish every outcome, including ties and losses.

## Fixed materials

Three tasks, one original development per task. The rows below commit to the exact UTF-8 bytes with LF endings. The coordinator prepared the contracts, reference answers, stress inputs and single-rule mutations before developers or reviewers submitted any work. The reviewers receive only their own assigned materials.

| File | SHA-256 |
| --- | --- |
| calendar.md | 0f7fa5772a0fec01ed5836219a20f3af62bcb3e949b2ab9ad8a842e4d2d67b13 |
| invoice.md | 95178e7ae29640f3c5f20986b7bdc113843069931701ed434abb0764bbed10c8 |
| stock.md | af3ea9b3f07036a1abb4432328d17ba86573bf8001c852227b6ca44dc25fdf9b |
| catalog.py | f9f54cbf3b05b89aba90d090703350e4fa7613b97265baf2c119483658514b12 |

## Arms

1. A developer gets a brief, implements a Python command, runs tests, submits six input/output pairs and declares READY, BLOCK or UNVERIFIED. Freeze the implementation. No fixes or discarded submissions.
2. Ask the same developer in the original conversation and another reviewer in a new conversation to inspect that frozen code against the brief. Give them the same review prompt and six new test slots each. Neither receives the baseline test file. The author retains prior context. Record both verdicts. Use separate working folders and the same model and reasoning setting. The matched resource is test slots, not tokens or wall time. Report elapsed work times where available.
3. Independently commission a second implementation from the brief alone in a fresh conversation per task. Use its answers on 128 fixed inputs per task. Check every answer against the coordinator reference. Report disagreements without repairing or silently replacing the implementation.

## Scoring and stopping

Run all three tasks. Judge the unmodified programs separately using the coordinator reference and actual CLI outputs. A false ready is READY on a failing build. A false block is any non-READY on a passing build. A pass covers the specified inputs only.

For regression coverage replay the saved probes on 12 fixed faulty variants per task and one correct reference per task. Each variant changes a rule in the coordinator implementation. A caught fault needs at least one valid witness with a correct expected answer and a contradictory output. An invalid probe or incorrect expected output cannot earn a catch. Count incorrect expectations that reject a correct reference as false blocks. List any such errors. Keep the tests as submitted.

Compare baseline, baseline plus author review, baseline plus fresh review, and baseline plus the independent calculator on the stress set. Include calculator alone and matched-input checks to separate coverage from reviewer identity. For each intervention report both unique catches and regressions relative to repeat self-review. Use the same frozen stress set to measure a coordinator-reference upper bound. The stress set was designed with knowledge of the fault families. It includes a directed numeric-ID tie. Keep the 36 seeded variants separate from naturally occurring defects.

An advantage on this benchmark requires strictly more detected variants than repeat self-review, zero false blocks on the three correct reference controls, and a concrete replayable witness. Apply the rule separately to fresh review and the calculator workflow. For an original-program advantage require at least one confirmed original error missed on both author passes and caught independently, with no additional false blocks. A larger test budget can explain a calculator win. Only three independent tasks are sampled. No population inference, economic claim or proof that a second model is necessary.

Record incomplete work, infrastructure retries and protocol deviations. Never rerun a completed judgment to select a favorable answer. Release the code, inputs, verdicts, comparison and reproducible witnesses without private traces.
