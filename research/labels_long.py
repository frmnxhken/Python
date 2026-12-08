"""Labels for the dedicated LONG core model.

Same 12 features and the same conservative 24h barrier logic as the frozen
baseline, but driven by the LONG_* config block so the long model can be
retrained independently without ever touching research/labels.py.

y = 1 when price reaches +LONG_LABEL_TARGET before -LONG_LABEL_STOP inside
LONG_LABEL_HORIZON_HOURS, measured on the M30 reference grid (no look-ahead
from D1/W1 bars). The EA additionally requires a deep-pullback filter before
it opens a long core position; that filter is an entry rule, not a label.
"""

import numpy as np

try:                                    # package import or Colab flat import
    from . import config as C
    from . import labels as L
except ImportError:                     # noqa: F401
    import config as C                  # type: ignore[no-redef]
    import labels as L                  # type: ignore[no-redef]


def make_long_labels(rates: np.ndarray,
                     horizon_hours: int = C.LONG_LABEL_HORIZON_HOURS,
                     stop: float = C.LONG_LABEL_STOP,
                     target: float = C.LONG_LABEL_TARGET,
                     reference: np.ndarray | None = None,
                     decision_times: np.ndarray | None = None) -> np.ndarray:
    """One label per bar: 1 = up-move first, 0 = down-move first / timeout."""
    return L.make_labels(rates, horizon_hours=horizon_hours, stop=stop,
                         target=target, reference=reference,
                         decision_times=decision_times)


def long_purge_hours() -> float:
    """Embargo must cover the label horizon so train/valid never overlap."""
    return float(C.LONG_LABEL_HORIZON_HOURS)


__all__ = ["make_long_labels", "long_purge_hours"]
