# validation-kit

[![ci](https://github.com/andrew-myers-collab/validation-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/validation-kit/actions/workflows/ci.yml)

Equipment and software validation uses many manual files that drift out of step: requirements, limits, protocols, results, and a trace matrix. When one file changes, the others often do not. `validation-kit` (`vkit`) reads plain CSV files and makes IQ/OQ/PQ protocol drafts, a trace matrix, success-run sample sizes, a list of trace gaps with finding IDs, and a hashed evidence pack for review. It uses only the Python 3 standard library.

> This tool does not make a process validated or compliant. It checks file consistency and calculates numbers. A qualified person must review all output.

## Quick start

```
python -m vkit samplesize --confidence 0.95 --reliability 0.95
python -m vkit check --requirements sample_data/requirements.csv --tests sample_data/tests.csv --results sample_data/results.csv --limits sample_data/limits.csv
python demo.py
```

Python 3.12 or later. No install step and no third-party packages.

## Sample output

Real output of `python demo.py`:

```
Sample size (C=0.95, R=0.95, c=0): 59
Requirements: 10  Tests: 12  PASS: 10  FAIL: 1  NOT RUN: 1  NO TEST: 1
Findings: 5 ERROR, 3 WARN
  VK001 ERROR REQ-009  requirement has no test
  VK002 ERROR TC-011  test names unknown req_id: REQ-099
  VK003 ERROR TC-004  latest run R2 failed
  VK004 WARN TC-012  test has no result row
  VK005 WARN REQ-002  high risk requirement has only unscripted tests
  VK007 ERROR TC-003  run R1 measured 153.1 is outside 148 to 152 degC but outcome is pass
  VK008 ERROR TC-010  30 samples tested with 0 failures; REQ-007 (high risk) needs 299
  VK011 WARN TC-006  test stage OQ differs from REQ-005 stage IQ
vkit check exit code: 1 (1 = ERROR findings found)
Evidence pack: demo_out/pack (13 files, MANIFEST.sha256 verified)
```

The demo always exits 0. It prints the `check` exit code that it saw.

## Commands

All commands accept `--help`.

| Command | What it does |
|---|---|
| `samplesize --confidence C --reliability R [--failures c] [--format text\|json]` | Print the success-run sample size n. |
| `samplesize --risk high\|medium\|low [--risk-table FILE] [--failures c]` | Look up C and R in the risk table, then calculate n. |
| `protocol --requirements F --limits F --tests F --stage IQ\|OQ\|PQ\|ALL --out DIR [--date YYYY-MM-DD]` | Write `DIR/protocol-<STAGE>.md`. Without `--date` the header shows `UNDATED`. |
| `trace --requirements F --tests F --results F --limits F [--out FILE.csv\|FILE.md] [--format text\|json]` | Print or write the trace matrix and the findings. |
| `check` (same inputs as `trace`) | Print only the findings. |
| `pack --requirements F --limits F --tests F --results F --out DIR [--date YYYY-MM-DD]` | Build the evidence pack. |
| `verify-pack DIR` | Check every hash in `DIR/MANIFEST.sha256`. |
| `sample-data --out DIR` | Write the synthetic data set. |

`trace`, `check`, and `pack` also accept `--risk-table FILE` for check VK008.

Exit codes: `0` = no ERROR findings; `1` = one or more ERROR findings (or `verify-pack` found a changed or missing file); `2` = usage or input-file error (missing column, bad number, unreadable file). WARN findings never change the exit code. JSON output uses sorted keys and a two-space indent.

## Sample size math

C = confidence, R = reliability, both in (0,1).

Zero failures (success run):

```
n = ceil( ln(1 - C) / ln(R) )
```

The tool rounds the quotient to 9 decimals before `ceil`, so float noise does not add 1 to an exact integer.

c allowed failures (binomial): n is the smallest integer >= c+1 with

```
sum_{i=0..c} comb(n, i) * (1 - R)^i * R^(n - i) <= 1 - C
```

For c = 0 this gives the same n as the first formula. The tool stops with exit 2 if n > 100000.

| C | R | c | n |
|---|---|---|---|
| 0.95 | 0.95 | 0 | 59 |
| 0.95 | 0.99 | 0 | 299 |
| 0.90 | 0.90 | 0 | 22 |
| 0.90 | 0.95 | 0 | 45 |
| 0.95 | 0.95 | 1 | 93 |
| 0.95 | 0.95 | 2 | 124 |

Each allowed failure increases n. At C = 0.95 and R = 0.95, one failure moves n from 59 to 93, and two failures move it to 124. Check VK008 uses the total failures of a PQ test as c, so a failure during a run raises the sample count that the test needs.

Risk table (example defaults, not regulatory values; you must set your own):

| Risk | Confidence | Reliability | n (c=0) |
|---|---|---|---|
| high | 0.95 | 0.99 | 299 |
| medium | 0.95 | 0.95 | 59 |
| low | 0.90 | 0.90 | 22 |

To use your own values, give a JSON file with all three levels:

```json
{"high": {"confidence": 0.95, "reliability": 0.99},
 "medium": {"confidence": 0.95, "reliability": 0.95},
 "low": {"confidence": 0.90, "reliability": 0.90}}
```

## Input files

All files are UTF-8 CSV with a header row. Blank lines are skipped. Unknown columns are ignored.

`requirements.csv` (`risk`: high, medium, low; `stage`: IQ, OQ, PQ):

```
req_id,text,risk,stage,source
REQ-001,Seal temperature holds within limits,high,OQ,URS-DEMO-1 s3.2
```

`limits.csv` (`lower`, `upper`, `nominal` may be blank):

```
param_id,req_id,name,unit,lower,upper,nominal
P-01,REQ-001,Seal temperature,degC,148.0,152.0,150.0
```

`tests.csv` (`req_ids` is a semicolon list; `method`: scripted, unscripted; `steps` are pipe-separated):

```
test_id,req_ids,stage,method,param_id,samples_planned,steps
TC-001,REQ-001,OQ,scripted,P-01,3,Set 150 degC|Hold 10 min|Record peak
```

`results.csv` (`outcome`: pass, fail; `executed_by` is a role label only):

```
test_id,run_id,measured,samples_tested,failures,outcome,executed_by,executed_on
TC-001,R1,151.2,3,0,pass,Tester A,2026-01-15
```

## Checks

Each check fires once per subject. Findings sort by ID, then subject.

| ID | Severity | Fires when |
|---|---|---|
| VK001 | ERROR | A requirement has no test. |
| VK002 | ERROR | A test names a `req_id` that does not exist. |
| VK003 | ERROR | The latest run of a test has outcome `fail`. |
| VK004 | WARN | A test has no result row. |
| VK005 | WARN | A `high` risk requirement has only `unscripted` tests. |
| VK006 | ERROR | A limit has `lower > upper`. |
| VK007 | ERROR | A `measured` value is outside its parameter limits (inclusive), but the outcome is `pass`. |
| VK008 | ERROR | A PQ test has total `samples_tested` below the binomial n for the requirement risk, with total `failures` as c. |
| VK009 | ERROR | A duplicate ID: `req_id`, `param_id`, `test_id`, or `test_id`+`run_id`. |
| VK010 | ERROR | An unknown `risk`, `stage`, `method`, or `outcome` value. |
| VK011 | WARN | A test stage differs from the stage of a linked requirement. |

The latest run is the run with the latest `executed_on`, then the highest `run_id` (R10 sorts after R9).

Trace matrix columns: `req_id, risk, stage, test_id, method, param_id, limit, runs, samples_tested, failures, last_outcome, status`. There is one row per (requirement, test) pair, plus one row for each requirement with no test. `status` is `PASS`, `FAIL`, `NOT RUN`, or `NO TEST`.

## Evidence pack layout

```
pack/
  inputs/            copies of requirements.csv, limits.csv, tests.csv, results.csv
  protocols/         protocol-IQ.md, protocol-OQ.md, protocol-PQ.md
  trace-matrix.csv
  trace-matrix.md
  findings.json
  sample-sizes.json  n per risk level (c = 0)
  SUMMARY.md         counts by status and severity
  MANIFEST.sha256    "<sha256>  <relative path>" per file, sorted, POSIX separators
```

`vkit pack` replaces an old pack in the same folder. It refuses to write into a folder that is not empty and has no `MANIFEST.sha256`. `vkit verify-pack DIR` lists changed, missing, and unlisted files and exits 1 if it finds any.

Each protocol draft has a header block (`DOC-ID-TBD`, revision `A`, date or `UNDATED`, stage), Purpose, Scope, Responsibilities (role names only), an Acceptance Criteria table, one Test Procedure table per test with blank Actual, Pass/Fail, and Initials/Date columns, a blank Deviations section, and an Approval block with blank lines. The tool does not capture signatures.

## Design notes

- Deterministic output. The same inputs and `--date` give a byte-identical pack. The tool writes no timestamps, uses `\n` line ends on all platforms, and sorts rows, findings, and JSON keys.
- Standard library only: `csv`, `json`, `math.comb`, `hashlib`, `argparse`. No numpy, scipy, pandas, or Jinja.
- The binomial search uses logs of `math.comb` terms, so large n does not overflow. P(X <= c) falls as n rises, so a binary search finds the smallest n.
- The sample data is fixed text in `vkit/sample.py`, so there is no randomness at run time. `python scripts/make_sample_data.py` writes it again to `sample_data/`.
- When an ID repeats, the first row wins for lookups, and VK009 reports the duplicate.

## Limits

- Inputs are CSV only. Output is Markdown, CSV, and JSON. There is no docx or PDF output.
- No electronic signatures, approval workflow, user accounts, database, GUI, or network calls.
- No process capability, tolerance intervals, or risk analysis. Risk level is an input.
- Sample size covers success-run (attribute) plans only.
- A limit with no bounds shows `see requirement text`. The tool does not read requirement text.

## References

Context only. This tool does not quote these documents.

- FDA 21 CFR Part 820, Quality Management System Regulation (final rule 89 FR 7496, 2 Feb 2024; effective 2 Feb 2026).
- ISO 13485:2016 (confirmed after the 2025 systematic review), clauses 4.1.6, 7.5.6, 7.5.8.
- FDA guidance "Computer Software Assurance for Production and Quality Management System Software" (final, 3 Feb 2026): process risk and scripted vs unscripted testing (VK005).
- FDA "General Principles of Software Validation" (final, 11 Jan 2002; section 6 superseded by the CSA guidance): trace from requirement to test.
- GHTF/SG3/N99-10:2004 "Quality Management Systems - Process Validation Guidance", Edition 2: IQ/OQ/PQ stage names.
- ISO 14971:2019 (confirmed 2025): risk levels as an input.

## Tests

```
python -m unittest discover -s tests -v
```

## All data is synthetic

All data in this repository is synthetic. "Demo Heat Sealer HS-DEMO", the requirement IDs, part IDs, and tester labels are fictional.

## License

MIT. See `LICENSE`.
