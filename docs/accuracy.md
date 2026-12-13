# Accuracy (seeded-error evaluation)

Errors were injected into copies of the sample data (`python -m dpr.eval.run`). The seeded set is small and
self-authored, so it is biased toward the checks implemented; treat it as a regression test, not a benchmark.

Overall: TP=8  FN=4  FP=0  precision=1.00  recall=0.67

| Check family | Detected | Missed | Recall |
|---|---|---|---|
| ARITH | 4 | 0 | 1.00 |
| CONT | 4 | 4 | 0.50 |

## Missed
- length: length: 80 -> 110 at 134+960 (TCS Schedule NH-753B (02-09-2026).pdf)
- length: length: 90 -> 120 at 127+550 (TCS Schedule NH-753B (02-09-2026).pdf)
- length: length: 400 -> 430 at 137+800 (TCS Schedule NH-753B (02-09-2026).pdf)
- length: length: 110 -> 140 at 153+120 (TCS Schedule NH-753B (02-09-2026).pdf)

## Run info
- seeded: 12
- runtime_s: 58.5
- ungrounded_dropped: 0
