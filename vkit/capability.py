"""Import control limits and capability results (schema vkit-capability/1) and run checks VK012 to VK018."""
import json
import math

from .inputs import InputError, first_by
from .trace import num

SCHEMA = "vkit-capability/1"
CPK_MIN_DEFAULT = 1.33
REQUIRED = ("param_id", "n", "mean", "sigma_within", "cpk")
OPTIONAL_NUMBERS = ("lsl", "usl", "cp", "pp", "ppk")


def _bad(where, message):
    raise InputError(f"capability: {where}: {message}")


def _number(value, where):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        _bad(where, f"expected a finite number, got {value!r}")
    return value


def load_capability(path):
    """Read and check one capability file. Return the list of characteristic dicts."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            doc = json.load(handle, parse_constant=lambda name: _bad(path, f"bad constant {name}"))
    except OSError as exc:
        raise InputError(f"capability: {path}: cannot read file: {exc}") from None
    except ValueError as exc:
        raise InputError(f"capability: {path}: bad JSON: {exc}") from None
    if not isinstance(doc, dict):
        _bad(path, "top level must be an object")
    if doc.get("schema") != SCHEMA:
        _bad("schema", f"expected {SCHEMA!r}, got {doc.get('schema')!r}")
    items = doc.get("characteristics")
    if not isinstance(items, list):
        _bad("characteristics", "missing or not a list")
    for index, item in enumerate(items):
        where = f"characteristics[{index}]"
        if not isinstance(item, dict):
            _bad(where, "must be an object")
        for key in REQUIRED:
            if item.get(key) is None:
                _bad(where, f"missing key {key!r}")
        if not isinstance(item["param_id"], str) or not item["param_id"].strip():
            _bad(f"{where}.param_id", "must be a non-empty string")
        n = item["n"]
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            _bad(f"{where}.n", f"expected an integer >= 1, got {n!r}")
        for key in ("mean", "sigma_within", "cpk") + OPTIONAL_NUMBERS:
            if key in item and item[key] is not None:
                _number(item[key], f"{where}.{key}")
        if item["sigma_within"] <= 0:
            _bad(f"{where}.sigma_within", "must be greater than 0")
        control = item.get("control_limits")
        if control is not None:
            if not isinstance(control, dict):
                _bad(f"{where}.control_limits", "must be an object")
            for key in ("lcl", "center", "ucl"):
                if key in control and control[key] is not None:
                    _number(control[key], f"{where}.control_limits.{key}")
        fired = item.get("rules_fired", [])
        if not isinstance(fired, list):
            _bad(f"{where}.rules_fired", "must be a list")
    return items


def _expected_cpk(item, limit):
    """Cpk from mean and sigma. File lsl/usl win; limits.csv bounds fill the gaps."""
    lsl = item.get("lsl") if item.get("lsl") is not None else (limit or {}).get("lower")
    usl = item.get("usl") if item.get("usl") is not None else (limit or {}).get("upper")
    sides = [b for b in (usl - item["mean"] if usl is not None else None,
                         item["mean"] - lsl if lsl is not None else None) if b is not None]
    return min(sides) / (3 * item["sigma_within"]) if sides else None


def find_capability(items, data, cpk_min=CPK_MIN_DEFAULT):
    """Return findings VK012 to VK018. Each check fires once per param_id."""
    limits = first_by(data["limits"], "param_id")
    found = {}

    def add(code, severity, subject, message):
        found.setdefault((code, subject), {"id": code, "severity": severity, "subject": subject,
                                           "message": message})

    for item in items:
        pid = item["param_id"]
        limit = limits.get(pid)
        if limit is None:
            add("VK012", "ERROR", pid, "capability file names a param_id that is not in limits.csv")
        if item["cpk"] < cpk_min:
            add("VK013", "WARN", pid, f"cpk {num(item['cpk'])} is below the minimum {num(cpk_min)}")
        control = item.get("control_limits") or {}
        if limit:
            lower, upper = limit["lower"], limit["upper"]
            lcl, ucl = control.get("lcl"), control.get("ucl")
            if (lcl is not None and lower is not None and lcl < lower) or (
                    ucl is not None and upper is not None and ucl > upper):
                add("VK014", "WARN", pid, "control limits lie outside the spec limits")
            for key, spec in (("lsl", lower), ("usl", upper)):
                if key in item and item[key] is not None and (
                        spec is None or not math.isclose(item[key], spec, rel_tol=0, abs_tol=1e-9)):
                    add("VK016", "ERROR", pid, f"{key} {num(item[key])} in the capability file differs from "
                        f"limits.csv {'lower' if key == 'lsl' else 'upper'} "
                        f"{'(blank)' if spec is None else num(spec)}")
        if item["n"] < 30:
            add("VK015", "WARN", pid, f"n = {item['n']} is below 30")
        if item.get("rules_fired"):
            add("VK017", "WARN", pid, "control chart rules fired: " + ", ".join(str(r) for r in item["rules_fired"]))
        expected = _expected_cpk(item, limit)
        if expected is not None and abs(item["cpk"] - expected) > 0.01:
            add("VK018", "WARN", pid, f"reported cpk {num(item['cpk'])} differs from calculated {expected:.3f}")
    return sorted(found.values(), key=lambda f: (f["id"], f["subject"]))


def merge(findings, extra):
    return sorted(findings + extra, key=lambda f: (f["id"], f["subject"]))


def lines(items):
    """One text line per characteristic."""
    rows = [["param_id", "n", "mean", "sigma_within", "cpk"]]
    rows += [[i["param_id"], str(i["n"]), num(i["mean"]), num(i["sigma_within"]), num(i["cpk"])] for i in items]
    widths = [max(len(r[c]) for r in rows) for c in range(5)]
    return ["  ".join(cell.ljust(w) for cell, w in zip(r, widths)).rstrip() for r in rows]
