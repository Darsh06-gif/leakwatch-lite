# Company matching evaluation

Evaluated labeled posts: 40. Missing labels in collected data: 0.

| Class | TP | FP | FN | TN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Overall micro | 16 | 0 | 0 | 104 | 1.000 | 1.000 | 1.000 |
| ZyloPay | 7 | 0 | 0 | 33 | 1.000 | 1.000 | 1.000 |
| Mitra Securities | 6 | 0 | 0 | 34 | 1.000 | 1.000 | 1.000 |
| Indravati Co-operative Bank | 3 | 0 | 0 | 37 | 1.000 | 1.000 | 1.000 |

Overall counts sum one-vs-rest company decisions. TN is therefore counted once per absent company.

## Overall confusion matrix
| Actual / predicted | Positive | Negative |
|---|---:|---:|
| Positive | 16 | 0 |
| Negative | 0 | 104 |

## Detection errors
No detection errors in the evaluated sample.

## Alert type classification
Correct types among correctly matched positive labels: 16/16.

## Limitations
The sample is small and fictional. Unlabeled posts are excluded. Undefined ratios are zero. Duplicate labels inherit the representative prediction.
