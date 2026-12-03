"""Trace matrix, limit text, and the VK checks."""
import csv
import io
import re

from .inputs import METHODS, OUTCOMES, RISKS, STAGES, first_by
from .samplesize import DEFAULT_RISK_TABLE, success_run_n

MATRIX_COLUMNS = ["req_id", "risk", "stage", "test_id", "method", "param_id", "limit", "runs",
                  "samples_tested", "failures", "last_outcome", "status"]
STATUSES = ["PASS", "FAIL", "NOT RUN", "NO TEST"]


def num(value):
    return f"{value:.15g}"


def limit_text(limit):
    """Rule 5: show the bounds of a limit as text."""
    if limit is None:
        return "see requirement text"
    if limit["lower"] is None and limit["upper"] is None:
        return limit.get("limit_text") or "see requirement text"
    unit = f" {limit['unit']}" if limit["unit"] else ""
    if limit["lower"] is not None and limit["upper"] is not None:
        return f"{num(limit['lower'])} to {num(limit['upper'])}{unit}"
    if limit["lower"] is not None:
        return f">= {num(limit['lower'])}{unit}"
    return f"<= {num(limit['upper'])}{unit}"


def _natural(text):
    # "R10" sorts after "R9".
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


def runs_by_test(data):
    """Group result rows by test_id. The first row wins for a repeated test_id+run_id."""
    unique = {}
    for row in data["results"]:
        unique.setdefault((row["test_id"], row["run_id"]), row)
    grouped = {}
    for row in unique.values():
        grouped.setdefault(row["test_id"], []).append(row)
    return grouped


def latest_run(runs):
    """The run with the latest executed_on, then the highest run_id."""
    return max(runs, key=lambda row: (row["executed_on"], _natural(row["run_id"])))


def build_matrix(data):
    """Rule 6: one row per (req_id, test_id) pair plus one row per requirement with no test."""
    reqs = first_by(data["requirements"], "req_id")
    limits = first_by(data["limits"], "param_id")
    tests = first_by(data["tests"], "test_id")
    runs = runs_by_test(data)
    rows = []
    for req_id in sorted(reqs):
        base = {"req_id": req_id, "risk": reqs[req_id]["risk"], "stage": reqs[req_id]["stage"]}
        linked = sorted(t for t in tests if req_id in tests[t]["req_ids"])
        if not linked:
            rows.append({**base, "test_id": "", "method": "", "param_id": "", "limit": "", "runs": 0,
                         "samples_tested": 0, "failures": 0, "last_outcome": "", "status": "NO TEST"})
        for test_id in linked:
            test, test_runs = tests[test_id], runs.get(test_id, [])
            last = latest_run(test_runs)["outcome"] if test_runs else ""
            status = "NOT RUN" if not test_runs else ("PASS" if last == "pass" else "FAIL")
            rows.append({**base, "test_id": test_id, "method": test["method"], "param_id": test["param_id"],
                         "limit": limit_text(limits.get(test["param_id"])), "runs": len(test_runs),
                         "samples_tested": sum(r["samples_tested"] for r in test_runs),
                         "failures": sum(r["failures"] for r in test_runs),
                         "last_outcome": last, "status": status})
    return rows


def status_counts(rows):
    return {status: sum(1 for row in rows if row["status"] == status) for status in STATUSES}


