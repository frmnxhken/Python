# News-only comparison: PatternBot baseline vs AI gateway + real articles

> Event-level research only. The AI gateway returns a **score**, never an order. No EA, model, threshold or preset was changed. Nothing here is promoted.

## Scope and data

- Events: **135** unique high-impact USD releases (`brain/lora/data/eval.jsonl`, 24h labels).
- Article corpus: real fxstreet-id / VIFX full article bodies fetched via JSON-LD (`brain/data/news_articles.csv`).
- Events with at least one article published **before** the release: **130**; actually scored: **126**.
- No-look-ahead: only articles with `published_epoch < event.time` and within **72h** were used (max 2 newest articles). No article written after the release was shown to either scorer.
- AI model: **Qwen/Qwen2.5-1.5B-Instruct** (base Instruct, prompt/few-shot `article_v1`, temperature 0). No retraining, no LoRA adapter.

## Results (24h forward return labels)

| Scorer | Universe | n | AUC | Accuracy | Coverage | Mean score (up) | Mean score (down) |
|---|---|---:|---:|---:|---:|---:|---:|
| PatternBot deterministic news score | all events | 135 | 0.5063 | 0.5045 | 0.8222 | 0.0156 | 0.007 |
| PatternBot deterministic news score | covered events | 126 | 0.4905 | 0.4854 | 0.8175 | 0.0167 | 0.0379 |
| AI gateway + real article text | covered events | 126 | 0.4197 | 0.5159 | 1.0 | -0.2683 | -0.2167 |

- Directional agreement on covered events: **48/126 (0.381)**.
- Mean AI confidence: **0.7405**.
- AI bias counts: {'bullish': 0, 'bearish': 125, 'neutral': 1}.
- PatternBot bias counts (all events): {'bullish': 57, 'bearish': 54, 'neutral': 24}.

## All predictions

`ret_24h` is the measured forward return; `up=1` means gold rose. Blank AI fields mean no pre-event article was available (or the run was limited).

