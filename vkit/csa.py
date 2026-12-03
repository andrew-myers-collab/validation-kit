"""Risk-based Computer Software Assurance (CSA) test plan. The plan is a draft for a qualified person."""
import csv
import io

from .inputs import InputError, first_by
from .trace import _natural

COLUMNS = ["req_id", "risk", "csa_impact", "approach", "record_level", "tests", "scripted_tests", "gap"]
RECORD_LEVEL = {
    "scripted": "steps, expected result, actual result, pass or fail, tester, date",
    "limited-scripted": "objective evidence and a pass or fail statement",
    "unscripted": "what was tested, issues found, conclusion, tester, date",
    "vendor-record": "assessment of the vendor record, reference, conclusion",
}
BLOCKING = ("NO_TEST", "UNDER_TESTED")


def _choice(row, key, allowed):
    value = row.get(key, "")
    if value not in allowed:
        raise InputError(f"{row['_where']} {key}: bad value {value!r} (use {' or '.join(a for a in allowed if a)})")
    return value


def approach_for(risk, impact, vendor_evidence):
    """Rule 2. A high risk requirement with not-high impact (JUSTIFY) gets limited-scripted."""
    if impact == "high":
        return "scripted"
    if vendor_evidence == "yes":
        return "vendor-record"
    return "unscripted" if risk == "low" else "limited-scripted"


def plan(data):
    """Return one row per requirement, sorted by req_id in natural order."""
    tests = list(first_by(data["tests"], "test_id").values())
    rows = []
    for req_id, req in first_by(data["requirements"], "req_id").items():
        risk = _choice(req, "risk", ("high", "medium", "low"))
        csa = _choice(req, "csa_impact", ("", "high", "not-high"))
        vendor = _choice(req, "vendor_evidence", ("", "yes", "no"))
        impact = csa or ("high" if risk == "high" else "not-high")
        approach = approach_for(risk, impact, vendor)
        linked = sorted((t for t in tests if req_id in t["req_ids"]), key=lambda t: _natural(t["test_id"]))
        scripted = [t["test_id"] for t in linked if t["method"] == "scripted"]
        gaps = set()
        if not linked:
            gaps.add("NO_TEST")
        if approach == "scripted" and not scripted:
            gaps.add("UNDER_TESTED")
        if risk == "high" and impact == "not-high":
            gaps.add("JUSTIFY")
        rows.append({"req_id": req_id, "risk": risk, "csa_impact": impact, "approach": approach,
                     "record_level": RECORD_LEVEL[approach], "tests": ";".join(t["test_id"] for t in linked),
                     "scripted_tests": ";".join(scripted), "gap": ";".join(sorted(gaps)) or "OK"})
    return sorted(rows, key=lambda r: _natural(r["req_id"]))


def has_gap(rows):
    return any(g in BLOCKING for row in rows for g in row["gap"].split(";"))


def plan_csv(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def plan_md(rows):
    cell = lambda v: str(v).replace("|", "\|")
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    lines += ["| " + " | ".join(cell(r[c]) for c in COLUMNS) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def plan_text(rows):
    table = [COLUMNS] + [[str(r[c]) for c in COLUMNS] for r in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(COLUMNS))]
    return "\n".join("  ".join(cell.ljust(w) for cell, w in zip(line, widths)).rstrip() for line in table)
