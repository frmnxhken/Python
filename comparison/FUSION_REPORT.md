# Offline fusion replay: deterministic + AI news score

> Event-level research only. The EA was not involved, no order was placed, and no model, threshold or preset was changed. NOT PROMOTED.

## Limitation (read first)

The 135-event corpus contains no per-event chart probabilities from the frozen PatternBot model. The **deterministic news score is used as a proxy for the technical side**. This replay therefore answers only: *does adding the AI article score improve the deterministic news score?* It does **not** validate the live Phase E bridge, where `tech_score` comes from frozen-model M30/H1/D1 probabilities.

- Events: 135; scored rows: 126.
- Normal profile: 1.5 technical-proxy : 1 news.
- High-impact profile: 2.0 technical-proxy : 1 news (all 126 scored events are impact 2).
- Hints mapped at combined score > 0.1 = BUY, < -0.1 = SELL.

## Results (24h labels, covered events)

| Signal | n | AUC | Accuracy | Coverage | Mean up | Mean down |
|---|---:|---:|---:|---:|---:|---:|
| Deterministic (proxy) | 126 | 0.4905 | 0.4854 | 0.8175 | 0.0167 | 0.0379 |
| AI article score | 126 | 0.4197 | 0.5159 | 1.0 | -0.2683 | -0.2167 |
| Fused normal 1.5:1 | 126 | 0.4664 | 0.5042 | 0.9444 | -0.0973 | -0.0639 |
| Fused high 2:1 | 126 | 0.4711 | 0.5172 | 0.9206 | -0.0783 | -0.047 |

- Fused normal agreement with deterministic: 0.7937; with AI: 0.5873.
- Fused high agreement with deterministic: 0.8175; with AI: 0.5635.
- Fused bias counts (normal): {'bearish': 67, 'bullish': 52, 'neutral': 7}.
- Fused bias counts (high): {'bearish': 64, 'bullish': 52, 'neutral': 10}.
- Hint counts (normal): {'SELL': 51, 'BUY': 49, 'NONE': 26}.
- Hint counts (high): {'SELL': 50, 'BUY': 52, 'NONE': 24}.

## Verdict

Fusion does **not** clearly beat the deterministic score on AUC (best fused 0.4711 vs baseline 0.4905). The AI article score adds no measurable ranking value in this proxy replay. It stays report-only and is NOT PROMOTED.

No live deployment. Frozen model `52cb3372828cca11` unchanged.
