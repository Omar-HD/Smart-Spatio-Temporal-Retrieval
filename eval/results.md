## Retrieval quality (15 test queries)

Weights (fixed, tuned on T1–T3 only): alpha=1.0, beta=20.0, gamma=2.0, delta=5.0; time scale 7d, geo scale 500km.
Judged pairs for the test queries: 554; retrieved but unjudged (test and training): 0.
MAP uses the top-20 retrieval depth and all available judged relevant documents per query. P@10 and MAP treat grades 1–2 as relevant; nDCG@10 uses linear gains 0–2.

| Variant | Signals | P@10 | MAP | nDCG@10 |
|---|---|---|---|---|
| A | BM25 only | 0.707 | 0.441 | 0.583 |
| B | BM25 + semantic | 0.800 | 0.545 | 0.660 |
| C | BM25 + recency + localization | 0.787 | 0.526 | 0.726 |
| D | All four signals | 0.887 | 0.614 | 0.779 |

## nDCG@10 per query (for the error analysis)

| Query | A | B | C | D | D - A |
|---|---|---|---|---|---|
| Q1 | 0.104 | 0.357 | 0.155 | 0.305 | +0.201 |
| Q2 | 1.000 | 1.000 | 1.000 | 1.000 | +0.000 |
| Q3 | 0.817 | 0.898 | 0.956 | 1.000 | +0.183 |
| Q4 | 0.871 | 0.869 | 0.929 | 0.889 | +0.018 |
| Q5 | 0.047 | 0.047 | 1.000 | 1.000 | +0.953 |
| Q6 | 0.464 | 0.694 | 0.458 | 0.737 | +0.273 |
| Q7 | 1.000 | 1.000 | 1.000 | 1.000 | +0.000 |
| Q8 | 0.523 | 0.639 | 0.624 | 0.680 | +0.156 |
| Q9 | 0.736 | 0.736 | 0.887 | 0.736 | +0.000 |
| Q10 | 0.572 | 0.784 | 0.719 | 0.848 | +0.276 |
| Q11 | 0.392 | 0.446 | 0.638 | 0.650 | +0.258 |
| Q12 | 0.357 | 0.375 | 0.441 | 0.548 | +0.191 |
| Q13 | 0.754 | 0.775 | 0.891 | 0.891 | +0.137 |
| Q14 | 0.420 | 0.588 | 0.475 | 0.698 | +0.277 |
| Q15 | 0.693 | 0.698 | 0.719 | 0.698 | +0.004 |

## Three weakest queries for D (error-analysis candidates)

- **Q1** ('cocoa harvest', 'February 1987', 'Brazil'): nDCG@10 = 0.305
- **Q12** ('copper production', 'March 1987', 'Chile'): nDCG@10 = 0.548
- **Q11** ('tanker attacks shipping', 'June 1987', 'Persian Gulf'): nDCG@10 = 0.650
