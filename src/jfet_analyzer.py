"""Command-line interface for the N-channel JFET analyzer.

Units are fixed for the whole program: current in mA, voltage in V,
resistance in kOhm. This file owns parsing, validation, plotting, and
printing; the model math lives in jfet_model.py.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jfet_model import shockley_id, transfer_curve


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
            "N-channel JFET transfer characteristic. "
            "Units: IDSS in mA, VP in V (must be negative)."
        ),
    )
    parser.add_argument(
        "--idss",
        type=float,
        default=8.0,
        metavar="mA",
        help="saturation drain current (default: 8 mA)",
    )
    parser.add_argument(
        "--vp",
        type=float,
        default=-4.0,
        metavar="V",
        help="pinch-off voltage, negative (default: -4 V)",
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
    idss_ma: float,
    vp_v: float,
    vgs_lo: float,
    vgs_hi: float,
    out_path: Path,
    show: bool,
    warning: str | None = None,
) -> Path:
    """Draw and save the transfer curve; return the saved path."""
    import matplotlib

    if not show:
        matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    vgs_values, id_values = transfer_curve(idss_ma, vp_v)

    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    ax.plot(vgs_values, id_values, color="#07766e", linewidth=2,
            label="Shockley model")
    ax.set_xlim(vgs_lo, vgs_hi)
    ax.set_ylim(0.0, idss_ma * 1.05)
    ax.set_xlabel("VGS (V)")
    ax.set_ylabel("ID (mA)")
    ax.set_title(
        "N-channel JFET transfer characteristic "
        f"(IDSS = {idss_ma:.3f} mA, VP = {vp_v:.3f} V)"
    )
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right")

    if warning:
        fig.text(0.5, 0.015, f"WARNING: {warning}", ha="center",
                 color="#c0392b", fontsize=9, wrap=True)
        fig.subplots_adjust(bottom=0.20)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, bbox_inches="tight")
    if show:
        plt.show()
    plt.close(fig)
    return out_path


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

    vgs_lo, vgs_hi, warning = _resolve_window(args)
    out_path = Path(args.out)
    try:
        saved = plot_curve(
            args.idss,
            args.vp,
            vgs_lo,
            vgs_hi,
            out_path,
            show=not args.no_show,
            warning=warning,
        )
    except OSError as exc:
        print(f"error: cannot write plot to {out_path}: {exc}", file=sys.stderr)
        return 1

    print(_transfer_line(args.idss, args.vp))
    if warning:
        print(f"WARNING  : {warning}")
    print(f"Plot     : {saved.as_posix()}")
    return 2 if warning else 0


if __name__ == "__main__":
    sys.exit(main())
