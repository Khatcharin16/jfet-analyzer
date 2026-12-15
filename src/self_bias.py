"""DC self-bias solution for an N-channel JFET.

Units: current in mA, voltage in V, resistance in kOhm.

The circuit is VGS = -ID*RS, so the Shockley equation becomes
ID = IDSS*(1 - ID*RS/|VP|)^2, a quadratic in ID whose physical root lies in
(0, |VP|/RS) - the same condition as VP < VGS < 0.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

_TOL = 1e-9


@dataclass(frozen=True)
class SelfBiasSolution:
    k_per_ma: float
    a: float
    b: float
    c: float
    roots_ma: tuple[float, float]
    id_ma: float
    vgs_v: float
    rejected_ma: float
    rejected_vgs_v: float


@dataclass(frozen=True)
class RegionCheck:
    is_saturation: bool
    vgs_minus_vp_v: float
    margin_v: float  # negative value = shortfall in volts
    vds_v: float


def solve_self_bias(idss_ma: float, vp_v: float, rs_kohm: float) -> SelfBiasSolution:
    """Solve the self-bias quadratic and pick the physical root.

    Raises ValueError if the quadratic has no real root or no root inside
    (0, |VP|/RS).
    """
    k = rs_kohm / abs(vp_v)
    a = idss_ma * k * k
    b = -(2.0 * idss_ma * k + 1.0)
    c = idss_ma

    discriminant = b * b - 4.0 * a * c
    if discriminant < 0.0:
        raise ValueError("self-bias quadratic has no real root")
    sqrt_d = math.sqrt(discriminant)
    root_low = (-b - sqrt_d) / (2.0 * a)
    root_high = (-b + sqrt_d) / (2.0 * a)

    limit_ma = 1.0 / k  # |VP| / RS
    valid = [r for r in (root_low, root_high) if -_TOL <= r <= limit_ma + _TOL]
    if not valid:
        raise ValueError("no physical root inside (0, |VP|/RS)")

    id_ma = min(valid)
    if len(valid) > 1:
        rejected = max(valid)
    else:
        rejected = root_high if abs(id_ma - root_low) <= _TOL else root_low

    return SelfBiasSolution(
        k_per_ma=k,
        a=a,
        b=b,
        c=c,
        roots_ma=(root_low, root_high),
        id_ma=id_ma,
        vgs_v=-id_ma * rs_kohm,
        rejected_ma=rejected,
        rejected_vgs_v=-rejected * rs_kohm,
    )


def drain_source_voltage(
    vdd_v: float, id_ma: float, rd_kohm: float, rs_kohm: float
) -> float:
    """Return VDS = VDD - ID*(RD + RS) in volts."""
    return vdd_v - id_ma * (rd_kohm + rs_kohm)


def check_saturation(vgs_v: float, vds_v: float, vp_v: float) -> RegionCheck:
    """Check VDS >= VGS - VP (saturation) for the saturation model."""
    vgs_minus_vp = vgs_v - vp_v
    margin = vds_v - vgs_minus_vp
    return RegionCheck(
        is_saturation=margin >= -_TOL and vds_v > 0.0,
        vgs_minus_vp_v=vgs_minus_vp,
        margin_v=margin,
        vds_v=vds_v,
    )
