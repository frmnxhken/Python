"""Canonical feature extraction. Pure NumPy, no MT5 calls.

IMPORTANT: this file and MQL5/Include/PatternFeatures.mqh implement the same
12 formulas on closed bars, oldest first. Any change here MUST be mirrored
there, then research/parity.py must be run before trusting a backtest.
"""

import numpy as np

try:                                    # works as a package and in Google Colab
    from . import config as C
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]


def _sma(values: np.ndarray, period: int, end: int) -> float:
    """SMA of `period` values finishing AT index `end` (inclusive)."""
    return float(values[end - period + 1:end + 1].mean())


def rsi(values: np.ndarray, period: int = C.RSI_PERIOD) -> np.ndarray:
    """Wilder RSI, same smoothing as MT5 iRSI and Indicators.py.

    Result[i] is the RSI at close[i]; entries before index `period` are NaN.
    """
    values = np.asarray(values, dtype=np.float64)
    n = len(values)
    out = np.full(n, np.nan)
    if n <= period:
        return out

    deltas = np.diff(values)
    gains = np.where(deltas > 0, deltas, 0.0)
    losses = np.where(deltas < 0, -deltas, 0.0)

    avg_gain = float(gains[:period].mean())
    avg_loss = float(losses[:period].mean())

    def _value(gain, loss):
        if loss == 0:
            return 100.0 if gain > 0 else 50.0
        rs = gain / loss
        return 100.0 - 100.0 / (1.0 + rs)

    out[period] = _value(avg_gain, avg_loss)
    for i in range(period, len(deltas)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
        out[i + 1] = _value(avg_gain, avg_loss)
    return out


def atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray,
        period: int = C.ATR_PERIOD) -> np.ndarray:
    """Wilder ATR. Result[period] is seeded from TR[1..period], then smoothed."""
    highs = np.asarray(highs, dtype=np.float64)
    lows = np.asarray(lows, dtype=np.float64)
    closes = np.asarray(closes, dtype=np.float64)
    n = len(closes)
    out = np.full(n, np.nan)
    if n <= period:
        return out

    tr = np.empty(n, dtype=np.float64)
    tr[0] = highs[0] - lows[0]
    for i in range(1, n):
        tr[i] = max(highs[i] - lows[i],
                    abs(highs[i] - closes[i - 1]),
                    abs(lows[i] - closes[i - 1]))

    out[period] = float(tr[1:period + 1].mean())
    for i in range(period + 1, n):
        out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out


def parabolic_sar(highs: np.ndarray, lows: np.ndarray,
                  step: float = C.SAR_STEP, maximum: float = C.SAR_MAX):
    """Wilder SAR, identical start-up guess and flip logic to Indicators.py."""
    highs = np.asarray(highs, dtype=np.float64)
    lows = np.asarray(lows, dtype=np.float64)
    n = len(highs)
    if n < 3:
        raise ValueError("need at least 3 bars for the SAR")

    sar = np.zeros(n, dtype=np.float64)
    is_long = np.zeros(n, dtype=bool)

    long = True
    af = step
    ep = highs[0]
    sar[0] = lows[0]
    is_long[0] = True

    for i in range(1, n):
        new_sar = sar[i - 1] + af * (ep - sar[i - 1])
        prev2 = i - 2 if i >= 2 else i - 1
        if long:
            new_sar = min(new_sar, lows[i - 1], lows[prev2])
            if lows[i] < new_sar:
                long = False
                new_sar = ep
                ep = lows[i]
                af = step
            elif highs[i] > ep:
                ep = highs[i]
                af = min(af + step, maximum)
        else:
            new_sar = max(new_sar, highs[i - 1], highs[prev2])
            if highs[i] > new_sar:
                long = True
                new_sar = ep
                ep = highs[i]
                af = step
            elif lows[i] < ep:
                ep = lows[i]
                af = min(af + step, maximum)
        sar[i] = new_sar
        is_long[i] = long
    return sar, is_long