def find(data, risk_table=None):
    """Run checks VK001 to VK011. Each check fires once per subject. Sort by id, then subject."""
    risk_table = risk_table or DEFAULT_RISK_TABLE
    found = {}

    def add(code, severity, subject, message):
        found.setdefault((code, subject), {"id": code, "severity": severity, "subject": subject,
                                           "message": message})

    # VK009 duplicate IDs and VK010 unknown enum values.
    id_keys = {"requirements": ("req_id",), "limits": ("param_id",), "tests": ("test_id",),
               "results": ("test_id", "run_id")}
    enums = {"requirements": {"risk": RISKS, "stage": STAGES}, "tests": {"stage": STAGES, "method": METHODS},
             "results": {"outcome": OUTCOMES}}
    for kind, keys in id_keys.items():
        seen = set()
        for row in data[kind]:
            subject = "/".join(row[k] for k in keys)
            if subject in seen:
                add("VK009", "ERROR", subject, f"duplicate ID in {kind} file")
            seen.add(subject)
            bad = [f"{field}={row[field]!r}" for field, allowed in enums.get(kind, {}).items()
                   if row[field] not in allowed]
            if bad:
                add("VK010", "ERROR", subject, f"unknown value: {', '.join(bad)}")

    reqs = first_by(data["requirements"], "req_id")
    limits = first_by(data["limits"], "param_id")
    tests = first_by(data["tests"], "test_id")
    runs = runs_by_test(data)

    for param_id, limit in limits.items():
        if limit["lower"] is not None and limit["upper"] is not None and limit["lower"] > limit["upper"]:
            add("VK006", "ERROR", param_id, f"limit lower {num(limit['lower'])} > upper {num(limit['upper'])}")

    for req_id, req in reqs.items():
        linked = [t for t in tests.values() if req_id in t["req_ids"]]
        if not linked:
            add("VK001", "ERROR", req_id, "requirement has no test")
        elif req["risk"] == "high" and all(t["method"] == "unscripted" for t in linked):
            add("VK005", "WARN", req_id, "high risk requirement has only unscripted tests")

    for test_id, test in tests.items():
        missing = [r for r in test["req_ids"] if r not in reqs]
        if missing or not test["req_ids"]:
            add("VK002", "ERROR", test_id, f"test names unknown req_id: {', '.join(missing) or '(none)'}")
        for req_id in test["req_ids"]:
            req = reqs.get(req_id)
            if req and req["stage"] in STAGES and test["stage"] in STAGES and req["stage"] != test["stage"]:
                add("VK011", "WARN", test_id, f"test stage {test['stage']} differs from {req_id} stage {req['stage']}")
        test_runs = runs.get(test_id, [])
        if not test_runs:
            add("VK004", "WARN", test_id, "test has no result row")
            continue
        last = latest_run(test_runs)
        if last["outcome"] == "fail":
            add("VK003", "ERROR", test_id, f"latest run {last['run_id']} failed")
        limit = limits.get(test["param_id"])
        if limit:
            for run in test_runs:
                value = run["measured"]
                outside = value is not None and (
                    (limit["lower"] is not None and value < limit["lower"])
                    or (limit["upper"] is not None and value > limit["upper"]))
                if outside and run["outcome"] == "pass":
                    add("VK007", "ERROR", test_id, f"run {run['run_id']} measured {num(value)} is outside "
                        f"{limit_text(limit)} but outcome is pass")
        if test["stage"] == "PQ":
            tested = sum(r["samples_tested"] for r in test_runs)
            failed = sum(r["failures"] for r in test_runs)
            for req_id in test["req_ids"]:
                level = risk_table.get(reqs[req_id]["risk"]) if req_id in reqs else None
                if not level:
                    continue
                try:
                    needed = success_run_n(float(level["confidence"]), float(level["reliability"]), failed)
                except ValueError:
                    needed = None
                if needed is None or tested < needed:
                    add("VK008", "ERROR", test_id, f"{tested} samples tested with {failed} failures; "
                        f"{req_id} ({reqs[req_id]['risk']} risk) needs {needed or 'more than 100000'}")

    return sorted(found.values(), key=lambda f: (f["id"], f["subject"]))


def has_error(findings):
    return any(f["severity"] == "ERROR" for f in findings)


def finding_line(finding):
    return f"{finding['id']} {finding['severity']} {finding['subject']}  {finding['message']}"


def matrix_csv(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=MATRIX_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _cell(value):
    return str(value).replace("|", "\\|")


def matrix_md(rows):
    lines = ["| " + " | ".join(MATRIX_COLUMNS) + " |", "|" + "---|" * len(MATRIX_COLUMNS)]
    lines += ["| " + " | ".join(_cell(row[c]) for c in MATRIX_COLUMNS) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def matrix_text(rows):
    table = [MATRIX_COLUMNS] + [[str(row[c]) for c in MATRIX_COLUMNS] for row in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(MATRIX_COLUMNS))]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(line, widths)).rstrip() for line in table)