| Time (UTC) | Event | Art | Base | AI | AI bias | Conf | ret 24h | up | Rationale |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| 2026-08-11 16:00 | Existing Home Sales | 0 | 0.5 |  |  |  | 0.00763558 | 1 |  |
| 2026-08-12 14:30 | CPI m/m | 1 | -0.5 | -0.2 | bearish | 0.8 | -0.00245664 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-12 14:30 | Core CPI m/m | 1 | -0.5 | -0.2 | bearish | 0.7 | -0.00245664 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-12 14:30 | CPI y/y | 1 | 0.5 | -0.2 | bearish | 0.8 | -0.00245664 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-12 14:30 | Core CPI n.s.a. m/m | 1 | 0.0 | -0.2 | bearish | 0.7 | -0.00245664 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-12 14:30 | CPI | 1 | 0.5 | -0.2 | bearish | 0.8 | -0.00245664 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-12 16:30 | EIA Crude Oil Stocks Change | 1 | -0.5 | -0.2 | bearish | 0.7 | -0.00994464 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-12 19:00 | 10-Year Note Auction | 1 | 0.5 | -0.2 | bearish | 0.7 | -0.01361702 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-13 14:30 | PPI m/m | 1 | -0.5 | -0.2 | bearish | 0.7 | -0.00317951 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-13 14:30 | Initial Jobless Claims | 1 | 0.5 | -0.2 | bearish | 0.8 | -0.00317951 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-13 19:00 | 30-Year Bond Auction | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.00381418 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-14 14:30 | Retail Sales m/m | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.00905227 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-14 14:30 | Core Retail Sales m/m | 2 | -0.5 | -0.1 | bearish | 0.7 | 0.00905227 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-19 16:30 | EIA Crude Oil Stocks Change | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.01258829 | 1 | Lower US yields and a weaker dollar push gold down. |
| 2026-08-20 14:30 | Philadelphia Fed Manufacturing Index | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.02487043 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-08-20 14:30 | Initial Jobless Claims | 2 | -0.5 | -0.2 | bearish | 0.8 | 0.02487043 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-08-25 16:00 | New Home Sales | 0 | -0.5 |  |  |  | 0.00149904 | 1 |  |
| 2026-08-25 16:00 | CB Consumer Confidence Index | 0 | -0.5 |  |  |  | 0.00149904 | 1 |  |
| 2026-08-26 14:30 | Durable Goods Orders m/m | 2 | -0.5 | -0.2 | bearish | 0.8 | -0.00839856 | 0 | Hawkish Fed language and positive employment data suggest a potential tightening of monetary policy. |
| 2026-08-26 14:30 | Core PCE Price Index m/m | 2 | -0.5 |  |  |  | -0.00839856 | 0 | SCORE_ERROR: ValueError: model did not return a JSON object |
| 2026-08-26 14:30 | Core PCE Price Index y/y | 2 | 0.0 | -0.2 | bearish | 0.8 | -0.00839856 | 0 | Hawkish Fed language and rising inflation concerns push gold down. |
| 2026-08-26 14:30 | GDP q/q | 2 | 0.0 |  |  |  | -0.00839856 | 0 | SCORE_ERROR: ValueError: model did not return a JSON object |
| 2026-08-26 14:30 | GDP Sales q/q | 2 | 0.0 | -0.3 | bearish | 0.7 | -0.00839856 | 0 | Hawkish Fed language and rising inflation concerns push gold down. |
| 2026-08-26 16:30 | EIA Crude Oil Stocks Change | 2 | -0.5 |  |  |  | -0.00869498 | 0 | SCORE_ERROR: ValueError: model did not return a JSON object |
| 2026-08-27 14:30 | Initial Jobless Claims | 2 | 0.5 |  |  |  | 0.00073072 | 1 | SCORE_ERROR: ValueError: model did not return a JSON object |
| 2026-08-31 15:45 | MNI Chicago Business Barometer | 1 | -0.5 | -0.2 | bearish | 0.7 | -0.01578148 | 0 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-01 15:45 | S&P Global Manufacturing PMI | 1 | -0.5 | -0.2 | bearish | 0.7 | 0.0066732 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-01 16:00 | ISM Manufacturing PMI | 1 | 0.5 | -0.2 | bearish | 0.7 | 0.01033912 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-01 16:00 | ISM Manufacturing Prices Paid | 1 | 0.5 | -0.2 | bearish | 0.7 | 0.01033912 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-01 16:00 | JOLTS Job Openings | 1 | -0.5 | -0.2 | bearish | 0.7 | 0.01033912 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-02 14:15 | ADP Nonfarm Employment Change | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.0288567 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-02 16:30 | EIA Crude Oil Stocks Change | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.02276697 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-03 14:30 | Initial Jobless Claims | 2 | 0.5 | -0.5 | bearish | 0.8 | -0.01135003 | 0 | Higher US yields and hawkish Fed expectations push gold down. |
| 2026-09-03 15:45 | S&P Global Services PMI | 2 | -0.5 | -0.8 | bearish | 0.9 | -0.01786759 | 0 | Higher US yields and a stronger US dollar push gold down. |
| 2026-09-03 16:00 | ISM Non-Manufacturing PMI | 2 | 0.5 | -0.5 | bearish | 0.8 | -0.01136884 | 0 | Higher US yields and hawkish Fed expectations push gold down. |
| 2026-09-03 16:00 | ISM Non-Manufacturing Prices Paid | 2 | 0.5 | -0.5 | bearish | 0.8 | -0.01136884 | 0 | Higher US yields and hawkish Fed expectations push gold down. |
| 2026-09-04 14:30 | Unemployment Rate | 2 | 0.0 | -0.2 | bearish | 0.7 | -0.01442199 | 0 | Higher US yields and a stronger US dollar push gold down. |
| 2026-09-04 14:30 | Nonfarm Payrolls | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.01442199 | 0 | Higher US yields and a stronger US dollar push gold DOWN. |
| 2026-09-04 14:30 | Average Hourly Earnings m/m | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.01442199 | 0 | Higher US yields and a stronger US dollar push gold DOWN. |
| 2026-09-09 19:00 | 10-Year Note Auction | 2 | 0.0 | -0.2 | bearish | 0.7 | -0.00814033 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-10 14:30 | PPI m/m | 2 | 0.5 | -0.3 | bearish | 0.8 | 0.00321173 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-10 14:30 | Initial Jobless Claims | 2 | 0.5 | -0.2 | bearish | 0.8 | 0.00321173 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-10 16:00 | Existing Home Sales | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.00402317 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-10 18:00 | EIA Crude Oil Stocks Change | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.0023917 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-10 19:00 | 30-Year Bond Auction | 2 | 0.5 | -0.2 | bearish | 0.8 | 0.0009283 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-11 14:30 | CPI m/m | 2 | 0.5 | -0.3 | bearish | 0.8 | -0.01399896 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-11 14:30 | Core CPI m/m | 2 | 0.0 | -0.2 | bearish | 0.8 | -0.01399896 | 0 | Higher US yields and a stronger US dollar push gold DOWN. |
| 2026-09-11 14:30 | CPI y/y | 2 | 0.5 | -0.3 | bearish | 0.8 | -0.01399896 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-11 14:30 | Core CPI n.s.a. m/m | 2 | 0.5 | -0.2 | bearish | 0.8 | -0.01399896 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-11 14:30 | CPI | 2 | 0.5 | -0.2 | bearish | 0.8 | -0.01399896 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-16 14:30 | Retail Sales m/m | 1 | -0.5 | -0.3 | bearish | 0.8 | 0.00726918 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-09-16 14:30 | Core Retail Sales m/m | 1 | -0.5 | -0.3 | bearish | 0.8 | 0.00726918 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-09-16 16:30 | EIA Crude Oil Stocks Change | 1 | -0.5 | -0.3 | bearish | 0.8 | 0.00352653 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-16 20:00 | Fed Interest Rate Decision | 2 | 0.5 | -0.3 | bearish | 0.8 | 0.00216946 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-09-16 20:30 | FOMC Press Conference | 2 | 0.0 | -0.5 | bearish | 0.8 | -0.00242548 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-17 14:30 | Philadelphia Fed Manufacturing Index | 2 | 0.5 | -0.3 | bearish | 0.7 | 0.00428494 | 1 | Higher US yields and hawkish Fed language push gold down. |
| 2026-09-17 14:30 | Initial Jobless Claims | 2 | -0.5 | -0.2 | bearish | 0.8 | 0.00428494 | 1 | Higher US yields and hawkish Fed language push gold DOWN. |
| 2026-09-23 16:30 | EIA Crude Oil Stocks Change | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.0071318 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-09-24 14:30 | Initial Jobless Claims | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.00755088 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-09-24 16:00 | New Home Sales | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.00243205 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-09-25 14:30 | Durable Goods Orders m/m | 1 | 0.5 | -0.2 | bearish | 0.8 | -0.03387522 | 0 | Higher US yields and hawkish Fed language push gold down. |
| 2026-09-29 16:00 | CB Consumer Confidence Index | 1 | 0.0 | -0.1 | bearish | 0.7 | 0.00399048 | 1 | Higher US yields and hawkish Fed language push gold DOWN. |
| 2026-09-29 16:00 | JOLTS Job Openings | 1 | 0.5 | -0.1 | bearish | 0.7 | 0.00399048 | 1 | Higher US yields and hawkish Fed language push gold DOWN. |
| 2026-09-30 14:15 | ADP Nonfarm Employment Change | 2 | -0.5 | -0.1 | bearish | 0.7 | -0.00097053 | 0 | Higher US yields and hawkish Fed language push gold DOWN. |
| 2026-09-30 14:30 | Core PCE Price Index m/m | 2 | 0.0 | -0.1 | bearish | 0.7 | -0.00192281 | 0 | Higher US yields and hawkish Fed language push gold DOWN. |
| 2026-09-30 14:30 | Core PCE Price Index y/y | 2 | 0.0 | -0.1 | bearish | 0.7 | -0.00192281 | 0 | Higher US yields and hawkish Fed language push gold DOWN. |
| 2026-09-30 14:30 | GDP q/q | 2 | 0.0 | -0.1 | bearish | 0.7 | -0.00192281 | 0 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-30 14:30 | GDP Sales q/q | 2 | 0.0 | -0.1 | bearish | 0.7 | -0.00192281 | 0 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-09-30 15:45 | MNI Chicago Business Barometer | 2 | 0.0 | -0.1 | bearish | 0.7 | -0.01022287 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-09-30 16:30 | EIA Crude Oil Stocks Change | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.00344248 | 0 | Higher US yields and hawkish Fed language push gold DOWN. |
| 2026-10-01 14:30 | Initial Jobless Claims | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.00836794 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-01 15:45 | S&P Global Manufacturing PMI | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.0029843 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-01 16:00 | ISM Manufacturing PMI | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.00165336 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-01 16:00 | ISM Manufacturing Prices Paid | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.00165336 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-02 14:30 | Unemployment Rate | 2 | 0.0 | -0.2 | bearish | 0.7 | -0.01102002 | 0 | Higher US yields and a stronger US dollar push gold down. |
| 2026-10-02 14:30 | Nonfarm Payrolls | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.01102002 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-02 14:30 | Average Hourly Earnings m/m | 2 | 0.0 | -0.2 | bearish | 0.7 | -0.01102002 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-05 15:45 | S&P Global Services PMI | 1 | -0.5 | -0.2 | bearish | 0.7 | -0.00100804 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-05 16:00 | ISM Non-Manufacturing PMI | 1 | 0.5 | -0.2 | bearish | 0.8 | -0.00163753 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-05 16:00 | ISM Non-Manufacturing Prices Paid | 1 | -0.5 | -0.2 | bearish | 0.8 | -0.00163753 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-07 16:30 | EIA Crude Oil Stocks Change | 2 | -0.5 | -0.2 | bearish | 0.8 | 0.00638352 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-07 19:00 | 10-Year Note Auction | 2 | 0.5 | -0.2 | bearish | 0.8 | 0.00396434 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-08 14:30 | Initial Jobless Claims | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.01231673 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-08 19:00 | 30-Year Bond Auction | 2 | 0.5 | -0.2 | bearish | 0.8 | 0.01780658 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-13 16:00 | Existing Home Sales | 1 | -0.5 | -0.2 | bearish | 0.7 | -0.02191757 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-14 14:30 | CPI m/m | 2 | -0.5 | -0.2 | bearish | 0.8 | 0.00311663 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-14 14:30 | Core CPI m/m | 2 | 0.5 | -0.2 | bearish | 0.8 | 0.00311663 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-14 14:30 | CPI y/y | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.00311663 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-14 14:30 | Core CPI n.s.a. m/m | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.00311663 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-14 14:30 | CPI | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.00311663 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-15 14:30 | Retail Sales m/m | 2 | 0.0 | -0.9 | bearish | 0.9 | 0.0052257 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-10-15 14:30 | Core Retail Sales m/m | 2 | 0.5 | -0.9 | bearish | 0.9 | 0.0052257 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-10-15 14:30 | PPI m/m | 2 | 0.5 | -0.9 | bearish | 0.9 | 0.0052257 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-10-15 14:30 | Philadelphia Fed Manufacturing Index | 2 | 0.5 | -0.9 | bearish | 0.9 | 0.0052257 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-10-15 14:30 | Initial Jobless Claims | 2 | -0.5 | -0.3 | bearish | 0.7 | 0.0052257 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-10-15 18:00 | EIA Crude Oil Stocks Change | 2 | -0.5 | -0.9 | bearish | 0.9 | 0.00244769 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-10-21 16:30 | EIA Crude Oil Stocks Change | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.01690404 | 0 | Higher US yields and a stronger US dollar push gold down. |
| 2026-10-22 14:30 | Initial Jobless Claims | 2 | -0.5 | -0.1 | bearish | 0.7 | -0.00822301 | 0 | Lower US yields and a weaker dollar support gold. |
| 2026-10-27 14:30 | Durable Goods Orders m/m | 2 | -0.5 | -0.2 | bearish | 0.8 | 0.01015853 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-27 16:00 | New Home Sales | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.00507319 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-27 16:00 | CB Consumer Confidence Index | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.00507319 | 1 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-28 16:30 | EIA Crude Oil Stocks Change | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.0057907 | 0 | US yield increase and stronger dollar pressure on gold. |
| 2026-10-28 20:00 | Fed Interest Rate Decision | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.00792177 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-28 20:30 | FOMC Press Conference | 2 | 0.0 | -0.2 | bearish | 0.7 | -0.00703901 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-29 14:30 | Core PCE Price Index m/m | 2 | 0.0 | -0.2 | bearish | 0.7 | -0.01614067 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-29 14:30 | Core PCE Price Index y/y | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.01614067 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-29 14:30 | GDP q/q | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.01614067 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-29 14:30 | GDP Sales q/q | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.01614067 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-29 14:30 | Initial Jobless Claims | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.01614067 | 0 | Higher US yields and a stronger dollar are pushing gold down. |
| 2026-10-30 15:45 | MNI Chicago Business Barometer | 2 | -0.5 | -0.3 | bearish | 0.7 | 0.00085226 | 1 | Higher US yields and hawkish Fed expectations push gold down. |
| 2026-11-02 17:00 | ISM Manufacturing PMI | 0 | -0.5 |  |  |  | -0.00522187 | 0 |  |
| 2026-11-02 17:00 | ISM Manufacturing Prices Paid | 0 | -0.5 |  |  |  | -0.00522187 | 0 |  |
| 2026-11-03 17:00 | JOLTS Job Openings | 1 | 0.5 | -0.2 | bearish | 0.8 | 0.02950048 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-04 15:15 | ADP Nonfarm Employment Change | 2 | 0.5 | -0.3 | bearish | 0.7 | 0.02051544 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-11-04 16:45 | S&P Global Services PMI | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.01140729 | 1 | Higher US yields and hawkish Fed language push gold down. |
| 2026-11-04 17:00 | ISM Non-Manufacturing PMI | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.01989542 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-11-04 17:00 | ISM Non-Manufacturing Prices Paid | 2 | 0.5 | -0.2 | bearish | 0.7 | 0.01989542 | 1 | Higher US yields and a stronger US dollar push gold down. |
| 2026-11-04 17:30 | EIA Crude Oil Stocks Change | 2 | 0.5 | -0.2 | bearish | 0.8 | 0.01941136 | 1 | US yield increase and hawkish Fed sentiment push gold down. |
| 2026-11-05 15:30 | Initial Jobless Claims | 2 | 0.0 | -0.2 | bearish | 0.8 | -0.01867836 | 0 | Higher US yields and a stronger US dollar push gold down. |
| 2026-11-06 15:30 | Unemployment Rate | 2 | 0.0 | -0.2 | bearish | 0.7 | 0.01887105 | 1 | Higher US yields and a stronger US dollar push gold DOWN. |
| 2026-11-06 15:30 | Nonfarm Payrolls | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.01887105 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-06 15:30 | Average Hourly Earnings m/m | 2 | -0.5 | -0.2 | bearish | 0.7 | 0.01887105 | 1 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-10 15:30 | CPI m/m | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.00903551 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-10 15:30 | Core CPI m/m | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.00903551 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-10 15:30 | CPI y/y | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.00903551 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-10 15:30 | Core CPI n.s.a. m/m | 2 | 0.5 | -0.2 | bearish | 0.7 | -0.00903551 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-10 15:30 | CPI | 2 | -0.5 | -0.2 | bearish | 0.7 | -0.00903551 | 0 | Higher US yields and a stronger US dollar are pushing gold down. |
| 2026-11-10 20:00 | 10-Year Note Auction | 2 | 0.0 | 0.1 | neutral | 0.5 | -0.00837259 | 0 | The article does not provide strong evidence to predict a specific direction for gold. |
| 2026-11-12 15:30 | Initial Jobless Claims | 2 | 0.0 | -0.2 | bearish | 0.8 | 0.00110032 | 1 | Higher US yields and hawkish Fed expectations push gold down. |
| 2026-11-12 17:00 | Existing Home Sales | 2 | -0.5 | -0.2 | bearish | 0.8 | 0.00574096 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-11-12 19:00 | EIA Crude Oil Stocks Change | 2 | 0.5 | -0.2 | bearish | 0.8 | 0.00249946 | 1 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-11-12 20:00 | 30-Year Bond Auction | 2 | 0.0 | -0.2 | bearish | 0.8 | -0.00082444 | 0 | Higher US yields and hawkish Fed expectations push gold down. |
| 2026-11-13 15:30 | PPI m/m | 2 | 0.5 | -0.2 | bearish | 0.8 | -0.00574339 | 0 | Higher US yields and hawkish Fed expectations push gold DOWN. |
| 2026-11-17 15:30 | Retail Sales m/m | 1 | 0.5 | -0.2 | bearish | 0.7 | -0.0218824 | 0 | Higher US yields and hawkish Fed expectations push gold down. |
| 2026-11-17 15:30 | Core Retail Sales m/m | 1 | 0.5 | -0.2 | bearish | 0.7 | -0.0218824 | 0 | Higher US yields and hawkish Fed expectations push gold down. |

## Verdict

The deterministic PatternBot news scorer beats the AI gateway on covered events. Keep the baseline; the AI output stays report-only. Not promoted.

Never deploy this on a live account. Demo forward test only, and only after the full promotion gate passes.
