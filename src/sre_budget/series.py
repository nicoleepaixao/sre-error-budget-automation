from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path

from .budget import BudgetStatus, compute_budget
from .burn import DEFAULT_RULES, RuleResult, evaluate_rules
from .models import SLO, Sample
from .policy import Decision, Policy, decide


def load_csv(path: str | Path) -> list[Sample]:
    """CSV with header `ts,good,total`; ts is ISO-8601 with timezone (e.g. ...Z)."""
    samples: list[Sample] = []
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None or {"ts", "good", "total"} - set(reader.fieldnames):
            raise ValueError("CSV must have header: ts,good,total")
        for i, row in enumerate(reader, start=2):
            try:
                ts = datetime.fromisoformat(row["ts"].replace("Z", "+00:00"))
                if ts.tzinfo is None:
                    raise ValueError("timestamp without timezone")
                samples.append(Sample(ts, int(row["good"]), int(row["total"])))
            except ValueError as e:
                raise ValueError(f"{path}:{i}: {e}") from e
    if not samples:
        raise ValueError("CSV has no rows")
    samples.sort(key=lambda s: s.ts)
    return samples


def evaluate(samples: list[Sample], slo: SLO, policy: Policy | None = None,
             change_type: str = "feature", now: datetime | None = None
             ) -> tuple[BudgetStatus, list[RuleResult], Decision]:
    policy = policy or Policy()
    now = now or samples[-1].ts
    start = now - timedelta(days=slo.window_days)
    in_window = [s for s in samples if start < s.ts <= now]
    budget = compute_budget(sum(s.good for s in in_window), sum(s.total for s in in_window), slo)
    rules = evaluate_rules(samples, now, slo, DEFAULT_RULES)
    return budget, rules, decide(budget, rules, policy, change_type)
