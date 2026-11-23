"""Generate the SYNTHETIC sample series in samples/ (deterministic, no randomness).

Layout: 27 days hourly, then the last 3 days every 5 minutes, ending 2026-01-31T00:00Z.
Each scenario is a function (ts -> error rate). These are made-up numbers for tests,
not measurements of any real system.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

END = datetime(2026, 1, 31, tzinfo=timezone.utc)
OUT = Path(__file__).resolve().parent.parent / "samples"


def points():
    t = END - timedelta(days=30) + timedelta(hours=1)
    while t <= END - timedelta(days=3):
        yield t, 3600
        t += timedelta(hours=1)
    t = END - timedelta(days=3) + timedelta(minutes=5)
    while t <= END:
        yield t, 300
        t += timedelta(minutes=5)


def write(name, rate):
    lines = ["ts,good,total"]
    for ts, secs in points():
        total = 10 * secs  # 10 req/s
        bad = round(total * rate(ts))
        lines.append(f"{ts.strftime('%Y-%m-%dT%H:%M:%SZ')},{total - bad},{total}")
    (OUT / f"{name}.csv").write_text("\n".join(lines) + "\n")


H = lambda n: END - timedelta(hours=n)
# healthy: 0.05% errors all month -> 50% of a 99.9% budget
write("healthy", lambda ts: 0.0005)
# slow_burn: 0.06% for 27 days, 0.3% in the last 3 days (burn 3x) -> ticket rules, caution
write("slow_burn", lambda ts: 0.0006 if ts <= END - timedelta(days=3) else 0.003)
# exhausted: 0.2% for 27 days (budget gone) but clean for the last 3 days
write("exhausted", lambda ts: 0.002 if ts <= END - timedelta(days=3) else 0.0)
# outage: healthy month, then 20% errors during the last hour -> fast burn, budget not yet spent
write("outage", lambda ts: 0.0005 if ts <= H(1) else 0.2)
