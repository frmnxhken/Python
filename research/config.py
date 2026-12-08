"""Single source of truth for the pattern, labels, model and trading rules.

Both the Python research code and the MQL5 EA read their numbers from here
(the .mqh include is generated from this module's FEATURE_NAMES/order).
Changing a value here means re-running: data download -> train -> export ->
parity check -> backtest.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:                      # Colab / minimal installs still work
    load_dotenv = None

# ---------------- paths ----------------
RESEARCH_DIR = Path(__file__).resolve().parent
PROJECT_DIR = RESEARCH_DIR.parent            # MQL5/Scripts/Python
# Locally: .../MQL5. In Colab (/content/research) there is no MQL5 tree;
# run_colab() overrides the output dirs below, so a harmless fallback is fine.
MQL5_ROOT = (RESEARCH_DIR.parents[2] if len(RESEARCH_DIR.parents) > 2
             else RESEARCH_DIR / "_mql5")
DATA_DIR = RESEARCH_DIR / "data"
MODELS_DIR = RESEARCH_DIR / "models"
INCLUDE_DIR = MQL5_ROOT / "Include"
EXPERTS_DIR = MQL5_ROOT / "Experts"
FILES_DIR = MQL5_ROOT / "Files"

if load_dotenv is not None:
    load_dotenv(PROJECT_DIR / ".env")    # credentials + terminal path live here

def _terminal_path() -> str:
    """Read MT5_TERMINAL_PATH, repairing \\t/\\n/\\r unescaped by dotenv."""
    raw = os.environ.get("MT5_TERMINAL_PATH",
                         r"C:\Program Files\MetaTrader 5\terminal64.exe")
    return raw.replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


TERMINAL_PATH = _terminal_path()
METAEDITOR_PATH = r"C:\Program Files\MetaTrader 5\metaeditor64.exe"

# ---------------- instrument & trading (LIVE IS ON BY DEFAULT) ----------------
SYMBOL = "XAUUSD"
LIVE_TRADING = True          # default ON. Never flip this for "convenience".
MAGIC = 123456
LOT = 0.1
MAX_LOT = 0.3
STOP_LOSS = 10.0             # price units, e.g. 10.00 USD for XAUUSD
TAKE_PROFIT = 30.0
DEVIATION = 20
FILLING = "IOC"
COMMENT = "pattern-bot"

# ---------------- timeframes: four equal voters ----------------
TIMEFRAMES = ("M30", "H1", "D1", "W1")
TF_SECONDS = {"M5": 300, "M30": 1800, "H1": 3600, "D1": 86400, "W1": 604800}
EVAL_TF = "M30"              # evaluation clock: decide on each closed M30 bar

# ---------------- PHASE B: dedicated long + M5 scalp models ----------------
# The validated baseline above is FROZEN. Everything below is additive and is
# used only by the new train_long / train_scalp pipelines and the new EA modes.
MAGIC_CORE = MAGIC           # 123456 - existing core layer magic
MAGIC_SCALP = 123457         # new scalp layer magic (hedging account)
MODEL_LONG_FILE = "PatternModelLong.mqh"
MODEL_SCALP_FILE = "PatternModelScalp.mqh"

# Dedicated long core model: same four voters / 12 features, its own P(up) head.
TIMEFRAMES_LONG = ("M30", "H1", "D1", "W1")
LONG_LABEL_HORIZON_HOURS = 24
LONG_LABEL_STOP = 10.0       # symmetric barriers keep the base rate learnable
LONG_LABEL_TARGET = 10.0
LONG_BUY_THRESHOLD = 0.55    # P(up) above this -> BUY vote (EA LongBuyThreshold)
LONG_SELL_THRESHOLD = 0.45   # diagnostics only; long model never opens SELLs
# EA-side "deep pullback" filter for a long core entry (feature f1 = bb_z,
# f5 = rsi_norm). f1 <= -0.5 puts price in the lower half of the BB channel;
# f5 <= -0.3 is roughly RSI(14) <= 35.
LONG_PULLBACK_BBZ = -0.5
LONG_PULLBACK_RSI = -0.3

# M5 scalp model: short horizon, spread-aware ATR barriers on the M5 grid.
TIMEFRAMES_SCALP = ("M5",)
SCALP_TF = "M5"
SCALP_LABEL_HORIZON_BARS = 8       # 8 x M5 = 40 minutes
SCALP_TARGET_ATR = 1.0             # target = max(target ATR mult, spread floor)
SCALP_STOP_ATR = 1.0
SCALP_SPREAD_POINTS = 20           # MQL5: reject scalp entries above this spread
SCALP_MIN_BARRIER_POINTS = 10      # floor so spread/slippage do not dominate
SCALP_BUY_THRESHOLD = 0.55
SCALP_SELL_THRESHOLD = 0.45
SCALP_QUORUM = 1                   # single fast timeframe voter
SCALP_SL = 5.0                     # tight trading stops (price units)
SCALP_TP = 10.0
SCALP_FRESHNESS_BARS = 3

QUORUM = 3                   # >=3 votes must agree, otherwise no trade
BUY_THRESHOLD = 0.55         # P(up) above this -> BUY vote (matches EA presets)
SELL_THRESHOLD = 0.45        # P(up) below this -> SELL vote (matches EA presets)
FRESHNESS_MULTIPLIER = 1.0   # a vote expires after N * own bar period
REQUIRE_FAST_TF = False      # optional: require M30 or H1 inside the quorum

# ---------------- indicator parameters (mirrored exactly in MQL5) ----------------
BB_PERIOD = 20
BB_DEVIATION = 2.0
RSI_PERIOD = 14
ATR_PERIOD = 14
SAR_STEP = 0.02
SAR_MAX = 0.2
WARMUP_BARS = 240            # enough for SAR/RSI/BB to settle before a vote
EPS = 1e-12

# ---------------- feature contract: ORDER IS SIGNIFICANT ----------------
FEATURE_NAMES = (
    "body_share_signed",  # 0  share of candle body on the "pattern" side of BB mid, signed
    "bb_z",               # 1  (close - mid) / (upper - mid)
    "bb_width",           # 2  (upper - lower) / mid
    "mom5",               # 3  signed close steps over the last 5 bars
    "mid_touch5",         # 4  fraction of last 5 bars whose range contains their BB mid
    "rsi_norm",           # 5  (RSI14 - 50) / 50
    "sar_trend",          # 6  +1 dots below price (up), -1 dots above (down)
    "sar_dist_atr",       # 7  (close - SAR) / ATR14
    "atr_pct",            # 8  ATR14 / close
    "body_atr",           # 9  |close - open| / ATR14
    "close_loc",          # 10 position of close inside the bar range
    "ret3_atr",           # 11 (close - close[-3]) / ATR14
)
N_FEATURES = len(FEATURE_NAMES)

# ---------------- labels & validation ----------------
LABEL_HORIZON_HOURS = 24     # common wall-clock horizon makes TF votes comparable
LABEL_STOP = 10.0            # training-label barrier (NOT the trading SL)
LABEL_TARGET = 10.0          # symmetric barrier: ~50% base rate, learnable signal
PURGE_HOURS = 24             # embargo around time-based splits (overlapping labels)
SEED = 42

# ---------------- model ----------------
N_ESTIMATORS = 60
MAX_DEPTH = 3
LEARNING_RATE = 0.05
MIN_SAMPLES_LEAF = 40
HOLDOUT_FRACTION = 0.25
WALK_FORWARD_FOLDS = 4
MAX_TREE_NODES = 2 ** (MAX_DEPTH + 1) - 1   # padded array width in the .mqh

# ---------------- Colab free tier (CPU, time-limited session) ----------------
# Caps keep a full train+export run to roughly 30-120 s on a free CPU runtime.
COLAB_MAX_SAMPLES_PER_TF = 6000   # 4 TFs -> <=24k rows
COLAB_N_ESTIMATORS = 40           # trees in the exported model
COLAB_MAX_DEPTH = 3               # 15 nodes/tree -> small .mqh
COLAB_LEARNING_RATE = 0.08
COLAB_FOLDS = 2                   # walk-forward folds in the notebook
COLAB_HISTORY_YEARS = 2

# ---------------- history download ----------------
HISTORY_YEARS = 2               # keep Colab uploads small and training fast


def tf_seconds(name: str) -> int:
    return TF_SECONDS[name]
