from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class SLO:
    """Availability-style SLO: `target` is a fraction, e.g. 0.999."""
    target: float
    window_days: int = 30

    def __post_init__(self) -> None:
        if not 0.0 < self.target < 1.0:
            raise ValueError("SLO target must be strictly between 0 and 1 (e.g. 0.999)")
        if self.window_days <= 0:
            raise ValueError("window_days must be positive")

    @property
    def budget_fraction(self) -> float:
        """Fraction of events allowed to be bad (1 - target)."""
        # rounded to avoid float noise (1 - 0.999 = 0.0010000000000000009)
        return round(1.0 - self.target, 12)


@dataclass(frozen=True)
class Sample:
    """Counts of good/total events observed in the interval ending at `ts`."""
    ts: datetime
    good: int
    total: int

    def __post_init__(self) -> None:
        if self.total < 0 or self.good < 0 or self.good > self.total:
            raise ValueError(f"invalid sample at {self.ts}: good={self.good} total={self.total}")

    @property
    def bad(self) -> int:
        return self.total - self.good
