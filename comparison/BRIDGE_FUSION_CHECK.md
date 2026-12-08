# Offline AIMode=0 log-only bridge round-trip

> OFFLINE CHECK ONLY. PhaseEBridge EA was not attached and no real `PhaseEBridge.csv` was created. Live log-only confirmation still requires the EA on a demo chart. No order was sent; AI/news remains NOT PROMOTED.

- Snapshot: `Temp\opencode\bridge_check\snapshot_1.json` (schema `phase_e_snapshot_v1`, sequence 1, bar_epoch 1786631400).
- Frozen model hash: `52cb3372828cca11` (hash-enforced).
- Frozen-model P(up): M30 `0.478188`, H1 `0.470839`, D1 `0.447619` → `tech_score=-0.068903`.
- News event: `Initial Jobless Claims` (impact 2), cached AI score `-0.2`.
- Decision service ran with `--fusion`; output is `phase_e_decision_v2`.

## Decision JSON

```json
{
  "schema": "phase_e_decision_v2",
  "in_response_to": 1,
  "bar_epoch": 1786631400,
  "direction": "SELL",
  "action_hint": "SELL",
  "confidence": 0.5126,
  "tech_score": -0.068903,
  "news_score": -0.2,
  "combined_score": -0.112602,
  "weights": {
    "tech": 2.0,
    "news": 1.0,
    "profile": "high_impact"
  },
  "near_high_impact": true,
  "news_events": 1,
  "rationale": "tech/news weighted fusion; Initial Jobless Claims=-0.20",
  "model": "base-qwen2.5-1.5b-article-v1+frozen-patternbot",
  "prompt_version": "article_v1",
  "created_epoch": 1796027587
}
```

## EA validation (PhaseEBridge.mq5 rules)

Reject reasons: `none` (schema, sequence, bar, staleness, confidence, hint).

## Rows the EA would write to `MQL5\Files\PhaseEBridge.csv` with `AIMode=0`

```
AI_DECISION_OK,SELL,0.5126,-0.1126,base-qwen2.5-1.5b-article-v1+frozen-patternbot
AI_FUSION,SELL,-0.0689,-0.2000,-0.1126
AI_LOG_ONLY,SELL,AIMode=0  (no AI_PENDING_SET expected)
```

Because `AIMode=0`, the EA returns after `AI_LOG_ONLY`; there is no `AI_PENDING_SET` and no entry. The live check must confirm the same sequence in the real CSV.
