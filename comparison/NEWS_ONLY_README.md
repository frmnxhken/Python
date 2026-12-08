# News-only comparison (report only)

Compares **PatternBot's deterministic news score** against the **AI gateway using real
article text** on the same 135 high-impact USD events. The AI returns a score only. No EA,
model, threshold or preset changes; nothing is promoted by this experiment.

## Reproduce

```powershell
# 1) Build the real article corpus from the 93 captured fxstreet-id / VIFX URLs.
#    Uses JSON-LD articleBody + datePublished; saved to brain/data/news_articles.csv
.\venv\Scripts\python.exe -m brain.article_feed --delay 0.5

# 2) Score events with both sides (needs torch/transformers in .venv-lora).
#    Only articles published BEFORE each event, within 72h, max 2 newest.
.\.venv-lora\Scripts\python.exe -m comparison.compare_news_only --batch-size 8

# 3) Render the side-by-side report.
.\venv\Scripts\python.exe -m comparison.write_news_only_report
```

Artifacts:

- `brain/data/news_articles.csv` — article corpus (body, publish time, SHA256, fetch time).
- `brain/data/article_fetch_manifest.jsonl` — per-URL fetch audit.
- `brain/data/cache/article_scores_article_v1.json` — deterministic score cache.
- `brain/data/cache/article_audit_article_v1.jsonl` — raw model output per event.
- `comparison/news_only_predictions.csv` — all event-level predictions.
- `comparison/news_only_summary.json` — AUC / accuracy / agreement.
- `comparison/NEWS_ONLY_REPORT.md` — full 135-row report and verdict.

## No-look-ahead rules

- Articles without a usable `datePublished` are dropped entirely.
- An article is eligible only when `published_epoch < event.time`.
- Only the newest 2 articles within 72h are shown; text is capped at 1,800 chars.
- The forward return label is never shown to the model.

## Interpretation

This is event-level research, **not** an EA backtest or equity curve. Even if the AI score
wins on AUC, adoption still needs walk-forward + clean OOS comparison and a demo forward
test. No live deployment.
