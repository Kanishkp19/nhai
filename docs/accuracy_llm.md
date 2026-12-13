# Accuracy (seeded-error evaluation)

> Recorded 13 Dec 2026 with the LLM stages on. Not re-run on 14 Dec (free quota spent). The deterministic re-run is in `accuracy.md` (FP=0, precision 1.00).

Errors were injected into copies of the sample data (`python -m dpr.eval.run`). The seeded set is small and
self-authored, so it is biased toward the checks implemented; treat it as a regression test, not a benchmark.

Overall: TP=8  FN=4  FP=1  precision=0.89  recall=0.67

| Check family | Detected | Missed | Recall |
|---|---|---|---|
| ARITH | 4 | 0 | 1.00 |
| CONT | 4 | 4 | 0.50 |

## Missed
- length: length: 80 -> 110 at 134+960 (TCS schedule PDF)
- length: length: 90 -> 120 at 127+550 (TCS schedule PDF)
- length: length: 400 -> 430 at 137+800 (TCS schedule PDF)
- length: length: 110 -> 140 at 153+120 (TCS schedule PDF)

## Run info
- seeded: 12
- runtime_s: 164.5
- ungrounded_dropped: 0
