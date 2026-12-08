"""Short-horizon, spread-aware labels for the M5 scalp model.

Unlike the 24h baseline labels, these are measured on the M5 grid itself:
a decision at M5 bar close is judged over the next SCALP_LABEL_HORIZON_BARS
bars. Barriers scale with ATR(14) but have a floor tied to spread + minimum
reward so the model does not learn noise that is eaten by trading costs.

Convention (same as labels.py): if one M5 bar touches both barriers, the
conservative outcome is a LOSS (label 0). Timeouts are also 0.
"""

import numpy as np

try:                                    # package import or Colab flat import
    from . import config as C
    from . import features as F
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]
    import features as F                # type: ignore[no-redef]


def make_scalp_labels(rates: np.ndarray,
                      times: np.ndarray | None = None,
                      horizon_bars: int = C.SCALP_LABEL_HORIZON_BARS,
                      target_atr: float = C.SCALP_TARGET_ATR,
                      stop_atr: float = C.SCALP_STOP_ATR,
                      spread_points: int = C.SCALP_SPREAD_POINTS,
                      min_barrier_points: int = C.SCALP_MIN_BARRIER_POINTS,
                      point: float = 0.01) -> np.ndarray:
    """Return one label per decision time in `times` (M5 bar CLOSE + 1 tick).

    `rates` is the M5 structured array (oldest first); `times` normally comes
    from features_for_rates() and already represents closed-bar times. Labels
    always look FORWARD on the same M5 series, so there is no look-ahead.
    """
    if times is None:
        times = np.asarray(rates["time"], dtype=np.int64)
    times = np.asarray(times, dtype=np.int64)
    n = len(times)

    ref_times = np.asarray(rates["time"], dtype=np.int64)
    highs = np.asarray(rates["high"], dtype=np.float64)
    lows = np.asarray(rates["low"], dtype=np.float64)
    closes = np.asarray(rates["close"], dtype=np.float64)
    atr = F.atr(highs, lows, closes)
    barrier_floor = max(spread_points, min_barrier_points) * point

    labels = np.zeros(n, dtype=np.int8)
    for i in range(n):
        start = int(np.searchsorted(ref_times, int(times[i]), side="left"))
        if start >= len(ref_times) or not np.isfinite(atr[start]) or atr[start] <= 0:
            continue
        entry = float(closes[start])
        target = max(target_atr * float(atr[start]), barrier_floor)
        stop = max(stop_atr * float(atr[start]), barrier_floor)
        up, down = entry + target, entry - stop
        end = min(start + 1 + horizon_bars, len(ref_times))
        for j in range(start + 1, end):
            if lows[j] <= down:          # conservative: down first wins ties
                labels[i] = 0
                break
            if highs[j] >= up:
                labels[i] = 1
                break
    return labels


def scalp_purge_hours() -> float:
    """Embargo covering the whole scalp label horizon (~40 minutes)."""
    return C.SCALP_LABEL_HORIZON_BARS * C.tf_seconds(C.SCALP_TF) / 3600.0


__all__ = ["make_scalp_labels", "scalp_purge_hours"]
