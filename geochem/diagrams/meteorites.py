"""Meteorites: three oxygen isotopes, 26Al-26Mg isochron, hydrogen and water of the matrices."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection

from .. import meteorites
from ..style import mark_reference
from .free import by_group as draw_groups
from .stable import _finish, _view

_GRAY = "0.35"
# (slope, intercept): terrestrial fractionation; carbonaceous chondrite anhydrous minerals (Clayton et al. 1973); primitive chondrule
# minerals (Ushikubo et al. 2012); Young & Russell (1998)
LINES = {"TF": (0.52, 0, "-"), "CCAM": (0.941, -4.00, "--"), "PCM": (0.987, -2.70, "-."), "Y&R": (1.00, -1.044, ":")}
# Mean Δ17O (‰) of the equilibrated ordinary chondrites (Clayton et al. 1991)
ORDINARY = {"H": 0.73, "L": 1.07, "LL": 1.26}
_MAX_RESULTS = 10


def _bars(ax, x, y, sx, sy):
    """Errors at 2σ, under the points."""
    ends = []
    if sx is not None:
        ends += [((a - 2 * s, b), (a + 2 * s, b)) for a, b, s in zip(x, y, sx) if np.isfinite(a + b + s)]
    ends += [((a, b - 2 * s), (a, b + 2 * s)) for a, b, s in zip(x, y, sy) if np.isfinite(a + b + s)]
    if ends:
        ax.add_collection(LineCollection(ends, colors="0.65", linewidths=0.8, zorder=2), autolim=False)


def oxygen_three(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 7)) -> plt.Figure:
    """δ17O against δ18O, with the terrestrial line and the lines of the anhydrous minerals of chondrites."""
    df = df.reset_index(drop=True)
    data = meteorites.oxygen(df)
    fig, ax = plt.subplots(figsize=figsize)
    both = data[["x", "y"]].notna().all(axis=1)
    seen_x, seen_y = (_view(np.concatenate([data[v][both] - 2 * data[s][both].fillna(0), data[v][both] + 2 * data[s][both].fillna(0)]), room=0.05) for v, s in (("x", "sx"), ("y", "sy")))
    ends = np.array(seen_x)
    for name, (slope, start, dashes) in LINES.items():
        first = name == "TF"
        ax.plot(ends, slope * ends + start, color="0.15" if first else "0.45", lw=1.2 if first else 1, ls=dashes, zorder=1, label=name)
    _bars(ax, data["x"], data["y"], data["sx"], data["sy"])
    mark_reference(ax)
    draw_groups(ax, df, data["x"], data["y"], group_col, legend=False)
    ax.legend(frameon=False)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel("δ$^{18}$O (‰, VSMOW)")
    ax.set_ylabel("δ$^{17}$O (‰, VSMOW)")
    ax.set_title("Oxygen three isotopes")
    fig.tight_layout()
    return fig


def oxygen_excess(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """Δ17O against Mg#, with the terrestrial line and the means of the ordinary chondrites when the points come near them."""
    df = df.reset_index(drop=True)
    data = meteorites.excess_places(df)
    both = data[["x", "y"]].notna().all(axis=1)
    fig, ax = plt.subplots(figsize=figsize)
    spread = 2 * data["sy"][both].fillna(0)
    seen_x, seen_y = _view(data["x"][both]), _view(np.concatenate([data["y"][both] - spread, data["y"][both] + spread]), 0)
    near = data["y"][both].max() > -1.5
    if near:
        seen_y = seen_y[0], max(seen_y[1], 1.45)
    ax.axhline(0, color="0.15", lw=1, zorder=1)
    ax.annotate("TF", (0.99, 0), xycoords=ax.get_yaxis_transform(), xytext=(0, 2), textcoords="offset points", ha="right", va="bottom", fontsize=8, color=_GRAY)
    if near:
        for name, height in ORDINARY.items():
            ax.axhline(height, color="0.55", lw=0.9, ls=(0, (4, 3)), zorder=1)
            ax.annotate(name, (1.008, height), xycoords=ax.get_yaxis_transform(), ha="left", va="bottom" if name == "LL" else "center" if name == "L" else "top", fontsize=8, color=_GRAY, annotation_clip=False)
    _bars(ax, data["x"], data["y"], None, data["sy"])
    mark_reference(ax)
    draw_groups(ax, df, data["x"], data["y"], group_col)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel("Mg# (mol %)")
    ax.set_ylabel("Δ$^{17}$O (‰)")
    ax.set_title("Δ$^{17}$O and Mg# of chondrules")
    fig.tight_layout()
    return fig


def _power(value, error) -> str:
    """'(6.3 ± 1.2) × 10$^{-6}$'."""
    ten = int(np.floor(np.log10(abs(value)))) if value else -6
    a, b = value / 10 ** ten, error / 10 ** ten
    digits = min(max(1 - int(np.floor(np.log10(b))), 1), 3) if b > 0 else 2
    return f"({a:.{digits}f} ± {b:.{digits}f}) × 10$^{{{ten}}}$".replace("(-", "(−")


def _time(found) -> str:
    """'2.15 +0.22/−0.18 Ma after CAI', the older end when the ratio is not above zero."""
    top = found.ratio + found.ratio_error
    if found.ratio <= found.ratio_error:
        return f"> {meteorites.after_cai(top):.1f} Ma after CAI" if top > 0 else "no $^{26}$Al"
    middle = meteorites.after_cai(found.ratio)
    late, early = meteorites.after_cai(found.ratio - found.ratio_error) - middle, middle - meteorites.after_cai(top)
    return f"{middle:.2f} +{late:.2f}/−{early:.2f} Ma after CAI"


