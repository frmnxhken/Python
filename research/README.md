# Pattern bot research pipeline

Quick reference. Full project documentation is in `../AGENTS.md`.

## Workflow

```powershell
# 0. SECURE THE ROLLBACK FIRST: PatternModel-old.mqh must hold the validated
#    baseline (hash 52cb3372828cca11), not the neutral stub.
copy MQL5\Include\PatternModel.mqh MQL5\Include\PatternModel-old.mqh

# 1. get history from a running, logged-in MT5 terminal
#    credentials + terminal path come from ../.env (MT5_LOGIN, MT5_PASSWORD,
#    MT5_SERVER, MT5_TERMINAL_PATH). Refresh M30/H1/D1 only: --years 4 would
#    shrink W1 from ~8 to 6 years. W1 is left untouched by --only.
.\venv\Scripts\python.exe -m research.data --download --years 4 --only M30 H1 D1

# 2. sanity-check feature math with synthetic candles (no MT5 needed)
.\venv\Scripts\python.exe -m research.features
.\venv\Scripts\python.exe -m research.data --synthetic
.\venv\Scripts\python.exe -m research.train --no-walk

# 3. DIAGNOSE before training: label balance, AUC/calibration, vote split at
#    both 0.60/0.40 and 0.55/0.45. Read-only, exports nothing.
.\venv\Scripts\python.exe -m research.train --diagnose

# 4. train (Colab quick defaults locally, or full size with --full).
#    --balanced = stratified up/down sampling per timeframe (challenger).
.\venv\Scripts\python.exe -m research.train --balanced

# 5. package for Google Colab free tier, upload the zip in ColabTrain.ipynb
.\venv\Scripts\python.exe -m research.pack_data

# 6. copy downloaded PatternModel.mqh to MQL5/Include, then compile BOTH
#    PatternBot.mq5 and DumpFeatures.mq5 in MetaEditor (0 errors expected).

# 7. MANDATORY parity check before any backtest
#    run MQL5/Scripts/DumpFeatures.mq5 in MT5, then:
.\venv\Scripts\python.exe -m research.parity

# 8. backtest / walk-forward / demo forward-test PatternBot.mq5 in MT5
```

## Model contract

- Four equal voters: **M30, H1, D1, W1**. Evaluation happens at each closed M30 bar.
- One shared gradient-boosted tree model, trained on pooled samples with a common
  **24-hour wall-clock** label horizon (barriers ±10, measured on M30 reference data,
  so higher-timeframe bars cannot leak a week of future price action into a label).
- A TF votes BUY when `P(up) > BuyThreshold` (0.60), SELL when `P(up) < SellThreshold`
  (0.40), otherwise abstains. **Order opens only when ≥3 votes agree in direction**,
  at the next M30 bar open.
- A vote expires after 1× its own bar period (input `FreshnessX`).
- 12 features computed from the last 240 **closed** bars, in `config.FEATURE_NAMES` order.
  `research/features.py` and `MQL5/Include/PatternFeatures.mqh` must stay identical.

## Colab free tier

`ColabTrain.ipynb` installs scikit-learn, unzips `research_colab.zip`, runs
`colab_trainer.py` and downloads the generated `PatternModel.mqh`. Default quick
settings cap each TF at 6000 samples and use 40 trees of depth ≤3, which keeps a
full training + export run around a minute on a free CPU runtime. Training needs no
MetaTrader5 package — only the CSVs produced locally by `research/data.py`.

## Generated files

- `MQL5/Include/PatternModel.mqh` — generated, never hand-edit. A neutral stub
  (P=0.5, all votes abstain) is written until the first real training run.
- `research/models/` — last model, last export metadata, per-fold models.
- `research/data/` — cached history CSVs (also shipped to Colab in the zip).

Live trading is **ON** by default in both the Python bot and the EA. Use a demo
account for the forward test.
