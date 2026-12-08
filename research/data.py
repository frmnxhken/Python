"""Download and cache MT5 history for the four voting timeframes.

The MT5 python package lives in the project venv; data files are plain CSV so
training can run in any Python with numpy/scikit-learn.
"""

import argparse
from datetime import datetime, timedelta, timezone

import numpy as np

try:                                    # works as a package and in Google Colab
    from . import config as C
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]

DTYPE = np.dtype([("time", "<i8"), ("open", "<f8"), ("high", "<f8"),
                  ("low", "<f8"), ("close", "<f8"), ("tick_volume", "<i8")])


def path_for(symbol: str, tf: str):
    C.DATA_DIR.mkdir(parents=True, exist_ok=True)
    return C.DATA_DIR / f"{symbol}_{tf}.csv"


def load(symbol: str, tf: str) -> np.ndarray:
    """Load cached bars (oldest first) as a structured array."""
    path = path_for(symbol, tf)
    if not path.exists():
        raise FileNotFoundError(f"No cached data at {path}. Run: python -m research.data --download")
    data = np.loadtxt(path, delimiter=",", skiprows=1, dtype=DTYPE, ndmin=1)
    return np.asarray(data, dtype=DTYPE)


def save(rates: np.ndarray, symbol: str, tf: str) -> None:
    path = path_for(symbol, tf)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write("time,open,high,low,close,tick_volume\n")
        for r in rates:
            fh.write(f"{int(r['time'])},{r['open']},{r['high']},{r['low']},"
                     f"{r['close']},{int(r['tick_volume'])}\n")
    print(f"  saved {len(rates):>7} {tf:>3} bars -> {path.name}")


def download(symbol: str = C.SYMBOL, years: int = C.HISTORY_YEARS,
             terminal_path: str = C.TERMINAL_PATH,
             timeframes: tuple[str, ...] = C.TIMEFRAMES) -> None:
    """Fetch history from the running MT5 terminal for the selected TFs.

    ``timeframes`` lets us refresh M30/H1/D1 without shrinking the 8-year W1
    cache (data.py gives W1 ``max(years, 6)`` years, so --years 4 alone is not
    safe for W1).
    """
    import MetaTrader5 as mt5

    print("Connecting to MT5 (the terminal must be running and logged in)...")
    if not mt5.initialize(path=terminal_path, timeout=30):
        raise RuntimeError(
            f"MT5 initialize failed: {mt5.last_error()}. "
            "Start terminal64.exe, log in, then retry.")
    try:
        if not mt5.symbol_select(symbol, True):
            raise RuntimeError(f"Cannot select {symbol}: {mt5.last_error()}")
        end = datetime.now(timezone.utc) + timedelta(days=1)
        for tf in timeframes:
            # Weekly bars need a longer window to satisfy the 240-bar warmup.
            tf_years = max(years, 6) if tf == "W1" else years
            constant = getattr(mt5, "TIMEFRAME_" + tf)

            # Some brokers reject very wide ranges on intraday TFs with
            # "Terminal: Invalid params" (-2) instead of returning partial
            # data. Retry with progressively shorter windows so we still cache
            # whatever history the account actually has (M5 on this demo only
            # reaches back ~90 days even though M30/W1 go much further).
            window_days = 365 * tf_years
            rates = None
            last_err = None
            while window_days >= 7:
                start = end - timedelta(days=window_days)
                rates = mt5.copy_rates_range(symbol, constant, start, end)
                if rates is not None and len(rates) >= C.WARMUP_BARS + 10:
                    break
                last_err = mt5.last_error()
                if rates is not None:
                    print(f"  {tf}: {len(rates)} bars in {window_days}d window "
                          f"(need {C.WARMUP_BARS + 10}); widening back off...")
                rates = None
                window_days //= 2

            if rates is None:
                raise RuntimeError(
                    f"No usable history for {symbol} {tf}: {last_err}. "
                    "Scroll that chart further back and retry, or use --years 6.")
            if window_days < 365 * tf_years:
                print(f"  {tf}: used a {window_days}d window (broker rejected wider).")

            # copy_rates_range() with a future `end` returns the still-forming
            # current bar as the last row. Its OHLC changes until the bar closes,
            # while the MQL5 dump scripts use CopyRates(shift >= 1) (closed bars
            # only). Keep parity exact by dropping that partial bar.
            open_bar = mt5.copy_rates_from_pos(symbol, constant, 0, 1)
            if open_bar is not None and len(open_bar) and len(rates):
                open_time = int(open_bar[0]["time"])
                if int(rates[-1]["time"]) == open_time:
                    rates = rates[:-1]
                    print(f"  {tf}: dropped still-forming bar {open_time}")

            save(rates, symbol, tf)
    finally:
        mt5.shutdown()


def synthetic(symbol: str = C.SYMBOL, count: int = 2000, seed: int = C.SEED) -> None:
    """Generate deterministic fake candles for pipeline smoke tests (no MT5)."""
    rng = np.random.default_rng(seed)
    for tf in C.TIMEFRAMES:
        step = C.tf_seconds(tf)
        times = np.arange(count, dtype=np.int64) * step
        close = 2000 + np.cumsum(rng.normal(0, 3.0 * np.sqrt(step / 1800), count))
        open_ = np.r_[close[0], close[:-1]] + rng.normal(0, 0.8, count)
        high = np.maximum(open_, close) + np.abs(rng.normal(0, 1.2, count))
        low = np.minimum(open_, close) - np.abs(rng.normal(0, 1.2, count))
        rates = np.zeros(count, dtype=DTYPE)
        rates["time"] = times
        rates["open"] = open_
        rates["high"] = high
        rates["low"] = low
        rates["close"] = close
        rates["tick_volume"] = rng.integers(1, 100, count)
        save(rates, symbol, tf)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--download", action="store_true", help="download real MT5 history")
    ap.add_argument("--synthetic", action="store_true", help="write deterministic fake bars")
    ap.add_argument("--symbol", default=C.SYMBOL)
    ap.add_argument("--years", type=int, default=C.HISTORY_YEARS)
    ap.add_argument("--only", nargs="+", default=None, metavar="TF",
                    help="refresh only these timeframes, e.g. --only M30 H1 D1")
    args = ap.parse_args()
    if args.synthetic:
        synthetic(args.symbol)
    elif args.download:
        download(args.symbol, args.years,
                 timeframes=tuple(args.only) if args.only else C.TIMEFRAMES)
    else:
        ap.error("choose --download or --synthetic")