def al_mg_isochron(df: pd.DataFrame, group_col: str = None, by_group: bool = False, x_error: float = 2.0, y_error: float = 0.5, figsize=(8, 6)) -> plt.Figure:
    """
    δ26Mg* against 27Al/24Mg: the slope gives the initial 26Al/27Al, and the time after the first solids.

    by_group : one line per group of group_col, instead of one for all the analyses
    x_error (%), y_error (‰) : errors at 2σ, for the analyses whose table gives none
    """
    df = df.reset_index(drop=True)
    data = meteorites.al_mg(df, x_error, y_error)
    grouped = bool(group_col) and group_col in df.columns
    if grouped:                      # an analysis without a group is not drawn: it must not count either
        data.loc[df[group_col].isna(), ["x", "y"]] = np.nan
    groups = {name: i for i, (name, _) in enumerate(df.groupby(group_col))} if grouped else {}
    sets = [(name, data[df[group_col] == name]) for name in groups] if grouped and by_group else [(None, data)]
    fits = [(name, points, found) for name, points in sets if (found := meteorites.fit_al_mg(points))]
    if not fits:
        raise ValueError("At least 3 analyses with different 27Al/24Mg required" + (" in a group" if grouped and by_group else ""))
    fig, ax = plt.subplots(figsize=figsize)
    x, y = data["x"], data["y"]
    far = 1.06 * x.max()
    low, high = min(y.min(), *(f.start for *_, f in fits)), max(y.max(), *(f.start + f.line.slope * p["x"].max() for _, p, f in fits))
    tall = high - low or 1
    said = []
    for name, points, found in fits:
        text = f"($^{{26}}$Al/$^{{27}}$Al)$_0$ = {_power(found.ratio, found.ratio_error)}, {_time(found)}, MSWD = {found.mswd:.2g}, n = {found.n}"
        said.append(text if name is None else f"{name}: {text}")
        if name is None:
            said.append(f"δ$^{{26}}$Mg*$_0$ = {found.start:.2f} ± {found.start_error:.2f} ‰".replace("= -", "= −"))
    if len(said) > _MAX_RESULTS:
        said = [*said[:_MAX_RESULTS], f"and {len(said) - _MAX_RESULTS} more"]
    top = low + 1.04 * tall / (1 - 0.045 * len(said) - 0.02)
    first = meteorites.CANONICAL / meteorites.MG26_MG24 * 1000                  # the first solids
    ax.plot([0, far], [0, first * far], color="0.55", lw=0.9, ls=(0, (4, 3)), zorder=1)
    level = low + 0.8 * tall
    ax.annotate("CAI, 5.25 × 10$^{-5}$", (level / first, level) if level / first < 0.8 * far else (0.75 * far, first * 0.75 * far), xytext=(6, -3), textcoords="offset points", va="top", fontsize=8, color=_GRAY)
    _bars(ax, x, y, data["sx"], data["sy"])
    mark_reference(ax)
    for name, points, found in fits:
        across = np.array([0, points["x"].max()])
        line, = ax.plot(across, found.line.intercept + found.line.slope * across, lw=1.2, zorder=3, color="black" if name is None else f"C{groups[name]}")
        line.set_gid("reference" if name is None else f"group:{name}")
    draw_groups(ax, df, x, y, group_col)
    ax.text(0.015, 0.985, "\n".join(said), transform=ax.transAxes, va="top", fontsize=8.5, zorder=6, bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1.5})
    ax.set_xlim(0, far)
    ax.set_ylim(low - 0.12 * tall, top)
    ax.set_xlabel("$^{27}$Al/$^{24}$Mg")
    ax.set_ylabel("δ$^{26}$Mg* (‰)")
    ax.set_title("$^{26}$Al-$^{26}$Mg isochron" + ("s" if len(fits) > 1 else ""))
    fig.tight_layout()
    return fig


def water_hydrogen(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """δD against water content of matrices, glasses and minerals: mixing of reservoirs, loss of water, terrestrial water."""
    df = df.reset_index(drop=True)
    data, unit = meteorites.hydrogen_places(df)
    both = data[["x", "y"]].notna().all(axis=1)
    fig, ax = plt.subplots(figsize=figsize)
    low, high = _view(data["x"][both])
    ax.axhline(0, color="0.55", lw=0.9, ls=(0, (4, 3)), zorder=1)
    ax.annotate("VSMOW", (0.99, 0), xycoords=ax.get_yaxis_transform(), xytext=(0, 2), textcoords="offset points", ha="right", va="bottom", fontsize=8, color=_GRAY)
    _bars(ax, data["x"], data["y"], data["sx"], data["sy"])
    mark_reference(ax)
    draw_groups(ax, df, data["x"], data["y"], group_col)
    spread = 2 * data["sy"][both].fillna(0)
    _finish(ax, (max(low, 0), high), _view(np.concatenate([data["y"][both] - spread, data["y"][both] + spread]), 0))
    ax.set_xlabel(f"H$_2$O ({unit})")
    ax.set_ylabel("δD (‰, VSMOW)")
    ax.set_title("Hydrogen isotopes and water")
    fig.tight_layout()
    return fig
