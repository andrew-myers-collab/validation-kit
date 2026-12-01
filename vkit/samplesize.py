"""Success-run sample size (zero failures and c failures)."""
import json
import math

from .inputs import RISKS, InputError

# Example defaults only. These are not regulatory values. Set your own in a risk table file.
DEFAULT_RISK_TABLE = {
    "high": {"confidence": 0.95, "reliability": 0.99},
    "medium": {"confidence": 0.95, "reliability": 0.95},
    "low": {"confidence": 0.90, "reliability": 0.90},
}
MAX_N = 100000


def _check(confidence, reliability, failures=0):
    for name, value in (("confidence", confidence), ("reliability", reliability)):
        if not 0 < value < 1:
            raise ValueError(f"{name} must be in (0,1), got {value}")
    if failures < 0:
        raise ValueError(f"failures must be >= 0, got {failures}")


def zero_failure_n(confidence, reliability):
    """Rule 1: n = ceil(ln(1-C) / ln(R)), quotient rounded to 9 decimals first."""
    _check(confidence, reliability)
    return math.ceil(round(math.log(1 - confidence) / math.log(reliability), 9))


def _prob_at_most(n, c, reliability):
    """Binomial probability of c or fewer failures in n samples."""
    log_q, log_r = math.log(1 - reliability), math.log(reliability)
    return sum(math.exp(math.log(math.comb(n, i)) + i * log_q + (n - i) * log_r) for i in range(c + 1))


def success_run_n(confidence, reliability, failures=0):
    """Rule 2: smallest n >= c+1 with P(X <= c) <= 1 - C. Raise ValueError when n > MAX_N."""
    _check(confidence, reliability, failures)
    n = zero_failure_n(confidence, reliability)
    if failures > 0:
        alpha = 1 - confidence
        low, high = max(n, failures + 1), MAX_N
        if _prob_at_most(high, failures, reliability) > alpha:
            n = MAX_N + 1
        else:
            # P(X <= c) falls as n rises, so a binary search finds the smallest n.
            while low < high:
                mid = (low + high) // 2
                if _prob_at_most(mid, failures, reliability) <= alpha:
                    high = mid
                else:
                    low = mid + 1
            n = low
    if n > MAX_N:
        raise ValueError(f"sample size exceeds {MAX_N}")
    return n


def load_risk_table(path=None):
    """Return the default table, or read and check a JSON risk table file."""
    if path is None:
        return DEFAULT_RISK_TABLE
    try:
        with open(path, encoding="utf-8-sig") as handle:
            table = json.load(handle)
    except (OSError, ValueError) as exc:
        raise InputError(f"{path}: cannot read risk table: {exc}") from None
    if not isinstance(table, dict):
        raise InputError(f"{path}: risk table must be a JSON object")
    for level in RISKS:
        entry = table.get(level)
        try:
            _check(float(entry["confidence"]), float(entry["reliability"]))
        except (TypeError, KeyError, ValueError) as exc:
            raise InputError(f"{path}: bad entry for {level!r}: {exc}") from None
    return table
