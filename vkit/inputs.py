"""Read and parse the four CSV input files."""
import csv
import datetime
import math

RISKS = ("high", "medium", "low")
STAGES = ("IQ", "OQ", "PQ")
METHODS = ("scripted", "unscripted")
OUTCOMES = ("pass", "fail")
KINDS = ("requirements", "limits", "tests", "results")

COLUMNS = {
    "requirements": ["req_id", "text", "risk", "stage", "source"],
    "limits": ["param_id", "req_id", "name", "unit", "lower", "upper", "nominal"],
    "tests": ["test_id", "req_ids", "stage", "method", "param_id", "samples_planned", "steps"],
    "results": ["test_id", "run_id", "measured", "samples_tested", "failures", "outcome",
                "executed_by", "executed_on"],
}
# Optional columns. Code that needs them reads them; a missing column is not an error.
OPTIONAL = {"requirements": ["csa_impact", "vendor_evidence"], "limits": ["limit_text"]}


class InputError(Exception):
    """A usage or input-file problem. The CLI exits with code 2."""


def _float(value, where):
    if value == "":
        return None
    try:
        number = float(value)
    except ValueError:
        raise InputError(f"{where}: bad number {value!r}") from None
    if not math.isfinite(number):
        raise InputError(f"{where}: bad number {value!r}")
    return number


def _int(value, where, minimum):
    try:
        number = int(value)
    except ValueError:
        raise InputError(f"{where}: bad integer {value!r}") from None
    if number < minimum:
        raise InputError(f"{where}: value {number} is below {minimum}")
    return number


def _date(value, where):
    try:
        if len(value) != 10:
            raise ValueError
        datetime.date.fromisoformat(value)
    except ValueError:
        raise InputError(f"{where}: bad date {value!r} (use YYYY-MM-DD)") from None
    return value


def read_csv(path, kind):
    """Return the rows of one CSV file as a list of dicts with stripped string values."""
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            header = [name.strip() for name in (reader.fieldnames or [])]
            missing = [name for name in COLUMNS[kind] if name not in header]
            if missing:
                raise InputError(f"{path}: missing column(s): {', '.join(missing)}")
            reader.fieldnames = header
            keep = COLUMNS[kind] + [c for c in OPTIONAL.get(kind, []) if c in header]
            rows = []
            for raw in reader:
                row = {key: (value or "").strip() for key, value in raw.items() if key in keep}
                if not any(row.values()):
                    continue  # skip blank lines
                row["_where"] = f"{path} line {reader.line_num}"
                rows.append(row)
            return rows
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise InputError(f"{path}: cannot read file: {exc}") from None


def parse(kind, rows):
    """Convert numeric, list, and date fields in place and return the rows."""
    for row in rows:
        where = row["_where"]
        if kind == "limits":
            for key in ("lower", "upper", "nominal"):
                row[key] = _float(row[key], f"{where} {key}")
        elif kind == "tests":
            row["req_ids"] = [r.strip() for r in row["req_ids"].split(";") if r.strip()]
            row["samples_planned"] = _int(row["samples_planned"], f"{where} samples_planned", 1)
            row["steps"] = [s.strip() for s in row["steps"].split("|") if s.strip()]
        elif kind == "results":
            row["measured"] = _float(row["measured"], f"{where} measured")
            row["samples_tested"] = _int(row["samples_tested"], f"{where} samples_tested", 0)
            row["failures"] = _int(row["failures"], f"{where} failures", 0)
            row["executed_on"] = _date(row["executed_on"], f"{where} executed_on")
    return rows


def load(paths):
    """Load the files named in paths (a dict kind -> path). Missing kinds become empty lists."""
    data = {kind: [] for kind in KINDS}
    for kind, path in paths.items():
        data[kind] = parse(kind, read_csv(path, kind))
    return data


def first_by(rows, key):
    """Index rows by key. The first row wins when an ID repeats."""
    index = {}
    for row in rows:
        index.setdefault(row[key], row)
    return index
