"""24-hour, fixed-horizon labels shared by all four timeframes.

y = 1 when price reaches +LABEL_TARGET before -LABEL_STOP within
LABEL_HORIZON_HOURS after the decision, else 0. Symmetric barriers (10/10 by
default) keep the base rate near 50%; trading SL/TP (10/30) are separate.

CRITICAL: labels are always measured on the M30 reference series. A W1 bar's
high/low covers a whole week, so using it to judge a 24-hour outcome would be
look-ahead. Every TF sample is mapped to its decision time (bar open + TF
period) and the following 24h of M30 bars decide the outcome.
"""

import numpy as np

try:                                    # works as a package and in Google Colab
    from . import config as C
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]


def make_labels(rates: np.ndarray, horizon_hours: int = C.LABEL_HORIZON_HOURS,
                stop: float = C.LABEL_STOP, target: float = C.LABEL_TARGET,
                reference: np.ndarray | None = None,
                decision_times: np.ndarray | None = None) -> np.ndarray:
    """One label per bar. `reference` (M30) and `decision_times` are expected.

    When `reference`/`decision_times` are omitted (smoke tests only), the
    supplied rates and their bar-open times are used as a fallback.
    """
    if reference is None:
        reference = rates
    if decision_times is None:
        decision_times = np.asarray(rates["time"], dtype=np.int64)

    ref_times = np.asarray(reference["time"], dtype=np.int64)
    highs = reference["high"]
    lows = reference["low"]
    closes = reference["close"]
    horizon = int(horizon_hours * 3600)
    n = len(decision_times) if decision_times is not None else len(rates) - 1
    labels = np.zeros(n, dtype=np.int8)

    for i in range(n - 1):
        t = int(decision_times[i])
        start = int(np.searchsorted(ref_times, t, side="left"))
        if start >= len(ref_times):
            continue
        entry = float(closes[start])
        up, down = entry + target, entry - stop
        anchor = int(ref_times[start])   # first M30 bar at/after the decision
        for j in range(start + 1, len(ref_times)):
            if int(ref_times[j]) - anchor > horizon:
                break
            # Conservative: a bar containing both barriers counts as a loss.
            if lows[j] <= down:
                labels[i] = 0
                break
            if highs[j] >= up:
                labels[i] = 1
                break
    return labels


def time_split(times: np.ndarray, holdout: float = C.HOLDOUT_FRACTION,
               purge_hours: int = C.PURGE_HOURS):
    """Time-based train/validation indices with an embargo around the boundary."""
    times = np.asarray(times, dtype=np.int64)
    order = np.argsort(times)
    cut = times[order[int(len(order) * (1.0 - holdout))]]
    purge = int(purge_hours * 3600)
    train = np.where(times < cut - purge)[0]
    valid = np.where(times >= cut)[0]
    return train, valid


def purged_folds(times: np.ndarray, folds: int = C.WALK_FORWARD_FOLDS,
                 purge_hours: int = C.PURGE_HOURS):
    """Expanding-window walk-forward folds: (fold_no, train_idx, valid_idx)."""
    times = np.asarray(times, dtype=np.int64)
    unique = np.unique(times)
    purge = int(purge_hours * 3600)
    edges = np.linspace(0, len(unique) - 1, folds + 1).astype(int)
    for f in range(folds):
        val_start = int(unique[edges[f + 1]])
        val_end = int(unique[edges[f + 2]]) if f + 2 <= folds else int(unique[-1]) + 1
        train = np.where(times < val_start - purge)[0]
        valid = np.where((times >= val_start) & (times < val_end))[0]
        if len(train) and len(valid):
            yield f + 1, train, valid
