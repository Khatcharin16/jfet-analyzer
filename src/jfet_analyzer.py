"""Command-line interface for the N-channel JFET analyzer.

Units are fixed for the whole program: current in mA, voltage in V,
resistance in kOhm. This file owns parsing, validation, printing, and
plotting; the model math lives in jfet_model.py and self_bias.py.
"""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path

from jfet_model import shockley_id, transfer_curve
from self_bias import (
    RegionCheck,
    SelfBiasSolution,
    check_saturation,
    drain_source_voltage,
    solve_self_bias,
)


class _Parser(argparse.ArgumentParser):
    """ArgumentParser that reports syntax errors with exit code 1."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="jfet_analyzer",
        description=(
            "N-channel JFET transfer characteristic and DC self-bias Q-point. "
            "Units: IDSS in mA, VP in V (must be negative), RS/RD in kOhm."
        ),
    )
    parser.add_argument(
        "--idss",
        type=float,
        default=8.0,
        metavar="mA",
        help="saturation drain current in mA (default: 8 mA)",
    )
    parser.add_argument(
        "--vp",
        type=float,
        default=-4.0,
        metavar="V",
        help="pinch-off voltage in V, negative (default: -4 V)",
    )
    parser.add_argument(
        "--rs",
        type=float,
        default=1.0,
        metavar="kOhm",
        help="source resistor in kOhm, > 0 (default: 1 kOhm)",
    )
    parser.add_argument(
        "--rd",
        type=float,
        default=2.0,
        metavar="kOhm",
        help="drain resistor in kOhm, >= 0 (default: 2 kOhm)",
    )
    parser.add_argument(
        "--vdd",
        type=float,
        default=15.0,
        metavar="V",
        help="supply voltage in V, > 0 (default: 15 V)",
    )
    parser.add_argument(
        "--vgs-at",
        type=float,
        action="append",
        metavar="V",
        help=(
            "print ID at this VGS in V, then exit without a plot; "
            "repeatable; model range VP <= VGS <= 0"
        ),
    )
    parser.add_argument(
        "--vgs-min",
        type=float,
        default=None,
        metavar="V",
        help="lower edge of the plotted view window in V (default: VP)",
    )
    parser.add_argument(
        "--vgs-max",
        type=float,
        default=None,
        metavar="V",
        help="upper edge of the plotted view window in V (default: 0 V)",
    )
    parser.add_argument(
        "--out",
        default="outputs/transfer_curve.png",
        metavar="PATH",
        help="plot output path (default: outputs/transfer_curve.png)",
    )
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="save the plot without opening a window",
    )
    return parser


def validate(args: argparse.Namespace) -> list[str]:
    errors: list[str] = []
    if args.idss <= 0:
        errors.append(f"error: IDSS must be > 0 mA (got {args.idss:g})")
    if args.vp >= 0:
        hint = f"; did you mean {-args.vp:.3f}?" if args.vp > 0 else ""
        errors.append(
            "error: VP must be negative for an N-channel JFET "
            f"(got {args.vp:g}){hint}"
        )
    if args.rs <= 0:
        errors.append(
            f"error: RS must be > 0 kOhm (got {args.rs:g}); "
            "self-bias needs a positive source resistor"
        )
    if args.rd < 0:
        errors.append(f"error: RD must be >= 0 kOhm (got {args.rd:g})")
    if args.vdd <= 0:
        errors.append(f"error: VDD must be > 0 V (got {args.vdd:g})")
    if args.vp < 0 and args.vgs_at:
        for vgs in args.vgs_at:
            if not (args.vp <= vgs <= 0.0):
                errors.append(
                    f"error: VGS = {vgs:.3f} V is outside the model "
                    f"({args.vp:.3f} <= VGS <= 0 V)"
                )
    if args.vp < 0:
        lo_req = args.vp if args.vgs_min is None else args.vgs_min
        hi_req = 0.0 if args.vgs_max is None else args.vgs_max
        if lo_req >= hi_req:
            errors.append(
                f"error: --vgs-min ({lo_req:.3f} V) must be < "
                f"--vgs-max ({hi_req:.3f} V)"
            )
    return errors


def _transfer_line(idss_ma: float, vp_v: float) -> str:
    return (
        f"Transfer : ID = {idss_ma:.3f}*(1 - VGS/({vp_v:.3f}))^2  [mA],  "
        f"{vp_v:.3f} <= VGS <= 0 V"
    )


def _quadratic_line(sol: SelfBiasSolution) -> str:
    b_sign = "-" if sol.b < 0 else "+"
    c_sign = "-" if sol.c < 0 else "+"
    return (
        f"Quadratic: {sol.a:.3f}*ID^2 {b_sign} {abs(sol.b):.3f}*ID "
        f"{c_sign} {abs(sol.c):.3f} = 0  (ID in mA)"
    )


def _roots_line(sol: SelfBiasSolution, vp_v: float) -> str:
    return (
        f"Roots    : {sol.id_ma:.3f} mA (valid) | "
        f"{sol.rejected_ma:.3f} mA (rejected: VGS = {sol.rejected_vgs_v:.3f} V "
        f"< VP = {vp_v:.3f} V, cutoff side)"
    )


def _region_line(region: RegionCheck) -> str:
    if region.is_saturation:
        return (
            f"Region   : saturation (VDS = {region.vds_v:.3f} V >= "
            f"VGS - VP = {region.vgs_minus_vp_v:.3f} V, "
            f"margin {region.margin_v:.3f} V)"
        )
    shortfall = abs(region.margin_v)
    return (
        f"Region   : INVALID for the saturation model (VDS = "
        f"{region.vds_v:.3f} V < VGS - VP = {region.vgs_minus_vp_v:.3f} V, "
        f"shortfall {shortfall:.3f} V)"
    )


def _warning_lines(text: str, width: int = 96) -> list[str]:
    return textwrap.wrap(
        text,
        width=width,
        initial_indent="WARNING  : ",
        subsequent_indent="           ",
    )


def _resolve_window(args: argparse.Namespace) -> tuple[float, float, str | None]:
    """Clamp the requested view window; return (low, high, warning)."""
    lo_req = args.vp if args.vgs_min is None else args.vgs_min
    hi_req = 0.0 if args.vgs_max is None else args.vgs_max

    lo = min(max(lo_req, args.vp), 0.0)
    hi = min(max(hi_req, args.vp), 0.0)

    if hi - lo <= 1e-12:
        return (
            args.vp,
            0.0,
            f"requested view window [{lo_req:.3f}, {hi_req:.3f}] V is empty "
            f"after clamping; using the full range [{args.vp:.3f}, 0.000] V",
        )
    if abs(lo - lo_req) > 1e-12 or abs(hi - hi_req) > 1e-12:
        return (
            lo,
            hi,
            f"view window clamped to [{lo:.3f}, {hi:.3f}] V "
            f"(requested [{lo_req:.3f}, {hi_req:.3f}] V)",
        )
    return lo, hi, None


def plot_curve(
    *,
    idss_ma: float,
    vp_v: float,
    vgs_lo: float,
    vgs_hi: float,
    rs_kohm: float,
    out_path: Path,
    show: bool,
    q_point: tuple[float, float] | None = None,
    warnings: tuple[str, ...] = (),
) -> tuple[object, Path]:
    """Draw and save the transfer curve, load line and Q-point.

    Returns (figure, saved path). The caller prints the result block and
    then shows/closes the figure, so a failed save never follows an "OK".
    """
    import matplotlib

    if not show:
        matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    vgs_values, id_values = transfer_curve(idss_ma, vp_v)
    y_top = idss_ma * 1.05

    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    ax.plot(
        vgs_values, id_values, color="#07766e", linewidth=2,
        label="Shockley model",
    )
    ax.plot(
        [0.0, -y_top * rs_kohm], [0.0, y_top],
        linestyle="--", linewidth=1.2, color="#5a5a5a",
        label="self-bias load line (VGS = -ID*RS)",
    )

    if q_point is not None:
        q_id, q_vgs = q_point
        if vgs_lo - 1e-12 <= q_vgs <= vgs_hi + 1e-12 and q_id <= y_top:
            ax.plot(
                [q_vgs], [q_id], marker="o", markersize=8, color="#e08a1e",
                markeredgecolor="#a8620f", linestyle="none", zorder=5,
                label="Q-point",
            )
            ax.annotate(
                f"Q ({q_id:.3f} mA, {q_vgs:.3f} V)",
                xy=(q_vgs, q_id), xytext=(10, 12), textcoords="offset points",
                fontsize=9, color="#8a4f08",
            )

    ax.set_xlim(vgs_lo, vgs_hi)
    ax.set_ylim(0.0, y_top)
    ax.set_xlabel("VGS (V)")
    ax.set_ylabel("ID (mA)")
    ax.set_title(
        "N-channel JFET transfer characteristic "
        f"(IDSS = {idss_ma:.3f} mA, VP = {vp_v:.3f} V)"
    )
    ax.grid(True, alpha=0.3)
    ax.legend(loc="best", fontsize=9)

    if warnings:
        fig.text(
            0.5, 0.015, "WARNING: " + " | ".join(warnings),
            ha="center", color="#c0392b", fontsize=9,
            wrap=True,
        )
        fig.subplots_adjust(bottom=0.22)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    return fig, out_path


def _close_figure(fig: object) -> None:
    import matplotlib.pyplot as plt

    plt.close(fig)


def _show_and_close(fig: object) -> None:
    import matplotlib.pyplot as plt

    plt.show()
    plt.close(fig)


def _format_result(
    args: argparse.Namespace,
    sol: SelfBiasSolution,
    vds_v: float,
    region: RegionCheck,
    warnings: list[str],
    saved: Path,
) -> list[str]:
    lines = [
        "=== N-channel JFET self-bias analysis ===",
        f"Inputs   : IDSS = {args.idss:.3f} mA | VP = {args.vp:.3f} V | "
        f"RS = {args.rs:.3f} kOhm | RD = {args.rd:.3f} kOhm | "
        f"VDD = {args.vdd:.3f} V",
        _transfer_line(args.idss, args.vp),
        _quadratic_line(sol),
        _roots_line(sol, args.vp),
        f"Q-point  : IDQ = {sol.id_ma:.3f} mA | VGSQ = {sol.vgs_v:.3f} V | "
        f"VDSQ = {vds_v:.3f} V",
        _region_line(region),
    ]
    for warning in warnings:
        lines.extend(_warning_lines(warning))
    lines.append("Status   : OK" if not warnings else "Status   : WARNING (exit 2)")
    lines.append(f"Plot     : {saved.as_posix()}")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    errors = validate(args)
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 1

    if args.vgs_at:
        print(_transfer_line(args.idss, args.vp))
        for vgs in args.vgs_at:
            id_ma = shockley_id(vgs, args.idss, args.vp)
            print(f"Query    : VGS = {vgs:.3f} V -> ID = {id_ma:.3f} mA")
        return 0

    try:
        sol = solve_self_bias(args.idss, args.vp, args.rs)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    vds_v = drain_source_voltage(args.vdd, sol.id_ma, args.rd, args.rs)
    region = check_saturation(sol.vgs_v, vds_v, args.vp)

    vgs_lo, vgs_hi, window_warning = _resolve_window(args)

    warnings: list[str] = []
    if window_warning:
        warnings.append(window_warning)
    if not region.is_saturation:
        if vds_v <= 0.0:
            warnings.append(
                f"VDS <= 0 V - no drain-source headroom. The triple above is "
                f"the saturation-model solution only; it is not a physical "
                f"Q-point."
            )
        else:
            warnings.append(
                f"VDS = {vds_v:.3f} V < VGS - VP = "
                f"{region.vgs_minus_vp_v:.3f} V - the device is in the ohmic "
                f"region; the saturation-model triple above is not a "
                f"physical Q-point."
            )

    out_path = Path(args.out)
    try:
        fig, saved = plot_curve(
            idss_ma=args.idss,
            vp_v=args.vp,
            vgs_lo=vgs_lo,
            vgs_hi=vgs_hi,
            rs_kohm=args.rs,
            out_path=out_path,
            show=not args.no_show,
            q_point=(sol.id_ma, sol.vgs_v),
            warnings=tuple(warnings),
        )
    except OSError as exc:
        print(f"error: cannot write plot to {out_path}: {exc}", file=sys.stderr)
        return 1

    for line in _format_result(args, sol, vds_v, region, warnings, saved):
        print(line)

    if not args.no_show:
        _show_and_close(fig)
    else:
        _close_figure(fig)

    return 2 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
