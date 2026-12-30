# Burn rate, explained

**SLO** 99.9% over 30 days means an **error budget** of 0.1% of requests (about 43.2 minutes of total outage).

**Burn rate** = observed error ratio / error budget ratio. Burn rate 1 spends exactly the whole budget in 30 days; burn rate 14.4 spends it in 30d / 14.4 = about 50 hours.

Budget consumed if a burn rate lasts for a window:

    consumed = burn_rate x window / 30d

| Burn rate | Long window | Short window | Consumed | Route | Severity |
|-----------|-------------|--------------|----------|-------|----------|
| 14.4 | 1h  | 5m  | 2%  | page   | critical |
| 6    | 6h  | 30m | 5%  | page   | warning  |
| 3    | 1d  | 2h  | 10% | ticket | warning  |
| 1    | 3d  | 6h  | 10% | ticket | info     |

(Values from the Google SRE Workbook, "Alerting on SLOs". `tests/test_burn_math.py` checks the arithmetic.)

## Why two windows

An alert fires only if **both** windows are above `burn_rate x budget`:

- the **long window** proves the burn is significant (it already consumed the percentage above);
- the **short window** (1/12 of the long one) makes the alert **reset quickly** once the problem is fixed. With only the 1h window, the page would keep firing for up to an hour after recovery.

`tests/test_simulation.py::test_02_*` shows this on synthetic traffic: the page fires within 2 minutes and resolves about 5 minutes after the errors stop, while the 1h window is still above the threshold.

## Threshold in the generated rule

For `objective: 99.9` the fast alert is

    slo:sli_error:ratio_rate1h{...} > (14.4 * 0.001) and slo:sli_error:ratio_rate5m{...} > (14.4 * 0.001)

so it fires when more than 1.44% of requests fail in both windows.

## Known limits of this approach

- Low-traffic services: a handful of failed requests can cross the threshold. Consider a minimum-traffic condition or a synthetic probe.
- The ratio is traffic-weighted (sum of errors / sum of requests), not an average of per-minute ratios.
- No `for:` clause is used on purpose: the windows already provide the smoothing.
