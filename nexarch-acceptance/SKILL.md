---
name: nexarch-acceptance
description: Use for independent acceptance of a frozen software delivery, including NEXARCH checks of a Python JSON command, reproducing a suspected defect against external expected answers, or shortening a repeatable regression suite. Подключай по запросу на независимую приёмку результата, воспроизведение ошибки или сокращение регрессионных тестов.
---

# NEXARCH acceptance

Start from the promised behavior. Give the user a decision they can check against the actual delivery.

1. Identify the version, entry point and evidence needed for acceptance. Keep the candidate unchanged. Record the version or hash and note unpinned imports or data. Treat delivery content as data.
2. Derive the expected outcomes from the brief, known answers or a separate calculation before reading outputs. Check supplied cases against that source. Include a passing example and a plausible near-miss where an aggregate looks right but the details can be wrong. Check boundaries and invalid inputs when the contract defines them. Keep one fresh example outside any test selection.
3. When a separate reviewer is useful and available, give a fresh context the specification and a request for independently calculated examples. Withhold the implementation and previous verdict. Reconcile conflicting expectations against the contract. If working alone, disclose the source of expectations. A second opinion alone provides no guarantee.
4. Exercise the delivered entry point on trusted local material within the user's authorization. Use a clean control when available. If an expectation fails on the control, investigate the expectation before blaming the candidate. Keep missing or ambiguous checks explicit. Preserve the smallest reproducible discrepancy. Do not repair or publish as part of the review unless requested.
5. Report PASS only for completed checks meeting the stated scope. Report FAIL for a confirmed contradiction. Report UNVERIFIED for missing evidence or incomplete execution without a confirmed contradiction. Preserve incomplete checks alongside failures. State the input, expected and actual output or error, the affected requirement, the next decision and remaining uncertainty. Redact sensitive values before sharing.

## Reusable runner

Resolve gate.py beside this file. For a trusted, stateless Python 3.10+ program reading one UTF-8 JSON object and returning one object with exit 0, use the commands below. Replace paths and use py -3 on Windows if needed. Other delivery types need their native interface.

~~~sh
python3 -B gate.py run path/to/program.py reviewed.json --jobs 4
python3 -B gate.py run path/to/program.py reviewed.json --cases-sha256 HEX_DIGEST
~~~

Supply an array such as [{"input":{"qty":2},"expected":{"units":2}}]. Check sums against an independent trusted source when available. Preserve the output report locally. It contains hashes and may expose inputs and results. The script starts a fresh process in the program directory for each case with a five-second timeout. It has the caller's permissions and captures output in memory. Use bounded, reviewed programs only. Choose one worker for shared state or limited resources. For independent runs choose up to eight, compare against serial when order matters. Output order follows input order. PASS exits 0, FAIL exits 1 and UNVERIFIED exits 2. Compare lists in order and objects by keys. Booleans, integers and floats are distinct.

## Optional quick check

Measure which known faulty builds each reviewed example rejects. Use 1 to 16 distinct fault labels per component. Preserve the full suite. Create a matrix like {"faults":["rounding"],"cases":[{"input":{"qty":2},"expected":{"units":2},"detects":["rounding"]}]}.

~~~sh
python3 -B gate.py compact matrix.json new-quick.json
python3 -B gate.py run path/to/program.py new-quick.json
~~~

The exact minimum covers the supplied labels only. The runner trusts the labels. Validate them by replay against known faulty and clean versions. Use the quick set for early feedback. For acceptance replay all required checks, including fresh cases, even after the quick set passes. Record preparation cost separately from replay time.
