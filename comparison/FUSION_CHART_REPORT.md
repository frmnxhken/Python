# Fusion replay with real frozen-model chart score

> Event-level research only. No EA, order, threshold, preset or model was changed. NOT PROMOTED.

## Method

- Frozen model: `PatternModel.mqh` hash `52cb3372828cca11` (hash enforced by parser).
- Chart score: mean P(up) on last closed M30, H1, D1 bar strictly before the event, mapped to −1..+1 by `tech_score_from_probabilities()`.
- W1 excluded because the tester has too few weekly bars to vote.
- Features are the canonical `research.features` code that passed parity against MQL5.
- Events with both chart and AI scores: 126 (chart errors: 0).
- Profiles: normal 1.5 chart : 1 news; high-impact 2 chart : 1 news; hints at >0.1 / <-0.1.

## Results (24h labels)

| Signal | n | AUC | Accuracy | Coverage | Mean up | Mean down |
|---|---:|---:|---:|---:|---:|---:|
| Deterministic news (baseline) | 126 | 0.4905 | 0.4854 | 0.8175 | 0.0167 | 0.0379 |
| AI article score | 126 | 0.4197 | 0.5159 | 1.0 | -0.2683 | -0.2167 |
| Frozen-model chart score | 126 | 0.5199 | 0.5143 | 0.8333 | -0.0764 | -0.0775 |
| Fused chart+AI normal 1.5:1 | 126 | 0.4492 | 0.52 | 0.9921 | -0.1532 | -0.1332 |
| Fused chart+AI high 2:1 | 126 | 0.4598 | 0.52 | 0.9921 | -0.1404 | -0.1239 |

- Chart vs AI agreement: 0.9841.
- Fused vs chart agreement: normal 0.9921, high 0.9921.
- Chart bias: {'neutral': 21, 'bearish': 105}.
- Fused bias (normal): {'bearish': 125, 'neutral': 1}; (high): {'bearish': 125, 'neutral': 1}.
- Fused hints (normal): {'NONE': 17, 'SELL': 109}; (high): {'NONE': 26, 'SELL': 100}.

## Verdict

Adding the AI article score does **not** clearly improve the real chart score on AUC (best fused 0.4598 vs chart 0.5199). The AI layer remains report-only and is NOT PROMOTED.

For reference, the deterministic news score AUC on the same covered events was 0.4905. No live deployment. Frozen model `52cb3372828cca11` unchanged.
