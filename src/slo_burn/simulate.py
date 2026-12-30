"""Offline simulation of the generated burn rate alerts.

The simulator reads the alert `expr` strings from the generated rules and evaluates them
against synthetic per-minute (errors, total) series, so it exercises what was actually
emitted instead of a parallel copy of the logic.

Simplifications (not Prometheus semantics): one sample per minute; a window shorter than
the elapsed time uses the samples available so far; no `for:` and no staleness handling.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Sequence

from .generator import window_minutes

_EXPR_RE = re.compile(
    r"^slo:sli_error:ratio_rate(?P<lw>\d+[mhd])\{[^}]*\} > \((?P<lf>[\d.e+-]+) \* (?P<lb>[\d.e+-]+)\)"
    r" and slo:sli_error:ratio_rate(?P<sw>\d+[mhd])\{[^}]*\} > \((?P<sf>[\d.e+-]+) \* (?P<sb>[\d.e+-]+)\)$"
)


@dataclass(frozen=True)
class ParsedAlert:
    tier: str
    severity: str
    route: str
    long_window: str
    short_window: str
    threshold: float  # error ratio above which each window must be


def parse_alerts(rule_groups: Sequence[dict], slo_name: str) -> List[ParsedAlert]:
    out = []
    for g in rule_groups:
        for r in g["rules"]:
            if "alert" not in r or r["labels"].get("slo_name") != slo_name:
                continue
            m = _EXPR_RE.match(r["expr"])
            if not m:
                raise ValueError(f"unrecognised alert expr: {r['expr']}")
            thr_l = float(m["lf"]) * float(m["lb"])
            thr_s = float(m["sf"]) * float(m["sb"])
            if thr_l != thr_s:
                raise ValueError("long and short thresholds differ")
            out.append(ParsedAlert(r["labels"]["burn_tier"], r["labels"]["severity"], r["labels"]["route"],
                                   m["lw"], m["sw"], thr_l))
    return out


def window_ratio(errors: Sequence[float], totals: Sequence[float], window: str) -> List[float]:
    """Error ratio per minute over a trailing window (NaN-like None -> 0.0 when no traffic)."""
    w = window_minutes(window)
    pe, pt = [0.0], [0.0]
    for e, t in zip(errors, totals):
        pe.append(pe[-1] + e)
        pt.append(pt[-1] + t)
    out = []
    for i in range(1, len(pe)):
        lo = max(0, i - w)
        tot = pt[i] - pt[lo]
        out.append((pe[i] - pe[lo]) / tot if tot > 0 else 0.0)
    return out


def evaluate(alerts: Sequence[ParsedAlert], errors: Sequence[float], totals: Sequence[float]) -> Dict[str, List[bool]]:
    """Per-minute firing state for each tier."""
    result = {}
    for a in alerts:
        long_r = window_ratio(errors, totals, a.long_window)
        short_r = window_ratio(errors, totals, a.short_window)
        result[a.tier] = [l > a.threshold and s > a.threshold for l, s in zip(long_r, short_r)]
    return result


def first_true(states: Sequence[bool], start: int = 0):
    for i in range(start, len(states)):
        if states[i]:
            return i
    return None


def constant(minutes: int, rate: float, rps_total: float = 100.0) -> "tuple[List[float], List[float]]":
    """Series with a constant error ratio `rate` and `rps_total` requests per second."""
    per_min = rps_total * 60
    return [per_min * rate] * minutes, [per_min] * minutes


def concat(*parts):
    errors, totals = [], []
    for e, t in parts:
        errors += e
        totals += t
    return errors, totals
