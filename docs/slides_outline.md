# Slides outline
1 Title. 2 Problem (700+ pages, manual cross-checks). 3 Solution overview. 4 Learned-rules loop + dual extraction. 5 Grounded findings + severity policy.
6 Architecture + free stack. 7 Live results / ground-truth table. 8 Accuracy (seeded errors, precision/recall, limits). 9 Scalability (new DPR, rule reuse, cost).
10 Sustainability (officer feedback loop, on-prem option). 11 Limitations and roadmap. 12 Team. Note: sample data is confidential; show only in the submission.

Real numbers: latest LLM run 2 Critical / 26 Major / 68 Minor / 19 Advisory; generalisation: four invented projects, first-run scores 10/12, 6/9, 7/10, then 8/8 on the untuned fourth (docs/generalisation_test.md); eval precision 0.89, recall 0.67 on 12 seeds (regression test); 25 rules verified by dual-pass agreement; 3.8% of LLM facts dropped for ungrounded quotes.