def _feature_at(i, opens, highs, lows, closes, rsi_values, atr_values,
                sar_values, is_long) -> np.ndarray:
    """One feature vector; indicator arrays are computed once by the callers."""
    o, c = opens[i], closes[i]
    eps = C.EPS
    p = C.BB_PERIOD

    mid = _sma(closes, p, i)
    std = float(closes[i - p + 1:i + 1].std())       # population std, like MT5 iBands
    upper = mid + C.BB_DEVIATION * std
    lower = mid - C.BB_DEVIATION * std

    # 0: signed share of the body lying on the "pattern" side of the middle line
    body = abs(c - o)
    f0 = 0.0
    if body > 0 and min(o, c) < mid < max(o, c):
        f0 = (mid - o) / body if c > o else -(o - mid) / body

    f1 = float(np.clip((c - mid) / (upper - mid + eps), -5.0, 5.0))
    f2 = float(np.clip((upper - lower) / (mid + eps), 0.0, 1.0))

    steps = np.diff(closes[i - 5:i + 1])              # 5 signed close steps
    f3 = float(np.clip(np.sign(steps).sum() / 5.0, -1.0, 1.0))

    touches = 0
    for j in range(i - 4, i + 1):
        mj = _sma(closes, p, j)
        if lows[j] <= mj <= highs[j]:
            touches += 1
    f4 = touches / 5.0

    f5 = float(np.clip((rsi_values[i] - 50.0) / 50.0, -1.0, 1.0))
    f6 = 1.0 if is_long[i] else -1.0
    f7 = float(np.clip((c - sar_values[i]) / (atr_values[i] + eps), -10.0, 10.0))
    f8 = float(np.clip(atr_values[i] / (c + eps), 0.0, 1.0))
    f9 = float(np.clip(body / (atr_values[i] + eps), 0.0, 10.0))
    f10 = float((c - lows[i]) / (highs[i] - lows[i] + eps))
    f11 = float(np.clip((c - closes[i - 3]) / (atr_values[i] + eps), -10.0, 10.0))

    features = np.array([f0, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10, f11],
                        dtype=np.float64)
    return np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)


def _window(values, i: int):
    """Last WARMUP_BARS bars ending at i. MQL5 copies exactly this same window."""
    arr = np.asarray(values, dtype=np.float64)
    return arr[max(0, i - C.WARMUP_BARS + 1):i + 1]


def compute_features(opens, highs, lows, closes, index: int = -1) -> np.ndarray:
    """Return the 12-feature vector at `index`.

    Only the last WARMUP_BARS closed bars are used, exactly matching the MQL5
    EA's `CopyRates(symbol, tf, 1, WARMUP_BARS, ...)` window. Pass the full
    closed-bar history (oldest first); `index` is the last closed bar.
    """
    n = len(closes)
    i = n - 1 if index == -1 else index
    if i < C.WARMUP_BARS - 1 or n < C.WARMUP_BARS:
        raise ValueError(f"need {C.WARMUP_BARS} closed bars, got {n} (index {i})")

    ow, hw = _window(opens, i), _window(highs, i)
    lw, cw = _window(lows, i), _window(closes, i)
    last = len(cw) - 1
    return _feature_at(last, ow, hw, lw, cw,
                       rsi(cw), atr(hw, lw, cw), *parabolic_sar(hw, lw))


def features_for_rates(rates: np.ndarray, warmup: int = C.WARMUP_BARS):
    """Feature matrix for a structured MT5 rates array (oldest first).

    Returns (features, times) for bars index warmup..n-2; the final bar is
    kept out because a vote needs a following bar to measure its outcome.
    """
    opens = rates["open"]
    highs = rates["high"]
    lows = rates["low"]
    closes = rates["close"]
    n = len(rates)

    rows, times = [], []
    for i in range(warmup, n - 1):
        rows.append(compute_features(opens, highs, lows, closes, index=i))
        times.append(int(rates["time"][i]))
    if not rows:
        return np.empty((0, C.N_FEATURES)), np.empty(0, dtype=np.int64)
    return np.vstack(rows), np.asarray(times, dtype=np.int64)


def self_test() -> None:
    """Cheap sanity check on synthetic candles."""
    rng = np.random.default_rng(C.SEED)
    n = 300
    close = 2000 + np.cumsum(rng.normal(0, 3, n))
    open_ = np.r_[close[0], close[:-1]] + rng.normal(0, 1, n)
    high = np.maximum(open_, close) + np.abs(rng.normal(0, 2, n))
    low = np.minimum(open_, close) - np.abs(rng.normal(0, 2, n))
    x = compute_features(open_, high, low, close)
    assert x.shape == (C.N_FEATURES,), x.shape
    assert np.all(np.isfinite(x)), x
    assert -1.001 <= x[0] <= 1.001
    assert 0.0 <= x[4] <= 1.0
    assert -1.001 <= x[5] <= 1.001
    assert x[6] in (-1.0, 1.0)
    assert 0.0 <= x[10] <= 1.0
    print("features.self_test OK:", np.round(x, 4))


if __name__ == "__main__":
    self_test()
