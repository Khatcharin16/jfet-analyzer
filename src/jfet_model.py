"""N-channel JFET Shockley transfer model.

Units for the whole program: ID in mA, voltages in V.
"""

from __future__ import annotations


def shockley_id(vgs_v: float, idss_ma: float, vp_v: float) -> float:
    """Return ID in mA for a given VGS in V.

    Valid model range is VP <= VGS <= 0 (VP < 0 for an N-channel JFET).
    VGS <= VP is cutoff (ID = 0). VGS > 0 is outside the model.
    """
    if vgs_v > 0.0:
        raise ValueError("VGS > 0 is outside the model (VP <= VGS <= 0)")
    if vgs_v <= vp_v:
        return 0.0
    ratio = 1.0 - vgs_v / vp_v
    return idss_ma * ratio * ratio


def transfer_curve(
    idss_ma: float, vp_v: float, n_points: int = 201
) -> tuple[list[float], list[float]]:
    """Return (VGS values, ID values) sampled on [VP, 0] inclusive."""
    if n_points < 2:
        raise ValueError("n_points must be >= 2")
    step = (0.0 - vp_v) / (n_points - 1)
    vgs_values = [vp_v + i * step for i in range(n_points)]
    vgs_values[-1] = 0.0
    id_values = [shockley_id(vgs, idss_ma, vp_v) for vgs in vgs_values]
    return vgs_values, id_values
