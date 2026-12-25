# Changelog

Log reviews and configuration changes for the MT5 Python bot / PatternBot EA.
Each entry records the source log, the relevant run parameters, findings and action taken.

**Convention (from 2026-11-19):** every new entry must end with a **Change summary table**
(what changed / file(s) / result) and the master **Change matrix** below must be updated in the
same edit. Never overwrite earlier entries — append only.

## Change matrix (all changes, newest first)

| Date / time | Change | File(s) touched | Result / status |
|---|---|---|---|
| 2026-12-25 | **Python bot RSI thresholds changed**: SELL advice at/above 70, BUY advice at/below 30 (was 80/20, strict &gt;/&lt;) | `main.py`, `Indicators.py`, `changelog.md` | **CODE OK** - py_compile PASS; `RSI().signal(30/70)` returns BUY/SELL; MQL5 EA/PatternBot untouched |
| 2026-12-24 | **Every transaction labelled `Pattern bot open` / `Harmonic bot open` / `Volume bot open`**: shared label map by magic; watcher now watches Pattern + Harmonic magics, all three WhatsApp report messages and the gateway order formatter use the exact labels; VolumeBotResearch.csv added to reports; Harmonic/Volume research EA CSVs append a `bot` column | `brain/notify/bot_labels.py` (new), `brain/notify/open_orders.py`, `brain/notify/pattern_report.py`, `brain/gateway/messages.py`, `MQL5/Experts/HarmonicBotResearch.mq5/.ex5`, `MQL5/Experts/VolumeBotResearch.mq5/.ex5`, `changelog.md` | **CODE OK / PUSHED `c73d161`** - py_compile PASS, watcher `--selftest` shows all 3 labels, report `--dry-run` shows all 3 sections, both EAs compile 0/0; frozen PatternBot / `52cb3372828cca11` untouched; Harmonic/Volume remain research-only (no promotion, no live deployment) |
| 2026-12-19 | **Watcher auto-start + VPS dead-bot heartbeat watchdog**: added Windows startup scripts (`start_watcher.ps1/.cmd`, `register_startup_task.ps1`, `watcher.env.example.ps1`) and a VPS gateway heartbeat watchdog (`POST /heartbeat`, `/status`, timeout alert once then pause until recovery) plus watcher `--heartbeat*` options | `brain/notify/start_watcher.ps1` (new), `brain/notify/start_watcher.cmd` (new), `brain/notify/register_startup_task.ps1` (new), `brain/notify/watcher.env.example.ps1` (new), `brain/notify/open_orders.py`, `brain/gateway/wa_service.py`, `brain/gateway/README.md`, `brain/gateway/docker/wa.env.example`, `.gitignore`, `changelog.md` | **CODE OK (local, not committed)** - py_compile PASS; watcher selftest unchanged; gateway heartbeat smoke test PASS (dead alert sent once, watchdog paused until recovery heartbeat, then re-armed); no EA/preset/model change (`52cb3372828cca11` untouched) |
| 2026-12-19 | **Plan logged: Fibonacci retracement + harmonic (XABCD/PRZ) scan-first candidate**: added `PLAN-2026-12-19-01` based on `HARMONIC_PATTERN.md` (confirmed swings only, ATR buffers, PRZ/confluence scoring, scan/calibration before any order mode) | `PLAN.md`, `changelog.md` | **PLAN ONLY (not implemented, not promoted)** - no EA/MQL5 code change; frozen baseline `52cb3372828cca11` untouched; no live deployment |
| 2026-12-18 | **Watcher: TLS-interception escape hatch for Telegram/other HTTPS channels**: `NOTIFY_TLS_NO_VERIFY=1` opts into an unverified TLS context; `brain/gateway/channels.py` now routes all `urlopen` calls through one helper | `brain/gateway/channels.py`, `changelog.md` | **CODE OK (py_compile + selftest PASS)** - needed on the operator PC where an AV/proxy injects a self-signed root (`CERTIFICATE_VERIFY_FAILED: self-signed certificate in certificate chain`); default verification unchanged; proper fix remains `SSL_CERT_FILE` pointing at the proxy CA |
| 2026-12-18 | **Watcher startup config message (Telegram/any channel)**: `brain.notify.open_orders` can send one config/startup message on init with account id, server/name/broker, balance/equity, watched magics, log path, channel and an optional `--mode` label; enabled with `--notify-start` | `brain/notify/open_orders.py`, `changelog.md` | **CODE OK (local, not committed)** - py_compile PASS and `--selftest` unchanged; sends on watcher init only when `--notify-start` is set (no EA change, no preset/model change, hash `52cb3372828cca11` untouched); mode is a user-supplied label because the watcher cannot read the EA's internal StrategyMode |
| 2026-12-12 | **CI/CD for the notification stack (GitHub Actions)**: `ci.yml` byte-compiles the Python tree, imports the gateway, runs the watcher self-test, `npm ci` + `node --check` the sidecar, rebuilds **both** Docker images without pushing and validates all three compose files on every push/PR; `deploy.yml` builds + pushes `ghcr.io/<owner>/patternbot-wa-{gateway,js}` and recreates the VPS stack over SSH with an immutable tag, a gateway health gate and a non-cancelling `concurrency` lock | `.github/workflows/ci.yml` (new), `.github/workflows/deploy.yml` (new), `brain/gateway/docker/docker-compose.ghcr.yml` (new), `brain/gateway/docker/deploy_remote.sh` (new), `brain/gateway/docker/CI-CD.md` (new), `brain/gateway/docker/README.md`, `dev/check_workflows.py` (new), `.gitattributes` (new), `.gitignore`, `AGENTS.md`, `changelog.md` | **FIRST RUN: CI GREEN / CD GATED ON SECRETS** - run `2a7dc09` (2026-12-12 23:54 UTC): `ci` **success** (compileall, gateway imports, watcher self-test, `npm ci` + `node --check`, **both images built**, all three compose files parsed, LF check, `dev/check_workflows.py`); `deploy.build` **success**, published `ghcr.io/frmnxhken/patternbot-wa-gateway` + `...-js` (tags `sha-...`, `edge`); `deploy.deploy` **failed at "Check deploy configuration"** because `DEPLOY_HOST` / `DEPLOY_USER` / `DEPLOY_SSH_KEY` are unset - fail-closed, every SSH step skipped; both GHCR packages are **private** (401), so make them public or add `GHCR_PULL_TOKEN` before the first real deploy; offline `actionlint` 1.7.12 reported 0 problems on both workflows; **no EA / preset / model change**, hash `52cb3372828cca11` untouched |
| 2026-12-12 | **SWING strategy mode (`StrategyMode=7`, `MODE_SWING`)**: structure + candle-pattern detection on M30 with an H1 bias veto, percentage-match scoring (`0.70*shape + 0.30*context`, gates 70 total / 60 shape), pending limit/stop entries, and a scan-only stage that forward-simulates every candidate before any order is allowed. No ML votes, no parity gate, frozen baseline untouched | `MQL5/Include/SwingPatterns.mqh` (new), `MQL5/Experts/PatternBot.mq5` (v2.10, compiled), `MQL5/Scripts/SwingScan.mq5` (new, compiled), `MQL5/Profiles/Tester/PatternBot_Swing_Scan.set` (new), `MQL5/Profiles/Tester/PatternBot_Swing_Trade.set` (new), `AGENTS.md`, `changelog.md` | **CODE DONE / COMPILE PASS (0 errors, 0 warnings, both files)** - 14 detectors (12 candle + 2 structure) over ~55 aliases, comma list trimmed/case-folded with unknown-token warnings and an alias trace in the banner; hit definition frozen as `swing_v1` (+1.0 ATR before -1.0 ATR within 48 closed M30 bars); presets 112 -> **150/150** explicit inputs, no duplicates/CRCRLF; defaults `SwingScanOnly=true`, `StrategyMode=MODE_SNIPE` so every existing preset is byte-identical; model hash `52cb3372828cca11` unchanged. **Scanner/backtest/demo validation still pending** - manual MT5 steps |
| 2026-12-09 11:55 | **Docker deployment for the notification stack**: two self-contained images (`python:3.12-slim` gateway, `node:22-bookworm-slim` + Baileys sidecar), a compose stack, an optional Caddy TLS overlay, env templates and a VPS runbook | `brain/gateway/Dockerfile` (new), `brain/gateway/.dockerignore` (new), `brain/gateway/whatsapp_js/{Dockerfile,.dockerignore,package-lock.json}` (new), `brain/gateway/docker/{docker-compose.yml,docker-compose.tls.yml,Caddyfile,README.md,wa.env.example,wa-js.env.example,docker.env.example}` (new), `.gitignore`, `AGENTS.md`, `changelog.md` | **CONFIGS VALIDATED (no Docker daemon here)** - both compose files parse with all paths resolving; gateway image layout sim PASS (import, `/health` 200, 401/200 on `/notify`); Node image sim PASS (`npm ci --omit=dev` from the lockfile: 62 pkgs, 0 dev deps, `/health` 200, `/qr` 401/200, `/send` 503 unpaired + 401 bad token); all files LF/no BOM; `wa.env`/`wa-js.env` now gitignored; regression 14/14, reason ALL PASS, 8/8, 18/18, 9/9; **no EA/preset/model change**, hash `52cb3372828cca11` untouched |
| 2026-12-09 12:15 | **JS WhatsApp sidecar (`WA_CHANNEL=whatsapp_js`)**: Node + Baileys service on the VPS that owns a QR-paired WhatsApp Web session and exposes loopback `POST /send`, called by the Python gateway as a new provider | `brain/gateway/whatsapp_js/{server.js,package.json}` (new), `brain/gateway/channels.py`, `brain/gateway/wa_service.py`, `brain/gateway/README.md` (section 3.5), `.env.example`, `.gitignore`, `changelog.md` | **CODE OK (not deployed, not paired)** - sidecar 18/18 checks PASS against Baileys 7.2.0 (real QR issued, `/send` 503 while unpaired, auth on `/qr` and `/send`); fail-closed chain 9/9 PASS (503 -> gateway 502 -> ticket NOT marked sent); Python 14/14 + 8/8 still PASS; no EA/preset/model change, hash `52cb3372828cca11` untouched |
| 2026-12-09 11:40 | **Open-order notifications (WhatsApp) via a VPS gateway**: PC watcher polls positions and posts to a token-protected VPS endpoint that owns the WhatsApp provider; per-fill message carries lot, side, open, SL, TP, ticket, layer, R:R and an optional reason composed from the EA's own CSV rows | `brain/gateway/{wa_service,channels,messages}.py` (new), `brain/gateway/README.md` (new), `brain/notify/open_orders.py` (new), `.env.example` (new), `.gitignore`, `changelog.md` | **CODE OK (not deployed)** - gateway 14/14 checks PASS (auth/health/dedupe/rate-limit/allowlist/bad-body/501); watcher 8/8 end-to-end PASS with a fake position (state written, no duplicate resend, 401 does not mark sent, SL/TP in the delivered body); **no EA/preset/model change**, hash `52cb3372828cca11` untouched; reason line degrades gracefully because the running EA locks its CSV (see entry) |
| 2026-12-08 22:25 | **Per-timeframe RSI level filter (opt-in, group 12)**: M15/M30/H1/H4/D1 levels derived from each TF's 20-bar average high/low mapped onto its own RSI scale, used as a core-layer entry veto | `MQL5/Include/RsiLevels.mqh` (new), `MQL5/Experts/PatternBot.mq5` (compiled), 8 hardened `.set` presets | **CODE OK** - compile 0 errors / 0 warnings; default `UseRsiLevelFilter=false` keeps the validated baseline byte-identical; presets 102 -> 112 explicit keys, no CRCRLF; model hash `52cb3372828cca11` unchanged; offline 30d calibration: `RsiVetoCount=2` allows ~30% of decisions at band 1.0 |
| 2026-12-08 21:50 | **Manual SL/TP override inputs**: operator can change core SL/TP from the Inputs tab while keeping the SNIPE preset (new group 2b: `OverrideSLTP`, `ManualSL`, `ManualTP`) | `MQL5/Experts/PatternBot.mq5` (compiled), 8 hardened `.set` presets | **CODE OK** - compile 0 errors / 0 warnings; default `OverrideSLTP=false` keeps the validated baseline byte-identical; presets extended 99 -> 102 explicit keys, no CRCRLF; model hash `52cb3372828cca11` unchanged |
| 2026-12-08 16:55 | **Health check**: EA running on demo at a new balance, M15 chart, 0 trades, log writing, no errors | `changelog.md` | **HEALTHY (demo)** - demo `94029677`, equity 51,850.18, 0 pos/0 orders, banner SNIPE/no OVERRIDE/hash `52cb3372828cca11`/Guard OFF/News OFF/Core ON/Scalp OFF; multi-instance attach 10:52-10:58 cleaned up to one M15 instance; 0 EA-magic deals since Oct; `PatternBot_DemoForward.csv` flushed 2,270 B; 12/6 tester attempt stopped by user |
| 2026-12-08 11:20 | **Python bot: RSI confirmed by average high/low levels** (M15, last 20 closed bars) | `main.py`, `changelog.md` | **CODE OK** - `avg_levels()` returns (avg low, avg high); BUY only at/below avg low, SELL only at/above avg high; `log_level_reject` logs `NO_TRADE` once per candle/TF; py_compile + smoke test PASS; live M15 avg low 3774.54 / avg high 3784.94; MQL5 EA untouched |
| 2026-12-08 10:55 | **Python bot: RSI now runs on H1 + M15** (Bollinger/SAR/confirmations unchanged) | `main.py`, `changelog.md` | **CODE OK** - `RSI_TIMEFRAMES = (H1, M15)`, per-TF once-per-candle guard, one entry per loop; py_compile + smoke test PASS; live read H1 RSI 54.34 / M15 50.49 (no signal); MQL5 EA untouched |
| 2026-12-08 07:15 | **Overnight demo-forward check (M30)**: correct instance survived the night; brief connection drop 05:55 reconnected; no trades | `changelog.md` | **RUNNING (demo)** - banner 22:27:31 matches validated baseline exactly; 0 positions/orders; CSV size hidden while EA holds file open |
| 2026-12-07 21:50 | **Demo attach verified (M30)**: confirmed correct single M30 demo-forward instance running after duplicate/wrong-timeframe cleanup | `MQL5\Logs\20261207.log`, `changelog.md` | **RUNNING (demo)** - XAUUSD M30, SNIPE, no OVERRIDE, hash `52cb3372828cca11`, Guards 0.00/0.00%, Guard/News OFF, Scalp OFF, log `PatternBot_DemoForward.csv`; no positions/orders |
| 2026-12-04 17:20 | **Live demo startup check**: terminal is on the demo account with expert trading allowed, but PatternBot never initialized - no new EA CSV, no journal entries, no orders | `changelog.md` | **BLOCKED** - EA not attached to a chart (or attach failed before `OnInit`); demo account itself is ready |
| 2026-12-04 14:28 | **Demo-forward baseline preset created**: dedicated real-time-on-demo preset with all 99 inputs explicit, `LiveTrading=true`, legacy risk `0 / 0`, guard/news OFF, own log file | `PatternBot_DemoForward_Baseline.set`, `PatternBot.set`, `PLAN.md`, `AGENTS.md`, `changelog.md` | **READY FOR DEMO ONLY** - not live/cash; banner must match validated baseline; no EA/model change |
| 2026-12-04 12:35 | **Reviewed 2026-12-01/02 tester attempts**: one completed news-only run, one known-drift regression repeat, three aborted news runs | `20261201.log`, `20261202.log`, `PatternBot_News.csv`, `changelog.md`, `PLAN.md`, `AGENTS.md` | **PARTIAL** - news-only **3,258.75 USD** (news ON, guard OFF, 0.5/5 risk caps), 1,285 decisions (799 SELL / 486 BUY), 51 trades (19 TP / 32 SL), 236 `daily_loss_halt` SKIPs; no guard-ON or tight-limit run completed |
| 2026-11-30 06:15 | **Offline AIMode=0 bridge round-trip run**: real frozen-model snapshot → `--fusion` decision → EA validation replica → expected `AI_FUSION` / `AI_LOG_ONLY` rows | `comparison/run_bridge_fusion_check.py`, `comparison/BRIDGE_FUSION_CHECK.md`, `Temp/opencode/bridge_check/*`, `PLAN.md`, `changelog.md` | **OFFLINE PASS** - v2 decision accepted (confidence 0.5126), `AI_FUSION` SELL / tech -0.0689 / news -0.2000 / combined -0.1126; no order; live EA log-only check still required |
| 2026-11-30 05:58 | **Legacy-risk guard-OFF/news-OFF OOS regression PASSED**: re-ran with `MaxTotalLots=0` / `MaxDailyLossPct=0` | `20261130.log`, `PatternBot_LegacyRegression.csv`, `changelog.md`, `PLAN.md` | **PASS** - 1,831.42 USD (+83.14%), 100 SELL decisions, 15 trades (6 TP / 9 SL), 60 pending set / 16 failed, zero SKIPs; current EA is behaviorally identical to the validated 07:33 baseline |
| 2026-11-29 11:47 | **Guard-OFF/news-OFF OOS regression reviewed**: banner fully valid, but result was 2,040.22 USD, not 1,831.42. Root cause: the hardened regression preset explicitly enabled the **Phase B daily-loss guard** (`MaxDailyLossPct=5.0`) that did not exist in the validated 07:33 build | `PatternBot_Snipe_LegacyRisk_Regression.set` (new), `PatternBot.set` (auto-saved inputs neutralized), `PLAN.md`, `changelog.md` | **REGRESSION FAILED AS CONFIGURED** - 20 `daily_loss_halt` SKIPs, 13 trades (6 TP / 7 SL); new legacy-risk preset sets `MaxDailyLossPct=0`, `MaxTotalLots=0` for the re-run |
| 2026-11-29 | **Real chart-score fusion replay**: parsed frozen `PatternModel.mqh` (hash enforced), computed per-event M30/H1/D1 probabilities from closed bars, fused with AI article score | `research/mqh_model.py`, `comparison/compare_fusion_chart.py`, `comparison/fusion_chart_predictions.csv`, `comparison/fusion_chart_summary.json`, `comparison/FUSION_CHART_REPORT.md`, `PLAN.md`, `changelog.md` | **AI DEGRADES AUC** - chart 0.5199 vs fused 0.4492 / 0.4598; chart-vs-AI agreement 0.9841; NOT PROMOTED; frozen model unchanged |
| 2026-11-29 | **Offline fusion replay on the 135-event corpus**: deterministic news score used as a PROXY for the technical side; tested 1.5:1 and 2:1 blends of deterministic + AI article score | `comparison/compare_fusion.py`, `comparison/fusion_predictions.csv`, `comparison/fusion_summary.json`, `comparison/FUSION_REPORT.md`, `PLAN.md`, `changelog.md` | **NO GAIN / NOT PROMOTED** - fused AUC 0.4664 / 0.4711 vs baseline 0.4905; accuracy rose but ranking worsened; frozen model `52cb3372828cca11` unchanged |
| 2026-11-27 ~08:00 | **News-only comparison + two-score fusion built + running-PC spec documented**: real fxstreet-id article corpus, base-Qwen article scorer (no LoRA), 1.5:1 / 2:1 tech:news fusion, v2 hint decision schema, `AIMode=0` log-only EA path, measured hardware/software requirements | `brain/article_feed.py`, `brain/ai_gateway_news.py`, `brain/fusion.py`, `brain/bridge/*.py`, `MQL5/Experts/PhaseEBridge.mq5/.ex5`, `comparison/*`, `PLAN.md`, `RUNNING_PC_SPECS.md`, `changelog.md` | **REPORT DELIVERED / AI FAILED GATE 3** - AI AUC 0.4197 vs baseline 0.4905 on 126 covered events; 125/126 bearish; NOT PROMOTED; compile PASS 0/0, selftests PASS, baseline hash `52cb3372828cca11` unchanged |
| 2026-11-27 | **Phase E bridge built + full side-by-side comparison delivered**: `PhaseEBridge.mq5` (compile PASS), `brain/bridge/` decision service + forwarder (selftest / round-trip PASS), 135-event per-prediction CSV and report; AI column = Kaggle model via bridge, 135/135 match | `MQL5/Experts/PhaseEBridge.mq5/.ex5`, `brain/bridge/*.py`, `comparison/*`, `PLAN.md`, `AGENTS.md`, `changelog.md` | **BRIDGE WORKS / MODEL FAIL** - AI AUC 0.500/0.500 vs PatternBot 0.5751/0.5063; NOT PROMOTED; demo forward only |
| 2026-11-27 | **Kaggle-trained LoRA model compared vs PatternBot's heuristic**: downloaded `results.zip` is a Qwen2.5-1.5B QLoRA adapter (not an MQL5 model); all 135 holdout scores are `-1.0`, AUC 0.500/0.500 vs heuristic 0.5751/0.5063 | `C:\Users\Wahyudi\Downloads\results.zip` (read), `brain/lora/self/kaggle/`, `changelog.md` | **FAIL / NOT PROMOTED** - no usable signal; no AI bot built at that point; baseline untouched |
| 2026-11-27 | **Phase E-0 implemented**: `MinStopDistancePoints` added (default 0 = legacy), pending price clamped before SL/TP derivation, distances floored, diagnostics + banner, explicit input in 25 presets | `MQL5/Experts/PatternBot.mq5`, `MQL5/Profiles/Tester/*.set`, `PLAN.md`, `changelog.md` | **CODE DONE / COMPILE PASS (0 errors, 0 warnings)** - tester regression 1,831.42 / 4,189.76 still pending |
| 2026-11-26 | **LoRA adapter FAILED the gate** (AUC 0.500/0.500, constant `-1.0`): Colab adapter evaluated on the 135-event holdout; root cause = 73.5% of targets saturated at `\|score\|=1.0`; de-saturated 2% dataset built + corrected Kaggle rerun staged | `brain/lora/self/eval_report_local1122.json`, `brain/lora/data_2pct/`, `kaggle_push/`, `changelog.md` | **FAIL / NOT PROMOTED** - heuristic 0.5751/0.5063 on same rows; nothing uploaded or pushed; baseline untouched |
| 2026-11-26 | **`brain/news_scorer.py` import typo fixed**: line 11 read `import timepwd` (module could not be imported); restored stdlib `import time` used by `time.time()` in `score()` | `brain/news_scorer.py`, `changelog.md` | **FIXED** — `import brain.news_scorer` OK; no EA/MQL5/model/preset change |
| 2026-11-25 | **Kaggle/Colab QLoRA unblocked — `LORA_QUANT=none` fallback added**: fp16/bf16 LoRA path with no bitsandbytes (`adamw_torch` instead of `paged_adamw_8bit`), for hosts where bnb will not install or `torch._utils` is broken | `brain/lora/colab_train.py`, `changelog.md` | **CODE READY** — py_compile OK; default 4-bit path unchanged; adoption gate unchanged |
| 2026-11-21 09:10 | **Local LoRA trainer hang diagnosed and fixed**: Trainer stalled in the optimizer/scheduler save stage (checkpoint-20 incomplete: no `scheduler.pt` / `rng_state.pth` / `trainer_state.json`, no `adapter.zip`); model-only checkpoints, verbose stage logging, faulthandler and incomplete-checkpoint skip added | `brain/lora/train_lora.py`, `brain/lora/colab_train.py`, `brain/lora/README.md`, `changelog.md` | **FIXED / VERIFIED** - py_compile + `brain.lora.selftest` ALL PASS; 2-step smoke run exit 0, checkpoint + `adapter.zip` + `COMPLETE` status |
| 2026-11-21 05:16 | **Phase D news+guard backtest reviewed** (user's MT5 run): final **894.80 USD**, guard DD kill switch latched 08-06, news shifted votes from 100% SELL to 62% SELL / 38% BUY | `20261121.log`, `PatternBot_NewsGuard.csv`, `AGENTS.md`, `changelog.md` | **NOT VALIDATION** - 936.62 USD below baseline; guard/news-OFF regression still missing; no code change |
| 2026-11-21 ~04:55 | **CUDA wheel download stopped at user's request**; partial file left in place | `%TEMP%\opencode\wheels\*.part` | **STOPPED BY USER** - 392 MiB / 2,625.6 MiB kept; user will download himself |
| 2026-11-21 07:15 | **Local CUDA LoRA training started** (RTX 5050, torch 2.11.0+cu128): wheel installed by user, `requirements-lora.txt` installed, trainer running checkpointed | `brain/lora/self/train_local.log`, `changelog.md` | **RUNNING** - background; train → evaluate, adopt gate (4h AUC > 0.4999 / 24h AUC > 0.5210) |
| 2026-11-21 04:49 | **Colab free GPU quota-blocked → local CUDA path chosen by user**: added resumable ranged wheel downloader; started 2.6 GB CUDA torch download in background | `brain/lora/download_wheel.py` (new), `README.md`, `changelog.md` | **DONE** - ranged fetch verified; user downloaded the wheel; wheel install verified; training started |
| 2026-11-20 16:26 | **Colab `FileNotFoundError: /content/train.jsonl` fixed**: inputs now restored from Drive or uploaded by cell 4, plus shallow search + clear diagnostic in the trainer | `brain/lora/colab_train.py`, `LoRA_ColabTrain.ipynb`, `selftest.py`, `README.md`, `changelog.md` | **FIXED** - py_compile + selftest ALL PASS (input-resolution test added); re-upload notebook + script and run cells in order |
| 2026-11-20 16:09 | **LoRA training made disconnect-safe**: periodic resumable checkpoints, stable `adapter.zip` + status mirror, optional Google Drive persistence, background Colab launch + partial download | `brain/lora/colab_train.py`, `train_lora.py`, `LoRA_ColabTrain.ipynb` (9 cells), `selftest.py`, `README.md`, `changelog.md` | **READY** - py_compile + selftest ALL PASS (checkpoint tests added); re-upload script/notebook in Colab; training still pending |
| 2026-11-20 14:32 | **Crawl paused for LoRA**: full VIFX crawl stopped at page 125/945 with 0 errors (resumable cache/manifests intact) | `tools/scrapper/data/archive/`, `changelog.md` | **PAUSED** - deliberate, by user request |
| 2026-11-20 15:06 | **Colab trainer made transformers-version tolerant**: filters unsupported `TrainingArguments` kwargs (newer Colab removed `warmup_ratio`) | `brain/lora/colab_train.py`, `train_lora.py`, `changelog.md` | **FIXED** - py_compile + selftest ALL PASS; re-upload script in Colab |
| 2026-11-20 14:52 | **CUDA PyTorch download aborted** (~244 MiB / 2,626 MiB) because local bandwidth is ~150–230 KB/s; partial file removed | `.venv-lora/`, `changelog.md` | **ABORTED** - no torch installed |
| 2026-11-20 14:55 | **Colab T4 LoRA path built** for slow internet: self-contained trainer + 5-cell notebook, tiny upload/download | `brain/lora/colab_train.py` (new), `LoRA_ColabTrain.ipynb` (new), `README.md`, `train_lora.py`, `evaluate_lora.py` | **READY** - notebook 5 cells, py_compile + selftest PASS; awaiting Colab run |
| 2026-11-20 14:35 | **Dedicated `brain/lora/self/` directory created** for adapter / merged model / eval report + one-command runner | `brain/lora/self/`, `brain/lora/train_lora.py`, `evaluate_lora.py`, `export_ollama.py`, `run_all.ps1`, `README.md` | **READY** - defaults point to `self/`; selftest ALL PASS |
| 2026-11-20 14:32 | **Separate `.venv-lora` created**; CUDA PyTorch install started for QLoRA training | `.venv-lora/`, `brain/lora/requirements-lora.txt` | **IN PROGRESS** - training not started |
| 2026-11-20 14:25 | **Experimental LoRA preparation built** (PLAN-06): temporal train/eval dataset, QLoRA trainer/evaluator/export scaffold; NOT promoted | `brain/lora/` (new, 8 files), `brain/README.md`, `PLAN.md`, `changelog.md` | **CODE BUILT** - dataset 313/135 rows, offline selftest ALL PASS, dry-run OK; ML env install + training pending |
| 2026-11-20 14:20 | **HTTP retry/backoff added** to VIFX crawls; resumed full 945-page crawl | `tools/scrapper/http_fetch.py`, `archive.py`, `news_archive.py`, `cli.py` | **RUNNING** - retries 4 / backoff 1.0s; previous run stopped at page 100/945 with 23 `IncompleteRead` errors |
| 2026-11-20 14:11 | **Fundamental news detail archive added**: `crawl-news`, per-symbol `news/` folder, article snapshots + manifest, no source-URL column | `tools/scrapper/news_archive.py` (new), `cli.py`, `selftest.py`, `README.md`, `changelog.md` | **CODE BUILT** - selftest ALL PASS (11 checks); full crawl queued until table crawl finishes |
| 2026-11-20 13:59 | **VIFX all-pagination XAUUSD archive added**: resumable crawler, article manifest, symbol CSV folders, no `source_url` column | `tools/scrapper/archive.py` (new), `tables_export.py`, `cli.py`, `selftest.py`, `http_fetch.py`, `README.md`, `data/XAUUSD/`, `data/archive/`, `changelog.md` | **RUNNING** - 3-page test archived 2 articles; full 945-page crawl launched |
| 2026-11-20 13:59 | **Full 448-event Qwen evaluation complete** | `brain/data/eval_report.json`, `brain/cache/audit_v1.jsonl` | **NOT PROMOTED** - Qwen 4h AUC 0.4915 / 24h 0.4359 vs heuristic 0.4999 / 0.5210 |
| 2026-11-20 13:38 | **VIFX article table exports**: OHLC, economic calendar, trading suggest, support/resistance and market review now written to five append-only CSVs | `tools/scrapper/tables_export.py` (new), `cli.py`, `selftest.py`, `run_daily_0600.ps1`, `README.md`, `data/vifx_*.csv`, `changelog.md` | **WORKING** - selftest ALL PASS; 20-Nov capture exported 1/5/5/7/2 rows; rerun idempotent |
| 2026-11-20 13:31 | **Cleaned VIFX README**: converted appended raw HTML notes into readable Markdown, kept table hooks and sample data, added scheduler wrapper to layout | `tools/scrapper/README.md`, `changelog.md` | **DOCUMENTED** - 0 raw HTML tags; user's VIFX structure notes preserved; no code/model change |
| 2026-11-20 11:15 | **VIFX daily capture workflow completed and verified**: page-2/3 card scan, review-table parse, partial-row filter, stale-M30 detection | `tools/scrapper/` (`broker.py`, `evaluate.py`, `cli.py`, `selftest.py`, `README.md`, `vifx-broker.json`), `changelog.md` | **WORKING** - selftest ALL PASS; live capture `ok` (SELL 3690 / TP 3660 / SL 3720); compare pending M30 refresh |
| 2026-11-20 10:05 | **Phase E-L1 prompt-based news scorer built** (offline harness + Ollama client, no fine-tuning) | `brain/` (new, 10 files), `PLAN.md`, `AGENTS.md`, `changelog.md` | **CODE BUILT** — selftest PASS; heuristic baseline ~random (4h AUC 0.4999); VPS eval pending |
| 2026-11-19 16:20–16:30 | Phase D first backtests — **VOID**: news CSV misparsed (0 events), wrong modeling/window, guard preset had `EnableScalp=true` | `NewsCalendar.mqh`, `PhaseD_News_Guard.set`, `PatternBot.set`, `changelog.md` | **FIXED** — 7-field loader + 4-way CSV lookup + diagnostic; scalp OFF; regression still pending |
| 2026-11-19 — | **Phase D news layer implemented** (opt-in fundamental score 1.5:1 / 2:1 high-impact, 30/15-min blackout, pending cancel, CSV calendar export, tester support) | `PatternBot.mq5`, `NewsCalendar.mqh`, `NewsCalendarExport.mq5`, 6 `.set`, `PHASED_QUICKSTART.md` | **CODE COMPLETE** — compile 0 errors / 0 warnings; backtest + demo pending |
| 2026-11-19 — | Added 14 news inputs to every existing tester preset (all now 98/98 inputs explicit) | all `.set` presets, `PatternBot.set` | **FIXED** — no stale-state leak from new inputs |
| 2026-11-19 — | Corrected Phase D calendar API usage for this MQL5 build (importance from `MqlCalendarEvent`, values via Has*/Get*, times already in server time) | `NewsCalendar.mqh`, `NewsCalendarExport.mq5` | **FIXED** — both compile cleanly |
| 2026-11-19 14:48 | Root cause of the 1-day window found: `TicksMode=4` (real-ticks based) clamps dates to 2026-11-18 | `AGENTS.md`, terminal.ini (read only) | **DOCUMENTED** — set Modeling = "Every tick" first |
| 2026-11-19 14:46 | Preset fix worked (Core ON / Scalp OFF / Guard OFF) but window still 1-day real ticks | `PatternBot_Regression.csv`, tester log | **INCONCLUSIVE** — flat 1000.00; 10 SELL, 6 pending expired |
| 2026-11-19 14:46 | **Hardened guard-OFF regression preset** created (all 84 EA inputs explicit); auto-saved `PatternBot.set` neutralized | `PatternBot_Snipe_GuardOFF_Regression.set`, `PatternBot.set` | **FIXED** — one Load now clears stale Phase B/C state |
| 2026-11-19 14:43 | Second backtest — same stale scalp-only config repeated (guard OFF, flat 1000.00) | `PatternBot.csv`, tester log | **VOID** — preset Load did not reset new inputs |
| 2026-11-19 14:37 | Backtest reported by user — **VOID for Phase C** (scalp-only, guard OFF) | `PatternBot.csv`, tester log, `AGENTS.md` | **FLAT / INCONCLUSIVE** — 1000.00; 210 decisions all spread-blocked; no guard events |
| 2026-11-19 — | **Phase C baseline guard implemented** (daily entry cap, conviction bonus, best chance, hedge, loss/give-back guards, manual-exit discipline) | `PatternBot.mq5`, 2 `.set`, `PHASEC_QUICKSTART.md` | **CODE COMPLETE** — compile 0 errors / 0 warnings; backtest + demo pending |
| 2026-11-19 — | Documented per-model accuracy/AUC scores | `AGENTS.md`, `research/models/*.json` | **DOCUMENTED** — baseline ~0.502, long 0.5054, scalp 0.5050 |
| 2026-11-19 13:42 | Phase B SCALP_M5 backtest (1-day real ticks) | `PatternBot_Scalp.csv`, tester log | **FLAT / INCONCLUSIVE** — 1000.00; 210 decisions all spread-blocked (20 vs 50) |
| 2026-11-19 13:40 | Phase B LONG-only backtest (1-day real ticks, 2 runs) | `PatternBot_Long.csv`, tester log | **FLAT (expected)** — 1000.00; 46 BUY attempts, 0 votes ≥0.52, 0 fills |
| 2026-11-19 13:35 | **HYBRID first clean real-ticks backtest** (mode 6, $1k, 1 day) | `PatternBot_Hybrid.csv`, tester log | **PASS (architecture)** — 1453.50 USD (+45.35%); 2 core-SHORT fills; long/scalp 0 fills |
| 2026-11-19 13:30 | **Root cause of error 5004 found**: CRCRLF line endings in the 3 Phase B presets → normalized to LF | 3 Phase B `.set` | **FIXED** — ready to rerun |
| 2026-11-19 13:24 | Phase B HYBRID backtest attempt — OnInit error 5004 + stale override | 3 Phase B `.set`, docs | **VOID** — invalid log filename (see 13:30) |
| 2026-11-19 — | All three Phase B parity gates PASS; data.py drops forming bar to prevent M5 drift | `research/data.py`, `research/data/XAUUSD_M5.csv`, `changelog.md` | **PASS** — baseline 480 / long 480 / scalp 120 rows |
| 2026-11-19 — | Parity gates hardened (warmup skip) + cache refresh → baseline parity PASS | `research/parity.py`, `parity_long.py`, `parity_scalp.py`, 4 cache CSVs | **PASS** — 480 rows, 0 vote mismatches |
| 2026-11-19 — | **Phase B implementation** (modes 4–6, dual layers, 2 candidate models) | `PatternBot.mq5`, `research/*`, 3 `.set`, `PHASEB_QUICKSTART.md` | **CODE COMPLETE** — parity + backtests pending |
| 2026-11-19 09:33 | Real-ticks forward test (1-day window) | — | **INCONCLUSIVE** — flat 1,000; all 6 pending expired |
| 2026-11-19 09:24 + 09:25 | **$10k validation** SNIPE OOS (clean preset) | `PatternBot_Snipe_High10k_Clean.set` | **PASS** — 10,831.42 USD (+831.42 / +8.31%) |
| 2026-11-19 09:20 | $10k attempt — actually a repeat of OOS | — | **VOID** — deposit still $1,000, `OverrideThresholds=true` leaked |
| 2026-11-19 — | Hardened $10k forward-test preset created | `PatternBot_Snipe_High10k_Clean.set` | Ready; NOT loaded at 09:20 |
| 2026-11-19 07:31 | OOS run attempt 2026-08-01 → 11-18 | — | **VOID** — SCALP_M30 preset used, not SNIPE |
| 2026-11-19 07:33 | **OOS validation** SNIPE 2026-08-01 → 11-18 | `PatternBot_Snipe_Low1k_OOS.set` | **PASS** — 1,831.42 USD (+83.14%) |
| 2026-11-19 07:31 | Clean OOS preset created | `PatternBot_Snipe_Low1k_OOS.set` | Used at 07:33, passed |
| 2026-11-19 07:17 | Threshold 0.49/0.44 A/B (override active) | `PatternBot_Snipe_Thr_049_044.set` | **REJECTED** — 924.80 USD (−7.52%) |
| 2026-11-19 07:27 | Threshold 0.49/0.45 A/B | `PatternBot_Snipe_Thr_049_045.set` | **REJECTED** — 3,873.86 USD (−7.5% vs baseline) |
| 2026-11-19 07:25 | Threshold 0.50/0.45 A/B | `PatternBot_Snipe_Thr_050_045.set` | **REJECTED** — 3,979.56 USD (−5.0% vs baseline) |
| 2026-11-19 07:2x | Buy-only presets created | `PatternBot_Snipe_Thr_050_045.set`, `PatternBot_Snipe_Thr_049_045.set` | Tested at 07:25 / 07:27, both rejected |
| 2026-11-19 06:52 | Threshold 0.49/0.44 run | — | **VOID** — stale EA binary, no valid result |
| 2026-11-19 06:51 | `OverrideThresholds` input + banner, 3 presets, recompile | `PatternBot.mq5`, 3 `.set` files | 0 errors; override verified at 07:17 |
| 2026-11-19 06:41–06:45 | Baseline model restored & reproduced | `PatternModel.mqh`, both `.ex5` | **PASS** — 4,189.76 USD (+318.98%) |
| 2026-11-19 06:31 | Balanced candidate backtest | `PatternModel.mqh` (`c2c5e6be1c25213f`) | **FAILED** — flat 1,000 USD, 0 decisions |
| 2026-11-19 06:25–06:38 | Colab tooling, history refresh, parity | `research/*`, `ColabTrain.ipynb`, `research_colab.zip`, `DumpFeatures.mq5` | Parity PASS on candidate |
| 2026-11-18 17:02 | SNIPE mode (+318.98% baseline) | `PatternBot.mq5`, `PatternFeatures.mqh` | Validated baseline `52cb3372828cca11` |
| 2026-11-18 07:49 | FOK filling required | tester settings | IOC fails, FOK works |

## Review index

- 06:29:59 — Python bot `bot.log` / `transactions.csv` (bot not running)
- 07:47 / 07:49 — Tester $10k, IOC / FOK filling comparison
- 15:37 — Tester $1k, SHORT_TERM baseline (blow-up, `No money`)
- 16:13 — Tester $1k, SHORT_TERM with stale forced input
- 16:16 — Tester $1k, SCALP_M30 preset (all signals spread-blocked)
- 16:17 — log re-check (no new run after tuning)
- 16:30 — Tester $1k, tuned scalp (`UsePreset=false`, spread 60)
- 17:02 — Tester $1k, SNIPE (`StrategyMode=1`)

## 2026-11-18 — Python bot log review

- **Source:** `MQL5/Scripts/Python/bot.log`, `transactions.csv`
- No `python.exe` process was running. Both files last written at `2026-11-18 06:29:59`.
- Final log line: `[STOP][XAUUSD]` after a short `START`/`STOP` cycle (`trading ON` → `STOP` one second later).
- **Conclusion:** the Python bot was not running; something starts and immediately exits it.

## 2026-11-18 — Strategy Tester log review (07:47 and 07:49 runs)

- **Source:** `...\Tester\D0E8209F77C8CF37AD8BF550E51FF075\Agent-127.0.0.1-3000\logs\20261118.log`
- Both: $10,000 deposit, leverage 1:100, `2026-01-01 → 2026-11-17`, XAUUSD M30, generated ticks.
- 07:47 — `InpFillingMode=0` (IOC): final balance `10,000.00`, orders failed with `Unsupported filling mode`.
- 07:49 — `InpFillingMode=1` (FOK): final balance `12,286.02` (+22.86%).
- **Conclusion:** FOK is required for this broker; IOC fails. Modeling was generated ticks, so fidelity is low.

## 2026-11-18 — Strategy Tester log review (15:37 run)

- **Source:** same tester log + `Agent-...\MQL5\Files\PatternBot.csv`
- $1,000 deposit, `2026-01-01 → 2026-08-01`, `StrategyMode=2` SHORT_TERM, FOK, `UseCostFilter=false`, `MinNetRewardUSD=5.0`.
- Final balance `111.50` (−88.85%). 16 orders filled, 429 rejected with retcode `10019 / No money`.
- 446 SELL decisions vs 1 BUY → confirms the one-sided signal bias noted in AGENTS.md.
- **Conclusion:** the failure was position sizing/margin (0.1 lot needs ~$150 margin) plus the short-only signal, not the model.

## 2026-11-18 — EA source change and compile

- Added `AutoNetRewardPercent` (default `0.5`, % of account equity) to `PatternBot.mq5`.
- `MinNetRewardUSD` is now a force override: `0.0` = auto from equity, `>0` = fixed USD value.
- `EffectiveMinNetRewardUSD()` falls back to balance when equity is unavailable; `COST_SKIP` rows now log `min=` and `auto`/`forced`.
- Compiled with MetaEditor: `Result: 0 errors, 0 warnings`; `PatternBot.ex5` rebuilt at 15:48.
- Pre-backtest parity check: `research.parity` PASS (480 dump rows, 0 vote mismatches).
- Strategy-layer change only — no feature-parity rerun required.

## 2026-11-18 — Tester presets created

- Location: `MQL5\Profiles\Tester\`
- `PatternBot_High10k.set` — deposit 10,000, `StrategyMode=2` SHORT_TERM (validated baseline), auto min reward $50.
- `PatternBot_Low1k.set` — deposit 1,000, `StrategyMode=0` SCALP_M30 preset, auto min reward $5.
- `PatternBot_1k.set` — earlier low-balance version, superseded.
- Note: initial deposit is a Settings-tab value and is **not** stored in a `.set` file.

## 2026-11-18 — Strategy Tester log review (16:13 run)

- $1,000 deposit, `StrategyMode=2` SHORT_TERM, `AutoNetRewardPercent=0.5` present but `MinNetRewardUSD=5.0` forced, `UseCostFilter=false`.
- Final balance `111.50` again — identical to the 15:37 run.
- **Conclusion:** old input values were loaded; the auto-reward input was not actually in effect.

## 2026-11-18 — Strategy Tester log review (16:16 run)

- $1,000 deposit, `StrategyMode=0` SCALP_M30 preset ON, FOK, `UseCostFilter=true`, auto min reward `$5.00` (banner confirmed `auto 0.50% equity`).
- Final balance `1,000.00` — no trades taken.
- `PatternBot.csv` counts: `VOTE 18,684`, `NO_TRADE 6,361`, `DECISION 447`, `COST_SKIP 447`, `ORDER_FILLED 0`, `ORDER_REJECTED 0`.
- All 447 skips were `max_spread=20, spread=50`.
- **Conclusion:** SCALP_M30 hardcodes `MaxSpreadPoints=20` in `ApplyPreset()`; the lower `MaxSpreadPoints` input is ignored while `UsePreset=true`. Auto min-reward calculation works correctly.

## 2026-11-18 — Tuning action

- Created `PatternBot_Low1k_wide_spread.set`: `UsePreset=false`, manual SCALP_M30 values (SL 5 / TP 10, FreshnessX 0.3, RequireFastTF=true, cooldown 1, max 5/day, trailing 2, BE 3, max hold 4), `MaxSpreadPoints=60`, cost filter ON, auto min reward $5, lot 0.1, FOK.
- Log re-checked at 16:17: no new tester run yet (last run still the 16:16 SCALP_M30 run).
- **Next step:** rerun `2026-01-01 → 2026-08-01` with $1,000 and this preset, then review the log and append the result here.

## 2026-11-18 — Strategy Tester log review (16:30 tuned low-balance run)

- **Source:** same tester log + `Agent-...\MQL5\Files\PatternBot.csv`
- Inputs: $1,000 deposit, leverage 1:100, `2026-01-01 → 2026-08-01`, generated ticks,
  `StrategyMode=0`, `UsePreset=false`, SL 5 / TP 10, FreshnessX 0.3, RequireFastTF=true,
  cooldown 1, max 5 trades/day, `MaxSpreadPoints=60`, trailing 2, BE 3, max hold 4,
  cost filter ON, auto min reward $5, lot 0.1, FOK.
- **Final balance: 133.80 USD** (−86.62%).
- `PatternBot.csv` counts: `VOTE 18,684`, `NO_TRADE 6,361`, `DECISION 447`
  (446 SELL / 1 BUY), `ORDER_FILLED 279` (278 SELL / 1 BUY), `ORDER_REJECTED 23`
  (all `No money`), `SKIPPED 145` (144 `max_trades_per_day=5`, 1 already-open position),
  `SL_MODIFIED 7,455`, `COST_SKIP 0`.
- Tester log exits: **260 stop-loss triggers vs 19 take-profit triggers** (~6.8% TP rate;
  a 1:2 payoff needs >33% wins). Early trades show SL being pulled to just above entry
  by trailing/break-even, then stopped out.
- **Conclusion:** widening the spread filter worked — orders now fill — but the exit
  settings lose badly at 0.1 lot on a $1k account. The signal is still ~100% short.
  Next tuning should target exits (disable trailing/BE or widen SL) and/or use MODE_SNIPE
  for the bias comparison; a retrain is not indicated by account size.

## 2026-11-18 — Preset matrix created

- Added four tester presets in `MQL5/Profiles/Tester/`:
  - `PatternBot_Scalp_Low1k.set` / `PatternBot_Scalp_High10k.set` — `UsePreset=false`,
    SL 5 / TP 10, freshness 0.3, fast TF required, cooldown 1, max 5/day, spread 60,
    trailing and break-even OFF, max hold 4, cost filter ON (auto min $5 / $50).
  - `PatternBot_Snipe_Low1k.set` / `PatternBot_Snipe_High10k.set` — `UsePreset=true`,
    `StrategyMode=1`, SL 10 / TP 30, pending limit at BB middle, cost filter OFF to match
    the earlier baseline.
- `PatternBot_High10k_Snipe.set` is an earlier equivalent of `PatternBot_Snipe_High10k.set`.
- `AGENTS.md` updated with the new preset list.

## 2026-11-18 — Strategy Tester log review (17:02 low-balance SNIPE run)

- **Source:** same tester log + `Agent-...\MQL5\Files\PatternBot.csv`
- Inputs: $1,000 deposit, leverage 1:100, `2026-01-01 → 2026-08-01`, generated ticks,
  `StrategyMode=1` SNIPE, `UsePreset=true`, SL 10 / TP 30, pending limit at M30 BB middle,
  cost filter OFF, lot 0.1, FOK.
- **Final balance: 4,189.76 USD** (+318.98%).
- `PatternBot.csv`: `VOTE 18,684`, `NO_TRADE 6,361`, `DECISION 447`
  (446 SELL / 1 BUY), `PENDING_SET 241`, `PENDING_FAILED 69` (all retcode `10015`,
  invalid price), no `No money` rejections.
- Tester log: 130 deals (~65 round trips), 25 take-profit triggers vs 40 stop-loss
  triggers (~38.5% win rate — above the ~25% breakeven for a 1:3 payoff).
- **Conclusion:** SNIPE is strongly profitable on this range, but the direction split is
  essentially identical to SHORT_TERM (446 SELL / 1 BUY). Per AGENTS.md this confirms the
  one-sided bias is in the **signal**, not the execution layer. Further work, if any, must
  go through the full promotion gate (Colab -> parity PASS -> recompile -> walk-forward /
  OOS backtest), never a blind model swap.

## 2026-11-18 — Planned challenger retrain

- `AGENTS.md` updated with the completed SNIPE bias investigation and the plan to train a
  controlled 2026-regime challenger this evening using refreshed 4-year M30/H1 + 8-year W1 history.
- Tuning focus: short-only vote imbalance; keep the 12-feature/label contract and Python↔MQL5 parity.
- Promotion gate unchanged: Colab training → `DumpFeatures.mq5` → `research.parity` PASS →
  recompile both EAs → walk-forward + out-of-sample backtest → promote only if it passes.
  `PatternModel-old.mqh` remains the rollback copy.

## 2026-11-19 05:59 — Challenger training preparation (no model promoted)

- **Source:** `AGENTS.md` planned retrain + local diagnostic run on `research/data/*.csv`
  (M30/H1 2022-11-21→2026-11-18, D1 2024-11-19→2026-11-18, W1 2018-11-25→2026-11-15).
- **Action 1 — rollback fixed:** copied validated `MQL5/Include/PatternModel.mqh`
  (hash `52cb3372828cca11`) to `PatternModel-old.mqh`. The old file was the neutral stub.
- **Action 2 — threshold alignment:** `research/config.py` and `MQL5/Scripts/DumpFeatures.mq5`
  now use 0.55/0.45, matching `PatternBot.mq5` presets, so parity vote checks reflect EA behavior.
  Model, 12 features and label definition unchanged.
- **Action 3 — tooling:** added `--diagnose` / `--diagnose-only` (read-only label/AUC/vote
  report) and `--balanced` (stratified up/down sampling per TF) to `research.train` and
  `research.colab_trainer`; added `research.data --only` so M30/H1/D1 can be refreshed without
  shrinking the 8-year W1 cache; `ColabTrain.ipynb` now has a separate diagnostics cell before
  the balanced training cell. `research_colab.zip` regenerated at 05:58 with current code/CSVs.
- **Finding (diagnose, unbiased sampling, 12,450 samples):** base rate 0.4747 up / 0.5253 down;
  logistic AUC 0.5007; GBM holdout AUC 0.4965, pred_mean 0.481 vs actual 0.476; vote split
  @0.60/0.40 = 9 BUY / 27 SELL / 3077 ABSTAIN, @0.55/0.45 = 49 BUY / 456 SELL / 2608 ABSTAIN.
  Labels are nearly balanced and the model has no holdout edge, so the 446 SELL / 1 BUY live
  bias is driven by the P(up) distribution against thresholds, not by label imbalance.
  Balanced sampling alone is unlikely to fix it; calibration/threshold tuning is the next lever.
- **Smoke test:** `research.train --balanced --no-walk --max-per-tf 6000` produced hash
  `10ed30f291c00fc7`, `export verification = 0` (temp file, **not** promoted). py_compile and
  notebook JSON checks pass. MT5 was not running, so history was NOT re-downloaded; D1 remains
  ~2 years. Refresh with `research.data --download --years 4 --only M30 H1 D1` before the run.
- **Next action:** run the two Colab cells (diagnose → `--balanced`), review the direction split,
  then follow the full promotion gate. Do not copy any downloaded `.mqh` into `MQL5/Include/`
  until the rollback, recompile, `DumpFeatures.mq5` + parity PASS and backtests are complete.

## 2026-11-19 06:05 — History refresh retry (MT5 now running)

- **Source:** live MT5 terminal (PID 39264, started 05:55), `research/data/*.csv`.
- **Action:** `research.data --download --years 4 --only M30 H1 D1` succeeded.
  M30 46,787 bars / H1 23,398 / D1 1,033 (previously 516), all `2022-11-21 → 2026-11-19`.
  W1 left untouched at 417 bars, `2018-11-25 → 2026-11-15` (~8 years). `research_colab.zip`
  regenerated again (1.23 MB) with the refreshed CSVs.
- **Re-diagnosis:** 12,967 samples, base rate 0.4696 up / 0.5304 down; logistic AUC ~0.50;
  GBM holdout AUC 0.5022, pred_mean 0.475 vs actual 0.465; votes @0.60/0.40 = 1 BUY / 65 SELL /
  3,176 ABSTAIN, @0.55/0.45 = 35 BUY / 530 SELL / 2,677 ABSTAIN.
- **Conclusion unchanged:** labels are near-balanced and holdout AUC ~random; the short bias is a
  probability/threshold artifact. Balanced sampling alone is unlikely to fix it. Model not
  touched; full promotion gate still required for any candidate.

## 2026-11-19 06:27 — Balanced candidate installed; parity PASS (gate NOT complete)

- **Source:** `MQL5/Files/features_dump.csv` (480 rows, written 06:26:41) + user-provided
  `research.parity` output. Thresholds now aligned at 0.55/0.45 across config, dump and EA.
- **Installed model:** `MQL5/Include/PatternModel.mqh` is now the Colab balanced challenger,
  hash `c2c5e6be1c25213f`, 40 trees, LR 0.08, `PM_INIT = -0.00077` (≈50/50 base rate, confirming
  balanced sampling). The validated baseline (`52cb3372828cca11`) was found in
  `MQL5/Include/Backup/PatternModel-old.mqh` and `-old2.mqh`; a copy was restored to the
  documented rollback path `MQL5/Include/PatternModel-old.mqh` (both Backup files left intact).
- **Parity result:** 480 dump rows; all 12 features within 5.0e-11; 0 vote mismatches;
  `RESULT: PASS - MQL5 and Python agree`.
- **Interpretation:** parity confirms the 12 features and vote logic are identical between MQL5
  and Python. It says nothing about profitability or direction balance.
- **Still required before promotion:** walk-forward + out-of-sample backtests of SHORT_TERM and
  SNIPE with this candidate, comparing the trade-direction distribution against the 446 SELL /
  1 BUY baseline, plus a demo forward test. Live trading is ON by default — do not run this
  candidate on a live account until the gate passes; otherwise restore the baseline and recompile.

## 2026-11-19 06:31 — Backtest review: balanced candidate FAILS (0 trades)

- **Source:** `...\Tester\D0E8...\Agent-127.0.0.1-3000\logs\20261119.log`, terminal
  `Tester\logs\20261119.log`, and `Agent-...\MQL5\Files\PatternBot.csv` (25,493 rows, UTF-16).
- **Run parameters:** `PatternBot_Snipe_Low1k.set`, XAUUSD M30, `2026-01-01 → 2026-08-01`,
  deposit $1,000, leverage 1:100, generated ticks, FOK, cost filter OFF, thresholds 0.55/0.45,
  `StrategyMode=1`, `UsePreset=true`. EA banner confirms **model hash `c2c5e6be1c25213f`**
  (balanced challenger) was compiled into `PatternBot.ex5`.
- **Result:** `final balance 1000.00 USD` — zero trades. `DECISION 0`, `PENDING_SET 0`,
  `ORDER_FILLED 0`, `ORDER_REJECTED 0`; only `VOTE 18,684`, `NO_TRADE 6,808`, `START 1`, `STOP 1`.
- **Vote detail:** `VOTE` rows by TF = M30 6,658 / H1 6,624 / D1 5,402 / **W1 0**;
  p_up min 0.3158, max 0.6070, mean 0.4956; BUY votes (>0.55) 136, SELL votes (<0.45) 475,
  abstain 18,073. `NO_TRADE` vote-count pairs peak at 2 (max 2 BUY or 2 SELL in any bar), so
  quorum 3 was never reached.
- **Structural note:** the tester cache has only 53 weekly bars; `VoteForTF()` returns 0 when
  `CopyRates(...) < PF_BARS` (240), so W1 never votes and quorum 3 effectively requires
  unanimity of M30/H1/D1. The 11/18 logs show the same W1 limitation in the baseline runs, so
  this is not caused by the candidate — but it makes the system fragile.
- **Verdict:** the balanced model compressed P(up) toward 0.5 and eliminated the simultaneous
  3-TF SELL votes that produced 446 decisions / +318.98% with the baseline. **Candidate FAILS
  the promotion gate** — do not use it live. It confirms the earlier diagnosis: label balancing
  is not the lever; the problem is threshold/calibration of the probability distribution.
- **Action required:** restore `PatternModel-old.mqh` (`52cb3372828cca11`), recompile both EAs,
  and re-run the same SNIPE test to confirm the baseline is reproduced. Then evaluate a
  threshold/calibration candidate (e.g. symmetric thresholds closer to 0.5) through the full gate.

## 2026-11-19 06:46 — Baseline restored and reproduction confirmed
- **Source:** `...\Tester\...\Agent-127.0.0.1-3000\logs\20261119.log` (runs at 06:41, 06:44,
  06:45) and `Agent-...\MQL5\Files\PatternBot.csv` (25,803 rows, last run at 06:45:34).
- **Action:** active `MQL5/Include/PatternModel.mqh` restored to baseline hash `52cb3372828cca11`;
  both EAs recompiled. EA banner in all three runs shows `Model hash : 52cb3372828cca11`, so no
  stale `.ex5` was used.
- **Result:** all three runs returned **`final balance 4189.76 USD`** on $1,000
  (**+318.98%**) — an exact reproduction of the 2026-11-18 17:02 baseline SNIPE run.
  `PatternBot.csv`: `VOTE 18,684`, `NO_TRADE 6,361`, `DECISION 447` (446 SELL / 1 BUY),
  `PENDING_SET 241`, `PENDING_FAILED 69` (retcode 10015 invalid price) — also identical.
- **Vote comparison** (same data/preset, only the model differs):

  | model | p_up mean / range | BUY votes (>0.55) | SELL votes (<0.45) | abstain |
  |---|---|---|---|---|
  | baseline `52cb...` | 0.4631 / 0.3797–0.7025 | 460 | 7,956 | 10,268 |
  | balanced `c2c5...` | 0.4956 / 0.3158–0.6070 | 136 | 475 | 18,073 |

- **Conclusion:** the baseline is confirmed good and remains live. The balanced challenger is
  rejected: it suppressed 94% of SELL votes and all quorum decisions. The signal bias is a
  threshold/calibration property of the probability distribution, not a label-balance problem.
  A future challenger should vary thresholds (e.g. symmetric 0.52/0.48) or calibration while
  keeping this baseline model, and still pass the full gate.

## 2026-11-19 06:51 — Threshold experiment prepared on the baseline model (no retrain)
- **Source of candidate values:** `decision_sim.py` over the 18,684 VOTE rows in the reproduced
  baseline `PatternBot.csv` (hash `52cb3372828cca11`), quorum 3 with M30/H1/D1 (W1 has no votes
  in the tester cache). p_up percentiles: p10 0.4302, p25 0.4378, p50 0.4561, p75 0.4801,
  p90 0.5055, mean 0.4631. Baseline 0.55/0.45 → 1 BUY / 446 SELL decisions.
- **EA change:** `PatternBot.mq5` gains `input bool OverrideThresholds = false`. When true,
  `ApplyPreset()` uses `BuyThreshold`/`SellThreshold` even with `UsePreset=true`, so SNIPE's
  pending-order execution and all exits stay identical to the validated baseline. (Using
  `UsePreset=false` instead would force `eff_SnipePending=false` and invalidate the A/B.)
  OnInit banner now appends `(OVERRIDE)` when active.
- **New tester presets** in `MQL5/Profiles/Tester/`, all from `PatternBot_Snipe_Low1k.set`
  with `OverrideThresholds=true`, `UsePreset=true`, `StrategyMode=1`, cost filter OFF:
  - `PatternBot_Snipe_Thr_049_044.set` — 0.49/0.44, simulated 66 BUY / 75 SELL (**primary**).
  - `PatternBot_Snipe_Thr_050_044.set` — 0.50/0.44, simulated 50 BUY / 75 SELL.
  - `PatternBot_Snipe_Thr_050_0435.set` — 0.50/0.435, simulated 50 BUY / 25 SELL.
- **Compile:** `PatternBot.mq5` recompiled via metaeditor64 CLI — 0 errors, 0 warnings,
  `PatternBot.ex5` updated 06:51:06. Model file unchanged (`52cb3372828cca11`); no parity
  impact because feature/vote extraction code was not touched.
- **Next:** user runs the three presets on XAUUSD M30, 2026-01-01 → 2026-08-01, $1,000,
  generated ticks, FOK; verify banner shows `(OVERRIDE)` and hash `52cb3372828cca11`, then
  compare direction split and final balance against baseline +318.98% (446 SELL / 1 BUY).
  Promote only if a candidate keeps or improves profitability and materially reduces the
  one-sided bias; then align `research/config.py` + `DumpFeatures.mq5` and rerun parity.

## 2026-11-19 06:52 — Threshold run INVALID: tester used a stale EA binary
- **Source:** `...\Agent-...\logs\20261119.log` run starting 06:52:01 and terminal
  `Tester\logs\20261119.log` (`"PatternBot.ex5" AVX2` sent 06:51:59 / 06:52:01).
- **Observed:** tester inputs show `BuyThreshold=0.49`, `SellThreshold=0.44` (preset values were
  loaded), but the EA's own input block **does not list `OverrideThresholds` at all**, the OnInit
  banner says `Thresholds : BUY > 0.55  SELL < 0.45` with no `(OVERRIDE)`, and final balance is
  exactly the baseline `4189.76 USD`. `PatternBot.csv` also shows the baseline 25,803 rows.
- **Diagnosis:** the running terminal (started 05:55) had the pre-edit EA cached in the Strategy
  Tester. `PatternBot.ex5` on disk was rebuilt at 06:51:06 (67,882 bytes, down from 68,690), but
  the tester kept the old parameter list, so the new `OverrideThresholds` input was silently
  dropped from the loaded `.set` and `ApplyPreset()` still applied 0.55/0.45. This is a stale
  binary/session issue, **not** a failed strategy test — no result can be drawn from this run.
- **Action:** re-select the EA in the Strategy Tester (choose another Expert, then PatternBot)
  or restart the terminal so the new `.ex5` is loaded; load the preset again; confirm the input
  list contains `OverrideThresholds=true` and the banner shows `(OVERRIDE)` before starting.
- **Do not** treat the 06:52 run as evidence about threshold 0.49/0.44.

## 2026-11-19 07:17 — Threshold 0.49/0.44 FAILS: balanced decisions, -7.52% balance
- **Source:** `...\Agent-...\logs\20261119.log` and terminal `Tester\logs\20261119.log`, run
  07:17:30; `Agent-...\MQL5\Files\PatternBot.csv` (25,591 rows). EA banner confirmed
  `Thresholds : BUY > 0.49  SELL < 0.44  (OVERRIDE)` and hash `52cb3372828cca11`, so the
  override was genuinely active this time.
- **Run parameters:** `PatternBot_Snipe_Thr_049_044.set`, XAUUSD M30,
  2026-01-01 → 2026-08-01, $1,000, generated ticks, FOK, cost filter OFF.
- **Result:** `final balance 924.80 USD` (**-7.52%**) vs baseline 4,189.76 (+318.98%).
- **Decisions:** `DECISION 141` = **66 BUY / 75 SELL** (simulation predicted 66/75 exactly),
  vs baseline 447 = 1 BUY / 446 SELL. `PENDING_SET 83`, `PENDING_FAILED 15`, only
  **16 filled trades** in the deal log (4 BUY / 12 SELL).
- **Trade breakdown:** BUY 4/4 STOPPED OUT, gross -39.79 USD. SELL 4 TP / 8 SL, gross
  +40.27 USD. Total gross +0.48 USD; the -75.20 net is commissions/swaps (~4.7 USD/trade).
  Every added BUY limit that filled was stopped out; loosening BUY did not create winners.
- **Interpretation:** changing BOTH thresholds simultaneously removed 83% of the winning SELL
  decisions (446 → 75) while the new BUY votes were all losers. The baseline's edge lives in
  high-conviction SELL votes (p < 0.45); 0.44 cut most of them. Threshold tuning is a viable
  lever but the A/B was confounded — need to change ONE side at a time.
- **New presets created** to isolate the buy side while preserving the baseline SELL edge:
  `PatternBot_Snipe_Thr_050_045.set` (BUY 0.50 / SELL 0.45; simulation: 50 BUY / 446 SELL)
  and `PatternBot_Snipe_Thr_049_045.set` (BUY 0.49 / SELL 0.45). Test 0.50/0.45 first;
  the baseline's 446 SELL decisions remain intact, so any P&L delta comes only from added buys.
- **Verdict:** 0.49/0.44 rejected. No model or config change; baseline remains active.

  | Metric | Baseline 0.55/0.45 | Candidate 0.49/0.44 |
  |---|---|---|
  | Final balance | 4,189.76 USD (+318.98%) | 924.80 USD (−7.52%) |
  | Decisions (BUY / SELL) | 447 (1 / 446) | 141 (66 / 75) |
  | Filled trades | not logged in CSV | 16 (4 BUY / 12 SELL) |
  | BUY outcome | — | 4/4 SL, −39.79 USD gross |
  | SELL outcome | profitable | 4 TP / 8 SL, +40.27 USD gross |
  | Total gross P&L | — | +0.48 USD (net −75.20 after costs) |

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | `OverrideThresholds` input + banner | `PatternBot.mq5` | Compiled, verified `(OVERRIDE)` at 07:17 |
  | Threshold A/B 0.49/0.44 | `PatternBot_Snipe_Thr_049_044.set` | **Rejected** |
  | Buy-only presets (SELL stays 0.45) | `PatternBot_Snipe_Thr_050_045.set`, `PatternBot_Snipe_Thr_049_045.set` | Tested at 07:25 / 07:27, both rejected |

## 2026-11-19 07:25 + 07:27 — Buy-only threshold A/B tests: both FAIL
- **Source:** `...\Agent-127.0.0.1-3000\logs\20261119.log` (runs 07:25:05 and 07:27:40) and
  `Agent-...\MQL5\Files\PatternBot.csv` (25,832 rows, last run 07:27). Both EA banners confirmed
  `(OVERRIDE)` plus hash `52cb3372828cca11`, so the threshold input was genuinely active in both.
- **Run parameters:** XAUUSD M30, 2026-01-01 → 2026-08-01, $1,000, generated ticks, FOK,
  `OverrideThresholds=true`, `UsePreset=true`, `StrategyMode=1`, cost filter OFF. Only
  `BuyThreshold` varied (SELL stayed at the validated 0.45).
- **Key finding:** the SELL side is **byte-for-byte identical** in all three runs — 446 SELL
  decisions, 64 SELL trades, 25 TP / 39 SL, +358.69 price units gross. Every extra BUY trade is
  an instant loser, and the balance loss is almost exactly (extra BUYs × ~10 price units × 10
  USD/price-unit for 0.1 lot) plus costs.

  | Metric | Baseline 0.55/0.45 | 0.50/0.45 (07:25) | 0.49/0.45 (07:27) |
  |---|---|---|---|
  | Final balance | **4,189.76 USD** (+318.98%) | 3,979.56 USD (+297.96%) | 3,873.86 USD (+287.39%) |
  | vs baseline | — | −210.20 USD (−5.0%) | −315.90 USD (−7.5%) |
  | DECISION (BUY / SELL) | 447 (1 / 446) | 496 (50 / 446) | 512 (66 / 446) |
  | Trades (BUY / SELL) | 65 (1 / 64) | 67 (3 / 64) | 68 (4 / 64) |
  | BUY outcome | 1 SL, −9.70 | 3 SL, −29.72 | 4 SL, −39.79 |
  | SELL outcome | 25 TP / 39 SL, +358.69 | identical | identical |
  | Gross P&L (price units) | +348.99 | +328.97 | +318.90 |

- **Verdict:** both candidates **REJECTED**. Lowering the BUY threshold adds only losing longs;
  the model has a genuine bearish edge in this sample and no buy-side threshold makes it
  profitable. The one-sided signal is not a threshold artifact to be tuned away — 0.55 already
  admits the minimum (1) of the losing BUY trades. Keep baseline 0.55/0.45; do not test the
  0.50/0.44 or 0.50/0.435 presets (tightening SELL already proved harmful at 0.49/0.44).
- **Next decision:** either accept the short-only edge and move to out-of-sample validation
  (2026-08-01 → 2026-11-18), or test a **hard short-only** variant (e.g. BUY 0.99 / SELL 0.45)
  that simply removes the single losing BUY — worth at most ~+97 USD, not a bias fix.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | 0.50/0.45 buy-only A/B | `PatternBot_Snipe_Thr_050_045.set` | Rejected (3,979.56) |
  | 0.49/0.45 buy-only A/B | `PatternBot_Snipe_Thr_049_045.set` | Rejected (3,873.86) |
  | Model / EA / parity | none | Unchanged — baseline `52cb3372828cca11` remains active |

## 2026-11-19 07:31 — OOS attempt VOID: SCALP preset used instead of SNIPE
- **Source:** `...\Agent-...\logs\20261119.log` run 07:31:01 (period 2026-08-01 → 2026-11-18)
  and `Agent-...\MQL5\Files\PatternBot.csv` (13,224 rows, 4.15 MB).
- **Observed inputs:** `StrategyMode=0` (**SCALP_M30**), `UsePreset=true`, `BuyThreshold=0.55`,
  `SellThreshold=0.45`, `OverrideThresholds=true` (carried over from the previous threshold run),
  `UseCostFilter=true`. EA banner: `Mode : SCALP_M30`, `SL/TP 5.00/10.00`, `Freshness 0.30`,
  `Snipe limit : OFF`, `Cost filter : ON`. Model hash `52cb3372828cca11`.
- **Result:** `final balance 1000.00 USD`, flat. CSV: `VOTE 9,617`, `NO_TRADE 3,406`,
  `DECISION 100` (all SELL), `PENDING_SET 0`, `ORDER_FILLED 0` — the scalp cost/spread filters
  blocked every signal.
- **Diagnosis:** the wrong `.set` was loaded (a SCALP preset). MT5 also preserves inputs not
  present in the loaded `.set`, which is why `OverrideThresholds=true` survived; it was harmless
  here because thresholds were 0.55/0.45, but it is a general trap when switching presets.
- **No conclusion about out-of-sample performance can be drawn from this run.**
- **Fix:** new preset `MQL5/Profiles/Tester/PatternBot_Snipe_Low1k_OOS.set` — identical to the
  validated SNIPE preset plus an explicit `OverrideThresholds=false` line, so stale threshold
  state cannot leak in. Re-run 2026-08-01 → 2026-11-18, $1,000, generated ticks, FOK; banner must
  read `Mode : SNIPE`, `Snipe limit : ON`, no `(OVERRIDE)`.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | OOS attempt with wrong preset | — | Void (SCALP mode, flat 1,000) |
  | Explicit-clean OOS preset | `PatternBot_Snipe_Low1k_OOS.set` | Created, pending test |

## 2026-11-19 07:33 — Out-of-sample validation PASS (SNIPE, baseline model)
- **Source:** `...\Agent-127.0.0.1-3000\logs\20261119.log` run 07:33:27 (period 2026-08-01 →
  2026-11-18) and `Agent-...\MQL5\Files\PatternBot.csv` (13,200 rows, 4.15 MB).
- **Run parameters:** XAUUSD M30, 2026-08-01 → 2026-11-18, $1,000 deposit, generated ticks,
  FOK filling, `StrategyMode=1` (SNIPE), `UsePreset=true`, `OverrideThresholds=false`,
  thresholds 0.55/0.45, model hash `52cb3372828cca11`. Banner confirmed `Mode : SNIPE`,
  `Snipe limit : ON`, **no `(OVERRIDE)`** — valid run.
- **Result:** `final balance 1831.42 USD` = **+83.14%** on $1,000. The signal generalizes
  out-of-sample and remains profitable after costs.

  | Metric | In-sample 2026-01-01 → 08-01 | Out-of-sample 2026-08-01 → 11-18 |
  |---|---|---|
  | Final balance | 4,189.76 USD (+318.98%) | **1,831.42 USD (+83.14%)** |
  | Model / thresholds | `52cb3372828cca11` / 0.55/0.45 | same |
  | DECISION | 447 (1 BUY / 446 SELL) | 100 (**0 BUY / 100 SELL**) |
  | Vote pairs | buy=0/sell=3 (446), buy=3/sell=0 (1) | buy=0/sell=3 (100) |
  | PENDING_SET / PENDING_FAILED | — | 60 / 16 |
  | Filled trades | 65 (1 BUY / 64 SELL) | 15 (all SELL) |
  | Trade outcome | 25 TP / 39 SL + 1 BUY SL | 6 TP / 9 SL |
  | Gross P&L (price units) | +348.99 | +90.53 |
  | Vote TFs | M30/H1/D1 (W1 0) | M30 3,429 / H1 3,412 / D1 2,776 (W1 0) |

- **Findings:**
  - Direction bias persists out-of-sample: 100/100 SELL decisions. In-sample was 446/447 SELL.
    The strategy is effectively short-only in both regimes, confirming the bearish edge is not
    an in-sample artifact of the tested window.
  - W1 still casts no votes (only ~53 weekly bars in cache < `PF_BARS` 240), so quorum 3 means
    unanimity of M30/H1/D1. OOS vote counts confirm M30/H1/D1 all voted, W1 = 0.
  - 16 `PENDING_FAILED` events (pending BUY/SELL LIMIT at the M30 Bollinger middle not filled
    before expiry) vs 60 set — normal SNIPE execution behavior, already present in-sample.
  - Profit is smaller and trade count lower than in-sample, consistent with a shorter window
    (~3.5 months) and a different price regime; the edge holds.
- **Verdict:** baseline model `52cb3372828cca11` with 0.55/0.45 passes out-of-sample validation.
  Combined with the earlier in-sample result and the failed challenger/threshold experiments,
  the baseline remains the validated configuration. No promotion or change needed.
- **Next decision:** move to higher-balance ($10k) testing or a demo forward test; do not
  retrain unless a deliberate, controlled challenger is requested through the full gate.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | OOS validation run (SNIPE, clean preset) | `PatternBot_Snipe_Low1k_OOS.set` | **PASS** — 1,831.42 USD (+83.14%) |
  | Model / EA / config | none | Unchanged — baseline `52cb3372828cca11` remains active |

## 2026-11-19 — Next-step prep: hardened $10k SNIPE preset
- **Context:** with in-sample and OOS validation both PASS, the next step is higher-balance
  ($10k) testing or a demo forward test. No code/model changes are pending.
- **Finding:** the existing `PatternBot_Snipe_High10k.set` had the correct signal config
  (SNIPE, `UsePreset=true`, 0.55/0.45, 0.1 lot, cost filter OFF) but **no explicit
  `OverrideThresholds` line**. Per the VOID 07:31 lesson, MT5 retains inputs absent from a
  `.set`, so a stale `OverrideThresholds=true` could leak into the run.
- **Action:** created `PatternBot_Snipe_High10k_Clean.set` — byte-identical to the validated
  $10k preset plus an explicit `OverrideThresholds=false` line and a banner-verification note.

  | Setting | Value | Check |
  |---|---|---|
  | StrategyMode / UsePreset | 1 (SNIPE) / true | banner `Mode : SNIPE` |
  | Thresholds | 0.55 / 0.45 | no `(OVERRIDE)` in banner |
  | OverrideThresholds | **false (explicit)** | prevents stale-input leak |
  | Lot / cost filter | 0.1 / OFF | matches validated baseline |
  | Deposit | $10,000 (Settings tab, not stored in `.set`) | set manually in tester |

- **Banner to verify before trusting the run:** `Mode : SNIPE`, `Snipe limit : ON`,
  `Thresholds : BUY > 0.55  SELL < 0.45` (no `(OVERRIDE)`), `Model hash : 52cb3372828cca11`.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Hardened $10k preset with explicit `OverrideThresholds=false` | `PatternBot_Snipe_High10k_Clean.set` | Created, pending test |
  | Model / EA / config | none | Unchanged — baseline `52cb3372828cca11` remains active |

## 2026-11-19 09:20 — $10k attempt VOID: clean preset was not loaded
- **Source:** `...\Agent-...\logs\20261119.log` run 09:20:20 and
  `Agent-...\MQL5\Files\PatternBot.csv` (13,200 rows).
- **What the log shows:** period **2026-08-01 → 2026-11-18** (same as OOS), **initial deposit
  $1,000**, not $10,000. Inputs: `StrategyMode=1`, `UsePreset=true`, thresholds 0.55/0.45,
  but **`OverrideThresholds=true`** and banner `(OVERRIDE)`. Model hash `52cb3372828cca11`.
- **Root cause:** the tester's stored `MQL5/Profiles/Tester/PatternBot.set` (auto-saved at
  09:20:19, immediately before the run) still had `OverrideThresholds=true` from the threshold
  experiments. `PatternBot_Snipe_High10k_Clean.set` has it explicitly `false`, but was **never
  loaded** — hitting Start reuses the tester's current/stored inputs. The Settings-tab deposit
  was likewise never changed from $1,000.
- **Numerically harmless but uninformative:** thresholds were still 0.55/0.45, so the result is
  byte-identical to the OOS pass — `final balance 1831.42 USD`, CSV 13,200 rows, 100/100 SELL,
  60 pending set / 16 failed. No new information; the $10k configuration was not exercised.
- **Fix for next attempt:**
  1. Tester **Inputs** tab → **Load** → select `PatternBot_Snipe_High10k_Clean.set` (do not rely
     on stored inputs).
  2. Tester **Settings** tab → Initial deposit = **10000**.
  3. Verify banner: `Mode : SNIPE`, `Snipe limit : ON`, `Thresholds : BUY > 0.55  SELL < 0.45`
     with **no `(OVERRIDE)`**, hash `52cb3372828cca11`.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | $10k attempt without loading clean preset | — | Void — duplicate OOS run (1,831.42, $1,000) |
  | Clean preset | `PatternBot_Snipe_High10k_Clean.set` | Unchanged; still needs to be loaded |

## 2026-11-19 09:24 + 09:25 — $10k validation PASS (clean preset correctly loaded)
- **Source:** `...\Agent-...\logs\20261119.log` runs 09:24:12 and 09:25:51; user supplied the
  09:25:56 EA banner. Both runs identical.
- **Run parameters (banner verified):** period 2026-08-01 → 2026-11-18, **initial deposit
  $10,000**, leverage 1:100, generated ticks, FOK (`InpFillingMode=1`), `StrategyMode=1` SNIPE,
  `UsePreset=true`, **`OverrideThresholds=false`** (banner had **no `(OVERRIDE)`**), thresholds
  0.55/0.45, lot 0.1, cost filter OFF, model hash `52cb3372828cca11`. Clean preset loaded
  correctly this time — the 09:20 void was fixed.
- **Result:** `final balance 10,831.42 USD` = **+831.42 USD (+8.31%)** on $10,000. CSV identical
  to the $1k OOS run (13,200 rows, VOTE 9,617 / NO_TRADE 3,406 / DECISION 100 all SELL /
  PENDING_SET 60 / PENDING_FAILED 16). Trades from deal log: 15 (all SELL), 6 TP / 9 SL,
  +90.53 gross.

  | Metric | $1,000 OOS (07:33) | $10,000 OOS (09:25) |
  |---|---|---|
  | Final balance | 1,831.42 USD | **10,831.42 USD** |
  | Absolute profit | +831.42 USD | **+831.42 USD** |
  | Return % | +83.14% | +8.31% |
  | Lot size | 0.1 (fixed) | 0.1 (fixed) |
  | Decisions / trades | 100 SELL / 15 | identical |
  | Trade outcome / gross | 6 TP / 9 SL, +90.53 | identical |
  | Model / thresholds / override | `52cb3372828cca11` / 0.55/0.45 / false | identical |

- **Findings:**
  - The result is **identical in absolute terms** to the $1k run (+831.42 USD), only the
    percentage differs because lot stays fixed at 0.1. This confirms the EA uses fixed lot
    sizing (`UseRiskPercent=false`) — raising the deposit does **not** scale position size or
    profit. Expect ~8.3% at $10k vs ~83% at $1k for the same period.
  - Signal, direction (100% SELL), trades, and votes are unchanged across account sizes — no
    equity-dependent behavior. This is what fixed-lot validation should look like.
- **Verdict:** PASS. $10k configuration behaves as expected; no code/model/config change needed.
  The only remaining untested path is a live demo forward test (real-time data, not generated
  ticks). Baseline `52cb3372828cca11` remains active.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | $10k OOS validation (clean preset correctly loaded) | `PatternBot_Snipe_High10k_Clean.set` | **PASS** — 10,831.42 USD (+831.42) |
  | Model / EA / config | none | Unchanged — baseline `52cb3372828cca11` remains active |

## 2026-11-19 09:33 — Real-ticks forward test (1-day window): INCONCLUSIVE
- **Source:** `...\Agent-...\logs\20261119.log` run 09:33:01 and user-supplied Core 01 banner.
- **Run parameters:** period **2026-11-18 00:00 → 2026-11-19 00:00** (1 day), **real ticks**
  (245,620 ticks, 46 M30 bars), deposit $1,000, `StrategyMode=1` SNIPE, `UsePreset=true`,
  `OverrideThresholds=false` (banner has no `(OVERRIDE)`), thresholds 0.55/0.45, hash
  `52cb3372828cca11`. Banner clean — valid config. Note: broker real-tick history begins
  2026-11-18, so this is the earliest possible real-ticks window.
- **Result:** `final balance 1000.00 USD` — flat. CSV 188 rows: VOTE 135 / NO_TRADE 36 /
  DECISION 10 (all SELL) / PENDING_SET 6 / PENDING_FAILED 0 / ORDER_FILLED 0. Deal log shows
  all 6 sell limits placed at the BB middle and **all expired after 1 hour** (expiry 2 bars),
  none filled — e.g. `sell limit 0.1 at 3849.95 (3809.32/3809.82)` → `order expired` 1 h later.
- **Diagnosis:** with only 46 M30 bars, the signal fired 10 SELL decisions (consistent with the
  short-only bias), but SNIPE's pending-limit entries sat above the falling market and were never
  touched before expiry. No fills → no P&L. This is expected SNIPE behaviour in a short,
  trending window, **not** a strategy failure — there was simply too little time for pending
  orders to fill.
- **Verdict:** INCONCLUSIVE — a 1-day real-ticks window cannot validate the strategy. It confirms
  the EA runs cleanly on real ticks with the correct config, but says nothing about profitability.
  A meaningful forward test needs weeks of real-tick data (accumulate on demo) or a longer window
  with "every tick" modeling. No code/model/config change; baseline remains active.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | 1-day real-ticks forward test | none (config unchanged) | Inconclusive — flat, 0 fills, 6 expired |
  | Model / EA / config | none | Unchanged — baseline `52cb3372828cca11` remains active |


## 2026-11-19 — Phase B implementation (core + scalp strategies)

- **Scope:** user-selectable SCALP / SNIPE / short / long / hybrid strategies for the MQL5
  PatternBot EA only. Python `main.py` untouched. Baseline model frozen (`52cb3372828cca11`).
- **EA:** `PatternBot.mq5` rewritten to v2.00 with three model includes (unique `PM_` / `PML_` /
  `PMS_` symbols), nine grouped input sections, `Direction` and `Term` selectors, new modes 4–6
  (`SCALP_M5`, `SNIPE_BI`, `HYBRID`), separate core/scalp switches and magics (123456 / 123457),
  `MaxTotalLots`, `MaxDailyLossPct`, scalp spread/position/hold controls, on-chart dashboard,
  effective-settings banner, startup warnings, and a `Layer` column appended to
  `PatternBot.csv` (final column `q`). Compiled 0 errors / 0 warnings.
- **Research pipeline:** `research/config.py` Phase B constants; multi-model `export_mql5.py`
  (`ModelSpec`, unique header symbols, baseline hash algorithm unchanged); new `labels_long.py`,
  `labels_scalp.py`, `train_long.py`, `train_scalp.py`, `parity_long.py`, `parity_scalp.py`,
  `colab_trainer_long.py`, `colab_trainer_scalp.py` and two Colab notebooks. Smoke-tested on
  synthetic data in `Temp\opencode\phaseb_smoke_out` only.
- **Data:** `research.data` now falls back to shorter MT5 ranges when a broker rejects wide
  requests (365d M5 returned `Invalid params`). M5 cached: 35,160 bars (2026-05-22 → 2026-11-19).
- **Candidate models trained locally** with the same exporter as Colab (`export verification
  ~1e-16`): long `baa9861555a900ee` (12,345 samples, holdout AUC 0.5054, ~4.6% BUY votes @0.55)
  and scalp `37decbc533ee0bb3` (6,000 M5 samples, holdout AUC 0.5050, 17 BUY / 812 SELL votes).
  Stubs replaced; EA and all three dump scripts recompiled cleanly. Baseline and rollback copy
  verified byte-identical (`PatternModel-old.mqh` was found missing and restored).
- **Parity scripts:** `DumpFeaturesLong.mq5` and `DumpFeaturesScalp.mq5` created and compiled
  (0 errors each); they write `features_dump_long.csv` / `features_dump_scalp.csv`.
- **Presets / guide:** `PhaseB_Hybrid_Baseline.set`, `PhaseB_Scalp_M5_Only.set`,
  `PhaseB_Long_Core_Only.set` (65 inputs each) and `PHASEB_QUICKSTART.md`.
- **Fixes during implementation:** added the previously missing `ScalpBuyThreshold` /
  `ScalpSellThreshold` inputs; made HYBRID long decisions independent of the short-only baseline
  quorum (otherwise long entries were almost always suppressed); added dedicated
  `ScalpMaxHoldBars` instead of reusing pending expiry.
- **Verdict:** code complete; **validation pending**. Neither candidate model is promoted.
  Required next: run both dump scripts in MT5 -> `research.parity_long` / `parity_scalp` PASS ->
  backtest all three new presets -> demo forward test. Long model is near-random (AUC 0.505) so
  long entries will be rare; scalp is provisional (broker real ticks only from 2026-11-18).

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Phase B EA v2.00 (modes 4–6, two layers, risk guards, banner) | `PatternBot.mq5` | 0 errors, 0 warnings |
  | Multi-model export + long/scalp train & parity modules | `research/*`, 2 notebooks | export verify ~1e-16; parity awaits MT5 dumps |
  | Candidate long + scalp models exported | `PatternModelLong.mqh` `baa9861555a900ee`; `PatternModelScalp.mqh` `37decbc533ee0bb3` | candidates only — not promoted |
  | Rollback copy restored | `PatternModel-old.mqh` | byte-identical to frozen baseline |
  | M5 history cached + resilient range fallback | `research/data.py`, `research/data/XAUUSD_M5.csv` | 35,160 bars |
  | Long/scalp dump scripts created | `DumpFeaturesLong.mq5`, `DumpFeaturesScalp.mq5` | 0 errors each |
  | Phase B presets + guide | 3 `.set` files, `PHASEB_QUICKSTART.md` | ready to Load in tester |
  | Baseline model | `PatternModel.mqh` | unchanged `52cb3372828cca11` |


## 2026-11-19 — Parity gate hardening + baseline parity PASS (Phase B dumps)

- **Source:** `research/parity.py` run against `MQL5\Files\features_dump.csv` (480 rows).
- **Failure:** `research.parity` crashed with `ValueError: need 240 closed bars, got 313 (index 238)`.
  Diagnosis (`Temp\opencode\diag_parity.py`): the cached history was stale (M30/H1 stopped at
  2026-11-19 04:00 while the dump reached 07:30) and the W1 dump rows mapped to cache indices
  192–311, below the `WARMUP_BARS - 1 = 239` minimum. Two independent causes of the same crash.
- **Fix 1 — graceful warmup skip:** added a `skipped_warmup` counter and `if idx < C.WARMUP_BARS - 1:
  ... continue` guard in all three gates (`parity.py`, `parity_long.py`, `parity_scalp.py`) so a
  short cache never aborts the whole check; the skip count is reported in the output.
- **Fix 2 — cache refresh:** re-downloaded M30/H1/D1 with `--only M30 H1 D1 --years 4`
  (46,790 / 23,399 / 1,032 bars) and W1 with `--only W1 --years 8` (417 bars, back to 2018-11-25)
  so all 480 dump rows have a full 240-bar warmup. All dump rows then matched their cache index
  (M30 46669–46788, H1 23278–23397, D1 911–1030, W1 296–415).
- **Result:** `research.parity` **PASS** — 480 rows, 0 vote mismatches, feature `max|diff|` ≤ 5e-11
  across all 12 features. Baseline model `52cb3372828cca11` unchanged; no EA/model/config change.
- **Still pending:** `parity_long` / `parity_scalp` need real MT5 dumps (`DumpFeaturesLong.mq5`,
  `DumpFeaturesScalp.mq5`); the warmup-skip path was smoke-tested with synthetic dumps only.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Graceful warmup skip in all parity gates | `research/parity.py`, `parity_long.py`, `parity_scalp.py` | no crash on short cache; skip count reported |
  | Refresh M30/H1/D1 (4y) + W1 (8y) history caches | `research/data/XAUUSD_{M30,H1,D1,W1}.csv` | all 480 dump rows have full 240-bar warmup |
  | Baseline parity re-run | `research/parity.py` | **PASS** — 480 rows, 0 vote mismatches, max\|diff\| ≤ 5e-11 |
  | Model / EA / config | none | unchanged — baseline `52cb3372828cca11` still active |


## 2026-11-19 — Phase B parity gates: long PASS, scalp drift fixed → all three PASS

- **Source:** `MQL5\Files\features_dump_long.csv` (480 rows) and `features_dump_scalp.csv`
  (120 rows), produced by `DumpFeaturesLong.mq5` / `DumpFeaturesScalp.mq5` in MT5.
- **Long parity:** PASS on first real run — 480 rows, 0 vote mismatches, feature and
  `max|P_mql - P_python|` diffs ≤ 5e-11. Model `baa9861555a900ee` verified.
- **Scalp parity initial FAIL:** feature diffs were large (f1 `8.1e-2`, f10 `3.8e-1`,
  f7 `1.9e-1`) yet **0 vote mismatches** — a data-alignment signature, not model drift.
  Diagnosis (`Temp\opencode\diag_scalp.py`): the M5 cache's last bar (2026-11-19 07:55) had
  `close=3739.120` while the closed MT5 bar was `3740.270`. The cache was written at 12:57
  while that bar was still forming; the dump at 13:16 used final closed values. Features
  recomputed from fresh MT5 bars matched the dump to `4e-11`, confirming cache drift only.
- **Root cause:** `research/data.py` used `copy_rates_range(..., end=now+1day)`, which returns
  the still-forming current bar. MQL5 dump scripts use `CopyRates(shift >= 1)` (closed bars only).
- **Fix:** after download, `data.py` compares the last cached bar's time with the current open
  bar from `copy_rates_from_pos(..., 0, 1)` and drops the partial bar. Re-downloaded M5
  (`--only M5 --years 1` → 182d window, dropped forming bar `1795076100`, 35,159 closed bars).
- **Result:** scalp parity **PASS (provisional)** — 120 rows, all 12 features ≤ 5e-11,
  `max|P_mql - P_python| = 4.9e-11`, 0 vote mismatches. Model `37decbc533ee0bb3` verified.
- **Gate status:** baseline 480 / long 480 / scalp 120 — all **PASS**. Models, EA and config
  unchanged. Backtests of the three Phase B presets are the remaining validation step.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Drop still-forming current bar after history download | `research/data.py` | cache now matches MQL5 closed-bar dumps |
  | Refresh M5 cache (182d window, forming bar dropped) | `research/data/XAUUSD_M5.csv` | 35,159 closed bars through 08:10 |
  | Long parity gate on real MT5 dump | `research/parity_long.py` | **PASS** — 480 rows, 0 vote mismatches |
  | Scalp parity gate on real MT5 dump | `research/parity_scalp.py` | **PASS (provisional)** — 120 rows, 0 vote mismatches |
  | Models / EA / config | none | unchanged — `52cb3372828cca11`, `baa9861555a900ee`, `37decbc533ee0bb3` |


## 2026-11-19 13:24 — Phase B HYBRID backtest attempt VOID (OnInit log-file lock)

- **Source:** `...\Terminal\...\Tester\logs\20261119.log` (UTF-16), lines ~9039–9043.
- **Run:** `StrategyMode=6` HYBRID, `Direction=0` BOTH, `Term=1`, `UsePreset=true`, $1,000 deposit,
  2026-11-18 → 11-19, real ticks, `PatternBot.ex5` (117,124 bytes).
- **VOID — no result:** `Cannot open log file PatternBot.csv  error 5004` → `OnInit returns non-zero
  code 1`. Verified `MQL5\Files\PatternBot.csv` is held by an **exclusive lock** (even a read-only
  open fails); only `terminal64.exe` and `metatester64.exe` are running, so a chart EA or a stale
  tester handle still holds the file. No EA code defect (OnDeinit does `FileClose`).
- **Second problem:** the banner printed `OverrideThresholds=true` while `PhaseB_Hybrid_Baseline.set`
  specifies `false` — the intended preset was not actually Loaded; MT5 reused its auto-saved
  `PatternBot.set`. This is the documented stale-input trap.
- **Fix applied:** each Phase B preset now uses a distinct `LogFileName` (`PatternBot_Hybrid.csv`,
  `PatternBot_Long.csv`, `PatternBot_Scalp.csv`) so a chart EA holding the default name cannot
  block the tester and separate runs cannot overwrite each other. Docs updated with the lock
  recovery steps. No EA source/model change — **no recompile needed**.
- **Operator action still required:** remove PatternBot from all charts, stop/restart the tester
  agent or MT5 to release the old lock, click **Load** on the intended preset, then verify the
  banner (`OverrideThresholds=false`, no `(OVERRIDE)`) before starting the backtest.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Unique per-preset CSV log filename | `PhaseB_Hybrid_Baseline.set`, `PhaseB_Long_Core_Only.set`, `PhaseB_Scalp_M5_Only.set` | avoids error 5004 lock collision / run overwrites |
  | Documented log paths + lock recovery | `PHASEB_QUICKSTART.md`, `AGENTS.md` | operators can recover from a locked CSV |
  | Failed 13:24 HYBRID run | tester log | **VOID** — OnInit aborted, no trades, no result |
  | Models / EA / config | none | unchanged — no recompile needed |


## 2026-11-19 13:30 — error 5004 root cause: CRCRLF in Phase B presets (FIXED)

- **Source:** tester log `...\Tester\logs\20261119.log` at 13:30:17 — `Cannot open log file
  PatternBot_Hybrid.csv  error 5004` with a **brand-new** filename. This disproved the initial
  "locked file" theory from 13:24 and triggered a byte-level check.
- **Root cause:** the three Phase B `.set` files had **`\r\r\n` (CR CR LF) line endings** —
  80/81 lines each. All other tester presets were clean (LF or CRLF only). Every input value
  therefore carried a trailing carriage return, so `LogFileName` was literally
  `PatternBot_Hybrid.csv\r`. A filename containing `\r` is invalid on Windows, so `FileOpen`
  failed with `ERR_FILE_CANNOT_OPEN (5004)` and OnInit aborted. This also explains why all
  earlier backtests (clean presets) worked and only Phase B runs failed.
- **Fix:** normalized all three Phase B presets to clean LF line endings. Verified raw bytes:
  `LogFileName=PatternBot_Hybrid.csv 0A...` and `OverrideThresholds=false`, with zero CR bytes.
- **Note:** an EA attached to a chart does hold the default `PatternBot.csv` with an exclusive
  lock, so the distinct per-preset log names (`PatternBot_Hybrid.csv` / `_Long.csv` / `_Scalp.csv`)
  remain useful to prevent collisions and run overwrites — but they were not the root cause.
- **Prevention:** after any edit to a `.set` file, check for CRCRLF:
  `[regex]::Matches($s, "\`r\`r\`n").Count` must be 0. A stray CR contaminates **every** input
  value, not just `LogFileName`.
- **No EA source or model change** — no recompile needed. Next: click **Load** on the intended
  preset, verify the banner (`OverrideThresholds=false`, no `(OVERRIDE)`), and rerun the backtest.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Normalize CRCRLF → LF (root-cause fix) | 3 Phase B `.set` files | **FIXED** — FileOpen receives a valid filename |
  | Distinct per-preset log filenames (kept) | 3 Phase B `.set` files | prevents lock collisions / run overwrites |
  | Models / EA / config | none | unchanged — no recompile needed |


## 2026-11-19 13:35 — Phase B HYBRID: first clean real-ticks backtest

- **Source:** `...\Agent-127.0.0.1-3000\MQL5\Files\PatternBot_Hybrid.csv` (1,368 rows, UTF-16)
  and `...\Tester\logs\20261119.log` (13:35:06 block).
- **Config (banner verified):** `Mode : HYBRID (presets ON)`, `Direction BOTH`, `Term 1`,
  `OverrideThresholds=false` (no `(OVERRIDE)`), thresholds 0.55/0.45, hashes
  `52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3`; $1,000 deposit, 2026-11-18 →
  11-19, real ticks, FOK. `LogFileName=PatternBot_Hybrid.csv` — the CRCRLF fix worked.
- **Result:** final balance **1,453.50 USD (+453.50 / +45.35%)** in one real-ticks day.
- **Decisions (256 total):** `CORE_SHORT` 2 SELL · `CORE_LONG` 44 BUY · `SCALP` 208 SELL + 2 BUY.
- **Fills: 2, both `CORE_SHORT` SELL 0.1** (frozen baseline model):
  1. `#2` sell @3809.32 (04:00) → trailing-SL exit @3783.21 (15:40) ≈ +$261.10
  2. `#4` sell @3745.36 (19:00) → EA close @3725.12 (23:58:59) ≈ +$202.40
  Gross ≈ +$463.50; net +$453.50 after commission/swap. No TP hits; 251 `SL_MODIFIED`
  rows (trailing stop worked). 109 `NO_TRADE`.
- **New models contributed zero trades:** all 210 `SCALP` decisions were rejected by the spread
  filter (`max_spread=20`, actual `spread=50`) — no scalp fills; 44 `CORE_LONG` BUY decisions
  produced no fills (near-random long model, rare quorum).
- **Verdict:** **PASS for the HYBRID architecture and the frozen core-SHORT layer on real ticks.**
  This is **not** validation of the long/scalp candidates — neither traded. A 1-day window is
  still too short to judge an edge; generated-tick results remain PROVISIONAL. No model promoted.
- **Operational note:** the broker's live spread in this window was 50 points, above the scalp
  cap of 20. Scalp must be retested in a low-spread session (or with a deliberate, documented
  cap change) before any conclusion about the scalp model.
- **Tooling note:** in `PatternBot.csv` rows the `layer` string is written at column index **18**,
  not the nominal final column `q` (19), which is empty. Analysis scripts must use index 18.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | First clean HYBRID real-ticks backtest | tester log, `PatternBot_Hybrid.csv` | **PASS** — 1,453.50 USD (+45.35%), 2 core-SHORT trades |
  | CRCRLF preset fix verified in a real run | 3 Phase B `.set` files | banner clean, `OverrideThresholds=false`, correct hashes |
  | Long / scalp candidate layers | `PatternModelLong.mqh`, `PatternModelScalp.mqh` | 0 fills each — not validated, still candidates |
  | Models / EA / config | none | unchanged — no recompile needed |


## 2026-11-19 13:39 + 13:40 — Phase B LONG-only backtest (flat, as expected)

- **Source:** `...\Agent-127.0.0.1-3000\MQL5\Files\PatternBot_Long.csv` (363 data rows) and
  `...\Tester\logs\20261119.log` (13:39:26 and 13:40:11 blocks). Both runs identical: flat.
- **Config verified:** `Mode HYBRID (presets ON)`, `Direction LONG_ONLY`, `EnableCoreShort=false`,
  `EnableCoreLong=true`, `EnableScalp=false`, `CoreRequirePullback=false`,
  `LongBuyThreshold=0.52` (relaxed to exercise the long path), `OverrideThresholds=false`,
  all three hashes correct. $1,000, 2026-11-18 → 11-19, real ticks, FOK.
- **Result:** final balance **1,000.00 USD (0.00%)** — no orders sent or filled.
- **Events:** 270 `VOTE` (D1 46, M30 45, H1 44), 46 `DECISION BUY` (all `CORE_LONG`), and
  **46 `NO_TRADE`** with `long_pullback_or_quorum_failed`, `long_votes=0` on every one.
- **Interpretation:** the `DECISION BUY` rows are candidate attempts logged before the quorum
  check; none actually reached a BUY vote even at the relaxed 0.52 cutoff, so no entry was opened.
  This matches the long model's holdout AUC ≈ 0.505 and sparse BUY votes. `LONG_ONLY` correctly
  suppressed the short core and scalp layers — no code defect.
- **Verdict:** long code path verified end-to-end, but the long model is **NOT validated** (no
  trades) and must not be promoted. `PhaseB_Long_Core_Only.set` remains a code-path exercise only.
  Further long work needs a genuinely predictive long model, not threshold tweaks.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | LONG-only backtest on real ticks (2 runs) | tester log, `PatternBot_Long.csv` | **FLAT** — 1,000.00, 0 fills |
  | Long path config (short/scalp off, pullback off, buy 0.52) | `PhaseB_Long_Core_Only.set` | verified in banner/inputs |
  | Models / EA / config | none | unchanged — long model still a candidate |


## 2026-11-19 13:42 — Phase B SCALP_M5 backtest (flat, spread-blocked)

- **Source:** `...\Agent-127.0.0.1-3000\MQL5\Files\PatternBot_Scalp.csv` (761 data rows) and
  `...\Tester\logs\20261119.log` (13:41:49 block).
- **Config verified:** `Mode SCALP_M5 (presets ON)`, `Direction BOTH`, `Term SHORT`, scalp ON,
  SL/TP 5.00/10.00, max pos 3, `spread<= 20`, pending ON, `OverrideThresholds=false`, all three
  hashes correct. $1,000, 2026-11-18 → 11-19, real ticks, FOK.
- **Result:** final balance **1,000.00 USD (0.00%)** — no orders sent or filled.
- **Events:** 275 `VOTE` (all M5), 210 `DECISION` (208 SELL / 2 BUY), **210 `COST_SKIP`** — every
  one `max_spread=20, spread=50` — 65 `NO_TRADE`, 0 fills.
- **Verdict:** **INCONCLUSIVE for the scalp model.** It never traded: the broker's live spread was
  50 points, above the 20-point cap, so all 210 signals were filtered out before entry. This says
  nothing about the scalp model's edge. To actually test it, use a low-spread session or make a
  deliberate, documented cap change (e.g. 60 points) and label the result PROVISIONAL (generated
  ticks are not validation). Do not promote `37decbc533ee0bb3` on this run.
- **Phase B backtest status: all three presets have now run.** HYBRID architecture works; neither
  new candidate produced a single fill, so **neither long nor scalp is validated**. Frozen baseline
  `52cb3372828cca11` remains the only validated model. No model promoted, no code change.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | SCALP_M5 backtest on real ticks | tester log, `PatternBot_Scalp.csv` | **INCONCLUSIVE** — flat, 0 fills, 210 spread skips |
  | Scalp config verified (spread cap 20, SL5/TP10, hashes) | `PhaseB_Scalp_M5_Only.set` | banner correct |
  | Models / EA / config | none | unchanged — neither candidate promoted |


## 2026-11-19 — Per-model accuracy/AUC scores documented in AGENTS.md

- **Source:** `research/models/last_train_report.json`, `last_train_report_long.json`,
  `last_train_report_scalp.json` (and matching `last_export*.json`). Requested by the user to
  display each model's accuracy score.
- **Findings (holdout AUC; 0.50 = random guessing):**
  - Baseline `52cb3372828cca11`: ~0.502 (original report overwritten; diagnostic on the same
    refreshed data gave GBM holdout AUC 0.5022 at 06:05). 12,967 samples; baseline vote split
    460 BUY / 7,956 SELL / 10,268 abstain.
  - Long `baa9861555a900ee`: holdout AUC 0.5054, walk-forward 0.5156, 12,345 samples,
    141 BUY votes @0.55.
  - Scalp M5 `37decbc533ee0bb3`: holdout AUC 0.5050, walk-forward 0.5059, 6,000 samples,
    17 BUY / 812 SELL / 671 abstain (provisional).
  - Caveat: `last_train_report.json` / `last_export.json` hold a smoke-test model
    `10ed30f291c00fc7` (AUC 0.5024) — **not** the baseline and not the rejected balanced
    challenger `c2c5e6be1c25213f`.
- **Interpretation:** all three models are near-random predictors; plain classification accuracy
  is roughly the majority-class rate (~53% down) with most bars abstaining. The validated edge
  comes from the 0.45 SELL threshold + quorum + SNIPE execution, not from predictive accuracy.
  No model change or promotion; baseline remains the only validated model.
- **Action:** added a "Model accuracy scores" table with these figures and caveats to the Phase B
  status section of `AGENTS.md`.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Added per-model AUC / sample / vote table | `AGENTS.md` | documented — baseline ~0.502, long 0.5054, scalp 0.5050 |
  | Clarified overwritten baseline report + smoke-test hash trap | `AGENTS.md` | prevents misattributing `10ed30f291c00fc7` |
  | Models / EA / config | none | unchanged - baseline remains the only validated model |

## 2026-11-19 - Phase C "Baseline Guard" implemented (anti-greed layer)

- **User requirement (verbatim intent):** "this EA doesn't take too greedy following our company
  baseline"; normal max **2 trades/day**, and in a high-probability scenario allow **2 more** —
  "1 for taking a best chances and the other one is to taking hedging if needed". Lot is equity/
  margin dependent but this broker's XAUUSD floor is **0.1** (step 0.1, max 20) and there is no
  smaller gold symbol, so no sub-0.1 ladder is possible here. Also requested **TP control** to
  stop emotional early profit-taking that misses the move and ends in a loss.
- **Broker check (live demo API):** account `94029677 @ VictoryInternational-DEMO`, balance
  50,052.70 / equity ~49,814, leverage 100, **`ACCOUNT_MARGIN_MODE = 2` (HEDGED)** — so an
  opposite order with a distinct magic creates a real hedge rather than netting the position shut.
- **Design — strictly opt-in.** `UseBaselineGuard = false` by default (input group 10). When off,
  `PhaseCEntryOK()` / `TryBestChance()` / `ManageHedge()` return immediately and all baseline
  behavior is unchanged; no model, feature, vote or threshold logic was touched.
- **Daily budget:** `BaseTradesPerDay = 2` total entries across core + scalp + hedge (pending
  orders count as entries). High conviction = M30/H1/D1 unanimous **and** each vote beyond the
  threshold by `ConvictionMargin = 0.03` (SELL p<=0.42 / BUY p>=0.58). W1 is excluded because it
  never votes in the tester (~53 bars < `PF_BARS`). Latching `HIGH_CONVICTION` adds
  `ConvictionBonus = 2` slots: one reserved `BEST_CHANCE` (same-direction re-entry, once/day),
  one reserved `HEDGE` (opposite, same lot, once/day).
- **Hedge:** triggers only when a non-hedge position floats >= `HedgeTriggerUSD = 50` (converted
  via tick value/size), uses magic `123458`, fixed `HedgeSL=10` / `HedgeTP=20`, hard time exit
  `HedgeMaxHoldBars=8` M30 bars, and can never hedge a hedge.
- **Loss / TP discipline:** peak-equity drawdown kill switch (10%), consecutive-loss halt (3),
  free-margin floor (50%), daily profit target (3%), give-back guard (50% of daily peak),
  manual-exit logging + `RevengeCooldownBars=4`, optional `DailyHaltCloseAll`. Fixed TP 30 is kept
  — no scale-out was added, so the validated exit logic is untouched.
- **Events added to CSV:** `NEW_DAY`, `HIGH_CONVICTION`, `BEST_CHANCE`, `HEDGE_TRIGGER`,
  `DEAL_OUT`, `MANUAL_EXIT`, `RISK_HALT`, `TARGET_HIT`, plus `SKIPPED` reasons
  (`entry_cap`, `guard_halt`, `low_free_margin`, `revenge_cooldown`). Dashboard and OnInit banner
  now show guard state, entries/budget, conviction, best/hedge usage, manual count and DD.
- **Presets:** `PhaseC_Snipe_Guard.set` (main, clean LF, own `PatternBot_PhaseC.csv`) and
  `PhaseC_Snipe_Guard_Tight.set` (deliberately tight limits to force the kill switches in a
  backtest; best chance off so the single bonus slot is reserved for the hedge test). Both carry
  every input explicitly to prevent MT5 stale-input leakage; `OverrideThresholds=false`.
- **Verification done:** `metaeditor64.exe /compile` → **0 errors, 0 warnings**; model hashes
  re-verified in the include files (baseline `52cb3372828cca11`, long `baa9861555a900ee`,
  scalp `37decbc533ee0bb3`); both `.set` files confirmed clean LF (0 CRCRLF). No parity run is
  required — no feature/vote change.
- **Not done yet:** Strategy Tester regression (guard OFF must reproduce 4,189.76 / 1,831.42),
  guard-ON and tight-limit backtests, and demo forward test. No live deployment, no model
  promotion. Tester automation is not present in this project, so these are manual MT5 steps.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Added Phase C input group 10 (guard opt-in + all limits) | `PatternBot.mq5` | 19 new inputs, default guard OFF |
  | Added guard helpers, budget, deal tracking, kill switches | `PatternBot.mq5` | `NEW_DAY`/`RISK_HALT`/`TARGET_HIT`/guard-halt CSV events |
  | Added high-conviction detection + one `BEST_CHANCE` entry | `PatternBot.mq5` | unlocks 2 extra slots only on unanimous strong votes |
  | Added hedging (trigger, open, time-exit, never hedge a hedge) | `PatternBot.mq5` | `HEDGE_TRIGGER` / magic 123458 / fixed SL10 TP20 |
  | Added manual-exit logging + revenge cooldown | `PatternBot.mq5` | `MANUAL_EXIT` discipline feedback |
  | Compile + hash verification | `PatternBot.mq5`, `PatternModel*.mqh` | 0 errors / 0 warnings; 3 hashes unchanged |
  | Added guard and tight-test presets (clean LF) | `PhaseC_Snipe_Guard*.set` | ready to Load in tester |
  | Operator guide | `PHASEC_QUICKSTART.md` | verification checklist + manual test steps |
  | Models / features / parity | none | unchanged — baseline remains the only validated model |
  | Backtest + demo forward test | — | **PENDING** (manual MT5 steps) |


## 2026-11-19 14:37 — Backtest reported by user (VOID for Phase C: scalp-only, guard OFF)

- **Source:** `...\Agent-127.0.0.1-3000\logs\20261119.log` (14:37:19–14:37:20 block) and
  `...\Agent-127.0.0.1-3000\MQL5\Files\PatternBot.csv` (762 lines, written 14:37:20). The CSV has
  no header row — column 0 is the event name, column 18 is `Layer`.
- **Banner actually verified:** `Mode : SNIPE (presets ON)`, `Direction BOTH`, `Term SHORT`,
  `Trading : LIVE ORDERS`, account `94029677 @ VictoryInternational-DEMO`, **`Core : OFF`**,
  **`Scalp : ON`** (SL/TP 5.00/10.00, max pos 3, `spread<= 20`, pending ON), `MaxSpreadScalp=20`,
  `Thresholds : BUY > 0.55  SELL < 0.45` (no `(OVERRIDE)`), `Quorum 3`,
  `Model hash : 52cb3372828cca11` (long `baa9861555a900ee`, scalp `37decbc533ee0bb3`),
  **`BaselineGuard: OFF  entries/day 0  conviction bonus 2  best=ON  hedge=ON`**,
  `Log file : PatternBot.csv`, plus the explicit warning "Phase C guard is OFF — daily entry cap /
  drawdown kill switch are inactive".
- **Test window:** 2026-11-18 00:00 → 2026-11-19 00:00, XAUUSD M30, **real ticks** (broker
  real-tick history begins 2026-11-18), 245,620 ticks / 46 M30 bars, deposit $1,000, FOK filling.
- **Result:** `final balance 1000.00 USD` — **flat, 0.00%**. 0 orders sent, 0 fills, 0 trades.
- **CSV events:** 275 `VOTE` (all M5, layer SCALP), 210 `DECISION` (208 SELL / 2 BUY, layer
  SCALP), **210 `COST_SKIP`** — every one `max_spread=20, spread=50` — 65 `NO_TRADE` (abstain),
  1 `START`, 1 `STOP`. No `PENDING_SET` / `PENDING_FAILED` / `ORDER_FILLED`. **No Phase C events
  at all** (`NEW_DAY`, `HIGH_CONVICTION`, `BEST_CHANCE`, `HEDGE_TRIGGER`, `DEAL_OUT`,
  `MANUAL_EXIT`, `RISK_HALT`, `TARGET_HIT`) — confirming the guard was OFF.
- **Verdict: VOID for Phase C — not a guard test.** With the guard OFF, the core layer OFF and only
  the M5 scalp layer active, this is effectively a repeat of the 13:42 Phase B scalp run: every
  signal was filtered before entry by the 20-point spread cap because the broker's live spread is
  50 points. It says nothing about the Baseline Guard, the 2-entry daily cap, the hedge, the TP
  discipline or the frozen baseline edge. It also does **not** reproduce the guard-OFF OOS
  regression (1,831.42 USD, 100 SELL decisions, 15 trades). Most likely cause: the tester reused
  the auto-saved `PatternBot.set` (scalp-only inputs) because the intended preset was not clicked
  **Load** before Start — the same operational trap as the VOID 09:20 run.
- **Action / next step:** no code or model change. Re-run the **guard-OFF regression** with
  `PatternBot_Snipe_Low1k_OOS.set` on 2026-08-01 → 11-18, $1,000, generated ticks. Verify the banner
  shows `Mode : SNIPE`, `Core : ON`, `Scalp : OFF`, `BaselineGuard: OFF`, all three hashes, and
  require exactly **1,831.42 USD** before trusting any guard-ON test. Then load
  `PhaseC_Snipe_Guard.set` (guard ON) and `PhaseC_Snipe_Guard_Tight.set`. Demo forward test only;
  no live deployment.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Logged the 14:37 backtest and decoded its actual banner | `changelog.md`, `AGENTS.md` | **VOID for Phase C** — guard OFF, scalp-only |
  | Recorded flat result + 210 spread skips + no guard events | `PatternBot.csv`, tester log | 1000.00, 0 fills, 208 SELL / 2 BUY |
  | Corrected run-procedure notes (no CSV header, check guard/layer lines, always Load preset) | `AGENTS.md` | prevents repeating the misconfigured run |
  | Models / EA / presets | none | unchanged — frozen baseline `52cb3372828cca11` still the only validated model |


## 2026-11-19 14:43–14:46 — Repeat VOID run, then root-cause fix

- **14:43 run:** the user reported "done" after a second run. Decoded the log again: **byte-for-byte
  the same config** as 14:37 — `StrategyMode=1`, `EnableCore=false`, `EnableScalp=true`,
  `MaxSpreadScalp=20`, `BaselineGuard: OFF`, `LogFileName=PatternBot.csv`, window
  2026-11-18 → 11-19 real ticks, `final balance 1000.00 USD`. No preset change had taken effect.
- **Root cause confirmed:** the auto-saved `MQL5/Profiles/Tester/PatternBot.set` held exactly those
  stale scalp-only inputs. In addition, `PatternBot_Snipe_Low1k_OOS.set` (the preset previously
  recommended for the regression) predates Phase B/C and **does not contain** `EnableCore`,
  `EnableScalp`, `UseBaselineGuard`, `Direction`, `Term`, `MaxTotalLots`, `LogFileName`, etc. MT5
  keeps absent inputs at their previous values on Load, so loading that old file could never reset
  the stale state.
- **Fix:** created `PatternBot_Snipe_GuardOFF_Regression.set` with **all 84 EA inputs written
  explicitly** — `EnableCore=true`, `EnableScalp=false`, `UseBaselineGuard=false`,
  `StrategyMode=1`, `OverrideThresholds=false`, thresholds 0.55/0.45, hash config unchanged,
  `LogFileName=PatternBot_Regression.csv`. Cross-checked: 84 EA inputs vs 84 preset keys, 0 missing,
  0 extra, 0 duplicates, 0 CRCRLF. Also copied it over the auto-saved `PatternBot.set` so a plain
  Start (without Load) can no longer resurrect the scalp-only config. Clean LF on both.
- **Operator requirement unchanged:** deposit $1,000 and the 2026-08-01 → 11-18 date range are
  Settings-tab values and must be set manually; verify the banner shows `Core : ON`, `Scalp : OFF`,
  `BaselineGuard: OFF`, SNIPE, no `(OVERRIDE)`, hash `52cb3372828cca11` before trusting the result.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Logged the second identical VOID run | `changelog.md` | 14:43 = 14:37, still stale scalp-only |
  | Identified auto-saved `PatternBot.set` + incomplete old OOS preset as root cause | `AGENTS.md`, `changelog.md` | explains why Load had no effect |
  | Added all-input guard-OFF regression preset | `PatternBot_Snipe_GuardOFF_Regression.set` | 84/84 inputs, clean LF, guard OFF, scalp OFF |
  | Neutralized auto-saved default preset | `PatternBot.set` | now identical to hardened preset |
  | Models / EA / features / parity | none | unchanged — frozen baseline still the only validated model |


## 2026-11-19 14:46–14:48 — Preset fix verified; real-ticks modeling clamps the date range

- **14:46 run (user reported "done"):** the hardened preset worked. Banner verified
  `Core : ON`, `Scalp : OFF`, `BaselineGuard: OFF`, `LogFileName=PatternBot_Regression.csv`,
  SNIPE, thresholds 0.55/0.45 with no `(OVERRIDE)`, hash `52cb3372828cca11`.
- **Result:** `final balance 1000.00 USD`, still flat — **because the window is still
  2026-11-18 → 11-19, real ticks**. CSV: 135 votes (M30/H1/D1, no M5), 10 `DECISION` (all SELL,
  CORE), 6 `PENDING_SET` (SELL_LIMIT, all expired), 0 fills, no Phase C events. This is the known
  inconclusive 1-day real-ticks test, not a model failure and not the OOS regression.
- **Root cause of the stubborn date range:** `terminal.ini [Tester]` shows `TicksMode=4`
  ("Every tick based on real ticks"), `DateFrom=1794960000` (2026-11-18), `DateTo=1795046400`
  (2026-11-19). This broker's real ticks only begin 2026-11-18, so with that modeling mode MT5
  clamps the window to 1 day regardless of the dates typed. Deposit is already $1,000.
- **Required operator action:** in the Strategy Tester Settings tab set **Modeling = "Every tick"**
  (generated ticks, `TicksMode=0`) **first**, then From **2026-08-01** (`1785542400`) / To
  **2026-11-18** (`1794960000`), deposit $1,000. Verify the banner's first timestamp reads
  `2026.08.01`. Expected result: **1,831.42 USD**, 100 SELL decisions, 15 trades.
- No code, model, preset or feature change. `terminal.ini` was read only — it must not be edited
  while MT5 is running (the terminal rewrites it on exit).

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Logged the 14:46 run and verified the preset fix | `changelog.md`, `PatternBot_Regression.csv` | Core ON / Scalp OFF / Guard OFF — preset OK |
  | Identified real-ticks modeling as the cause of the 1-day window | `AGENTS.md`, terminal.ini (read) | `TicksMode=4` clamps dates to 2026-11-18 |
  | Documented the correct OOS Settings-tab values | `AGENTS.md`, `changelog.md` | Modeling "Every tick", 2026-08-01 → 11-18, $1,000 |
  | Models / EA / features / parity | none | unchanged — frozen baseline still the only validated model |


## 2026-11-19 — Phase D: fundamental news scoring and blackout (code complete, validation pending)

- **User request:** "make this bot able to take a news about the economic that have impact on the
  selected symbol". Clarified intent: blend fundamental and technical vote scores at **1.5 : 1**
  normally and **2 : 1** when high-impact news is near (the user explicitly chose fundamental as
  the larger weight, contrary to the literal first wording). Scope: HIGH impact, symbol currency
  only (USD for XAUUSD); 30 min before / 15 min after an event blocks entries and cancels pending
  orders; open positions keep their normal SL/TP; CSV export so the tester can use the calendar.
- **Architecture:** new `MQL5/Include/NewsCalendar.mqh` (`CNewsFilter`) holds events in memory,
  loads `Terminal\Common\Files\NewsCalendar.csv` in the tester, and can rebuild from the live
  MQL5 calendar API on a chart (refresh capped at 1/min). New `NewsCalendarExport.mq5` writes the
  CSV snapshot with columns `time_epoch,currency,impact,title,forecast,prev,actual`.
- **Scoring:** each timeframe's technical `P(up)` is blended with a fundamental probability
  before the 0.55/0.45 vote test. `Wf=1.5` normal / `2.0` near HIGH impact, `Wt=1.0` unchanged.
  Past events use released surprises only; upcoming events use forecast-vs-prev only so a
  historical CSV cannot leak the actual outcome. If no usable event exists, the technical value
  passes through untouched — a missing CSV cannot suppress trading.
- **Blackout:** cached once per tick in `OnTick`; `PhaseCEntryOK()` checks it before every entry
  path (including the guard's bypassing "best chance"). Pending core/scalp limits are removed
  with reason `news_blackout`. New CSV events: `NEWS_SCORE`, `NEWS_BLOCK`, `NEWS_BLACKOUT_START`,
  `NEWS_BLACKOUT_END`, and `PENDING_REMOVED ... news_blackout`.
- **API corrections made during compile:** this MQL5 build exposes importance on
  `MqlCalendarEvent.importance` (not `MqlCalendarValue.impact_type`), values via
  `HasActualValue()` / `GetActualValue()` etc. (not `curr_value`), and event times already in
  trade-server time (no GMT offset). `StringTrimLeft/Right` and `StringToLower` take the string
  by reference. Both files now compile **0 errors / 0 warnings**; EA recompiled 0/0.
- **Presets:** `PhaseD_News_Only.set` (news ON, guard OFF), `PhaseD_News_Guard.set` (both ON),
  plus `PatternBot_Snipe_GuardOFF_Regression.set`, `PatternBot.set`, both Phase C presets extended
  with 14 news inputs explicitly OFF. All presets now cover all **98/98** EA inputs with clean
  line endings; no missing, duplicate, or CRCRLF keys.
- **Model hashes re-checked:** `52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3`.
  No features, labels, thresholds, quorum, parity code or model was changed. Phase D is a
  candidate layer, **not promoted**; no live deployment.
- **Validation still required in this order:** (1) guard-OFF/news-OFF regression must reproduce
  1,831.42 USD with Modeling = "Every tick", 2026-08-01 → 11-18, $1,000; (2) run
  `NewsCalendarExport.mq5` on a connected demo chart and confirm a non-empty CSV; (3)
  `PhaseD_News_Only.set` backtest; (4) `PhaseD_News_Guard.set` backtest; (5) demo forward test.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Added opt-in news scoring + blackout helpers | `PatternBot.mq5` | 14 inputs, group 11; OFF = baseline unchanged |
  | Blended fundamental score into every vote | `PatternBot.mq5` (`VoteForTF`, `EvaluateScalp`) | 1.5:1 / 2:1, no look-ahead |
  | Blocked all entry paths in the blackout | `PatternBot.mq5` (`PhaseCEntryOK`) | includes guard "best chance" |
  | Cancelled pending limits during blackout | `PatternBot.mq5` (`OnTick`) | core + scalp magic |
  | Added news source + banner + dashboard state | `PatternBot.mq5` | `News : ON events N source CSV` |
  | Added calendar loader/scorer module | `NewsCalendar.mqh` | live CSV or calendar API |
  | Added CSV exporter script | `NewsCalendarExport.mq5` | tester can now use news |
  | Created news presets and hardened existing ones | 6 `.set` files | 98/98 inputs each |
  | Added operator guide | `PHASED_QUICKSTART.md` | export → regression → news backtests |
  | Models / features / parity / thresholds | none | unchanged — frozen baseline still the only validated model |


## 2026-11-19 16:20–16:30 — Phase D first backtests: VOID, root cause found and fixed

- **User reported "done" after three tester runs.** Inspected `20261119.log` and the three
  `PatternBot_*.csv` files (all UTF-16 LE, no header row).
- **16:20 regression** (`PatternBot_Regression.csv`): `News : OFF`, but 49,219,649 ticks /
  10,178 M30 bars, first banner `2026.01.08`, final **5,250.58 USD** — not the validated OOS
  window (expected 16,117,454 ticks / 3,506 bars, first banner `2026.08.01`, 1,831.42 USD).
  552 DECISION rows, 286 `PENDING_SET`, 66 `PENDING_FAILED` — a much longer test than OOS.
- **16:27 news-only** (`PatternBot_News.csv`): **byte-identical** (12,509,564 bytes) to the
  regression CSV. Banner `News : ON  events 0  source NONE  curr USD` plus
  `WARNING : No news events available...`; zero `NEWS_*` rows. News had no effect at all.
- **16:30 news+guard** (`PatternBot_PhaseC.csv`): 1,727,738 ticks / 366 bars, final
  **1,592.10 USD**; banner `Scalp : ON`, `BaselineGuard: ON`, `News : ON events 0 source NONE`.
  Not a guard/news test of the core SNIPE baseline — the scalp layer traded alongside it.
- **Root cause of `events 0`:** `NewsCalendarExport.mq5` writes a 7-field header
  `time_epoch,currency,impact,title,forecast,prev,actual`. In `FILE_CSV` mode `FileReadString()`
  stops at the first comma, but `CNewsFilter::LoadCsv()` consumed the header with a **single**
  `FileReadString()` call. Only `time_epoch` was skipped; every data row was then shifted by six
  fields, so `StringToInteger("USD")` always returned 0 and all 3,714 events were discarded.
  The exported CSV itself is valid: UTF-16 LE BOM, 3,714 data rows, all exactly 7 fields, no
  embedded quotes/commas, epochs 1,767,232,800–1,798,741,800.
- **Fix:** rewrote `NewsCalendar.mqh` with `ParseCsvHandle()` — it skips fields until the first
  epoch-looking token (>1e9, <4e9), then reads exactly six more fields per event. `LoadCsv()` now
  tries four open modes (Common/local × Unicode/ANSI) and emits a diagnostic
  `NEWS CSV LOAD: <file> rows=<n> source=<COMMON|LOCAL>/<UNICODE|ANSI>` in the tester log.
- **Second bug fixed:** `PhaseD_News_Guard.set` had `EnableScalp=true` (copied from a Phase B
  hybrid preset), which produced the `Scalp : ON` banner at 16:30. Set to `EnableScalp=false`
  and gave it a dedicated `LogFileName=PatternBot_NewsGuard.csv`.
- **Operational:** `PatternBot.set` (the tester's auto-saved inputs) again held guard/news ON and
  scalp ON; overwritten with the hardened guard-OFF/news-OFF regression preset so a Start
  without Load cannot silently run a contaminated config. Always click **Load**.
- **Verification:** both `PatternBot.mq5` and `NewsCalendarExport.mq5` recompiled **0 errors /
  0 warnings** (EX5 at 16:41, header at 16:37). All six key presets re-validated: 98/98 inputs,
  no duplicates, no CRCRLF. Model hashes unchanged.
- **Still pending:** re-run the three validation steps in order with Modeling = "Every tick"
  (generated ticks), From 2026-08-01, To 2026-11-18, deposit $1,000. In MT5 reselect the Expert
  (another EA → PatternBot) or restart MT5 first, otherwise the cached old EX5 is used.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Logged three VOID Phase D runs and their banners | `changelog.md`, tester log, 3 CSVs | news 0 events; wrong window; scalp ON in guard run |
  | Fixed 7-field CSV header/row parsing + 4-way file lookup and diagnostic | `NewsCalendar.mqh` | 3,714 events will load; compile 0/0 |
  | Fixed guard preset scalp layer and log filename | `PhaseD_News_Guard.set` | `EnableScalp=false`, `PatternBot_NewsGuard.csv` |
  | Neutralized auto-saved tester inputs | `PatternBot.set` | now guard/news OFF, scalp OFF |
  | Revalidated all key presets | 6 `.set` files | 98/98 inputs, no dupes, no CRCRLF |
  | Models / features / parity / thresholds | none | unchanged — frozen baseline still the only validated model |

---

## 2026-11-20 10:05 — Phase E-L1: prompt-based news scorer built (offline)

**Source of truth:** `PLAN-2026-11-20-05`. User decision: prompt + few-shot only,
**no weight training / fine-tuning**; VPS is CPU only, 2 GB RAM; no labels existed, so
derive them from M30 for evaluation. Workflow: build the offline scorer + evaluation
harness first to measure whether a news signal has any edge before VPS deployment.

### What was built (`brain/` package, new)

- `config.py` — paths (env-overridable), Ollama host/model defaults, EA-mirroring news inputs.
  Canonical model `qwen2.5:1.5b` (~986 MB, instruct, Q4_K_M) chosen over the longer explicit tag
  after verifying Ollama tags; fallback `llama3.2:1b` (~0.7 GB).
- `data.py` — UTF-16 news calendar loader (header/7-field handling) and M30 close loader.
- `labels.py` — 448 labeled high-impact USD events from `NewsCalendar.csv` + `XAUUSD_M30.csv`.
  Entry = close of the last M30 bar at/before the event; forward 4h (8 bars) and 24h (48 bars);
  verified **0 look-ahead violations**. Base rates: 50.4% up (4h), 51.1% up (24h).
- `heuristic.py` — faithful port of `NewsCalendar.mqh` `Polarity()` + per-event
  `FundamentalScore()`; score -1..+1 (positive = gold up), f = 0.5 + 0.5 * 0.8 * score.
- `prompts/v1.txt` — versioned prompt, 8 hand-scored few-shot examples, strict JSON contract,
  `temperature=0` via client.
- `ollama_client.py` — stdlib-only `/api/chat` client (no `requests`), injectable `chat_fn`,
  `parse_json_object()` tolerates code fences.
- `news_scorer.py` — per-event cache keyed `time|currency|title`, atomic cache writes, JSONL
  audit (raw response, model, prompt version, latency, cached flag).
- `evaluate.py` — heuristic / random(seed 42) / LLM comparison; accuracy, coverage, tie-aware AUC.
- `selftest.py` — offline verification (heuristic port, AUC, label integrity, LLM prompt/parse/
  cache/audit with an injected fake chat function) — **ALL PASS**.
- `README.md` — operator guide; `setup_vps.sh` — idempotent 4 GB swap + Ollama + model pull.

### Key finding — the production heuristic has no directional edge

`brain/data/eval_report.json` (448 events, impact >= 2):

| Scorer | 4h AUC | 4h accuracy | 24h AUC | 24h accuracy | Coverage |
|---|---|---|---|---|---|
| Deterministic heuristic (`NewsCalendar.mqh` port) | 0.4999 | 0.5025 | 0.5210 | 0.5248 | 0.902 |
| Random (seed 42) | 0.4901 | 0.5208 | 0.4603 | 0.4792 | 0.964 |

The heuristic is net short (257 down / 147 up / 44 neutral) but does not discriminate direction.
A faithfully-ported quirk contributes: when `forecast` is `NA` the EA uses `0.0`, so
`surprise = actual - 0` saturates the score to ±1.0. This is production behavior, preserved for a
fair comparison. **Consequence:** the LLM must clearly beat ~0.50 AUC to justify adoption;
otherwise keep the deterministic layer and rely on blackout/volatility control, not direction.

### Commands run

```
.\\venv\\Scripts\\python.exe -m brain.evaluate --build-labels --scorers heuristic,random
.\\venv\\Scripts\\python.exe -m brain.selftest
```
No Ollama on this PC (`http://localhost:11434` unreachable), so the LLM scorer was exercised only
via the injected fake chat function in selftest; `--scorers llm` prints `LLM SKIPPED` rather than
fabricating a score.

### Still pending

- VPS: `sudo bash brain/setup_vps.sh`, then run `brain.evaluate --scorers llm` and inspect audit.
- Integrate with the bridge from PLAN-2026-11-20-03/-04; demo forward only, no live deployment.
- Phase D regression drift (2,040.22 vs 1,831.42) remains the unresolved gate for the EA news run.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Built offline news scorer package (labels, baseline, prompt, client, cache, eval, selftest) | `brain/` (new) | selftest ALL PASS; 448 labeled events |
  | Measured production heuristic on labeled events | `brain/data/eval_report.json` | ~random: 4h AUC 0.4999, 24h AUC 0.5210 |
  | Recorded PLAN-05 as CODE BUILT; aligned model tags to canonical `qwen2.5:1.5b` | `PLAN.md`, `AGENTS.md` | docs in sync |
  | Frozen model / EA / presets / MQL5 code | none | untouched — `52cb3372828cca11` still the only validated model |


## 2026-11-20 11:15 — VIFX daily 06:00 capture workflow (research feed only)

**Source of truth:** `tools/scrapper/data/ledger/broker_calls.jsonl` and the immutable
snapshots under `tools/scrapper/data/snapshots/vifx/`.

### Runs reviewed

| Capture ID | UTC | parse_status | Result |
|---|---|---|---|
| `vifx_20261120T035912Z_3d4458b4` | 03:59:12Z | `partial` | daily-suggestion article skipped; no direction/price/reviews |
| `vifx_20261120T040613Z_55f51a66` | 04:06:13Z | `ok` | SELL 3690, TP 3660, SL 3720; both review fields populated |

### Findings

1. The 03:59 capture only fetched fundamental + technical. The saved
   `technical/cards.json` contained 20-Nov cards for OIL, NASDAQ100, GBPUSD,
   EURUSD, DOW30 and AUDUSD — **no XAUUSD** — so the page-1-only resolver logged
   `no card/link matching 'DAILY MARKET SUGGESTION XAUUSD' found` and skipped the
   article. `inspect` had resolved it minutes earlier only because the XAUUSD
   card was still on page 1 at that time. Fix: `scan_pages: 3` on the derived
   URL; `collect_pages()` now augments the source page with cards from listing
   pages 2..N when no match exists on page 1. An offline test covers the exact
   "XAUUSD absent from page 1" case.
2. Live `inspect` after the fix scanned pages 2 and 3 (found an 18-Nov XAUUSD
   article); the subsequent live capture found the freshly published 20-Nov
   article on page 1. The resolver therefore handles both orderings.
3. The daily article's `ANALISIS | REVIEW` table is now preferred over the
   truncated listing excerpts (`fundamental_review` / `technical_review`).
4. `compare` initially showed a misleading `agree=false` for the partial row
   and reported `NOT_TRIGGERED` when there were simply no bars after capture.
   Fixed: partial rows are skipped by default (`--include-partial` to see them),
   and a missing post-capture M30 window now yields `triggered=null` /
   `not_triggered=null` with a `no M30 bars after capture` note.
5. `research/data/XAUUSD_M30.csv` ends at epoch `1795075200`
   (2026-11-19 08:00Z), before the capture, so the 20-Nov call cannot yet be
   scored. `MQL5/Files/PatternBot.csv` contains only 19-Nov decisions, so there
   is no same-day bot decision to compare either.

### Commands run

```
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli selftest        # ALL PASS (9 checks)
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli check
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli inspect --page all --cards --pagination --max-lines 2
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli capture
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli compare --offset-days 0
```

### Next steps

- Refresh M30 history before trusting any trigger score.
- Let the 06:00 capture run for several days, then compare agreement.
- VPS Ollama evaluation and Phase D regression remain pending from earlier plans.
- No EA / model / preset changes: frozen `52cb3372828cca11` untouched.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Scan up to 3 technical listing pages when the XAUUSD card is absent from page 1 | `vifx-broker.json`, `broker.py` (`_augment_listing_cards`) | live capture now resolves the article; offline regression test added |
  | Extract `ANALISIS | REVIEW` table into `fundamental_review` / `technical_review` | `broker.py`, `ledger.py` | both fields populated on 04:06 capture |
  | Skip partial ledger rows in `compare`; add `--include-partial` | `cli.py` | comparison no longer shows misleading `agree=false` |
  | Distinguish stale M30 cache from a real NOT_TRIGGERED | `evaluate.py`, `selftest.py` | `triggered=null` + explicit refresh note |
  | Documented page scanning, M30 refresh and partial-row policy | `tools/scrapper/README.md`, `changelog.md` | operator docs in sync |
  | EA / MQL5 / model / presets | none | untouched — research feed only |


## 2026-11-20 13:31 — VIFX scrapper README cleanup

**Source reviewed:** `tools/scrapper/README.md` (user-updated copy).

### Findings and action

- The README had 72 lines of useful VIFX structure notes appended as raw HTML.
  They were rewritten as clean Markdown sections and tables; no technical fact
  was intentionally dropped.
- Kept the stable parser hooks: `tbl-teknikal-ohlc`, `tbl-teknikal-calendar`,
  `tbl-teknikal-suggest`, `tbl-teknikal-support-resistance`, and
  `tbl-teknikal-review`.
- Kept the `TRADING SUGGEST` explanation: the header has four cells because
  `BUY/SELL` uses `colspan="2"`, while each data row has five cells. The parser
  aligns the day/direction/entry/TP/SL fields from the right.
- Kept the VIFX sample data: trading calls, OHLC row, calendar columns/rows,
  support/resistance levels, and both review excerpts (including the
  `MARKET RIVIEW` spelling note).
- Added `run_daily_0600.ps1` to the layout table and escaped the `ANALISIS |
  REVIEW` ledger entry so the Markdown table renders correctly.
- Verified the cleaned file contains 0 raw `<table|tr|td|th|div>` tags and has a
  consistent heading structure.

### Status

- Full Qwen evaluation was still running at 13:31 (started 13:24);
  `brain/data/eval_report.json` still contained the earlier n=10 result, so no
  full-run AUC conclusion is recorded yet.
- No scrapper code, EA code, preset, or model was changed. Frozen baseline
  `52cb3372828cca11` remains untouched.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Converted raw VIFX HTML notes to clean Markdown | `tools/scrapper/README.md` | 0 raw HTML tags; all structure notes preserved |
  | Added scheduler wrapper and table-hook documentation | `tools/scrapper/README.md` | `run_daily_0600.ps1` and `tbl-teknikal-*` hooks documented |
  | Recorded the documentation cleanup | `changelog.md` | matrix + append-only entry updated |
  | EA / MQL5 / model / presets | none | untouched — research/docs only |


## 2026-11-20 13:38 — VIFX article tables exported to CSV

**Source of truth:** immutable snapshot
`tools/scrapper/data/snapshots/vifx/vifx_20261120T040613Z_55f51a66/daily_suggestion/tables.json`.

### What was added

- New `tools/scrapper/tables_export.py`, stdlib only. It reads saved snapshots
  (no network) and writes five append-only CSVs under `tools/scrapper/data/`.
- New CLI command `export-tables` with `--capture-id` and `--out-dir`.
  Default = all ledger rows with `parse_status=ok`.
- `run_daily_0600.ps1` now runs `export-tables` after `capture` and checks both
  exit codes instead of only the last command.
- README documents the five output files, schemas and re-run behaviour.

### Outputs from the 20-Nov capture

| File | Data rows | Key result |
|---|---:|---|
| `vifx_ohlc.csv` | 1 | THURSDAY O 3727.93 / H 3758.26 / L 3620.11 / C 3624.97 |
| `vifx_economic_calendar.csv` | 5 | 5 USD events; blank day cells inherit FRIDAY |
| `vifx_trading_suggest.csv` | 5 | MON-FRI calls; FRIDAY SELL 3690 / TP 3660 / SL 3720 |
| `vifx_support_resistance.csv` | 7 | R3-R1, PIVOT, S1-S3; no false numeric parse from `R3` |
| `vifx_market_review.csv` | 2 | FUNDAMENTAL + TECHNICAL; source URL split out |

All rows include `capture_id`, `captured_utc`, `date_local` and `source_url`.
Re-running the command kept the same row counts (full-row de-duplication).

### Commands run

```
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli selftest        # ALL PASS (10 checks)
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli export-tables
.\\venv\\Scripts\\python.exe -m tools.scrapper.cli export-tables   # idempotency check
```

### Status

- These CSVs are a research feed only; they do not feed the EA.
- Frozen model `52cb3372828cca11`, EA, MQL5 code and presets were untouched.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Added snapshot-to-CSV exporter for five VIFX article tables | `tools/scrapper/tables_export.py` (new) | STDlib only; parses all five table shapes |
  | Added `export-tables` CLI command | `tools/scrapper/cli.py` | default all ok captures; `--capture-id` / `--out-dir` supported |
  | Added offline export tests and dedupe check | `tools/scrapper/selftest.py` | selftest ALL PASS (10 checks) |
  | Wired daily scheduler wrapper to export after capture | `tools/scrapper/run_daily_0600.ps1` | capture and export exit codes both checked |
  | Documented CSV schemas and generated the first five files | `tools/scrapper/README.md`, `tools/scrapper/data/vifx_*.csv` | 1 / 5 / 5 / 7 / 2 rows exported; rerun idempotent |
  | EA / MQL5 / model / presets | none | untouched — research data only |


## 2026-11-20 13:59 — VIFX symbol folders + all-pagination XAUUSD archive

**User decisions:** no `source_url` column in the table CSVs; crawl all
pagination for XAUUSD only; keep symbols in separate folders.

### Changes

- CSV schema now starts with `symbol`; filenames are `vifx_<SYMBOL>_*.csv`
  and files live under `tools/scrapper/data/<SYMBOL>/`. The old root-level
  `vifx_*.csv` files were removed after migration.
- `source_url` was removed from the five CSV schemas and from export metadata.
  It remains in snapshots, the main ledger and the new archive manifest.
- New `tools/scrapper/archive.py` + CLI `crawl-all`. It walks the technical
  listing pagination (945 pages live), filters
  `Daily Market Suggestion XAUUSD`, caches listing HTML under
  `data/archive/listings/`, writes immutable article snapshots, records
  `data/archive/article_manifest.jsonl`, and exports parsed tables.
- `http_fetch` now caches robots.txt per host+user-agent so a 945-page crawl
  does not issue 945 robots requests.
- CLI options: `--symbol`, `--page`, `--max-pages`, `--delay`, `--out-dir`,
  `--timeout`, `--ignore-robots`, `--dry-run`.

### Verification so far

- `selftest`: **ALL PASS (10 checks)** after the schema/folder changes.
- 3-page test: 5 candidates, 2 newly archived articles (19-Nov and 18-Nov),
  3 already known, 0 errors. Added 2 OHLC / 14 calendar / 10 suggest /
  14 S-R / 4 review rows.
- Full 945-page crawl launched at 13:59 and still running at the time of this
  entry. Final counts will be recorded when it completes.

### Full Qwen evaluation result (448 events)

| Scorer | 4h AUC | 24h AUC | Coverage |
|---|---:|---:|---:|
| Production heuristic | 0.4999 | 0.5210 | 0.9018 |
| Random | 0.4901 | 0.4603 | 0.9643 |
| `qwen2.5:1.5b` v1 prompt | 0.4915 | 0.4359 | 0.9174 |

Qwen does **not** clearly beat the heuristic; 24h is worse. No adoption, no
EA change, no live deployment. Audit: 445 cached rows in
`brain/cache/audit_v1.jsonl`.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Removed `source_url` from export schema | `tools/scrapper/tables_export.py`, `selftest.py` | CSV headers verified without it |
  | Moved CSVs to per-symbol folders | `tools/scrapper/tables_export.py`, `tools/scrapper/data/XAUUSD/` | `data/XAUUSD/vifx_XAUUSD_*.csv` |
  | Added resumable all-pagination crawler | `tools/scrapper/archive.py`, `cli.py` | 3-page test PASS; full crawl running |
  | Cached robots.txt per host | `tools/scrapper/http_fetch.py` | avoids ~1,000 redundant requests |
  | Documented archive + symbol folders | `tools/scrapper/README.md` | operator commands and structure updated |
  | Recorded full Qwen evaluation | `changelog.md` | Qwen not promoted |
  | EA / MQL5 / model / presets | none | untouched — research only |


## 2026-11-20 14:11 — Fundamental news detail archive (code built)

**User request:** create a `news` folder inside the symbol folder and crawl
fundamental detail pages for past months.

### Implementation

- New `tools/scrapper/news_archive.py` and CLI `crawl-news`.
- Crawls the 499-page fundamental listing, filters articles whose title or
  excerpt contains `XAUUSD`, `EMAS` or `GOLD` (plus the requested symbol),
  then fetches each article detail page.
- Article body is extracted from the first `.post-content` block; the repeated
  heading and short boilerplate lines are dropped.
- Output CSV:
  `data/XAUUSD/news/vifx_XAUUSD_news.csv` with columns `symbol`,
  `article_id`, `date_local`, `title`, `author`, `excerpt`, `body`,
  `word_count`, `snapshot_id`, `fetched_utc`. **No source URL column.**
- Raw article HTML is saved under `data/snapshots/vifx_news/<snapshot_id>/article/`.
- Progress manifest: `data/archive/news_manifest.jsonl`; listing cache:
  `data/archive/listings/fundamental/`. Reruns skip completed articles.
- CLI options: `--symbol`, `--max-pages`, `--delay`, `--timeout`,
  `--ignore-robots`, `--dry-run`.

### Verification

- Offline selftest added for symbol filtering, author/date/body extraction and
  the no-source-URL schema. **ALL PASS (11 checks)**.
- Full network crawl was not started yet because the 945-page XAUUSD table
  crawl is still running; only one crawler will hit VIFX at a time.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Added fundamental news detail crawler | `tools/scrapper/news_archive.py` (new) | 499-page listing + article detail extraction |
  | Added `crawl-news` CLI command | `tools/scrapper/cli.py` | symbol filter, max-pages, delay, dry-run |
  | Added offline parser tests | `tools/scrapper/selftest.py` | ALL PASS (11 checks) |
  | Documented `data/<SYMBOL>/news/` layout | `tools/scrapper/README.md` | output schema and manifest documented |
  | EA / MQL5 / model / presets | none | untouched — research only |


## 2026-11-20 14:20 — HTTP retry/backoff, full crawl resumed

The first full `crawl-all` run stopped at **page 100/945** with 23
`http.client.IncompleteRead` errors (`archived=50 candidates=157 errors=23`).
It was stopped deliberately; no data was lost because listing pages and article
manifests are cached.

- `http_fetch.fetch()` now retries transient failures with exponential backoff:
  `IncompleteRead`, `HTTPException`, socket/connection errors/timeouts and HTTP
  429/5xx. Non-retryable 4xx errors fail immediately. Retry notes are preserved
  in snapshot metadata for audit.
- New CLI flags on `crawl-all` and `crawl-news`: `--retries` (default 3) and
  `--backoff` (default 0.8 s).
- Verification: scrapper selftest **ALL PASS (11 checks)**; `py_compile` OK.
- Resumed with `--retries 4 --backoff 1.0`; final counts pending.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Retry/backoff for transient HTTP errors | `tools/scrapper/http_fetch.py` | `IncompleteRead`, 5xx/429, timeouts covered |
  | Exposed retry CLI flags | `tools/scrapper/cli.py`, `archive.py`, `news_archive.py` | `--retries`, `--backoff` |
  | Offline verification | `tools/scrapper/selftest.py` | ALL PASS (11 checks) |
  | EA / MQL5 / model / presets | none | untouched — research only |


## 2026-11-20 14:25 — PLAN-06: experimental LoRA preparation (not promoted)

**User request:** "prepare LoRA to train the qween model". This explicitly
relaxes the earlier "no fine-tuning in v1" rule **for this experiment only**;
the v1 prompt scorer stays unchanged and remains the production path.

**Hardware found:** NVIDIA RTX 5050 Laptop, 8 GB VRAM, 31.3 GB RAM (driver
591.84 / CUDA 13.1). Training is local only; the 2 GB VPS stays inference-only.

### Built

- `brain/lora/build_dataset.py`: 448 labeled events → **313 train / 135 eval**
  temporal JSONL in exact Qwen chat format (24h horizon, score scale 0.5%).
  `actual` is blanked by default so training cannot use post-release data that
  is unavailable at inference. Deterministic, no-shuffle split.
- `brain/lora/train_lora.py`: 4-bit NF4 QLoRA, r16/alpha32, all attention+MLP
  projections, 3 epochs, lr 1e-4, batch 1 × grad-accum 8, max len 1536;
  prompt tokens masked from loss. `--dry-run` works without torch.
- `brain/lora/evaluate_lora.py`: held-out AUC/accuracy/coverage vs heuristic on
  the same 135 events, both 4h and 24h.
- `brain/lora/export_ollama.py`: dev-only merge + Modelfile (temperature 0).
- `brain/lora/requirements-lora.txt`, `README.md`, `selftest.py`.
- `PLAN.md`: new `PLAN-2026-11-20-06` with the adoption gate.

### Verification / status

- `brain.lora.selftest`: **ALL PASS** (schema, split, no leakage, determinism,
  dry-run without torch); all modules `py_compile` OK.
- Dry-run reports missing `torch/transformers/peft/bitsandbytes/accelerate` in
  the runtime venv — expected. **No ML environment installed, no training run.**
- Not promoted. Adoption needs: separate `.venv-lora`, training, clear win over
  the heuristic on both horizons on the untouched holdout, walk-forward + OOS,
  then demo forward only.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Added LoRA dataset builder | `brain/lora/build_dataset.py` (new) | 313/135 rows, `actual` blanked, deterministic |
  | Added QLoRA trainer + dry-run | `brain/lora/train_lora.py` (new) | config verified; training not started |
  | Added held-out evaluator | `brain/lora/evaluate_lora.py` (new) | LoRA vs heuristic on 4h/24h |
  | Added dev Ollama export | `brain/lora/export_ollama.py` (new) | merge + Modelfile, not deployed |
  | Documented experiment + gate | `brain/lora/README.md`, `brain/README.md`, `PLAN.md` | `PLAN-2026-11-20-06` recorded |
  | Offline verification | `brain/lora/selftest.py` (new) | ALL PASS |
  | EA / MQL5 / model / presets | none | untouched — research only |


## 2026-11-20 14:32 — Crawl paused; LoRA environment setup started

**User decision:** pause the VIFX crawls and start LoRA work now.

- `crawl-all` was stopped cleanly at **page 125/945**, `archived=37`,
  `candidates=218`, **0 errors** (the retry fix eliminated the earlier
  `IncompleteRead` failures). Cached listing pages and article manifests are
  intact, so a later run resumes without redoing completed work.
- A dedicated `.venv-lora/` was created with Python 3.12.10 and pip 26.3 so the
  stdlib-only runtime `venv/` stays untouched.
- Installing CUDA PyTorch from the cu128 index (RTX 5050 / sm_120 needs a CUDA
  build); remaining ML packages come from `brain/lora/requirements-lora.txt`.
- Next: verify `torch.cuda.is_available()`, download the HF base model
  `Qwen/Qwen2.5-1.5B-Instruct`, train, then evaluate on the 135-event temporal
  holdout. No promotion without the full gate; no EA/model/preset changes.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Paused resumable article crawl | `tools/scrapper/data/archive/` | stopped at 125/945, 0 errors |
  | Created isolated ML environment | `.venv-lora/` (generated) | Python 3.12.10, pip 26.3 |
  | Started CUDA PyTorch install | `.venv-lora/` | in progress |
  | Created `brain/lora/self/` + runner | `brain/lora/self/`, `run_all.ps1` | adapter/merged/report defaults point here |
  | EA / MQL5 / model / presets | none | untouched — research only |


## 2026-11-20 14:55 — CUDA download aborted; Colab T4 LoRA path

**User reports very slow local internet.** Measured: CUDA wheel endpoint
~130 KB/s (2.6 GB → hours), PyPI CPU torch ~230 KB/s, Hugging Face ~158 KB/s.
Parallel ranged requests failed with `IncompleteRead`, so no speedup was
available locally.

- CUDA PyTorch download **aborted by user request** at 244.2 / 2,625.6 MiB
  (9.3%), pip processes stopped and the partial wheel removed. `.venv-lora`
  remains empty of ML packages; the runtime `venv/` was never touched.
- Added a **free Colab T4** path instead: `brain/lora/colab_train.py` (standalone
  QLoRA train + held-out eval, fp16 on T4 / bf16 when available) and
  `brain/lora/LoRA_ColabTrain.ipynb` (install → upload 4 small files → train →
  download adapter.zip + report). Only ~1 MB up / ~40 MB down.
- Local `train_lora.py` / `evaluate_lora.py` now choose fp16 automatically on
  GPUs without bf16 support.
- Verification: notebook JSON parses (5 cells), all LoRA scripts compile,
  `brain.lora.selftest` **ALL PASS**. Training itself is still pending — it
  must be run in Colab; no results exist yet and nothing is promoted.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Aborted slow CUDA wheel download | `.venv-lora/` | partial file removed, no torch installed |
  | Added standalone Colab trainer | `brain/lora/colab_train.py` (new) | 313/135 split, prompt v1, LoRA vs heuristic |
  | Added Colab notebook runbook | `brain/lora/LoRA_ColabTrain.ipynb` (new) | 5 cells, validated JSON |
  | fp16 fallback on non-bf16 GPUs | `brain/lora/train_lora.py`, `evaluate_lora.py` | compile OK |
  | Documented slow-internet workflow | `brain/lora/README.md` | Colab is now the recommended path |
  | EA / MQL5 / model / presets | none | untouched — research only |


## 2026-11-20 15:06 — Colab transformers-version compatibility fix

The user's first Colab run failed at `TrainingArguments(...)` with
`unexpected keyword argument 'warmup_ratio'` (newer transformers release in
Colab). Both trainers now inspect `TrainingArguments.__init__` and pass only
supported kwargs, with a `warmup_steps` fallback. No model/config change.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Filter unsupported TrainingArguments kwargs | `brain/lora/colab_train.py`, `train_lora.py` | compatible with old/new transformers |
  | Verification | `py_compile`, `brain.lora.selftest` | ALL PASS |
  | EA / MQL5 / model / presets | none | untouched — research only |


## 2026-11-20 16:09 — LoRA training made disconnect-safe (checkpoint + resume)

**User asked:** "make sure the training have a checkpoint so i can disconnect".
No model/prompt/EA change — this is trainer durability only.

- **Periodic checkpoints:** `Trainer` now uses `save_strategy="steps"`,
  `save_steps=20` (`LORA_SAVE_STEPS`) and `save_total_limit=3`
  (`LORA_KEEP_CKPTS`). With 313 rows / batch 1 / grad-accum 8 this is ~40
  optimizer steps per epoch, so ~6 checkpoints over 3 epochs.
- **Stable downloadable artifact:** a `TrainerCallback` copies each checkpoint's
  `adapter_model.safetensors` + `adapter_config.json` into `lora_self/adapter/`
  and atomically rewrites `adapter.zip` + `checkpoint_status.json`. A partial
  adapter can therefore be downloaded mid-training; the status file records
  step / epoch / timestamp / `CHECKPOINT` vs `COMPLETE`.
- **Resume:** on startup the script picks the newest `trainer/checkpoint-*`.
  If `/content` was wiped, and `LORA_DRIVE` is set (notebook cell 3 mounts
  Drive), the newest Drive checkpoint is copied back first, then
  `trainer.train(resume_from_checkpoint=...)` continues from that step.
  Drive failures are logged and never abort training.
- **Colab notebook (now 9 cells):** Drive mount, upload, **background** training
  launch (`subprocess.Popen`), repeatable progress cell, partial-download cell,
  wait cell, final-download cell. Background launch is what makes the other
  cells usable while training runs.
- **Local trainer equivalent:** `train_lora.py` gained `--save-steps`,
  `--keep-checkpoints`, `--resume`; checkpoints go to `self/adapter/trainer/`
  and the same stable zip/status is written. The zip deliberately excludes
  `trainer/` (optimizer state is not part of the downloadable adapter).
- A subtle bug was caught by the new selftest: `checkpoint_root()` had captured
  `OUT` as a default argument at import time, so an env/test override was
  ignored. It now resolves `OUT` at call time.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Step checkpoints + resume from newest | `brain/lora/colab_train.py`, `train_lora.py` | `save_steps=20`, keep 3, `resume_from_checkpoint` |
  | Stable `adapter.zip` + `checkpoint_status.json` mirror | `brain/lora/colab_train.py`, `train_lora.py` | atomic replace; partial adapter downloadable any time |
  | Optional Google Drive checkpoint persistence | `brain/lora/colab_train.py` + notebook cell 3 | survives runtime recycle; best-effort, never fatal |
  | Notebook: background train / status / partial + final download | `brain/lora/LoRA_ColabTrain.ipynb` | 9 cells, valid JSON |
  | Offline checkpoint tests (ordering, publish, Drive restore, zip excludes trainer/) | `brain/lora/selftest.py` | `py_compile` + `brain.lora.selftest` **ALL PASS** |
  | Updated slow-internet runbook | `brain/lora/README.md` | documents disconnect/resume procedure |
  | EA / MQL5 / model / presets | none | untouched — research only |

**Still pending:** re-upload the updated `colab_train.py` (and notebook) in
Colab, run training, inspect `eval_report.json`. No adapter exists yet and
nothing is promoted. Phase D regression (1,831.42 USD) remains pending.


## 2026-11-20 16:26 — Colab input `FileNotFoundError` fixed

**User error:** `FileNotFoundError: [Errno 2] No such file or directory:
'/content/train.jsonl'`. Cause: the training cell was run before the upload
cell, or the free runtime was recycled and wiped `/content`.

- `colab_train.py` now calls `resolve_input()` for `train.jsonl` and
  `eval.jsonl`. It checks the configured path, then shallow-searches
  `/content`, `LORA_DRIVE/inputs` and `LORA_DRIVE`, and on failure prints the
  files actually present in `/content` plus the instruction to run the upload
  cell. `news_labels.csv` stays optional (falls back to `meta.up`).
- Notebook cell 4 now **restores inputs from Drive** when present, otherwise
  uploads them into the stable `/content/lora_inputs/` folder, mirrors them to
  Drive, and sets `LORA_TRAIN` / `LORA_EVAL` / `LORA_LABELS`. Those env vars are
  inherited by the background training subprocess in cell 5.
- Cell 4 prints `{train.jsonl: True, eval.jsonl: True, news_labels.csv: True}`
  so a skipped upload is obvious before training starts.
- Verification: notebook JSON parses (9 cells), `py_compile` OK,
  `brain.lora.selftest` **ALL PASS**, including a new input-resolution test
  (direct path, Drive shallow search, optional-missing fallback).

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Shallow input search + actionable missing-file diagnostic | `brain/lora/colab_train.py` | no more opaque `/content/train.jsonl` error |
  | Input restore-from-Drive / upload / mirror + env vars | `brain/lora/LoRA_ColabTrain.ipynb` (cell 4) | inputs survive runtime recycle |
  | Offline input-resolution test | `brain/lora/selftest.py` | `ALL PASS` |
  | Updated Colab runbook | `brain/lora/README.md` | documents run order and recycle recovery |
  | EA / MQL5 / model / presets | none | untouched — research only |

**User action:** re-upload the notebook and `colab_train.py`, then run cells 1–5
in order (cell 4 must finish before cell 5). Training results still pending.


## 2026-11-21 04:49 — Colab GPU quota blocked; local CUDA path started

Colab reported "You cannot currently connect to a GPU due to usage limits".
No checkpoint or input data was lost (Drive holds both). The user chose to
**train on this PC** instead of waiting for the free-T4 quota.

- Confirmed local hardware: RTX 5050 Laptop **8,151 MiB**, driver 591.84,
  Python 3.12.10; `.venv-lora` contains only pip (no torch/transformers).
- Added `brain/lora/download_wheel.py`: a **resumable** HTTP-Range downloader
  (8 MiB requests, 8 retries with backoff, `.part` + `.status.json`, SHA256
  verification) because pip cannot resume and this link is ~150–230 KB/s.
  A 1 MiB ranged fetch from the PyTorch CDN was verified successfully.
- Started the CUDA wheel download in the background to
  `%LOCALAPPDATA%\Temp\opencode\wheels\torch-2.11.0+cu128-cp312-cp312-win_amd64.whl`
  (~2,625.6 MiB, expected ~3 hours). If interrupted, rerun the same command —
  it continues from the `.part` file instead of restarting.
- Documented local install, train and `--resume` steps in `brain/lora/README.md`
  (checkpoints live in `brain/lora/self/adapter/trainer/checkpoint-*`).

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Resumable ranged wheel downloader | `brain/lora/download_wheel.py` (new) | 1 MiB range test PASS; SHA256 + status file |
  | Background CUDA wheel download started | `%TEMP%\opencode\wheels\` | in progress (~2.6 GB) |
  | Local install / resume runbook | `brain/lora/README.md` | documents `.venv-lora`, `--resume`, checkpoint path |
  | EA / MQL5 / model / presets | none | untouched — research only |

**Pending:** wheel install → `requirements-lora.txt` → `train_lora` (3 epochs,
checkpointed) → `evaluate_lora`. No adapter or eval report exists yet; nothing
is promoted. Phase D regression (1,831.42 USD) still pending.

The wheel download was stopped at the user's request shortly after this entry
(~04:55); both downloader processes were terminated and the **392 MiB `.part`
file was deliberately kept** so it can be resumed or replaced by the user's
own download.


## 2026-11-21 05:16 — Phase D news+guard MT5 run reviewed (NOT a validation)

**Source:** `...\Agent-127.0.0.1-3000\logs\20261121.log` (UTF-16) and
`...\Agent-127.0.0.1-3000\MQL5\Files\PatternBot_NewsGuard.csv` (24,389 rows,
UTF-16, no header). User reported: "i already test the news guard preset in mt5".

**Banner / parameters — all correct:**
`Mode : SNIPE (presets ON)`, `Snipe limit : ON`, `Thresholds : BUY > 0.55
SELL < 0.45` with **no (OVERRIDE)**, `Model hash : 52cb3372828cca11`,
`Core : ON / Scalp : OFF`, `BaselineGuard: ON`, `News : ON events 3714 source CSV
curr USD`, fundamental 1.50:1 / high-impact 2.00:1, blackout -30/+15 min, cancel
pending ON. `UseNewsFilter=true`, `NewsCurrencies=USD`, `NewsMinImpact=2`,
`NewsCsvFile=NewsCalendar.csv`, `NewsStrength=0.8`, `OverrideThresholds=false`,
`LogFileName=PatternBot_NewsGuard.csv`. **News CSV loader fix confirmed working:**
`NEWS CSV LOAD: NewsCalendar.csv rows=3714 source=COMMON/UNICODE` (early void
runs had `events 0`).

**Run envelope:** 2026-08-01 → 2026-11-17 23:58, initial deposit **$1,000**,
"every tick generating", 16,117,454 ticks / 3,506 bars, 2:31:16 runtime.
**Final balance 894.80 USD (−105.20 / −10.52%)** vs baseline OOS 1,831.42 →
**−936.62 USD worse**.

**EA event findings:**
- `DECISION` **1,285** rows: **799 SELL / 486 BUY**. Baseline OOS was
  **100 decisions, all SELL**. News blending changed the signal character —
  `NEWS_SCORE` 9,617 rows (HIGH 2,831 / NORMAL 1,814 / NO_DATA 4,972; 4,645
  rows carried a real `f`). Mean blended p: HIGH 0.4572, NORMAL 0.4326 vs
  pure technical 0.4651; `f` takes extreme 0.1 / 0.9 values. The deterministic
  heuristic is ~random on our labels (4h AUC 0.4999), so this is injected noise
  overriding a genuinely short-only edge.
- `NEWS_BLOCK` 119 (77 blackout windows), so blackout worked as designed.
- `PENDING_SET` 6, `PENDING_FAILED` 24 — **all 24 fail with `[Invalid price]`
  (10015 / 4756)**, the known un-fixed 1-point clamp in `PlacePending()`
  (planned `MinStopDistancePoints`, PLAN-2026-11-20-02, still not implemented).
- `HIGH_CONVICTION` 54, `BEST_CHANCE` 2. Only **one** position filled:
  sell 0.1 @ 4081.28 on 08-05 03:35, stopped out @ 4091.27 08-05 04:40,
  `DEAL_OUT sl -102.70`.
- **Guard is why the run stayed flat:** `RISK_HALT` 76 (74 `total_drawdown`,
  1 `giveback`, 1 `daily_loss`). Give-back fired 08-05 03:38 (0.70 vs peak
  1.50), daily-loss 08-05 04:11 (949.10 < 950.00 floor), then the **10% peak
  equity DD kill switch** latched 08-06 01:00 (894.80 vs floating peak 1030.50
  = 13.2% DD). From 08-06 02:00 to 11-17 23:30 the guard skipped **1,116**
  signals for `total_drawdown` (+18 earlier `daily_loss`) — i.e. the EA was
  dead for ~3.5 of the 4 test months. The 1030.50 peak was **floating** profit
  on the single loser, not realised gains.

**Verdict:** this is a **valid configuration but not a Phase D validation**.
The mandated guard-OFF/news-OFF regression (must reproduce **1,831.42 USD**,
Every tick, 2026-08-01 → 11-18, $1,000) was never run first, so news and guard
effects cannot be isolated. What is observable is unfavourable: news blending
produced 486 BUY decisions in a short-only edge, the known `[Invalid price]`
bug destroyed 24 pending entries, and the guard's 10% DD latch permanently
disabled trading after one −102.70 loss. **No promotion; Phase D stays
unvalidated.** No EA, MQL5, model, preset or frozen-model changes were made.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Reviewed Phase D news+guard tester run (config, decisions, news usage, guard events, trades) | `20261121.log`, `PatternBot_NewsGuard.csv` | 894.80 USD; config correct; news CSV 3,714 rows |
  | Documented why the run is not a validation | `changelog.md`, `AGENTS.md` (Phase D status) | regression still missing; no promotion |
  | Stopped CUDA wheel download at user request, kept partial | `%TEMP%\opencode\wheels\*.part` | 392 MiB kept; user downloads himself |
  | EA / MQL5 / model / presets | none | untouched |

**Next (manual MT5, in this order):** (1) guard-OFF/news-OFF regression →
must print 1,831.42 USD; (2) `PhaseD_News_Only.set` (news only) → isolate news;
(3) `PhaseD_News_Guard.set` again only if (1) and (2) are understood. No live
deployment.


## 2026-11-21 07:15 — Local CUDA LoRA training started

User installed the CUDA torch wheel and ran the training start step.

- Verified environment first: `torch 2.11.0+cu128, cuda True, NVIDIA GeForce
  RTX 5050 Laptop GPU`; packages `transformers 5.23.0, peft 0.22.0,
  bitsandbytes 0.50.2, accelerate 1.16.0, datasets 5.2.0, safetensors 0.8.0`;
  `import brain.lora.train_lora` OK; data present:
  `brain/lora/data/train.jsonl` (313 rows, 12,647,749 bytes),
  `brain/lora/data/eval.jsonl` (135), `brain/data/news_labels.csv` (61,354 bytes).
- Started training in the background:
  ```powershell
  New-Item -ItemType Directory -Force -Path brain\lora\self
  & '.venv-lora\Scripts\python.exe' -m brain.lora.train_lora > 'brain\lora\self\train_local.log' 2>&1
  ```
  (Shell ID `sh_1fb756271001ILr8Pe7yffnPq6`, PID 31960. User steps in conversation:
  **wheel install** → `requirements-lora.txt` → **train**.)
- Check progress (safe anytime):
  ```powershell
  Get-Content brain\lora\self\train_local.log -Tail 10
  ```
  or check the status file `brain/lora/self/adapter/trainer/checkpoint_status.json`.
  Checkpoints write every 20 optimizer steps (3 kept) — partial progress is
  always available on interrupt.
- When training finishes, run the gate:
  ```powershell
  .\.venv-lora\Scripts\python.exe -m brain.lora.evaluate_lora --adapter brain\lora\self\adapter
  ```
  → `brain/lora/self/eval_report.json`; adoption gate = LoRA beats the heuristic
  on the same 135-row holdout with 4h AUC > 0.4999 and 24h AUC > 0.5210.

  **Change summary table:**

  | Change | File(s) | Result |
  |---|---|---|
  | Local CUDA LoRA training started | `brain/lora/self/train_local.log` | RUNNING (background) |
  |Wheel install + requirements installed| `.venv-lora` | torch 2.11.0+cu128, all ML deps |
  | Log review of the user's MT5 news+guard run | `20261121.log`, `PatternBot_NewsGuard.csv` | 894.80 USD, not validation |

**Notes:** main unknown is training time on the 8 GB RTX 5050 (1.5B QLoRA, 3
epochs, checkpointed). **No EA / MQL5 / model / preset / frozen-baseline
changes.** Phase D regression still pending.


## 2026-11-21 09:10 - Local LoRA trainer stalled after checkpoint - diagnosed and fixed

**User report:** "the trainer is kind stuck after saving model checkpoint".

**Source:** `brain/lora/self/train_local.log` (23,700 bytes, last write 09:00:45)
and `brain/lora/self/adapter/trainer/checkpoint-20/` (also
`adapter/bak_checkpoint-20/` from the 07:43 attempt).

**Findings:**

- The 08:39 run trained normally to step 20/120 in 06:20 (`loss 0.3109`,
  ~19.4 s/step), then printed `[transformers] Saving model checkpoint ...`.
  After that, the log had **no progress for ~14 minutes** until
  `forrtl: error (200): program aborting due to window-CLOSE event` - i.e. the
  console was closed while the process was still alive. There is no Python
  process running now; the run was killed, not crashed.
- Both checkpoint directories contain only `adapter_model.safetensors`,
  `adapter_config.json`, `optimizer.pt`, `README.md`, `training_args.bin`.
  **`scheduler.pt`, `rng_state.pth` and `trainer_state.json` are missing**, and
  no top-level `adapter.zip` / `checkpoint_status.json` was ever written.
  Trainer therefore stalled inside `_save_optimizer_and_scheduler()` (after
  `optimizer.pt`, before the scheduler state) and `on_save()` was never called,
  so the adapter mirror never ran.
- Environment: `torch 2.11.0+cu128`, `transformers 5.23.0`, `peft 0.22.0`,
  `bitsandbytes 0.50.2`, `accelerate 1.16.0`, RTX 5050 Laptop GPU.
  `TrainingArguments` in 5.23 also drops `save_safetensors` and `warmup_ratio`.
- The existing `checkpoint-20` **cannot be resumed** (no `trainer_state.json`);
  its adapter weights are intact and can be copied out for evaluation only.

**Fix applied (research-only, no EA/model change):**

- `brain/lora/train_lora.py`
  - `save_only_model=True` in `TrainingArguments`: Trainer writes model weights
    plus `trainer_state.json` but skips optimizer/scheduler/RNG serialization -
    the exact stage that stalled. Resume still works with a fresh optimizer.
  - `CheckpointMirror.on_save()` now prints a stage message **before** copying,
    and `... adapter.zip ready (...) - resuming training` **after** publishing;
    both use `flush=True`.
  - New `on_step_end()` prints `step=N epoch=...: training alive` every
    `--progress-every` optimizer steps (default 5, 0 disables) so the log never
    looks silent.
  - Auto-resume skips checkpoint directories without `trainer_state.json` and
    reports how many were skipped.
  - Optional `LORA_FAULT_DUMP_SECONDS=N` enables periodic Python stack dumps via
    `faulthandler` for any future stall.
  - New CLI flag `--progress-every`; all completion prints flushed.
- `brain/lora/colab_train.py`: same `save_only_model=True`, same post-save
  "resuming training" message, and the same incomplete-checkpoint filter.

**Verification:** `py_compile` on both scripts PASS; `brain.lora.selftest`
ALL PASS. A 2-step smoke run (`--epochs 0.05 --save-steps 1
--progress-every 1`, `%TEMP%\opencode\lora_smoke`) finished with **exit 0**:
both checkpoints printed `model checkpoint written` then
`adapter.zip ready ... - resuming training`, `trainer_state.json` was present
in `trainer/checkpoint-2`, no optimizer/scheduler/RNG files were written, and
the final log line was `adapter saved ... (status: COMPLETE)`. This confirms
the stall is gone and the log stays verbose through and after each save.

**Operator note:** the old `brain\lora\self\adapter\trainer\checkpoint-20` is
incomplete and will now be skipped automatically. To start a clean full run:

```powershell
$env:LORA_FAULT_DUMP_SECONDS='120'
& '.venv-lora\Scripts\python.exe' -u -m brain.lora.train_lora
```

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Diagnosed stall in Trainer optimizer/scheduler save | `brain/lora/self/train_local.log`, `checkpoint-20/` | incomplete checkpoint identified; no adapter.zip |
| Model-only checkpoints (no optimizer/RNG serialization) | `brain/lora/train_lora.py`, `brain/lora/colab_train.py` | next checkpoint will contain weights + `trainer_state.json` |
| Verbose pre/post-save + periodic step progress | `brain/lora/train_lora.py`, `brain/lora/colab_train.py` | flushed `... adapter.zip ready - resuming training` and `training alive` lines |
| Skip incomplete checkpoints on resume | `brain/lora/train_lora.py`, `brain/lora/colab_train.py` | old `checkpoint-20` ignored automatically |
| Optional periodic stack dumps | `brain/lora/train_lora.py` | `LORA_FAULT_DUMP_SECONDS=N` |
| Documented model-only checkpoints / verbose log / resume rules | `brain/lora/README.md` | operator runbook updated |
| Verification | `py_compile`, `brain.lora.selftest`, 2-step smoke run | static checks PASS; smoke exit 0, checkpoint + adapter.zip + `COMPLETE` status |

**Notes:** research-only LoRA path; **no EA / MQL5 / model / preset /
frozen-baseline change**. The LoRA adapter remains unpromoted and the adoption
gate (4h AUC > 0.4999, 24h AUC > 0.5210 vs heuristic) is unchanged. Phase D
regression is still pending.


## 2026-11-22 — Colab LoRA training run reviewed: training COMPLETE, eval-scoring crash fixed

**Source:** user-reported Colab `checkpoint_status.json` + `colab_train.log` tail
(user runs the Colab notebook `brain/lora/LoRA_ColabTrain.ipynb`).

**Colab run result (training):** `status COMPLETE, step=120, epoch 3.0`.
- Training itself finished — adapter saved at `/content/lora_self/adapter`
  (line 340 `model.save_pretrained` runs before the eval loop), `adapter.zip`
  + `checkpoint_status.json` written (line 342 `publish_adapter`, done=True),
  Drive mirror synced (line 346), log printed
  `[checkpoint] COMPLETE step=120`.
- The crash was **only** in the post-training held-out scoring loop:
  `AttributeError` at `colab_train.py:364` — `ids.shape[1]` where `ids` is a
  `BatchEncoding` (no `.shape`). Missing because of the crash: Colab-side
  `eval_report.json` + `predictions.json` (lines 381–382).

**Fixes applied:**
- `brain\lora\colab_train.py:364` → `gen[0][ids.input_ids.shape[1]:]`
  (BatchEncoding attribute access; `ids.input_ids` is the `[1, prompt_len]`
  tensor → `.shape[1]` = prompt length).
- `brain\lora\evaluate_lora.py:93` → same pattern
  (`out[0][ids.input_ids.shape[1]:]`).
- Verified: `py_compile` OK for `colab_train.py`, `evaluate_lora.py`,
  `train_lora.py` (the local trainer uses a different, valid pattern —
  `head`/`ids` are int lists from `tok.tok(...)["input_ids"]`, not a
  BatchEncoding).

**Where the Colab adapter is:** `/content/lora_self/adapter` in the Colab
session + Drive mirror `lora_self_checkpoints/checkpoint-120`.

**Next steps for the user:**
1. In Colab: download the adapter (notebook cell 6 "partial download" or
   cell 9 "final download") → `adapter.zip`.
2. Extract locally to e.g. `brain\lora\self\adapter`.
3. Adoption gate (local, on this PC):
   ```powershell
   $env:HF_TOKEN = (Select-String -Path '.env' -Pattern '^HF_TOKEN=(.+)$').Matches[0].Groups[1].Value
   .\.venv-lora\Scripts\python.exe -m brain.lora.evaluate_lora --adapter brain\lora\self\adapter
   ```
   → `brain/lora/self/eval_report.json`; gate = 4h AUC > 0.4999 and
   24h AUC > 0.5210 vs heuristic.
4. Alternatively rerun the notebook (~25 min) to also get the Colab-side
   `eval_report.json` + `predictions.json` now that the crash is fixed.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Fix `ids.shape` AttributeError in Colab post-training scoring | `brain/lora/colab_train.py:364` | BatchEncoding has no `.shape`; now `ids.input_ids.shape[1]` |
| Fix same pattern in local adoption-gate script | `brain/lora/evaluate_lora.py:93` | Same AttributeError root cause |
| Reviewed Colab run (COMPLETE step 120, epoch 3.0; crash pre-dates adapter save) | `changelog.md`, `brain/lora/LoRA_ColabTrain.ipynb` (docs) | Training valid; eval-report missing; nothing re-trained |
| EA / MQL5 / models / presets | none | untouched — research only |

No retrain, no promotion. Adoption gate pending evaluation of the Colab
adapter.


## 2026-11-25 — Kaggle QLoRA blocked by torch/bitsandbytes; `LORA_QUANT=none` fallback added

**Context:** the LoRA run moved from Colab (quota-blocked) to Kaggle (GPU T4 x2,
dataset `assets`). Three environment failures, none caused by our code:

1. `ModuleNotFoundError: No module named 'bitsandbytes'` after
   `pip uninstall -y bitsandbytes` + quiet reinstall — the install never landed
   in the kernel's site-packages (`!pip` vs `{sys.executable} -m pip`).
2. `Could not import module 'AutoModelForCausalLM'` — real cause from
   `TRANSFORMERS_VERBOSITY=debug`: `AttributeError: module 'torch' has no
   attribute '_utils'`, raised inside `torch._dynamo` (via
   `@torch.compiler.disable` in `transformers/generation/continuous_batching/cache.py`)
   on Kaggle's `torch 2.11.0+cu130` + `transformers 5.20.2`.
3. `ImportError: Using bitsandbytes 4-bit quantization requires bitsandbytes`
   again — bnb unavailable, and `colab_train.py` hardcoded 4-bit.

**Change:** `brain/lora/colab_train.py` now honours `LORA_QUANT`
(default `4bit` = unchanged QLoRA behaviour):

- `LORA_QUANT=none` → `AutoModelForCausalLM.from_pretrained(BASE, dtype=...)`
  in fp16/bf16, `enable_input_require_grads()`, plain `get_peft_model` (no
  `prepare_model_for_kbit_training`), and `optim='adamw_torch'` instead of
  `paged_adamw_8bit`. No bitsandbytes on that path.
- Default path untouched: same `BitsAndBytesConfig` (nf4, double quant), same
  LoRA config, same 3 epochs / 120 steps / checkpoint every 20.

**Verification:** `py_compile` OK. T4 16 GB estimate: 1.5B fp16 weights ~3.1 GB
+ LoRA + activations at `MAX_LEN=1536`, batch 1, grad-accum 8, gradient
checkpointing → ~8–10 GB, fits.

**Notes:** research-only LoRA path; **no EA / MQL5 / model / preset /
frozen-baseline change**. Adapter remains unpromoted; gate unchanged
(4h AUC > 0.4999 and 24h AUC > 0.5210 vs heuristic). Phase D regression
(1,831.42 USD) still pending.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Add `LORA_QUANT=none` fp16/bf16 LoRA path (no bitsandbytes) | `brain/lora/colab_train.py` | py_compile OK; default 4-bit path unchanged |
| Use `adamw_torch` when 4-bit is disabled | `brain/lora/colab_train.py` | avoids bnb-backed `paged_adamw_8bit` |
| Diagnose Kaggle torch `_utils` / bnb install failures | this entry | environment-only; no new dependency |
| EA / MQL5 / models / presets | none | untouched — research only |


## 2026-11-26 - brain/news_scorer.py import typo fixed (import timepwd -> import time)

**Context:** while checking the LoRA -> scorer path, `import brain.news_scorer` failed with
`ModuleNotFoundError: No module named 'timepwd'` at line 11. `score()` calls `time.time()`,
so the intended import is the stdlib `time`. The file was last edited 2026-11-26 17:44; this was
the only changed line, so the fix is a revert of that typo and nothing else.

**Verification:** `py_compile` OK and `import brain.news_scorer` now succeeds.

**Notes:** research-only fix. No EA / MQL5 / model / preset / frozen-baseline change; the LoRA
adapter remains unpromoted and the Phase D regression (1,831.42 USD) is still pending.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| `import timepwd` -> `import time` | `brain/news_scorer.py` | module imports again; `time.time()` resolves |
| Record the fix | `changelog.md` | matrix row + this entry |
| EA / MQL5 / models / presets | none | untouched - research only |

## 2026-11-26 - LoRA adapter FAILED the adoption gate (constant -1.0); target saturation identified; de-saturated retest staged

**Source:** `brain/lora/self/eval_report_local1122.json` (produced today by
`evaluate_lora --adapter adapter`), plus a direct base-vs-LoRA generation probe and a
target-distribution audit of `brain/lora/data/{train,eval}.jsonl`.

**What the adapter actually is:** `adapter/training_args.bin` records
`output_dir=/content/lora_self/trainer`, `bf16=True`, `optim=PAGED_ADAMW_8BIT`, 3 epochs,
lr 1e-4, batch 1 x grad-accum 8. It is therefore the **Colab** QLoRA run, not a local one;
the folder has no tokenizer files and no top-level `trainer_state.json` for the final step.

**Gate result on the 135-event temporal holdout:**

| Scorer | 4h AUC | 24h AUC | Notes |
|---|---|---|---|
| Heuristic (same rows) | **0.5751** | **0.5063** | coverage 0.822 |
| LoRA adapter | 0.5000 | 0.5000 | coverage 1.0, parse_errors 0, `mean_score_up = mean_score_down = -1.0` |
| Gate (full 448-row set) | 0.4999 | 0.5210 | unchanged |

AUC 0.5 with identical group means means every event received the same score: the adapter
collapsed. It is not a near-miss.

**Root cause (verified, not guessed):**

1. Base model *without* the adapter returns varied JSON on the same prompts
   (`score -0.4`, `score 0.6`), so the eval harness and prompt template are correct.
2. With the adapter, all three probe events returned
   `{"score":-1.0,...,"rationale":"Dataset target: 24h forward XAUUSD return -1.278% ..."}`,
   i.e. a fabricated return number plus a saturated score.
3. The training targets are saturated by construction: with `--score-scale 0.005`,
   **73.5%** of the 313 training targets and 65.2% of the 135 eval targets sit at
   `|score| = 1.0` (mean |score| 0.881). A model trained on that learns "answer with an
   extreme", and the rationale text teaches it to invent the percentage that justifies it.

**Action taken (research only, nothing promoted):**

- Rebuilt the dataset with a 2% score scale into `brain/lora/data_2pct/` (same 313/135
  temporal split, same prompt v1, `actual` still blanked). Saturation drops to **27.5%**
  train / **7.4%** eval, mean |score| 0.592 / 0.433.
- Staged a corrected Kaggle rerun in `kaggle_push/`: dataset (2% jsonl + labels +
  patched `colab_train.py`) and a 3-cell notebook that drops the `!pip install -U
  "torchao>=0.16.0"` step (it stalled the running kernel in cell 0 for 75+ min on a 3.4 MB
  download), sets `LORA_OUT=/kaggle/working/lora_self`, `LORA_QUANT=none`,
  `LORA_EPOCHS=1`, `LORA_LR=1e-4`, and **asserts the attached dataset is de-saturated**
  so an old assets version cannot silently be reused.
- Installed the Kaggle CLI in `venv` (2.2.5 + `six`) and authenticated via OAuth as
  `alvinsetyapranata`; `kernels output` for `alvinsetyapranata/expert-advertise` is still
  pending because that run is still `RUNNING`.

**Not done / still open:** the Kaggle adapter has not been downloaded or evaluated (its run
is stuck); no dataset version was uploaded and no kernel was pushed; `brain/lora/data/`
(0.5% scale) is unchanged and still the default; the frozen baseline
`52cb3372828cca11`, the EA, MQL5 files and all presets are untouched. Phase D regression
(1,831.42 USD) remains the higher-priority open item.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Evaluate Colab adapter on the 135-event holdout | `brain/lora/self/eval_report_local1122.json` (new) | **FAIL** - AUC 0.500/0.500, constant `-1.0` |
| Diagnose adapter vs harness | probe script (temp) | harness OK, adapter collapsed |
| Audit target saturation | `brain/lora/data/*.jsonl` (read-only) | 73.5% of train targets at `|score|=1.0` |
| Build de-saturated dataset (2%) | `brain/lora/data_2pct/` (new) | saturation 27.5% / 7.4%; default data untouched |
| Stage corrected Kaggle rerun | `kaggle_push/{dataset,kernel}/` (new) | notebook valid, 3 cells, no `torchao`, saturation assert |
| Kaggle CLI + auth | `venv` (kaggle 2.2.5, six), OAuth | authenticated; run still `RUNNING`, output pending |
| EA / MQL5 / models / presets | none | untouched - research only |


**Decision (2026-11-26, user):** no LoRA retrain. The LoRA/news-scorer experiment is closed as a
recorded negative result: the Colab adapter scored AUC 0.500 on both horizons (constant `-1.0`)
against a 0.5751/0.5063 heuristic, so it stays unpromoted and no dataset version is uploaded and
no kernel is pushed. `brain/lora/data_2pct/` and `kaggle_push/` remain on disk as unused,
ready-to-run staging only; `brain/lora/data/` stays the default. The stuck Kaggle run
(`alvinsetyapranata/expert-advertise`) was left for the user to cancel; it is not part of any
validation. Frozen baseline `52cb3372828cca11`, the EA, MQL5 files and all presets are
untouched, and the Phase D guard/news-OFF regression (1,831.42 USD) remains the open item.

## 2026-11-27 - Phase E-0 implemented (MinStopDistancePoints); Kaggle LoRA model inspected and FAILED the comparison

### Phase E-0 - broker minimum stop distance (code complete, validation pending)

**Source:** `PLAN.md` / `PLAN-2026-11-20-02`. Implemented exactly as agreed:
default `0` = legacy behaviour so the validated equity curves stay byte-identical.

- `MQL5/Experts/PatternBot.mq5`: new input `MinStopDistancePoints` in group 2 and helper
  `MinStopPoints()`; the helper returns `0` immediately at the default (no broker property
  query) and otherwise `max(input, SYMBOL_TRADE_STOPS_LEVEL)`.
- `PlaceSnipePending()`: the price is clamped **first** - BUY LIMIT at `bid - n*point`,
  SELL LIMIT at `ask + n*point` (opposite side of the spread); at `n == 0` the old
  `ask - point` / `bid + point` expressions are used verbatim. SL/TP distances are then
  floored to `n*point`, and only afterwards are SL/TP, `EffectiveLot()` and `CostOK()`
  derived from the final price.
- `SendOrder()`: same SL/TP distance floor for market entries (core, scalp and hedge).
- `PENDING_FAILED` rows now carry `min_stop`, `sl_dist`, `tp_dist` and `price`; the OnInit
  banner prints `Min stop : N points (LEGACY | broker min M)`.
- All 25 PatternBot tester presets (including the UTF-16 auto-saved `PatternBot.set`) now
  have an explicit `MinStopDistancePoints=0`; the five complete presets are 98 -> 99 keys.
  No CRCRLF was introduced.
- MetaEditor compile: **0 errors / 0 warnings**. Frozen model `52cb3372828cca11`,
  features, parity, votes and thresholds are untouched.
- **Not verified yet:** default `0` must still reproduce 1,831.42 USD OOS / 4,189.76 USD
  in-sample in the tester. Any `n > 0` is a new configuration requiring full walk-forward
  and OOS validation. The tester caches the old `.ex5` - reselect the Expert or restart MT5.

### Kaggle-trained model comparison - LoRA adapter vs PatternBot's deterministic scorer

**Source:** `C:\Users\Wahyudi\Downloads\results.zip` (downloaded 2026-11-27 07:15, 389.8 MB),
inspected with `ZipFile` (no full extraction). It contains a **QLoRA text adapter** for
`Qwen/Qwen2.5-1.5B-Instruct` (`lora_self/adapter`, checkpoints 80/100/120) - not a GBM
`PatternModel.mqh`, so it cannot be loaded by PatternBot at all. Only the final adapter,
tokenizer and reports were extracted into `brain/lora/self/kaggle/`.

**Result on the same untouched 135-event temporal holdout:**

| Scorer | 4h AUC | 24h AUC | Coverage |
|---|---|---|---|
| Deterministic heuristic (used by PatternBot Phase D when enabled) | **0.5751** | **0.5063** | 0.822 |
| Kaggle LoRA adapter (step 120, epoch 3) | 0.5000 | 0.5000 | 1.0 |
| Colab LoRA adapter (earlier run) | 0.5000 | 0.5000 | 1.0 |
| Gate from `PLAN-2026-11-20-06` | > 0.4999 | > 0.5210 | - |

`lora_self/predictions.json` has **135 rows with exactly one distinct score: `-1.0`**
(the adapter collapsed to a constant). Accuracy 0.5037 / 0.5259 is just the majority-class
rate. This reproduces the earlier Colab result, so the Kaggle hardware did not help: both
runs used the saturated 0.5% score-scale dataset (73.5% of training targets at
`|score| = 1.0`) and learned "always answer with an extreme".

**Interpretation:** there is no useful "bot using the trained model" to compare yet, and
building one would not improve on PatternBot. The AI path (`PhaseEBridge.mq5` +
`brain/`) is still unbuilt, has no Strategy Tester equity curve, and would only be
forward-testable on demo. On the only comparable measurement - event-level direction on
held-out news - the trained model is strictly worse than the heuristic PatternBot already
uses. **Nothing promoted; frozen baseline, EA logic and all presets unchanged.**

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Add `MinStopDistancePoints` input + helper | `MQL5/Experts/PatternBot.mq5` | DONE; legacy default 0 |
| Clamp pending price first, then floor SL/TP | `MQL5/Experts/PatternBot.mq5` (`PlaceSnipePending`, `SendOrder`) | DONE; n=0 expressions preserved verbatim |
| Diagnostics + banner | `MQL5/Experts/PatternBot.mq5` | `PENDING_FAILED` distances; `Min stop : ...` banner |
| Explicit input in every preset | `MQL5/Profiles/Tester/*.set` (25 files) | complete presets 99/99 keys, no CRCRLF |
| Compile EA | `PatternBot.ex5` | **PASS - 0 errors / 0 warnings** |
| Inspect Kaggle download | `C:\Users\Wahyudi\Downloads\results.zip` (read-only) | QLoRA adapter, not an MQL5 model |
| Extract final adapter + reports | `brain/lora/self/kaggle/` (new) | adapter + tokenizer + reports only |
| Compare Kaggle model vs heuristic | `brain/lora/self/kaggle/eval_report.json`, `predictions.json` | **FAIL - AUC 0.500/0.500, all scores -1.0** |
| Plan status | `PLAN.md`, `AGENTS.md`, `changelog.md` | E-0 DONE; LoRA NOT PROMOTED |


## 2026-11-27 - Phase E bridge built and full PatternBot-vs-AI comparison delivered

### User request
"give me the all prediction and result between both. first test the patternbot that not use
model and then connect the AI bridge to the model and give me the result between those type."

No retraining was done (user stopped the LoRA work). The Kaggle output in `results/` is a
Qwen2.5-1.5B QLoRA adapter, SHA256 `3B88BE93...6DC42E`, identical to the copy extracted from
`C:\Users\Wahyudi\Downloads\results.zip`. It is a text scorer, not an MQL5 `PatternModel.mqh`.

### Side A - PatternBot (no AI model)
- Validated deterministic EA results (unchanged): in-sample **4,189.76 USD** (+318.98%,
  447 decisions, 65 trades) and OOS **1,831.42 USD** (+83.14%, 100 decisions, 15 trades).
- On the same 135-event holdout its production Phase D heuristic scored 4h AUC **0.5751**,
  accuracy **0.5766** on 111 signals (57 BUY / 54 SELL), coverage 0.8222; 24h AUC **0.5063**.

### Side B - AI bridge connected to the Kaggle model (built this session)
- `MQL5/Experts/PhaseEBridge.mq5` + `.ex5`: thin EA, `LiveTrading=false` by default. Writes
  `snapshot_<sequence>.json` atomically on each closed M30 bar (candle, per-TF frozen-model
  P(up), USD high-impact news events, account, positions, spread, min-stop). Polls
  `decision_<sequence>.json`; validates schema, sequence, bar epoch, age and confidence;
  rejects stale/low-confidence decisions with `AI_DECISION_REJECT` and opens nothing. Executes
  SNIPE-style BUY/SELL LIMIT at the M30 Bollinger middle, magic `123459`, SL 10 / TP 30,
  spread cap, daily cap, `MinStopDistancePoints` support. Logs to `PhaseEBridge.csv`.
  MetaEditor compile: **0 errors / 0 warnings**.
- `brain/bridge/decision_service.py`: converts EA snapshots into contract-compliant decision
  JSON using the Kaggle model's saved 135 holdout scores; supports `--live-adapter` for new
  events (loads PEFT adapter, greedy decoding), cache-first, fail-closed. `--selftest` PASS.
- `brain/bridge/forwarder.py`: watches `MQL5/Files`, caches by sequence, writes decisions
  atomically; `--local` mode and `--vps-url` + shared-token HTTP mode per PLAN-04. Synthetic
  snapshot round-trip (`snapshot_7.json` -> `decision_7.json`, SELL -1.00) **PASS**.
- Bridge replay over all 135 events: `comparison/ai_bridge_decisions.jsonl`, 135 decisions,
  every one `SELL` with confidence 1.0; **135/135 fundamental scores match `predictions.json`**.

### Comparison result (same 135-event temporal holdout, EA decision rule applied to both)
| Metric | PatternBot heuristic | Kaggle LoRA via bridge |
|---|---:|---:|
| 4h AUC | **0.5751** | 0.5000 |
| 4h accuracy | **57.66%** (111 signals) | 50.37% (135 signals) |
| 24h AUC | **0.5063** | 0.5000 |
| 24h accuracy | **50.45%** | 52.59% |
| BUY / SELL | 57 / 54 | 0 / 135 |
| Coverage | 82.22% | 100% (constant score) |
| Directional agreement | - (reference) | 54 / 135 (40.0%) |

All 135 model scores are `-1.0`; AUC 0.500 means no ranking information. The AI's positive
signed 24h return (+12.38%) is an always-SELL bias against a down-drifting holdout, not skill.
Its 52.59% "accuracy" is the majority-class rate.

### Deliverables
- `comparison/all_predictions.csv` - 135 rows, every field: event time/title/impact,
  forecast/prev/actual, entry price, 4h/24h forward return + direction, PB score/`f`/decision/
  correctness, AI score/`f`/decision/correctness, signed returns, agreement flag.
- `comparison/COMPARISON_REPORT.md` - full report including the complete 135-row side-by-side
  prediction table and verdict.
- `comparison/compare_baseline_vs_ai.py`, `comparison/write_report.py`, `comparison/summary.json`
  - fully reproducible; AI column is read from the bridge decisions when present.

### Decision
**Bridge works, model does not.** Nothing promoted; frozen baseline `52cb3372828cca11` and all
validated presets are untouched. The AI path remains **demo-forward only**, no live deployment.
The AI path still has no Strategy Tester equity curve; a real forward test means attaching
`PhaseEBridge.mq5` to a demo XAUUSD M30 chart, starting the local forwarder and confirming
`AI_DECISION_OK` / `AI_PENDING_SET` in `PhaseEBridge.csv`.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Thin external-AI bridge EA | `MQL5/Experts/PhaseEBridge.mq5`, `.ex5` | **COMPILE PASS - 0 errors / 0 warnings** |
| Score-only decision service | `brain/bridge/decision_service.py` | SELftest PASS; 135/135 scores match model |
| Fail-closed local/VPS forwarder | `brain/bridge/forwarder.py` | snapshot -> decision round-trip PASS |
| 135 per-event AI decisions | `comparison/ai_bridge_decisions.jsonl` | all SELL, confidence 1.0 |
| Full side-by-side predictions | `comparison/all_predictions.csv`, `COMPARISON_REPORT.md`, `summary.json` | 135 rows; baseline wins AUC/accuracy |
| Plan + state docs | `PLAN.md`, `AGENTS.md`, `changelog.md` | -03/-04 CODE BUILT; model NOT PROMOTED |


### Addendum 2026-11-27 - independent re-evaluation of the extracted Kaggle adapter

The background job launched earlier (`brain.lora.evaluate_lora` on
`brain/lora/self/kaggle/adapter`, the byte-identical copy of `results/lora_self/adapter`)
completed after the report was written. It loaded the real PEFT weights (338/338 tensors),
parsed all 135 replies with **0 parse errors**, and reproduced the failure independently:

| Scorer | 4h AUC / accuracy | 24h AUC / accuracy | Mean score up / down |
|---|---|---|---|
| Kaggle LoRA adapter | 0.5000 / 0.5037 | 0.5000 / 0.5259 | **-1.0 / -1.0** (constant) |
| PatternBot heuristic | **0.5751** / 0.5766 | **0.5063** / 0.5045 | +0.0746 / -0.0515 |

Report: `brain/lora/self/kaggle/eval_report_ours.json`. This removes any doubt that the
`predictions.json` values were a reporting artifact â€” the adapter itself emits the constant.
`comparison/COMPARISON_REPORT.md` was regenerated with this confirmation.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Independent adapter re-evaluation | `brain/lora/self/kaggle/eval_report_ours.json` | **CONFIRMED FAIL** - constant -1.0, AUC 0.500/0.500 |
| Report regenerated with confirmation | `comparison/COMPARISON_REPORT.md` | updated; no code/model/preset change |

---

## 2026-11-27 ~08:00 - news-only comparison, fusion architecture and running-PC spec

**Source:** local implementation work, not an MT5 log review. No order was placed and no
EA/preset/model was promoted. Frozen model `52cb3372828cca11` verified unchanged in
`PatternModel.mqh` and `PatternModel-old.mqh`.

**User decisions applied:** AI returns a **hint/score only** with EA veto; fusion weights
**1.5 technical : 1 news**, **2:1 near HIGH-impact**; base Qwen runs **on this PC**; no
retraining, no fine-tuning, demo forward only.

**Work completed:**

- `brain/article_feed.py` fetched 92/93 captured VIFX/fxstreet-id URLs; 85 articles have a
  trustworthy `datePublished` and body. Only articles published strictly before the event
  (72h window, newest 2, 1,800 chars) are eligible — no look-ahead.
- `brain/ai_gateway_news.py` runs base `Qwen/Qwen2.5-1.5B-Instruct` locally through the chat
  template, `temperature=0`, `<|im_end|>` stop and left-padded batches. Deterministic cache
  keyed by event + article SHA256 + text budget, plus raw-output audit. Injectable `chat_fn`
  for offline tests. Diagnosed and fixed raw-prompt rambling, `<n>` placeholder confusion and
  right-padding corruption.
- `brain/fusion.py`: bounded weighted fusion, ±0.10 hint edges (equivalent to 0.55/0.45
  probability edges), strict decision whitelist that forbids price/lot/SL/TP/expiry fields,
  and `build_decision()` that fails closed when no cached news score exists.
- `brain/bridge/decision_service.py` gained `--fusion` / `--selftest-fusion`;
  `forwarder.py` gained `--fusion` and sanitises every decision before writing it.
- `MQL5/Experts/PhaseEBridge.mq5` now computes `tech_score` from the frozen model's
  M30/H1/D1 probabilities, accepts `phase_e_decision_v2` `action_hint` as a **direction hint
  only**, enforces new `AIMode=0` (log-only default), and logs `AI_FUSION` / `AI_LOG_ONLY`.
  All execution caps, spread, SL/TP and FOK remain EA-side.
- `RUNNING_PC_SPECS.md` documents measured hardware (Ryzen 9 270 8C/16T, 31.3 GB RAM, RTX 5050
  8 GB, Windows 11 build 26200, MT5 5.0.0.6295) and minimum/recommended specs for EA-only,
  full-stack and research profiles, plus operational requirements for a 24/7 demo test.

**Verification:** `python -m brain.fusion` PASS; decision service `--selftest` and
`--selftest-fusion` PASS; `py_compile` on all changed Python modules PASS;
`PhaseEBridge.mq5` compiled with **0 errors / 0 warnings**; model hashes unchanged. The full
130-event AI scoring run was still in progress (17 batches of 8, ~80-90 s per batch) at the
time of writing, so no AUC/verdict is claimed yet.

**Pending:** finish the scoring run → `comparison.write_news_only_report` → offline fusion
replay → `AIMode=0` log-only demo check → guard-OFF/news-OFF regression must still reproduce
1,831.42 USD → demo forward only. Nothing promoted.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Real article corpus + no-look-ahead scorer | `brain/article_feed.py`, `brain/ai_gateway_news.py`, `brain/prompts/article_v1.txt` | 85 usable articles; 130/135 events covered; raw outputs clean |
| Two-score fusion + strict hint contract | `brain/fusion.py`, `brain/bridge/decision_service.py`, `brain/bridge/forwarder.py` | selftests PASS; forbidden execution fields rejected |
| EA v2 hint handling + log-only default | `MQL5/Experts/PhaseEBridge.mq5` / `.ex5` | compile PASS 0/0; AI cannot bypass EA veto |
| Comparison/report tooling | `comparison/compare_news_only.py`, `comparison/write_news_only_report.py`, `comparison/NEWS_ONLY_README.md` | built; final 135-row report generated |
| Running-PC requirements | `RUNNING_PC_SPECS.md` | measured + minimum/recommended specs documented |
| Plan/log records | `PLAN.md`, `changelog.md` | `PLAN-2026-11-27-01` added; matrix updated |

---

## 2026-11-27 ~08:15 - final news-only report delivered (AI NOT PROMOTED)

**Source:** completed background scoring job
(`.venv-lora\Scripts\python.exe -m comparison.compare_news_only --batch-size 8`, 17 batches,
~24-37 s single / 74-103 s per batch of 8), then
`venv\Scripts\python.exe -m comparison.write_news_only_report`. No MT5 run, no orders, no
EA/preset/model change. Frozen `52cb3372828cca11` unchanged.

**Final event-level metrics (24h labels):**

| Scorer | Universe | n | AUC | Accuracy | Coverage | Mean up / down |
|---|---|---:|---:|---:|---:|---:|
| PatternBot deterministic | all events | 135 | 0.5063 | 0.5045 | 0.8222 | +0.0156 / +0.0070 |
| PatternBot deterministic | covered | 126 | **0.4905** | 0.4854 | 0.8175 | +0.0167 / +0.0379 |
| AI + real articles | covered | 126 | **0.4197** | 0.5159 | 1.0 | -0.2683 / -0.2167 |

- Agreement: 48/126 (0.381). AI confidence mean 0.7405.
- AI bias 0 bullish / 125 bearish / 1 neutral vs baseline 57/54/24. The higher AI accuracy
  is a bias artifact — the scorer never predicts up, so it scores well whenever gold falls.
  It ranks down-events **below** up-events (AUC below 0.5), which is worse than useless for
  a directional hint.
- 4 events had `SCORE_ERROR` (model returned no JSON); 4 events had no pre-event article and
  were left unscored. Fail-closed behavior preserved.
- Deliverables: `comparison/NEWS_ONLY_REPORT.md` (all 135 rows + verdict),
  `comparison/news_only_predictions.csv`, `comparison/news_only_summary.json`,
  `comparison/NEWS_ONLY_README.md`.

**Verdict:** gate 3 of `PLAN-2026-11-27-01` **FAILED**. The prompt-based base Qwen analyst
adds no actionable signal; it is **NOT PROMOTED** and stays report-only research. The
1.5:1 / 2:1 fusion and `AIMode=0` bridge path remain code-built but unvalidated. Next required
steps are unchanged: guard-OFF/news-OFF regression must reproduce 1,831.42 USD, then
`AIMode=0` log-only demo check, then demo forward only. No live deployment.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Final AI news scoring completed (126 events) | `brain/data/cache/article_scores_article_v1.json`, `comparison/news_only_predictions.csv`, `comparison/news_only_summary.json` | AI AUC 0.4197 below baseline 0.4905; heavily bearish |
| Final 135-row report generated | `comparison/NEWS_ONLY_REPORT.md` | verdict: NOT PROMOTED, research only |
| Plan status corrected | `PLAN.md`, `changelog.md` | stale "SCORING RUNNING" replaced with gate-3 failure + matrix update |

---

## 2026-11-29 - offline fusion replay on the 135-event corpus

**Source:** local research work, not an MT5 log review. No order placed, no EA/preset/model
changed. Frozen `52cb3372828cca11` unchanged.

**What was done:** added `comparison/compare_fusion.py`. It reads the existing
`news_only_predictions.csv` (135 events, 126 with AI scores) and applies `brain.fusion.fuse()`
to every scored row under two profiles: normal 1.5:1 and high-impact 2:1. Because the corpus
has no per-event chart probabilities from the frozen model, the deterministic news score is
used as a **proxy** for the technical side. The replay therefore only answers whether the
AI article score improves the deterministic score; it does **not** validate the live bridge.

**Results (24h labels, 126 covered events):**

| Signal | AUC | Accuracy | Coverage | Bias |
|---|---:|---:|---:|---|
| Deterministic baseline | 0.4905 | 0.4854 | 0.8175 | 57 up / 54 down / 24 neutral (all events) |
| AI article score | 0.4197 | 0.5159 | 1.0 | 0 up / 125 down / 1 neutral |
| Fused normal 1.5:1 | 0.4664 | 0.5042 | 0.9444 | 52 up / 67 down / 7 neutral |
| Fused high 2:1 | 0.4711 | 0.5172 | 0.9206 | 52 up / 64 down / 10 neutral |

Agreement with deterministic: 0.7937 normal / 0.8175 high. Agreement with AI:
0.5873 normal / 0.5635 high. Hints were roughly balanced (SELL 51 / BUY 49 / NONE 26
normal; SELL 50 / BUY 52 / NONE 24 high), so the fusion removed the AI's one-sided
bearish bias but did not improve ranking.

**Verdict:** fusion does not beat the deterministic score on AUC in either profile.
Accuracy improved, but AUC is the meaningful ranking metric here. The AI article score
adds no measurable ranking value in this proxy replay and stays report-only, **NOT
PROMOTED**. A real validation would need per-event frozen-model `tech_score`, then
walk-forward + OOS and demo forward test.

**Deliverables:** `comparison/fusion_predictions.csv`, `comparison/fusion_summary.json`,
`comparison/FUSION_REPORT.md`, `PLAN-2026-11-29-01`.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Offline fusion replay script | `comparison/compare_fusion.py` | runs on light venv; deterministic score used as technical proxy |
| Per-event fused predictions + metrics | `comparison/fusion_predictions.csv`, `comparison/fusion_summary.json` | fused AUC 0.4664 / 0.4711 below baseline 0.4905 |
| Fusion report and verdict | `comparison/FUSION_REPORT.md` | NOT PROMOTED; report-only research |
| Plan/log records | `PLAN.md`, `changelog.md` | `PLAN-2026-11-29-01` added; change matrix updated |

---

## 2026-11-29 - fusion replay with REAL frozen-model chart score

**Source:** local research work, not an MT5 log review. No order placed and no EA/preset/
model changed. Frozen `52cb3372828cca11` unchanged and hash-enforced by the new parser.

**What was done:** added `research/mqh_model.py`, which parses the static tree arrays in
`PatternModel.mqh` back into Python and refuses any header whose reconstructed hash is not
`52cb3372828cca11`. Added `comparison/compare_fusion_chart.py`, which computes P(up) on the
last **closed** M30/H1/D1 bar strictly before each event using the canonical
`research.features` code (parity-proven against MQL5), maps those probabilities to
`tech_score` with `brain.fusion.tech_score_from_probabilities()`, and fuses with the cached
AI article scores under 1.5:1 and 2:1 profiles. W1 is excluded because the tester has too
few weekly bars to vote.

**Results (126 covered events, 24h labels, 0 chart errors):**

| Signal | AUC | Accuracy | Coverage | Bias |
|---|---:|---:|---:|---|
| Deterministic news score | 0.4905 | 0.4854 | 0.8175 | mixed |
| AI article score | 0.4197 | 0.5159 | 1.0 | 0 up / 125 down / 1 neutral |
| Frozen-model chart score | **0.5199** | 0.5143 | 0.8333 | 0 up / 105 down / 21 neutral |
| Fused chart+AI normal 1.5:1 | 0.4492 | 0.5200 | 0.9921 | 0 up / 125 down / 1 neutral |
| Fused chart+AI high 2:1 | 0.4598 | 0.5200 | 0.9921 | 0 up / 125 down / 1 neutral |

Chart-vs-AI directional agreement was **0.9841**: both sides are bearish on nearly every
event. Adding the AI score made the fused signal more one-sided and **reduced AUC from
0.5199 to ~0.45**. Accuracy rose slightly to 0.5200, but AUC is the meaningful ranking
metric here, so the AI layer adds no value.

**Verdict:** the real chart score is mildly useful; the AI article layer is not. Fusion
with AI is **NOT PROMOTED** and stays report-only. This is still event-level research, not
an EA backtest. The next required validation remains the guard-OFF/news-OFF regression
(1,831.42 USD) and `AIMode=0` log-only demo check.

**Deliverables:** `research/mqh_model.py`, `comparison/compare_fusion_chart.py`,
`comparison/fusion_chart_predictions.csv`, `comparison/fusion_chart_summary.json`,
`comparison/FUSION_CHART_REPORT.md`, `PLAN-2026-11-29-02`.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Frozen `.mqh` parser with hash guard | `research/mqh_model.py` | selftest PASS; hash `52cb3372828cca11` enforced |
| Real chart-score fusion replay | `comparison/compare_fusion_chart.py` | 126 events, 0 chart errors; light venv |
| Per-event probabilities + fused metrics | `comparison/fusion_chart_predictions.csv`, `comparison/fusion_chart_summary.json` | chart AUC 0.5199; fused AUC 0.4492 / 0.4598 |
| Fusion-chart report and verdict | `comparison/FUSION_CHART_REPORT.md` | AI NOT PROMOTED; report-only research |
| Plan/log records | `PLAN.md`, `changelog.md` | `PLAN-2026-11-29-02` added; change matrix updated |

---

## 2026-11-29 11:47 — Guard-OFF / news-OFF OOS regression run: FAILED to reproduce 1,831.42 USD

**Source:** `...\Agent-127.0.0.1-3000\logs\20261129.log` (run 11:47:02 → 11:47:45) and
`Agent-...\MQL5\Files\PatternBot_Regression.csv` (13,206 rows, UTF-16 LE, no header).
The user reported "i've already run"; this section records the review.

**Banner / inputs — fully valid baseline configuration:**
`Mode : SNIPE`, `Snipe limit : ON`, `Thresholds : BUY > 0.55  SELL < 0.45` with no
`(OVERRIDE)`, `Model hash : 52cb3372828cca11`, `Core : ON` / `Scalp : OFF`,
`BaselineGuard: OFF`, `News : OFF`, `Min stop : 0 points (LEGACY)`, `InpFillingMode=1`,
deposit 1,000 USD, `2026.08.01 → 2026.11.18`, "every tick generating", 16,117,454 ticks /
3,506 bars — the same tick count and window as the validated 07:33 run. No stale preset leak.

**Result:** `final balance 2040.22 USD` (+104.02%) — NOT the expected 1,831.42 USD.

| Metric | Validated 2026-11-19 07:33 | This run |
|---|---:|---:|
| Final balance | 1,831.42 USD | **2,040.22 USD** |
| CSV rows | 13,200 | 13,206 |
| VOTE / NO_TRADE | 9,617 / 3,406 | 9,617 / 3,406 (identical) |
| DECISION | 100 (all SELL) | 100 (all SELL, identical) |
| PENDING_SET / PENDING_FAILED | 60 / 16 | 50 / 11 |
| SKIPPED | — | **20, all `daily_loss_halt`** |
| Filled trades | 15 (6 TP / 9 SL) | 13 (6 TP / 7 SL) |

**Root cause:** the signal path is byte-identical (same votes, decisions and tick data), but the
hardened `PatternBot_Snipe_GuardOFF_Regression.set` explicitly set the **Phase B "always active"
risk inputs** `MaxTotalLots=0.5` and `MaxDailyLossPct=5.0`. Those two inputs were introduced by
the v2.00 Phase B EA rewrite *after* the validated 07:33 OOS run, so the original baseline was
effectively unlimited lots with no daily-loss halt. The 5% daily-equity kill switch fired on
2026-09-08/10/15/22/24/25 and skipped 20 candidate entries, removing 10 pending orders and two
losing trades. That explains both the higher balance and the lower trade count — the model and
SNIPE logic did not drift. The same 2,040.22 drift was first observed on 2026-11-20 and had
remained unexplained until now (see the 2026-11-20 10:05 note).

**Fix applied (preset/config only — no EA/model recompile):**
- Created `PatternBot_Snipe_LegacyRisk_Regression.set`: identical to the hardened guard-OFF
  preset but with `MaxTotalLots=0` and `MaxDailyLossPct=0` (pre-Phase-B/legacy behavior),
  `LogFileName=PatternBot_LegacyRegression.csv`, and a banner line to verify
  `Guards : total lots<= 0.00 daily loss<= 0.00%`.
- Neutralized the tester's auto-saved `PatternBot.set` to the same two values, so hitting Start
  without Load cannot silently re-enable the daily-loss halt.
- Old `PatternBot_Snipe_GuardOFF_Regression.set` is kept as the guard/C/D/E-off preset with the
  current Phase B risk defaults; it is **not** a valid baseline regression preset.

**Next required action:** Load `PatternBot_Snipe_LegacyRisk_Regression.set`, deposit $1,000,
Every tick, 2026-08-01 → 2026-11-18, verify the banner including `Guards : total lots<= 0.00
daily loss<= 0.00%`, and confirm 1,831.42 USD / 100 SELL / 15 trades / 60 pending set /
16 failed. Only then is the current EA proven behaviorally identical to the validated baseline.
No model, threshold, feature or preset promotion is implied; `52cb3372828cca11` unchanged.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Reviewed 11:47 tester log + regression CSV | `20261129.log`, `PatternBot_Regression.csv` | valid banner, 2,040.22 USD, 20 `daily_loss_halt` skips |
| Diagnosed drift | `changelog.md` | Phase B `MaxDailyLossPct=5.0` absent from validated 07:33 build |
| New legacy-risk regression preset | `PatternBot_Snipe_LegacyRisk_Regression.set` | `MaxDailyLossPct=0`, `MaxTotalLots=0`, explicit 99 inputs |
| Hardened auto-saved tester inputs | `PatternBot.set` | same two values, prevents stale-input leak |
| Plan/log records | `PLAN.md`, `changelog.md` | `PLAN-2026-11-29-03` added; change matrix updated |

---

## 2026-11-30 05:58 — Legacy-risk guard-OFF/news-OFF regression PASS

**Source:** `...\Agent-127.0.0.1-3000\logs\20261130.log` (run 05:57:51 → 05:58:34) and
`Agent-...\MQL5\Files\PatternBot_LegacyRegression.csv` (13,201 rows, UTF-16 LE, no header).
Preset loaded: `PatternBot_Snipe_LegacyRisk_Regression.set`.

**Banner verified:** `Mode : SNIPE`, `Snipe limit : ON`, `Thresholds : BUY > 0.55  SELL < 0.45`
with no `(OVERRIDE)`, `Model hash : 52cb3372828cca11`, `Core : ON` / `Scalp : OFF`,
`Guards : total lots<= 0.00  daily loss<= 0.00%`, `BaselineGuard: OFF`, `News : OFF`,
`Min stop : 0 points (LEGACY)`. Deposit $1,000, 2026-08-01 → 2026-11-18, every tick generating,
16,117,454 ticks / 3,506 bars — identical window and tick data to the validated 07:33 run.

**Result: exact reproduction of the validated OOS baseline.**

| Metric | Validated 2026-11-19 07:33 | 2026-11-30 re-run |
|---|---:|---:|
| Final balance | 1,831.42 USD | **1,831.42 USD** |
| Ticks / bars | 16,117,454 / 3,506 | 16,117,454 / 3,506 |
| CSV rows | 13,200 | 13,201 |
| VOTE / NO_TRADE | 9,617 / 3,406 | 9,617 / 3,406 |
| DECISION | 100, all SELL | 100, all SELL |
| PENDING_SET / PENDING_FAILED | 60 / 16 | 60 / 16 |
| Filled trades | 15 (6 TP / 9 SL) | 15 (6 TP / 9 SL) |
| SKIPPED | — | 0 |

The one-row CSV difference (13,201 vs the documented 13,200) is a lifecycle/logging row only;
all decision, pending and trade metrics are byte-identical. This closes the 2,040.22 drift
opened by the Phase B risk caps: with the two legacy-risk inputs at 0, the current EA build
(including Phase B/C/D code and Phase E-0 `MinStopDistancePoints=0`) is behaviorally identical
to the validated 07:33 baseline on clean OOS. The Phase E-0 pending-price refactor is therefore
also regression-clean at its default.

**Verdict:** the mandatory guard-OFF/news-OFF regression gate now PASSES. The frozen model
`52cb3372828cca11`, thresholds 0.55/0.45, features and parity are unchanged. No model,
threshold or preset promotion is implied by this test.

**Next steps (in order):** (1) `AIMode=0` log-only bridge check on demo — verify `AI_FUSION` /
`AI_LOG_ONLY` rows and zero entries; (2) guard-ON backtest only after the baseline is confirmed;
(3) demo forward test. No live deployment. The AI/news layer remains NOT PROMOTED on all
research gates.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Legacy-risk regression re-run | `20261130.log`, `PatternBot_LegacyRegression.csv` | 1,831.42 USD, all metrics match validated baseline |
| Gate closed | `PLAN.md`, `changelog.md` | `PLAN-2026-11-29-03` marked PASS; change matrix updated |
| Model / EA / features / parity / thresholds | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-11-30 06:15 - Offline AIMode=0 bridge fusion round-trip (no EA attached)

**Command:** `.\\venv\\Scripts\\python.exe -m comparison.run_bridge_fusion_check`.

This is an **offline plumbing check only**: no real `PhaseEBridge.csv` exists and no order
was sent. The script builds a realistic `phase_e_snapshot_v1` from the frozen model on the
last closed M30/H1/D1 bar before a scored HIGH-impact USD event, runs the real
`brain.bridge.decision_service --fusion`, applies the same validation rules as
`PhaseEBridge.mq5` (schema / sequence / bar / age / confidence / hint), and prints the rows
the EA would write with `AIMode=0`.

**Result: OFFLINE PASS.**
- Snapshot: `Temp/opencode/bridge_check/snapshot_1.json`, sequence 1, bar_epoch 1786631400.
- Frozen model hash: `52cb3372828cca11` (hash-enforced by `research.mqh_model.load_model`).
- Frozen P(up): M30 0.478188 / H1 0.470839 / D1 0.447619 -> `tech_score=-0.068903`.
- News event: `Initial Jobless Claims`, impact 2, cached AI score -0.2000.
- Decision: `phase_e_decision_v2`, action hint `SELL`, confidence **0.5126**,
  `news_score=-0.2000`, `combined_score=-0.112602`, weights 2:1 (`high_impact`).
- Reject reasons: none.

Expected `MQL5\\Files\\PhaseEBridge.csv` rows:

```
AI_DECISION_OK,SELL,0.5126,-0.1126,base-qwen2.5-1.5b-article-v1+frozen-patternbot
AI_FUSION,SELL,-0.0689,-0.2000,-0.1126
AI_LOG_ONLY,SELL,AIMode=0  (no AI_PENDING_SET expected)
```

A first event (CPI m/m) was rejected only by `MinConfidence=0.50` (confidence 0.4863), which
also confirms fail-closed behavior. The checker scans scored events and selects the first
real v2 decision that clears the EA default, rather than lowering confidence. 50 of 126
covered events clear 0.50; all selected decisions in the scan are SELL.

**Verdict:** the AI_FUSION code path is wired correctly end-to-end offline. This does **not**
validate the AI/news layer and does not create a real EA log. The live `AIMode=0` check still
requires attaching `PhaseEBridge` to a demo XAUUSD M30 chart and confirming the same row
sequence in the real `PhaseEBridge.csv` with no `AI_PENDING_SET`. AI/news remains
**NOT PROMOTED**; no EA, model, preset, threshold or feature was changed.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Offline bridge round-trip checker | `comparison/run_bridge_fusion_check.py` | Reuses real snapshot/decision code; selects a ≥0.50-confidence event; compile PASS |
| Offline check output | `Temp/opencode/bridge_check/snapshot_1.json`, `decision_1.json` | v2 SELL, confidence 0.5126, no order |
| Report | `comparison/BRIDGE_FUSION_CHECK.md` | Documents expected `AI_DECISION_OK` / `AI_FUSION` / `AI_LOG_ONLY` rows |
| Plan/change records | `PLAN.md`, `changelog.md` | `PLAN-2026-11-30-01` added; change matrix updated |
| EA / model / features / presets / thresholds | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-04 12:35 - Review of 2026-12-01/02 tester attempts (one completed news-only run)

**Sources:** `...\Agent-127.0.0.1-3000\logs\20261201.log` and `20261202.log`;
`...\Agent-127.0.0.1-3000\MQL5\Files\PatternBot_News.csv` (23,869 data rows, UTF-16 LE,
no header). The 2026-12-02 log is a continuation of the run started at 22:51:37 on 12-01.
No new EA, model, feature, threshold or preset was changed.

### What actually completed

| Run (server time) | Configuration | Outcome |
|---|---|---|
| 2026-12-01 08:07:38 | Guard OFF, news OFF, risk caps `0.5 / 5%`, `PatternBot_Regression.csv` | Completed 08:08:29 - **2,040.22 USD**. Known Phase B risk-cap drift, not the legacy-risk regression |
| 2026-12-01 08:08:47 | Guard OFF, news ON, `PatternBot_News.csv` | Stopped 08:19:16 - no final balance; incomplete |
| 2026-12-01 13:00:20 | Guard OFF, news ON, `PatternBot_News.csv` | Stopped 17:15:01 - no final balance; incomplete |
| 2026-12-01 22:51:28 | Guard OFF, news ON, `PatternBot_News.csv` | Stopped after 2 seconds - no final balance |
| 2026-12-01 22:51:37 -> 2026-12-02 01:29:46 | Guard OFF, news ON, risk caps `0.5 / 5%`, `PatternBot_News.csv` | **Completed - 3,258.75 USD (+2,258.75 / +225.88%)** |

Only the last run is a completed news test. The three earlier news runs were manually stopped
and must not be used as results.

### Completed news-only run

Banner (from the 22:51:37 start): `Mode : SNIPE` (presets ON), no `(OVERRIDE)`,
`Model hash : 52cb3372828cca11`, `Core : ON` / `Scalp : OFF`, `BaselineGuard: OFF`,
`News : ON  events 3714  source CSV  curr USD`, `Min stop : 0 points (LEGACY)`,
`Guards : total lots<= 0.50  daily loss<= 5.00%`. Deposit $1,000, every tick generating,
2026-08-01 -> 2026-11-18, 16,117,454 ticks / 3,506 bars.

| Metric | Result |
|---|---:|
| Final balance | **3,258.75 USD** |
| Net profit | +2,258.75 USD (+225.88%) |
| Decisions | 1,285 (799 SELL / 486 BUY) |
| Filled trades | 51 (19 TP / 32 SL) |
| SELL trades | 35 (12 TP / 23 SL) |
| BUY trades | 16 (7 TP / 9 SL) |
| PENDING_SET / PENDING_FAILED | 248 / 369 |
| PENDING_REMOVED | 11 |
| NEWS_BLOCK | 109 |
| NEWS_BLACKOUT_START / END | 77 / 77 |
| SKIPPED | 236, all `daily_loss_halt` |
| Phase C guard events | none (`BaselineGuard=OFF`) |

The news layer changed the signal character substantially: baseline OOS had 100 SELL / 0 BUY,
this run had 799 SELL / 486 BUY. Both directions produced net-positive trades, but only one
completed run exists. The 5% daily-loss cap was active and skipped 236 decisions, so this is
also **not** directly comparable to the 1,831.42 USD legacy-risk baseline.

### Verdict

**News-only is a candidate result, not a promotion.** It shows the guard-OFF news path is no
longer dead like the 2026-11-21 guard-ON run (894.80 USD, 1,116 skips). It does **not** prove
the news layer improves the validated baseline: there is one completed run, a different risk
configuration (0.5 / 5% vs legacy 0 / 0), a different signal mix, no walk-forward, and no
guard-ON or tight-limit result. The frozen baseline `52cb3372828cca11` remains the only
validated model. AI/news remains NOT PROMOTED.

**Still not done:** `PhaseD_News_Guard.set` run, `PhaseC_Snipe_Guard*` runs, tight-limit
matrix, demo forward test, and the live `PhaseEBridge` `AIMode=0` log-only check. The pasted
`.venv-lora` activation path was not needed for these MT5 tests and no new LoRA result was
written after 2026-11-30.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Reviewed 2026-12-01/02 logs | `20261201.log`, `20261202.log`, `PatternBot_News.csv` | One completed news-only run: 3,258.75 USD; three aborted news attempts |
| Documented candidate result | `PLAN.md`, `AGENTS.md`, `changelog.md` | News-only stays a candidate; no promotion |
| Model / EA / features / parity / presets / thresholds | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-04 14:28 - Demo-forward baseline preset created

The user confirmed they want to run the EA **live in real time on a demo account**, not a cash
account. Created `MQL5/Profiles/Tester/PatternBot_DemoForward_Baseline.set` from the PASSED
legacy-risk regression configuration, with all **99 EA inputs explicit** and clean LF endings
(no CRCRLF). It writes to its own `MQL5\Files\PatternBot_DemoForward.csv` so it cannot
overwrite tester logs.

Key inputs: `StrategyMode=1` SNIPE, `UsePreset=true`, `OverrideThresholds=false`,
`LiveTrading=true`, `InpLot=0.1`, `InpFillingMode=1` (FOK), `MinStopDistancePoints=0`,
`MaxTotalLots=0`, `MaxDailyLossPct=0`, `EnableCore=true`, `EnableScalp=false`,
`UseBaselineGuard=false`, `UseNewsFilter=false`, thresholds `0.55 / 0.45`. The auto-saved
`PatternBot.set` was overwritten with the same config to prevent a stale news/guard config
from being reused when attaching the EA.

**Operator steps:** log in to the demo account, open XAUUSD M30, attach `PatternBot.ex5`,
click **Load** and select the new preset, verify the banner exactly as below, then enable
Algo Trading and monitor `PatternBot_DemoForward.csv`:

```text
Mode : SNIPE
Snipe limit : ON
Thresholds : BUY > 0.55  SELL < 0.45     (no OVERRIDE)
Model hash : 52cb3372828cca11
Guards : total lots<= 0.00  daily loss<= 0.00%
BaselineGuard: OFF    News : OFF
Core : ON    Scalp : OFF
Min stop : 0 points (LEGACY)
Log file : PatternBot_DemoForward.csv
```

**Warning:** `MaxTotalLots=0` and `MaxDailyLossPct=0` match the validated research baseline
but mean no total-lot or daily-loss brake. This preset is for **demo only**. Do not use it on
a live/cash account and do not use the unvalidated news-only `3,258.75 USD` config as the
forward-test baseline. No EA, model, feature, threshold or hash change was made.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Demo-forward preset | `PatternBot_DemoForward_Baseline.set` | 99 explicit inputs, clean LF, legacy risk 0/0, own CSV log |
| Auto-saved input neutralize | `PatternBot.set` | Same baseline config; stale news/guard inputs removed |
| Plan/handoff records | `PLAN.md`, `AGENTS.md`, `changelog.md` | `PLAN-2026-12-04-02` added; demo-only warning recorded |
| EA / model / features / parity / thresholds | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-04 17:20 - Live demo startup check (EA not attached/initialized)

The user reported that the EA is "not doing transaction". Read-only inspection of the running
terminal (process `terminal64`, PID 33268, started 2026-12-04 14:31 local) found:

| Check | Result |
|---|---|
| Terminal data path | `...\Terminal\D0E8209F77C8CF37AD8BF550E51FF075` (correct active folder) |
| Account | login `94029677`, `VictoryInternational-DEMO`, `trade_mode=0` (demo), balance 51,850.18 USD |
| Trading permissions | `trade_allowed=true`, `trade_expert=true`, connected=true |
| Open positions / orders | none |
| `MQL5\Files\PatternBot_DemoForward.csv` | **does not exist** |
| `MQL5\Files\PatternBot.csv` | still 2026-11-19 13:28, no new rows |
| `MQL5\Logs\20261204.log` | 0 bytes |
| Terminal `logs\20261204.log` | 0 bytes |
| Saved chart profiles | last written 2026-12-02 02:28; no `PatternBot`/Expert entry found |
| Current market | XAUUSD spread 50 points, broker stops level 200 points, server time 12:18 |

**Conclusion:** this is not a signal/filter problem. `OnInit()` writes
`PatternBot_DemoForward.csv` (header + `START`) as its first action, so the absence of that file
means the EA never reached `OnInit()` - it is not attached to a chart, or it was attached to a
different terminal/chart and immediately removed. No EA, model, preset or threshold was changed.

**Next action:** attach `PatternBot.ex5` to an XAUUSD M30 chart, load
`PatternBot_DemoForward_Baseline.set` from `MQL5\Profiles\Tester`, verify the banner in the
Experts tab, then enable Algo Trading. Expect `NO_TRADE` rows on most closed M30 bars and a
`DECISION`/`PENDING_SET` only when quorum 3 agrees; SNIPE limits can expire without filling.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Live startup inspection | `changelog.md` | No EA CSV, no journal, no orders: EA not attached/initialized |
| Account / permissions verified | none | Demo account, expert trading allowed |
| EA / model / features / parity / presets / thresholds | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-07 21:50 - Demo-forward M30 attach verified (running)

Read-only check of the live demo terminal after the user attached PatternBot.

| Check | Result |
|---|---|
| Terminal log | `expert PatternBot (XAUUSD,M30) loaded successfully` at 21:49:47 (H1 instance removed 21:47:31) |
| MQL5 banner (21:49:55) | `XAUUSD,M30`, `SNIPE (presets ON)`, `LIVE ORDERS (LiveTrading=true)`, demo account `94029677` |
| Signal / model | `Thresholds BUY > 0.55 SELL < 0.45` (no OVERRIDE), hash `52cb3372828cca11`, quorum 3 |
| Risk/config | `Guards total lots<= 0.00 daily loss<= 0.00%`, `BaselineGuard OFF`, `News OFF`, `Core ON` / `Scalp OFF`, `Min stop 0 (LEGACY)` |
| Log file | `PatternBot_DemoForward.csv` (created/touched 21:49:55) |
| Positions / orders | none (MT5 API check) |

**Conclusion:** the validated demo-forward baseline is attached and initialized on **XAUUSD M30 demo**. No duplicate H1/wrong-config instance visible after the last load. Expect mostly `NO_TRADE`; any entry will be a SNIPE pending limit and may expire unfilled. Demo only — no live/cash deployment.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Live attach/log verification | `changelog.md` | Confirmed correct M30 demo-forward banner/config running |
| EA / model / features / parity / presets / thresholds | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-08 07:15 - Overnight demo-forward check (XAUUSD M30)

Terminal (PID 4772, started 2026-12-07 22:25:24, build 6380) still running on the demo
account `94029677`.

| Check | Result |
|---|---|
| Last EA init banner | **22:27:31.945** `PatternBot (XAUUSD,M30)` - demo-forward preset |
| Banner content | `SNIPE (presets ON)`, `GUARDS 0.00/0.00%`, `BaselineGuard OFF`, `News OFF`, `Core ON` / `Scalp OFF`, `Min stop 0 (LEGACY)`, hash `52cb3372828cca11`, `Log file PatternBot_DemoForward.csv` |
| Duplicate/wrong instance | none loaded after 22:27:31 (no further load/remove events in the terminal log) |
| Network | connection lost 05:55:26, re-authorized 05:55:44, terminal re-synchronised |
| Positions / orders | **0 / 0** |
| Market | XAUUSD bid 3779.99 / ask 3780.49, spread 50 pts, M30 bars flowing |

`PatternBot_DemoForward.csv` shows `Length 0` in the directory listing because the EA holds the
file open with `FILE_SHARE_WRITE` only - the on-disk size is finalised when the EA is detached
and the file cannot be read while attached. This is expected, not a failure. Live confirmations
should come from the **Experts** tab and the **Trade/History** tabs; the CSV is post-run evidence.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Overnight live check | `changelog.md` | Correct demo-forward instance still attached, no trades, no duplicates |
| EA / model / features / parity / presets / thresholds | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-08 10:55 - Python bot RSI: H1 + M15 (M15 added, H1 kept)

User request: add an M15 timeframe for the **RSI indicator only**. Bollinger Bands, Parabolic SAR
and the M30/D1/W1 confirmations stay exactly as before (they are still H1-centric).

| Change | Details |
|---|---|
| `main.py` config | added `M15` constant + `TF_NAMES` entry; `RSI_TIMEFRAME = H1` replaced by `RSI_TIMEFRAMES = (H1, M15)` |
| `Bot.__init__` | `last_rsi_candle` is now a per-timeframe dict, so each TF fires at most once per candle |
| `Bot.check_rsi` | loops over `RSI_TIMEFRAMES`; marks each fired candle and opens at most **one** entry per loop (H1 evaluated first) |
| `Bot.welcome` | banner prints both RSI timeframes |
| RSI decision log | note now prefixed with the TF, e.g. `M15 RSI(14)=...` |

Verification:

- `python -m py_compile main.py` -> OK.
- Offline smoke test (`Temp\opencode\rsi_m15_smoke.py`) -> PASS: neutral both TFs = no entry;
  M15-only overbought = one SELL tagged `M15`; same candle does not fire twice; both TFs
  overbought together = exactly one entry.
- Live read-only check on XAUUSD: H1 RSI 54.34, M15 RSI 50.49 (both neutral, no signal).

**No MQL5 EA / model / feature / parity / preset / threshold changes** - the demo-forward EA keeps
`52cb3372828cca11`. This change only affects the standalone Python bot (`main.py`), which is
separate from the MT5 EA currently running on the demo chart.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| RSI multi-timeframe (H1 + M15) | `main.py` | py_compile OK, smoke test PASS, live RSI read OK |
| MQL5 EA / model / presets | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-08 11:20 - Python bot: RSI confirmed by average high/low levels (M15)

User request: compute the **average high** and **average low** price and use the average high as
the **up level** and the average low as the **down level**. Chosen usage: an **RSI confirmation
filter** (per the clarifying question), computed over **M15, last 20 closed bars**.

| Change | Details |
|---|---|
| `main.py` config | added `LEVEL_TIMEFRAME = M15` and `LEVEL_CANDLES = 20` |
| `Bot.avg_levels()` | returns `(down_level, up_level)` = (mean low, mean high) of the last `LEVEL_CANDLES` **closed** M15 bars (`rates[-(N+1):-1]`, forming bar skipped) |
| `Bot.check_rsi` | after RSI fires, level gate: BUY only when `ask <= down_level`; SELL only when `bid >= up_level`; the level-free RSI still cannot fire without passing |
| `Bot.log_level_reject` | logs `NO_TRADE` (once per candle per TF) when RSI fired but price is on the wrong side of the level |
| `Bot.welcome` | banner now states the level confirmation rule |
| `Bot.__init__` | added `last_level_log` dict keyed by timeframe |

Verification:

- `python -m py_compile main.py` -> OK.
- Offline smoke test (`Temp\opencode\rsi_m15_smoke.py`) -> `RSI + avg high/low smoke test PASS`:
  neutral RSI = no entry; M15 overbought + price above up level = SELL tagged `M15`; same candle
  does not fire twice; M15 overbought + price below up level = `NO_TRADE`, no entry, logged once;
  M15 oversold + price below down level = BUY; oversold + price above down level = rejected;
  both TFs fire = exactly one entry.
- Live read-only check on XAUUSD: M15 avg low (down level) 3774.54, avg high (up level) 3784.94;
  bid 3777.94 / ask 3778.44 sits inside the band, H1 RSI 54.17 and M15 RSI 50.13 neutral.

**No MQL5 EA / model / feature / parity / preset / threshold changes** - the demo-forward EA keeps
`52cb3372828cca11`. This only affects the standalone Python bot (`main.py`).

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Average high/low level confirmation | `main.py` | py_compile OK, smoke test PASS, live level read OK |
| MQL5 EA / model / presets | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-08 16:55 - Health check (EA runtime + Python bot)

Read-only check; no code, model, preset or terminal configuration changed.

Sources: `MQL5\Logs\20261208.log`, `MQL5\Logs\20261207.log`, `Tester\logs\2026120*.log`,
`MQL5\Files\PatternBot_DemoForward.csv`, `MQL5\Files\PatternBot.csv`, `bot.log`,
`transactions.csv`, live `MetaTrader5` queries.

**Live EA (the trading instance):**

| Check | Result |
|---|---|
| Terminal | PID 31624, started 2026-12-08 16:49:27, build 6380, connected, `trade_allowed=true` |
| Last init banner | **16:49:30.601** `PatternBot (XAUUSD,M15)` |
| Banner content | `SNIPE (presets ON)`, `BOTH` / Term SHORT, `LIVE ORDERS`, thresholds `0.55/0.45` no `(OVERRIDE)`, Quorum 3, Core ON / Scalp OFF, `BaselineGuard OFF`, `News OFF events 0 source NONE`, `Min stop 0 (LEGACY)`, `MaxTotalLots 0` / daily loss `0.00%` |
| Model hashes | `52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3` - all unchanged |
| Account | demo `94029677` @ `VictoryInternational-DEMO`, balance = equity = **51,850.18 USD**, margin free 51,850.18 |
| Positions / pending orders | **0 / 0** |
| Market | XAUUSD bid 3782.13 / ask 3782.63, spread 50 pts, tick flowing |
| EA-magic deals (123456-123459) since 2026-10-01 | **0** |
| Account deals since 2026-12-01 | 14, all `magic=0` (manual), e.g. +543.2 / +540.7 / +235.9 / +217.6 / +215.9 / +34.1 - **not EA trades** |
| Log file | `PatternBot_DemoForward.csv` flushed **2,270 bytes** at 16:49:37, then locked exclusively (`FILE_WRITE` + `FILE_SHARE_WRITE` only); not readable while attached - expected |
| Journal errors | none (no order rejections, no 5004, no init warnings beyond the documented `MaxTotalLots=0` / `Guard OFF` advisories) |

**Instance history today:** 10:52:24-10:52:45 opened banners on H1, M5, M30, H4 and M15;
10:57:27-10:58:29 re-inits on M30/H1/M15; since **10:58:29** only one M15 instance existed, and
after the 16:49:27 terminal restart a single M15 instance reloaded. No duplicate instance is
running now. Note the validated demo-forward record was built on **M30**; the core signal is
evaluated on closed **M30** bars (`EvaluateCore` -> `iTime(...,PERIOD_M30,1)`) regardless of the
chart timeframe, so the M15 chart does not change signals or SNIPE expiry - it is a record
deviation only.

**Python bot (`main.py`):** compiles; deps present (`MetaTrader5` 5.0.6231, `numpy` 2.5.5,
`scikit-learn` 1.9.1); `Temp\opencode\rsi_m15_smoke.py` re-run -> PASS. **Not running**:
`bot.log` / `transactions.csv` end at 2026-11-18 06:29 START/STOP, `ENABLE_TRADING=True` still.

**Validation state:** mandatory OOS regression last PASSED 2026-11-30 (1,831.42 USD) on the same
EA build (`.mq5` 11/27 07:14, `.ex5` 11/27 07:15 - unchanged since). The 2026-12-06 07:44 tester
run (2026.08.01 -> 11.18) was **stopped by user** at 07:45; no completed tester run since.
Demo forward remains unproven (0 EA fills).

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Recorded health check | `changelog.md` | EA healthy on demo, M15 chart, 0 positions/orders, log writing, no errors |
| EA / model / presets / Python code | none | unchanged - `52cb3372828cca11` still the only validated model |

---

## 2026-12-08 21:50 - Manual SL/TP override inputs (operator-changeable exits)

**Request:** "i want the user can change the TP and SL manually". The existing inputs
(`InpSL`/`InpTP`, group 3) do nothing while `UsePreset=true`, because `ApplyPreset()`
hard-codes `eff_SL=10.0` / `eff_TP=30.0` for `MODE_SNIPE` (line 464). The only existing way
to change them was `UsePreset=false`, which also sets `eff_SnipePending=false` (market entries
instead of the BB-middle pending limit) and reverts frequency/spread settings - i.e. a
different strategy, not a parameter tweak.

**What was added (input group 2b, right below the risk group):**

| Input | Default | Effect |
|---|---|---|
| `OverrideSLTP` | `false` | `true` = replace the core SL/TP with the manual values |
| `ManualSL` | `0.0` | core stop in price units (XAUUSD: 10.0 = $10); `0` = keep the mode value |
| `ManualTP` | `0.0` | core target in price units (XAUUSD: 30.0 = $30); `0` = keep the mode value |

- Applied at the very end of `ApplyPreset()`, after the mode values and the `UsePreset=false`
  branch, to `eff_SL`/`eff_TP` and `effCoreSL`/`effCoreTP`. SNIPE pending logic, quorum,
  thresholds, cooldown and spread settings are untouched.
- Setting only one side is allowed (the other keeps the mode value); `0` or negative = ignore.
- Banner: the Core line gets a `(MANUAL)` marker and an extra line
  `Exits : MANUAL SL x  TP y (0 = keep mode value)`; the standard START row time-stamps it.
- Warning added if `OverrideSLTP=true` with both values `0` (no effect) or when a scalp mode
  is active (the scalp layer uses `InpScalpSL`/`InpScalpTP`, not this override).
- Default `false` makes every new code path a no-op, so the validated baseline behaviour,
  the `52cb3372828cca11` hash and the pending 1,831.42 OOS record are unaffected.

**Verification:** `metaeditor64 /compile` -> **0 errors, 0 warnings** (`.ex5` 21:47:51, 186,894 B;
previous `.ex5` backed up to `Temp/opencode/PatternBot.ex5.bak`). Model hashes re-checked
unchanged. The 8 hardened presets (`PatternBot.set`, `PatternBot_DemoForward_Baseline.set`,
`PatternBot_Snipe_GuardOFF_Regression.set`, `PatternBot_Snipe_LegacyRisk_Regression.set`,
`PhaseC_Snipe_Guard*.set`, `PhaseD_News_Only/Guard.set`) were extended to **102/102**
explicit keys with `OverrideSLTP=false`, `ManualSL=0.0`, `ManualTP=0.0`; no CRCRLF.

**Risk note:** any non-default SL/TP invalidates the existing backtest/equity curves and must be
treated as a new experiment (log it here, re-run the OOS baseline, demo forward first). Keep
`OverrideSLTP=false` in the demo-forward preset.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Added `OverrideSLTP` / `ManualSL` / `ManualTP` inputs (group 2b) | `MQL5/Experts/PatternBot.mq5` | compile 0 errors / 0 warnings |
| Applied override at the end of `ApplyPreset()` (core SL/TP only) | `MQL5/Experts/PatternBot.mq5` | SNIPE pending + frequency settings preserved |
| Banner `(MANUAL)` marker + `Exits` line, two new init warnings | `MQL5/Experts/PatternBot.mq5` | startup record shows the active exits |
| Presets extended 99 -> 102 explicit keys (`OverrideSLTP=false`) | 8 hardened `.set` presets | no stale-value leak, no CRCRLF |
| Model / frozen baseline | none | `52cb3372828cca11` unchanged, nothing promoted |
## 2026-12-08 22:25 - Per-timeframe RSI level filter (opt-in entry veto)

**Request:** "in each timeframe m15, m30, h1, h4, d1 have a different RSI level so calculate it by finding the average high price and low price." Clarified via options: the levels are an **entry filter (veto)**, formula = **RSI at the average high/low** (price->RSI map), lookback = **20 bars**.

**Why a standalone header:** the frozen 12-feature contract in `PatternFeatures.mqh` drives parity with `research/features.py`. Adding RSI helpers there would risk the parity gate, so the math lives in a new header `MQL5/Include/RsiLevels.mqh` with its own Wilder RSI. `PatternFeatures.mqh` and `PatternModel.mqh` are untouched.

**Level definition (per timeframe, closed bars only):**
- `avgHigh = mean(high, 20)`, `avgLow = mean(low, 20)`.
- Least-squares fit `close = a + b*RSI` over the same 20 closed bars.
- `mid = (avgHigh+avgLow)/2`, `half = (avgHigh-avgLow)/2`.
- `OB price = mid + band*half`, `OS price = mid - band*half`; `band=1.0` = exactly avgHigh/avgLow.
- `OB level = (OB price - a)/b`, `OS level = (OS price - a)/b`, clamped to `[50,95]` / `[5,50]`.
- If `b <= 0` or the window is too short -> fallback `70/30` and the row is marked `fallback`.

**Filter behaviour (opt-in, default OFF):**
- `UseRsiLevelFilter=false` -> every new path returns immediately; behaviour is identical to the validated baseline.
- Applies to the **core layer (modes 0-3)** only, right after the direction filter in `EvaluateCore`; scalp/HYBRID layers are untouched.
- SELL is vetoed when a TF's RSI is `<=` its OS level; BUY is vetoed when `>=` its OB level. When at least `RsiVetoCount` enabled timeframes are beyond their level, the entry is skipped and a `SKIPPED,rsi_level_filter,...` row is written.
- Levels are recomputed at most once per closed M30 bar and logged as `RSI_LEVELS` rows (current rsi, ob, os, avgH, avgL per TF).

| Input (group 12) | Default | Effect |
|---|---|---|
| `UseRsiLevelFilter` | `false` | master switch; false = validated baseline |
| `RsiLevelLookback` | `20` | bars for the average high/low and the RSI->price fit |
| `RsiLevelPeriod` | `14` | Wilder RSI period |
| `RsiLevelBand` | `1.0` | 1.0 = exactly avgHigh/avgLow; >1 widens levels, fewer vetoes |
| `RsiVetoCount` | `2` | how many enabled TFs beyond their level block the entry |
| `RsiUseM15..RsiUseD1` | `true` | which timeframes participate |

**Calibration (offline, 250 SELL decisions over the last 30 days, model-parity votes):** at band 1.0 the fraction of entries still allowed is `veto=1` 14%, `veto=2` 30%, `veto=3` 60%, `veto=4` 85%, `veto=5` 98%. Band 1.5 raises those to 24/46/73/91/99%. `RsiVetoCount=2` was chosen as the default because the literal average-high/low levels hug RSI 50 and a 1-TF veto would have blocked ~86% of entries.

**Verification:** `metaeditor64 /compile` -> **0 errors, 0 warnings** (`.ex5` 22:22:24, 205,126 B, MD5 `F1AFF5D1A832CF8BCC4EE17E51E134B2`). Init warnings added for all-TFs-disabled, veto count outside `1..enabled`, and scalp modes. Banner adds `RSI filter : ON/OFF ...` and, when enabled, `RSI levels : M15 rsi/ob/os ... D1 ...`; the chart dashboard appends an `| RSI ...` segment. Model hashes re-checked (`52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3`). The 8 hardened presets were extended to **112/112** explicit keys with the group-12 inputs neutral (`UseRsiLevelFilter=false`, lookback 20, period 14, band 1.0, veto 2, all TFs true); no missing/duplicate keys, no CRCRLF.

**Risk note:** enabling the filter is a new experiment - it changes which SNIPE signals are taken, so the existing backtest/equity curves no longer apply. Keep it OFF in the demo-forward preset; to evaluate, enable it on a demo/tester run and compare decision counts and outcomes against the guard-OFF/news-OFF baseline (1,831.42 USD).

**How to use:** attach PatternBot, Inputs -> group 12 -> `UseRsiLevelFilter=true`, choose `RsiVetoCount`/`RsiLevelBand`, then reload the EA so the new build and inputs take effect. Confirm the banner shows `RSI filter : ON` with real level numbers and that `PatternBot_*.csv` receives `RSI_LEVELS` rows once per M30 bar.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| New RSI level header (Wilder RSI, least-squares price map, per-TF OB/OS) | `MQL5/Include/RsiLevels.mqh` | standalone; features/parity untouched |
| Group 12 inputs + `RefreshRsiLevels` / `RsiFilterAllows` + `EvaluateCore` veto | `MQL5/Experts/PatternBot.mq5` | compile 0 errors / 0 warnings; default OFF |
| Init warnings, banner lines, dashboard segment | `MQL5/Experts/PatternBot.mq5` | startup record + live levels visible |
| Presets extended 102 -> 112 explicit keys (neutral) | 8 hardened `.set` presets | no missing/duplicate keys, no CRCRLF |
| Model / frozen baseline | none | `52cb3372828cca11` unchanged, nothing promoted |

---

## 2026-12-09 11:40 - Open-order notifications (WhatsApp) via a VPS gateway

**Question answered first:** can `PatternBot.mq5` send WhatsApp messages? **No.**
Verified by grep: `PatternBot.mq5` (93 KB) and `PhaseEBridge.mq5` contain **zero**
occurrences of `SendNotification`, `WebRequest`, `Alert`, `SendMail` or `SendPush`.
The only outputs are the six `FileWrite`/`FileOpen` calls behind `LogRow()` and the
terminal Experts journal. MQL5 has no native WhatsApp API either, so any WhatsApp
path is either an HTTP call from the EA (`WebRequest`, needs new inputs in all ~30
presets and never fires in the Strategy Tester) or an external sender.

**Chosen architecture** (user has a VPS): the **VPS owns the WhatsApp credential**
and the trading PC only posts a text blob to it.

```
[Windows PC]  brain/notify/open_orders.py  --POST /notify-->  [VPS] brain/gateway/wa_service.py  --> WhatsApp
              polls positions_get()                          token + rate limit + dedupe + provider
```

### Why the watcher polls MT5 instead of parsing the CSV

`ORDER_FILLED` exists only for market orders (`SendOrder`). SNIPE and scalp entries
are pending limits placed by `PlaceSnipePending`, which logs `PENDING_SET` and
nothing when the limit later fills. A CSV-based `ORDER_FILLED` watcher would
therefore miss **every SNIPE entry**, i.e. the validated strategy's normal path.
`positions_get()` sees both, and is also the only source of authoritative
`price_open` / `sl` / `tp` / `volume` (the EA's `ORDER_FILLED` row does not log SL
or TP at all).

### Message content

```
PatternBot OPEN | 94029677
XAUUSD  SELL  0.10
open  4201.35
SL    4211.35   (10.00)
TP    4171.35   (30.00)
ticket 210012345 | CORE | R:R 1:3.00
reason: SNIPE SELL 3/3 (D1 0.434 H1 0.451 M30 0.446) | limit 4201.20 | news 0.61 (f 0.35)
2026.12.09 11:20:03
```

The `reason` line is best-effort and optional (`--no-reason`): `VOTE`, `DECISION`,
`PENDING_SET`, `NEWS_SCORE`, `HIGH_CONVICTION`, `HEDGE_TRIGGER` and `RSI_LEVELS`
rows inside `--reason-lookback` minutes are folded into one line. No new EA field
was invented, so nothing can be reported that the EA did not already log.

### Blocker found: the EA locks its own CSV (verified, not assumed)

`log_handle = FileOpen(LogFileName, FILE_WRITE|FILE_CSV|FILE_SHARE_WRITE)`
(line ~631) grants **write** sharing only. With the EA attached, a second process
gets:

```
read FAILED: [Errno 13] Permission denied: '...\MQL5\Files\PatternBot_DemoForward.csv'
```

This is the same lock that has always forced copying the CSV between tester runs.
Consequence: during live operation the watcher sends the position details **without**
the reason line and prints a one-time note; the reason works whenever the EA is
stopped. The fix is one flag - `FILE_SHARE_READ` - but it is a recompile and a chart
re-attach, so it was **not** applied; it needs explicit approval (it would restart
`PatternBot_DemoForward.csv` mid forward test).

### Verification (offline, no deployment yet)

- `py_compile` clean on all four new modules.
- Gateway, 14/14 checks PASS: `/health` 200; bad token 401; missing token 401;
  first POST 200 `sent:true`; same `key` again 200 `duplicate:true`; `order` dict
  formatted server-side; empty payload 400; invalid JSON 400; 9 KB body 400;
  unknown GET 404; `/decision` 501 placeholder; `--max-per-min 2` -> 429 on the
  third; `--allow-ip` -> 403; `/health` still open under an allowlist.
- Watcher: `--selftest` renders the message above; `--send-test --channel webhook`
  delivered through a real local gateway (`POST /notify 200 provider=stdout
  key=34e42ecd06f6b6d1 chars=164`).
- Watcher end-to-end with a **fake position** (no MT5 order, no real trade), 8/8 PASS:
  first poll exits 0 and writes the ticket to `state.json`; second poll resends
  nothing; a wrong token returns 401 and the ticket is **not** recorded; the
  gateway log shows the delivered body still carrying `SL 4211.35` / `TP 4171.35`.
- Reason parser: ALL PASS on synthetic EA rows (votes, DECISION, PENDING_SET,
  NEWS_SCORE, HIGH_CONVICTION, HEDGE_TRIGGER) plus UTF-16 LE decoding with a
  BOM and an odd tail offset (the reader drops the partially cut first line).
- Live terminal read: demo `94029677`, connected, 0 open positions, 18 history
  deals - confirms the MT5 polling path works on this machine. The live
  `PatternBot_DemoForward.csv` was readable **once** between attach cycles and
  parsed to 11 rows (`START`, `VOTE`, `NO_TRADE`), which is how the UTF-16
  encoding and the real column order were confirmed rather than assumed.

### Safety properties

One-way sink: the gateway can only deliver text, it has no trading authority and no
endpoint that reaches the EA. Dedupe is two-layered (PC state file written only
after a successful send, plus gateway `key`/`Idempotency-Key`), so a VPS outage or a
watcher restart cannot duplicate or lose an alert. `WA_GATEWAY_TOKEN` is mandatory -
the service refuses to start without it - and the bind address defaults to
`127.0.0.1`, so nothing is exposed until Caddy/Tailscale is put in front.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| VPS WhatsApp gateway (stdlib `http.server`, token auth, dedupe, rate limit, IP allowlist, 8 KB cap) | `brain/gateway/wa_service.py` (new) | 14/14 offline checks PASS; `/decision` reserved with 501 |
| Provider layer: stdout / callmebot / twilio / meta Cloud API / generic webhook | `brain/gateway/channels.py` (new) | shared by VPS and PC; raises `SendError`, never marks sent on failure |
| Server-side order formatter | `brain/gateway/messages.py` (new) | matches the PC layout for `{"order": {...}}` payloads |
| PC watcher: position polling + CSV reason enrichment + dedupe state | `brain/notify/open_orders.py` (new) | selftest + end-to-end POST PASS; degrades to no-reason when CSV locked |
| Deploy runbook: systemd unit, Caddy TLS, Tailscale, ufw, provider key matrix | `brain/gateway/README.md` (new) | documents the plain-HTTP open-relay risk and default loopback bind |
| Env template | `.env.example` (new) | all `WA_*` keys; `.env` untouched (secrets) |
| Dedupe state ignored by git | `.gitignore` | `brain/notify/state.json` |
| EA / presets / model | none | `52cb3372828cca11` unchanged, no recompile, presets still 112/112 |

---

## 2026-12-09 12:15 - JS WhatsApp sidecar (`WA_CHANNEL=whatsapp_js`)

**Decision:** the user asked for "a JS library" to do the WhatsApp integration, so the
VPS side gets a small Node service that keeps a WhatsApp Web session and exposes one
loopback endpoint. Everything else is unchanged: the PC still posts to the Python
gateway, and the gateway still owns the token, dedupe and rate limit.

```
[Windows PC] brain/notify/open_orders.py --POST /notify--> [VPS] brain/gateway/wa_service.py
                                                              |  provider=whatsapp_js
                                                              +--> whatsapp_js/server.js (Node + Baileys)
                                                                     |  POST /send {"to","text"}
                                                                     +--> WhatsApp Web session (QR-paired)
```

**Library:** `@whiskeysockets/baileys` pinned to **7.2.0**. Chosen over
`whatsapp-web.js` because it speaks the WhatsApp Web websocket protocol directly: no
Chromium/Puppeteer, ~80-120 MB RSS instead of ~500 MB, which matters on the 2 GB CPU
VPS. The `/send` contract is library-agnostic, so swapping in `whatsapp-web.js` later
means replacing `server.js` only.

**API of the sidecar** (bearer `WA_JS_TOKEN`, loopback bind by default):

| Route | Behaviour |
|---|---|
| `GET /health` | `{ok, connected, pairing, user, sent, failed, last_error}` - auth-free for probes, like the Python gateway |
| `POST /send` | `{"to"?, "text"}` -> 200 sent; 503 not paired/reconnecting; 504 send timeout; 400 no recipient/bad body |
| `GET /qr` | current pairing code as JSON (empty once paired) |
| `POST /logout` | unlink the device (then delete the auth dir and restart to re-pair) |

`to` accepts `62812...`, `+62812...`, or a full `...@s.whatsapp.net` / group jid. A
leading `0` is rejected with an explicit hint instead of being guessed, because a
wrong country-code assumption would silently message a stranger.

**Fail-closed behaviour (the important part).** An unpaired or reconnecting sidecar
answers `503`; `channels.send_whatsapp_js()` raises `SendError`; the gateway returns
`502`; the PC watcher therefore does **not** write the ticket to `state.json`, so the
next poll retries. No queue exists, so a stale order can never be delivered late.
`WA_JS_TOKEN` is mandatory on both sides - the sidecar exits without it, and the
provider raises before making a request.

**Security notes.** The sidecar binds `127.0.0.1` and is only reachable by the Python
gateway on the same host. The session directory (`WA_JS_AUTH_DIR`, default
`brain/gateway/whatsapp_js/auth`) holds WhatsApp credentials: it is now in
`.gitignore` and must be `0600`. Unofficial libraries link your number as a device
and are subject to WhatsApp's terms; low-volume self-messaging is normal practice but
a ban is not impossible. `meta` (official Cloud API) remains the zero-risk option and
needs no code change beyond `WA_CHANNEL`.

**Verification (offline; nothing paired, no message sent):**

- `node -e` import check against the installed 7.2.0: `makeWASocket`,
  `useMultiFileAuthState`, `DisconnectReason`, `fetchLatestBaileysVersion`,
  `Browsers` all present.
- Sidecar, 18/18 PASS: starts and prints a real WhatsApp Web QR (the code came back
  through `GET /qr` too, so the websocket connection itself works); `/health` 200 and
  auth-free; `/qr` and `/send` 401 without/with a wrong token; `/send` 503 while
  unpaired with `pairing:true`; empty text 400; 9 KB text 400; unknown route 404;
  startup banner logged; bad-token attempts logged.
- Fail-closed chain, 9/9 PASS: gateway started with `--provider whatsapp_js` reports
  `provider=whatsapp_js`; `POST /notify` returns `502` quoting `whatsapp-js: HTTP 503
  ... not connected`; a fake-position watcher run leaves the ticket **out of** the
  state file; the direct provider raises on 503 and also when `WA_JS_TOKEN` is unset.
- No regression: Python gateway 14/14, reason parser ALL PASS, watcher e2e 8/8, all
  `py_compile` clean.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Node/Baileys sidecar: QR pairing, auto-reconnect with backoff, `/send` + `/health` + `/qr` + `/logout`, timing-safe token, 16 KB body cap | `brain/gateway/whatsapp_js/server.js` (new) | 18/18 offline checks PASS against Baileys 7.2.0 |
| Dependency manifest, pinned (Node >= 20) | `brain/gateway/whatsapp_js/package.json` (new) | `npm install` clean locally (62 packages); standalone install+run re-verified against the pinned manifest |
| Standalone deployment note (this folder ships to `/opt/patternbot/whatsapp_js` alone) | `brain/gateway/whatsapp_js/README.md` (new) | env keys, API table, Baileys rationale, ban-risk note |
| Python provider `whatsapp_js` in `CHANNELS`, env `WA_JS_URL/WA_JS_TOKEN/WA_JS_TO` | `brain/gateway/channels.py` | raises `SendError` on any non-2xx; missing token fails closed |
| Provider choice + startup hint, env probe | `brain/gateway/wa_service.py` | `--provider whatsapp_js` accepted; warns on missing `WA_JS_TOKEN` |
| Deploy runbook: Node install, pairing, systemd unit, sidecar API, ban-risk note | `brain/gateway/README.md` (section 3.5) | documents loopback bind and why 503 is correct |
| Env template + secret ignores | `.env.example`, `.gitignore` | `auth/`, `node_modules/`, `*.log` under the sidecar are ignored |
| EA / presets / model | none | `52cb3372828cca11` unchanged, no recompile, presets still 112/112 |

---

## 2026-12-12 - SWING strategy mode (`MODE_SWING`, 7): code complete, validation pending

Source: local MetaEditor compiles (this session). No tester run, no demo attach yet.

**Intent.** A fourth, mutually exclusive strategy alongside SNIPE / SCALP / HYBRID: mid-term
swing trading on M15-M30-H1 that reads *structure and candle patterns* instead of the frozen
ML vote model. "M15 buy momentum / M30 sell" is only an optional context toggle
(`SwingUseM15Momentum`), never the backbone. H4 bias is optional and off by default.

**Why no parity gate.** The swing layer calls no `PatternPredict*()` function and consumes no
feature vector, so it cannot drift from `research/features.py`. `PatternModel.mqh` was not
opened. Hash re-verified: `52cb3372828cca11`.

**Detectors (v1, 14 ids / ~55 aliases).** `C1` engulfing+outside, `C2` pin-bar family,
`C3` doji (context only, +5, never triggers), `C4` morning/evening star, `C5` harami,
`C6` piercing/dark-cloud, `C7` tweezer, `C8` three soldiers/crows, `C9` inside-bar/fakey,
`C10` marubozu/belt-hold, `C11` three-methods/mat-hold, `C12` three-inside/outside,
`S1` flag/pennant, `S2` double top/bottom. Gap-based exotics (kicker, abandoned baby,
island reversal) are deliberately excluded from v1.

**Scoring.** `total = (1 - SwingContextWeight) * shape + SwingContextWeight * context`, with
`SwingContextWeight = 0.30`. Every numeric criterion is scored with `SwRamp()` (ideal -> 1.0,
limit -> 0.0) so the match is a real percentage, not a boolean. An entry needs
`total >= SwingMinScorePct` (70) **and** `shape >= SwingMinShapePct` (60) **and** no veto.
Context components (trend, key-level proximity, bias TF, optional H4/M15/volume) are averaged
over the *enabled* set only, so a disabled component can never inflate or deflate the score.

**H1 veto.** A candidate that fights the bias timeframe's HH/HL vs LH/LL structure is rejected
and logged with `veto=1`. Exemptions are per pattern id via `SwingCounterBiasPatterns`
(comma list, same alias resolution); `SwingAllowCounterBias=true` kills the veto globally.

**Hit definition - frozen and logged with every row.** `swing_v1`: measured from the signal
bar's close, `+B` ATR must print before `-B` ATR inside `N` closed setup bars
(`B = SwingScanBarrierATR = 1.0`, `N = SwingScanHorizon = 48` M30 = 24 h). Both barriers in one
bar = `AMBIGUOUS`; horizon reached with neither = `NO_HIT`. Three metrics are kept strictly
separate and are never merged into one number:

| CSV field | Meaning |
|---|---|
| `hit` | symmetric barrier outcome, no cost (`1` win / `-1` loss / `2` ambiguous / `3` expiry) |
| `hit_net` | same barriers widened by spread + `SwingScanSlippagePoints` (default 20 pts) |
| `exec` | waits for the pending order to fill, then walks SL/TP (`3` = never filled) |

**Closed bars only.** Detection runs on `sig = 1` and the forward walk reads `sig-1`, `sig-2`,
... A `repaint_guard` check logs `SWING_ERROR` if `r[1].time >= iTime(...,0)`.

**Scanner queue.** The EA's forward simulation is deferred: each candidate is queued in
`swing_scan[]` and advanced exactly one closed bar at a time, so a tester run cannot peek at
the future. The queue is capped at 256 records (oldest dropped) - which is exactly why the
separate `Scripts/SwingScan.mq5` exists: it has no cap and calibrates months of history in
seconds instead of hours.

**Session bucketing.** Non-overlapping UTC buckets, offset auto-detected and printed per run:
`ASIA 00-07`, `LONDON 07-12`, `LDN_NY 12-16`, `NEWYORK 16-21`, `OFFHOURS 21-00`
(`SwingServerUTCOffsetHours` overrides with a fixed value).

**News adjacency.** `SwingScanNewsGuardMin` (30 min) flags candidates inside a news window;
the flag is appended to the `regime=` field of `SWING_CANDIDATE` and carried in `news=` on
`SWING_SCAN`, so news-adjacent rows can be excluded offline. It needs `UseNewsFilter=true`
(the banner warns otherwise). Entry blocking still goes through `PhaseCEntryOK("SWING")`.

**CSV events (Layer = `SWING`).** `SWING_CONFIG`, `SWING_CANDIDATE`, `SWING_SKIP`,
`SWING_SCAN`, `SWING_MATCH`, `SWING_PENDING_SET`, `SWING_PENDING_FAILED`, `SWING_ERROR`.

**Execution.** New magic `123460`, asserted different from 123456/123457/123458 at init.
Structure patterns use a limit retest by default (`SwingStructureLimit=true`); reversal
candle patterns use stop orders. SL sits `SwingSLBufferATR` (0.25) ATR beyond the detector's
structural invalidation and is floored by `MinStopDistancePoints`; TP is `SwingRMultiple` (2.0)
x risk, or a measured move when `SwingTPMode=SWTP_MEASURED`. Pendings carry an explicit
`ORDER_TIME_SPECIFIED` expiry of `SwingEntryExpiryBars` (6) bars. Lot sizing reuses
`EffectiveLot`, and every entry passes `ExposureOK`, `CostOK`, the shared `MaxTotalLots` /
`MaxDailyLossPct` caps, the spread cap and the Phase C/news gate.

**Mode 7 is exclusive.** `ApplyPreset()` forces `effCoreEnabled=false`, `effScalpEnabled=false`,
`eff_SnipePending=false`, trailing/BE off, and maps the swing inputs onto the effective
spread/daily-trade/cooldown/max-hold values. `StrategyMode` default is still `MODE_SNIPE`, so
every existing preset behaves exactly as before.

**Config surface.** Input group 13, 38 new inputs. `SwingPatterns` is a comma list (`;` also
accepted); entries are trimmed, case/quote/space/`-`/`_` folded, aliases expanded, and unknown
tokens are printed as warnings plus the resolved list and a `Hammer->C2` style alias trace, in
both the banner and `SWING_CONFIG`.

**Compile + preset verification (this session):**

- `MQL5/Include/SwingPatterns.mqh` - compiled through a throwaway checker: **0 errors /
  0 warnings** (checker deleted).
- `MQL5/Experts/PatternBot.mq5` v2.10 - **0 errors / 0 warnings**; `PatternBot.ex5` rebuilt.
- `MQL5/Scripts/SwingScan.mq5` - **0 errors / 0 warnings**; `SwingScan.ex5` written.
- `PatternBot_Swing_Scan.set` and `PatternBot_Swing_Trade.set` - **150/150 EA inputs**,
  0 missing, 0 duplicates, **LF** line endings, no BOM.
- Model hashes unchanged: `52cb3372828cca11` / `baa9861555a900ee` / `37decbc533ee0bb3`.

**How to validate (manual MT5, in order):**

1. `Scripts/SwingScan.mq5` on XAUUSD M30, `InpBars=8000` (~8 months). Read
   `MQL5/Files/SwingScan_Report.csv`: per-pattern `PAT:` rows are the accepted subset, `ALL` /
   `PASS` / `VETOED` / `BAND:` / session rows give the context. A pattern is only a candidate
   for the whitelist with `n >= 30` (no `LOW_SAMPLE`) and `wilson_low > 50` on `hit_net`.
2. Fold the surviving ids into `SwingPatterns`, move the gates to the best score band, and
   re-run the scanner to confirm.
3. Load `PatternBot_Swing_Scan.set`, Modeling = **Every tick**, XAUUSD M30, wide dates, and
   confirm the banner reads `Mode : SWING`, `SCAN ONLY`, no `(OVERRIDE)`, hash
   `52cb3372828cca11`, and a non-empty `Swing list`. Then check `SWING_SCAN` rows.
4. Only then `PatternBot_Swing_Trade.set` (dedicated CSV `PatternBot_SwingTrade.csv`).
5. Demo forward only. **No live deployment.** Do not touch the frozen baseline preset.

**Known limits.** The scanner charges the *current* spread as a constant because per-bar
historical spread is not stored; tick volume differs by broker; the EA queue caps at 256
records; `C3` scores context only; nothing here has been backtested or forward-tested yet.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Detector engine: 14 detectors, `SwRamp` percentage scoring, context scorer, alias registry, comma-list resolver, Wilson-ready forward sim (`SwSimBarrier`, `SwSimExec`) | `MQL5/Include/SwingPatterns.mqh` (new) | 0 errors / 0 warnings via throwaway checker |
| `MODE_SWING` enum, `ENUM_SWING_TP`, group 13 (38 inputs), swing state globals, `IsOurMagic`/`GuardLayer`, `ApplyPreset()` mode-7 block | `MQL5/Experts/PatternBot.mq5` | 0 errors / 0 warnings, v2.10 |
| `SwingScanRec` queue, `SwingUTCOffset`, `SwingStructureOf`, `SwingMomentumM15`, `SwingBuildOptions`, `SwingNewsFlag`, `SwingLogCandidate`, `SwingQueueScan`, `SwingUpdateScans` | `MQL5/Experts/PatternBot.mq5` | deferred one-bar-at-a-time scan, 256-record cap |
| `SwingPlacePending` + `EvaluateSwing` (gates, dedupe-best, magic 123460, pending expiry, ledger counters) | `MQL5/Experts/PatternBot.mq5` | wired into `OnTick`, `ManagePositions`, `ManagePendingExpiry` |
| `UpdateDayState` swing reset, `DrawDashboard` swing line, `OnInit` magic/range/list validation, banner + `SWING_CONFIG` row | `MQL5/Experts/PatternBot.mq5` | banner prints resolved list, unknown tokens and the alias trace |
| Historical calibrator: same detectors/sims, no cap, Wilson 95% CI, `LOW_SAMPLE` marking, per-pattern / session / direction / score-band buckets, CSV report | `MQL5/Scripts/SwingScan.mq5` (new) | 0 errors / 0 warnings |
| Scan-only preset (all inputs explicit, own CSV) | `PatternBot_Swing_Scan.set` (new) | 150/150 keys, LF |
| Entry preset, clearly marked as gated on calibration | `PatternBot_Swing_Trade.set` (new) | 150/150 keys, LF |
| Frozen baseline model | `MQL5/Include/PatternModel.mqh` | untouched, `52cb3372828cca11` |

## 2026-12-12 - CI/CD for the notification stack (GitHub Actions): first run, CI green, CD gated on secrets

Source: first GitHub Actions run on commit `2a7dc09` (`ci` run 48901692714, `deploy` run
48901692705), plus the earlier offline validation (`actionlint` 1.7.12,
`dev/check_workflows.py`, `compileall`, `open_orders --selftest`).

**First-run result.**

- `ci` - **success**. All three jobs green: python byte-compile / gateway import / watcher
  self-test / LF check / `dev/check_workflows.py`; `npm ci` + `node --check server.js`; and
  **both Docker images built** plus all three compose files parsed and `bash -n
  deploy_remote.sh`. This is the first real proof that the Dockerfiles and the compose overlays
  are valid - `docker` is not installed on this PC.
- `deploy` - `build` **success**: published `ghcr.io/frmnxhken/patternbot-wa-gateway` and
  `ghcr.io/frmnxhken/patternbot-wa-js` (tags `sha-2a7dc09...`, `edge`). `deploy` **failed at
  "Check deploy configuration"** because `DEPLOY_HOST` / `DEPLOY_USER` / `DEPLOY_SSH_KEY` are not
  set - the intended fail-closed stop. Every later step (Configure SSH, Upload, Registry login,
  Run deploy) was skipped, so nothing was copied and no SSH connection was attempted.
- Both GHCR packages were created **private** (unauthenticated API returns 401, not 404). Before
  the first real deploy either flip Package settings -> *Change visibility* -> Public, or add
  `GHCR_PULL_TOKEN` (PAT with `read:packages`; `GHCR_PULL_USER` defaults to the repo owner).

**Intent.** Automate the only part of this repository that a GitHub-hosted Linux runner can
actually deploy: the WhatsApp notification stack (`brain/gateway/` + `brain/gateway/whatsapp_js/`).
The MQL5 side is deliberately out of scope - `PatternBot.mq5` needs MetaEditor and a running MT5
terminal, and it lives in the terminal's `MQL5/` tree, outside this repository. The PC-side watcher
(`brain/notify/open_orders.py`) needs the `MetaTrader5` package and a live terminal, so it stays on
the trading PC. Nothing in the pipeline can reach the EA, the presets, the account or the frozen
model.

**Two workflows.**

| Workflow | File | Trigger | Does |
|---|---|---|---|
| `ci` | `.github/workflows/ci.yml` | every push to `master`, every PR, manual | `compileall` on `brain/ comparison/ research/ main.py Indicators.py Logger.py`; `import brain.gateway.*`; `wa_service --help`; `open_orders --selftest`; `npm ci` + `node --check server.js`; build both images (no push, gha cache); `docker compose config` for the base, TLS overlay and GHCR overlay; CRLF rejection; `dev/check_workflows.py` |
| `deploy` | `.github/workflows/deploy.yml` | push to `master` touching `brain/gateway/**` or the workflow itself, tag `v*`, manual dispatch | resolve prefix + tag, build + push two images to GHCR, then `mkdir`/`scp` the compose file and `deploy_remote.sh` to the VPS and run `WA_TAG=<tag> bash ./deploy_remote.sh` over SSH |

**Tags.** `push` to `master` -> `sha-<12>` + `edge`; tag `vX.Y.Z` -> `vX.Y.Z` + `latest` +
`sha-<12>`; `workflow_dispatch` -> `sha-<12>` + `manual`. The deploy step always passes the exact
`sha-*` / `v*` tag, never a floating one, so "what is running" is traceable to a commit.

**`deploy.yml` trigger detail.** A single `on.push` block carries both `branches: [master]` and
`tags: ["v*"]`. That is correct because GitHub does not evaluate `paths` filters for tag pushes,
so a version tag always deploys even when it touches no gateway file. An earlier draft had two
separate `push:` keys, which GitHub rejects outright; `dev/check_workflows.py` exists specifically
to catch that class of mistake, since PyYAML would otherwise silently keep the last key.

**GHCR auth.** The build job uses `permissions: packages: write` and the automatic
`GITHUB_TOKEN`. The VPS side needs a token only while the packages stay private:
`GHCR_PULL_TOKEN` is piped over stdin into `docker login ghcr.io --password-stdin` so it never
lands in the remote process list. Packages made public need no token at all.

**Immutable-tag deploy.** `deploy_remote.sh` refuses to run without `docker` and the compose v2
plugin, refuses to run when `wa.env` / `wa-js.env` are missing (CI must never invent secrets), runs
`pull` then `up -d --remove-orphans`, polls `docker inspect` for `healthy` up to 45 times x 2 s,
prints both container logs on failure, runs a loopback `/health` curl on success, writes the
installed tag to `.deployed_tag` (gitignored) and prunes dangling images only - so the previous tag
stays in the local store and a rollback is `WA_TAG=<older> bash ./deploy_remote.sh`.

**Volume identity.** `docker-compose.ghcr.yml` keeps `name: patternbot-wa` and the
`wa_js_session` volume exactly as in `docker-compose.yml`. Renaming either would silently create a
fresh unpaired volume and force a new QR scan; the checker asserts both.

**Approval gate.** The deploy job runs under `environment: production`, so *Required reviewers*
can be added in repository settings without editing the workflow. `concurrency: group:
deploy-notifications, cancel-in-progress: false` prevents overlapping deploys from corrupting the
health gate.

**Not deployed by design.** `PatternBot.mq5`, `.set` presets, `PatternModel.mqh`,
`SwingPatterns.mqh`, `Scripts/*` and `brain/notify/open_orders.py`. There is also no MT5 or EA
artifact publishing: compilation happens locally in MetaEditor.

**Validation done (this session, offline).**

- `actionlint` 1.7.12 (`-no-color -shellcheck= -pyflakes= -oneline`) on both workflows: **0
  problems**, exit 0.
- `dev/check_workflows.py`: strict-YAML load of both workflows (duplicate key = error), step
  shape (`uses` xor `run`), all `uses` version-pinned, `deploy.yml` needs `tags` + `paths` +
  the three required secrets + `needs` + `packages: write` + `environment`, compose project name
  and volume identity, GHCR images must be `ghcr.io/*:${WA_TAG}`, shell structure of
  `deploy_remote.sh`, and CR scan over `*.sh` / `*.yml` / `*.yaml` -> **all checks passed**.
- `python -m compileall -q -f brain comparison research main.py Indicators.py Logger.py` -> exit 0.
- `python -c "import brain.gateway.wa_service, brain.gateway.channels, brain.gateway.messages"` ->
  OK; `wa_service --help` exits `-1` by design (argparse `--help`), the CI step only needs the
  import to succeed.
- `python -m brain.notify.open_orders --selftest --log <absent> --state <tmp>` -> formatted fake
  SELL message, exit 0, no MT5 needed.
- New files byte-checked for CR: `ci.yml` 0, `deploy.yml` 0, `deploy_remote.sh` 0,
  `docker-compose.ghcr.yml` 0, `.gitattributes` 0. `.gitattributes` forces `eol=lf` for `*.sh` /
  `*.yml` / `*.yaml` / `Dockerfile` so a Windows checkout with `core.autocrlf=true` cannot ship
  CRLF into a shebang script.
- Not verified here: the compose `config` runs and the image builds - `docker` is not installed on
  this PC, so CI proves them on the first push. The SSH path is unexercised until the secrets exist.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| CI workflow: compile, gateway import, watcher self-test, `npm ci` + `node --check`, both image builds (no push), three compose `config` runs, CRLF rejection, `dev/check_workflows.py` | `.github/workflows/ci.yml` (new) | `actionlint` 0 problems; steps validated locally where possible |
| CD workflow: tag resolution, GHCR build + push (immutable tag + `edge`/`latest`/`manual`), SSH config from secrets, `scp` compose + deploy script, optional `docker login --password-stdin`, remote deploy, job summary | `.github/workflows/deploy.yml` (new) | `actionlint` 0 problems; `needs`/`environment`/`concurrency`/permissions checked by `dev/check_workflows.py` |
| Production compose that pulls GHCR images instead of building; keeps `name: patternbot-wa` + `wa_js_session` | `brain/gateway/docker/docker-compose.ghcr.yml` (new) | parses under strict YAML; identity asserted by the checker |
| VPS-side deploy script: preflight, `pull`, `up -d`, 45 x 2 s health gate, log dump on failure, `/health` probe, `.deployed_tag`, dangling-image prune only | `brain/gateway/docker/deploy_remote.sh` (new) | LF, bash shebang, balanced blocks; syntax is re-checked with `bash -n` in CI |
| Operator runbook: image tags, one-time VPS prep, secret table, key generation, first deploy, rollback, troubleshooting, security notes | `brain/gateway/docker/CI-CD.md` (new) | documentation only |
| Pointer from the Docker README to the automated path | `brain/gateway/docker/README.md` | section 8 now leads with CI/CD |
| Offline validator: strict YAML (duplicate keys), step shape, version pinning, deploy-flow rules, compose identity, GHCR image form, shell structure, CR scan | `dev/check_workflows.py` (new) | all checks passed |
| Force LF for `*.sh` / `*.yml` / `*.yaml` / `Dockerfile` on checkout | `.gitattributes` (new) | 0 CR in the working tree copies |
| Ignore the deploy tag marker written by the remote script | `.gitignore` | `brain/gateway/docker/.deployed_tag` |
| Documentation of the pipeline, its scope and its untracked state | `AGENTS.md` | new "CI/CD (GitHub Actions)" section + three tree entries (`.github/workflows/`, `dev/`, `.gitattributes`) |
| First GitHub Actions run, `ci` (run 48901692714) | `.github/workflows/ci.yml` | **SUCCESS** - 3/3 jobs green: python compile/import/selftest + LF + checker, node install + syntax, and both Docker images built with all three compose files parsed |
| First GitHub Actions run, `deploy` (run 48901692705) | `.github/workflows/deploy.yml` | **build SUCCESS** - both images pushed to GHCR as private packages; **deploy FAILED BY DESIGN** at "Check deploy configuration" (no `DEPLOY_HOST` / `DEPLOY_USER` / `DEPLOY_SSH_KEY`), all SSH steps skipped |
| EA / presets / frozen model | `PatternBot.mq5`, `*.set`, `PatternModel.mqh` | untouched, hash `52cb3372828cca11` |

**How to activate the deploy (remaining user action, in order):**

1. ~~`git add` + commit + push~~ **DONE** - `2a7dc09` on `master`; CI ran green.
2. Add the secrets `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` (optional `DEPLOY_PORT`,
   `DEPLOY_PATH`, `GHCR_PULL_USER`, `GHCR_PULL_TOKEN`) - section 3 of `CI-CD.md`.
3. Prepare the VPS once: `/opt/patternbot/gateway/docker` with `wa.env` + `wa-js.env` (chmod 600),
   then pair the sidecar once (manual QR scan).
4. Since the GHCR packages are private, make them public or set `GHCR_PULL_TOKEN` first.
5. Push a gateway change or run **Actions -> deploy -> Run workflow**; watch `build` publish the
   two images and `deploy` recreate the stack.
6. Verify on the VPS: `cat .deployed_tag`, `docker compose -f docker-compose.ghcr.yml ps`,
   `curl -s http://127.0.0.1:8080/health`, then one real `POST /notify` with the gateway token.

**Known limits.** Plain SSH with a pinned tag, no signed commits or image signing; the runner
trusts the VPS host key on first contact (`StrictHostKeyChecking=accept-new`) rather than pinning
it in a secret; no automatic TLS (the Caddy overlay stays opt-in); no trading-grade artifact
publishing; the CD path itself has still never reached the VPS (blocked on the three deploy
secrets and the private GHCR packages).

## 2026-12-18 - Watcher startup config message (Telegram/any channel)

Source: local code change (this session). No MT5/Telegram send performed.

**Intent.** Send a configuration/startup message to Telegram (or any configured channel) when the
notification watcher starts, so the operator can confirm the account and mode on every init.

**What changed.** `brain/notify/open_orders.py` gained two args:
- `--notify-start` - send one startup/config message after MT5 connects (every watcher init).
- `--mode TEXT` - optional label included in that message (e.g. `SNIPE`).

The startup message includes: account login + server, name/broker (when available), balance/equity,
`--mode` label, watched magics, log path, channel, UTC timestamp. It is delivered through the same
channel path as position alerts (`telegram` direct, or `webhook` to the gateway).

**Boundary.** This is watcher-side only. The EA cannot send Telegram (no WebRequest/SendNotification);
the watcher cannot read the EA's internal `StrategyMode`, so `--mode` is an operator-supplied label.
No EA/MQL5/preset/model change.

**Verification.** `py_compile` PASS; `python -m brain.notify.open_orders --selftest --mode SNIPE`
output unchanged.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Add `--notify-start` startup config message + `--mode` label | `brain/notify/open_orders.py` | py_compile PASS, selftest unchanged |
| Changelog row/section | `changelog.md` | this entry |
| EA / presets / frozen model | (none) | untouched, hash `52cb3372828cca11` |

## 2026-12-18 - Watcher TLS failure on the trading PC (self-signed cert in chain)

Source: user CMD session. `--notify-start` sent `unreachable: <urlopen error [SSL:
CERTIFICATE_VERIFY_FAILED] certificate verify failed: self-signed certificate in certificate
chain>`; watcher kept polling, messages were not delivered and tickets were not marked sent.

**Cause.** `urllib` on the operator PC does not trust the certificate chain presented for
`api.telegram.org` - an antivirus or corporate proxy is intercepting HTTPS and injecting a
self-signed root. It is not a token/chat-id problem and not an EA problem.

**Fix implemented.** `brain/gateway/channels.py` now has a single `_urlopen()` helper used by all
providers. `NOTIFY_TLS_NO_VERIFY=1` selects `ssl._create_unverified_context()` and prints a warning
on stderr; otherwise normal verification applies (Python honours `SSL_CERT_FILE` / `SSL_CERT_DIR`).
Default behaviour is unchanged.

**Verification.** py_compile PASS; `--selftest` output unchanged.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Opt-in unverified TLS context for HTTPS channel sends | `brain/gateway/channels.py` | py_compile PASS, selftest unchanged |
| Changelog row/section | `changelog.md` | this entry |
| EA / presets / frozen model | (none) | untouched, hash `52cb3372828cca11` |

## 2026-12-19 - Plan logged: harmonic/Fibonacci candidate (scan-first)

Source: `HARMONIC_PATTERN.md` + user request to write the plan to `PLAN.md`.

**What changed.** Added `PLAN-2026-12-19-01` (Phase F candidate, PROPOSED) to `PLAN.md`.
The plan defines a scan-only/calibration-first Fibonacci retracement + harmonic XABCD/PRZ layer
(confirmed swings, ATR buffers, additive confluence score, Wilson CI / LOW_SAMPLE reporting).
It explicitly forbids changes to frozen baseline `52cb3372828cca11`, forbids wiring into
`PatternBot.mq5` execution before gates pass, and requires walk-forward/OOS + demo-forward only.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Add proposed harmonic/Fibonacci scan-first plan | `PLAN.md` | `PLAN-2026-12-19-01` appended (PROPOSED) |
| Changelog row/section | `changelog.md` | this entry |
| EA / presets / frozen model | (none) | untouched, hash `52cb3372828cca11` |

## 2026-12-19 - Watcher auto-start + VPS dead-bot heartbeat watchdog

Source: user request after unexpected PC restart; local code change (this session).

**Intent.** Start the watcher automatically on Windows startup and notify the operator when the
bot/PC/watcher goes dead. Because the PC is usually behind NAT (VPS cannot reliably inbound-ping
it), liveness is implemented as PC -> VPS heartbeats monitored by the VPS.

**What changed.**
- `brain/gateway/wa_service.py` (v1.1): added `POST /heartbeat` (token-protected), node heartbeat
  state, and a watchdog thread. If no heartbeat arrives within `WA_HEARTBEAT_TIMEOUT` (default 120s)
  the gateway sends one "BOT DEAD / NO HEARTBEAT" alert and marks the node alerted (no repeat spam)
  until a heartbeat is received again (init/recovery), then it re-arms. `/health`/`/status` expose
  node state. New env/args: `WA_HEARTBEAT_TIMEOUT`, `WA_HEARTBEAT_NOTIFY_RECOVERY`,
  `WA_HEARTBEAT_NOTIFY_INIT`.
- `brain/notify/open_orders.py`: added `--heartbeat`, `--heartbeat-url`, `--heartbeat-token`,
  `--heartbeat-interval` (default 60s). On startup it sends an init heartbeat; during `--loop` it
  sends periodic heartbeats. Heartbeat URL defaults to the webhook URL with `/notify` -> `/heartbeat`.
- `brain/notify/start_watcher.ps1` + `start_watcher.cmd`: restart-on-exit watcher launcher that reads
  local `watcher.env.ps1` (gitignored). `register_startup_task.ps1` registers a Scheduled Task
  (AtLogOn by default; restart on failure).
- Docs/examples: `brain/gateway/README.md`, `brain/gateway/docker/wa.env.example`, `.gitignore`.

**Verification.** `py_compile` PASS (`wa_service.py`, `open_orders.py`, `channels.py`); watcher
`--selftest --mode SNIPE` unchanged. Local gateway smoke test (stdout provider, timeout 2s): init
heartbeat accepted -> dead alert sent once after timeout -> watchdog paused (no repeat) -> recovery
heartbeat re-armed.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| VPS heartbeat watchdog (`/heartbeat`, dead alert once, pause until recovery) | `brain/gateway/wa_service.py` | py_compile PASS, smoke test PASS |
| Watcher heartbeat options + init/periodic heartbeat | `brain/notify/open_orders.py` | py_compile PASS, selftest unchanged |
| Windows auto-start scripts + env template | `brain/notify/start_watcher.ps1`, `start_watcher.cmd`, `register_startup_task.ps1`, `watcher.env.example.ps1` | new, local config gitignored |
| Docs/env/gitignore | `brain/gateway/README.md`, `brain/gateway/docker/wa.env.example`, `.gitignore` | updated |
| EA / presets / frozen model | (none) | untouched, hash `52cb3372828cca11` |

## 2026-12-24 - Transaction format: `Pattern / Harmonic / Volume bot open`

**User request:** change the format of every transaction to add `Pattern/Harmonic/Volume bot open`.

**Source / scope:** PC watcher + 3-message WhatsApp report (`PC -> VPS gateway -> WhatsApp`),
gateway order formatter, and the two research EA CSV logs. `PatternBot.mq5` and the frozen
baseline model `52cb3372828cca11` were **not** modified.

**What changed:**
- `brain/notify/bot_labels.py` (new): exact labels `Pattern bot open`, `Harmonic bot open`,
  `Volume bot open`; maps magics `123456/123457/123458` -> pattern, `223460/223461` -> harmonic,
  `223462` -> volume. Real position watching = `WATCH_MAGICS` (Pattern + Harmonic; Volume is
  analysis-only and places no orders).
- `brain/notify/open_orders.py`: every open-position message now starts with `<Bot> bot open`
  instead of hardcoded `PatternBot OPEN`; default `--magic` includes Harmonic magics; startup
  header updated; `--selftest` prints one sample for each of the three labels.
- `brain/notify/pattern_report.py`: `VolumeBotResearch.csv` loaded and summarised; the
  open-order report has `[Pattern bot open]`, `[Harmonic bot open]`, `[Volume bot open]` sections
  and every transaction line carries its exact bot label; probability and indicator-match reports
  also include the Volume readings and bot-open labels. Locked-CSV `PermissionError` handling
  retained.
- `brain/gateway/messages.py`: `/order` server-side formatter uses the same magic->label map.
- `HarmonicBotResearch.mq5` / `VolumeBotResearch.mq5`: appended `"bot"` column (`Harmonic bot open`
  / `Volume bot open`) to CSV header and `LogRow`.

**Verification:** `py_compile` PASS on all 4 Python files; `open_orders --selftest` prints
`Pattern bot open`, `Harmonic bot open`, `Volume bot open` headers; `pattern_report --dry-run`
prints all 3 messages with all 3 bot sections; both EAs compile **0 errors / 0 warnings**.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| Shared bot-open label map | `brain/notify/bot_labels.py` (new) | exact labels + magic lookup |
| Watcher message header + watched magics | `brain/notify/open_orders.py` | `<Bot> bot open` header; Pattern + Harmonic magics; selftest 3/3 |
| 3 WA reports include Volume + bot labels | `brain/notify/pattern_report.py` | `--dry-run` PASS; locked-CSV fix retained |
| Gateway `/order` formatter parity | `brain/gateway/messages.py` | same `<Bot> bot open` header |
| Research EA CSV `bot` column | `MQL5/Experts/HarmonicBotResearch.mq5/.ex5`, `VolumeBotResearch.mq5/.ex5` | compile 0 errors / 0 warnings |
| PatternBot EA / presets / frozen model | (none) | untouched, hash `52cb3372828cca11` |

## 2026-12-25 - Python bot RSI thresholds

**User request:** change RSI indicator to advise SELL at/above 70 and BUY at/below 30.

**What changed:**
- `Indicators.py`: `RSI` defaults `overbought=70`, `oversold=30`; `signal()` now uses `>=` / `<=`.
- `main.py`: `RSI_OVERBOUGHT=70`, `RSI_OVERSOLD=30`; welcome/log text updated to "at/above" / "at/below".

**Scope:** Python bot (`main.py` + `Indicators.py`) only. MQL5 `PatternBot.mq5` / `RsiLevels.mqh` and the frozen baseline (`52cb3372828cca11`) are untouched.

**Verification:** `py_compile` PASS; `RSI().signal(30)==BUY`, `signal(70)==SELL`, `signal(50)==None`.

**Change summary table:**

| Change | File(s) | Result |
|---|---|---|
| RSI sell/buy thresholds 70/30 inclusive | `Indicators.py`, `main.py` | py_compile PASS, signal check PASS |
| MQL5 EA / model / presets | (none) | untouched |
