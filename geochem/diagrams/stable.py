"""
Stable isotopes: waters (δ18O, δD), carbonates (δ18O, δ13C), sulfur (δ34S), mercury (δ202Hg, Δ199Hg).
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from ..stable import carbonate_places, from_vsmow, mercury_places, sulfur_values, water_places
from ..style import mark_reference, no_minor_ticks
from .free import by_group

_GRAY = "0.35"
# Craig (1961)
CRAIG = (8, 10)
# ‰ VSMOW, John et al. (2010, USGS SIR 2010-5070-B) after Taylor (1974, 1992): (δ18O, δD)
MAGMATIC = ((5, 9), (-80, -20))
# ‰: δ18O VSMOW and δ13C VPDB of Taylor et al. (1967)
CARBONATITES = ((6, 10), (-8, -4))
# ‰ VCDT: fresh MORB (Sakai et al. 1984), sulfate of the present ocean (Rees et al. 1978)
MORB, SEAWATER = (-2, 2), 21
# Δ199Hg / Δ201Hg given by light: reduction of Hg(II), degradation of methylmercury (Bergquist & Blum 2007)
BY_LIGHT = {"Hg(II) photoreduction": 1.00, "MeHg photodegradation": 1.36}


def _view(values, *more, room=0.08):
    """The limits that show the values, and the other points asked for."""
    every = [np.nanmin(values), np.nanmax(values), *more]
    low, high = min(every), max(every)
    margin = room * (high - low) or max(0.1 * abs(high), 1)
    return low - margin, high + margin


def _box(ax, across, up, name):
    ax.add_patch(Rectangle((across[0], up[0]), across[1] - across[0], up[1] - up[0], fill=False, ec=_GRAY, lw=1, ls="--", zorder=1))
    ax.annotate(name, (sum(across) / 2, up[1]), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8, color=_GRAY)


def _finish(ax, x, y):
    ax.set_xlim(*x, auto=True)
    ax.set_ylim(*y, auto=True)


def stable_water(df: pd.DataFrame, group_col: str = None, local_line: bool = False, figsize=(8, 6)) -> plt.Figure:
    """
    δD against δ18O of waters, with the global meteoric water line of Craig (1961). The box of magmatic
    waters is drawn when a sample is above 0 ‰ of δ18O.

    local_line : fits the line of the samples, from three of them
    """
    df = df.reset_index(drop=True)
    x, y = water_places(df)
    fig, ax = plt.subplots(figsize=figsize)
    both = x.notna() & y.notna()
    deep = x[both].max() > 0
    seen_x = _view(x[both], *([-15, *MAGMATIC[0]] if deep else []))
    seen_y = _view(y[both], *([0, -110, *MAGMATIC[1]] if deep else []))
    ends = np.array(seen_x)
    ax.plot(ends, CRAIG[0] * ends + CRAIG[1], color="0.15", lw=1.2)
    ax.annotate("Meteoric water line\nδD = 8 δ$^{18}$O + 10", (0.98, 0.02), xycoords="axes fraction", ha="right", va="bottom", fontsize=8, color=_GRAY)
    if deep:
        _box(ax, *MAGMATIC, "Magmatic water")
    if seen_x[0] <= 0 <= seen_x[1] and seen_y[0] <= 0 <= seen_y[1]:
        ax.plot([0], [0], marker="+", ms=11, mew=1.4, color="0.15", ls="none")
        ax.annotate("Seawater", (0, 0), xytext=(7, -3), textcoords="offset points", va="top", fontsize=8, color=_GRAY)
    if local_line and both.sum() >= 3 and np.ptp(x[both]):
        slope, start = np.polyfit(x[both], y[both], 1)
        ends = np.array([x[both].min(), x[both].max()])
        ax.plot(ends, slope * ends + start, color="0.15", lw=1, ls="--")
        ax.annotate(f"Samples: δD = {slope:.2f} δ$^{{18}}$O {'+' if start >= 0 else '−'} {abs(start):.1f}  (n = {both.sum()})", (0.98, 0.11),
                    xycoords="axes fraction", ha="right", va="bottom", fontsize=8, color=_GRAY)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel("δ$^{18}$O (‰, VSMOW)")
    ax.set_ylabel("δD (‰, VSMOW)")
    ax.set_title("Oxygen and hydrogen isotopes of waters")
    fig.tight_layout()
    return fig


def carbon_oxygen(df: pd.DataFrame, group_col: str = None, scale: str = "VPDB", given: str = None, figsize=(8, 6)) -> plt.Figure:
    """
    δ13C against δ18O of carbonates. The box of primary carbonatites is drawn when a sample is near it.

    scale : scale of the δ18O axis, "VPDB" or "VSMOW"
    given : scale of the table, None to read it in the header (else guessed from the values)
    """
    if scale not in ("VPDB", "VSMOW") or given not in (None, "VPDB", "VSMOW"):
        raise ValueError("scale is 'VPDB' or 'VSMOW'")
    df = df.reset_index(drop=True)
    x, y = carbonate_places(df, given, scale)
    both = x.notna() & y.notna()
    box = CARBONATITES[0] if scale == "VSMOW" else tuple(map(from_vsmow, CARBONATITES[0]))
    near = x[both].min() < box[1] + 5
    fig, ax = plt.subplots(figsize=figsize)
    seen_x = _view(x[both], *(box if near else []))
    seen_y = _view(y[both], *(CARBONATITES[1] if near else []))
    if near:
        _box(ax, box, CARBONATITES[1], "Primary carbonatites")
    for draw, (low, high) in ((ax.axvline, seen_x), (ax.axhline, seen_y)):
        if low < 0 < high:
            draw(0, color="0.6", lw=0.7)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel(f"δ$^{{18}}$O (‰, {scale})")
    ax.set_ylabel("δ$^{13}$C (‰, VPDB)")
    ax.set_title("Carbon and oxygen isotopes of carbonates")
    fig.tight_layout()
    return fig


def _side_by_side(values: pd.Series) -> pd.Series:
    """Heights within ±0.32 that keep close values apart."""
    some = values.dropna().sort_values()
    step = max(np.ptp(some) / 60, 0.05) if len(some) else 1
    rank = some.groupby(np.floor((some - some.min()) / step)).cumcount() if len(some) else some
    most = max(rank.max() if len(rank) else 0, 5)
    return (((rank + 1) // 2) * np.where(rank % 2, 1, -1) * 0.64 / most).reindex(values.index)


@no_minor_ticks
def sulfur(df: pd.DataFrame, group_col: str = None, sources: bool = True, figsize=None) -> plt.Figure:
    """
    δ34S of each group on its own row, with its median.

    sources : draws the sulfur of fresh MORB and the sulfate of the present ocean
    """
    df = df.reset_index(drop=True)
    values = sulfur_values(df)
    grouped = bool(group_col) and group_col in df.columns
    rows = {name: values[r.index] for name, r in df.groupby(group_col)} if grouped else {"": values}
    if grouped and all(v.isna().all() for v in rows.values()):
        raise ValueError("No analysis has all these values")
    fig, ax = plt.subplots(figsize=figsize or (8, min(max(3.5, 1.6 + 0.5 * len(rows)), 12)))
    height = pd.Series(np.nan, index=df.index)
    for i, (name, own) in enumerate(rows.items()):
        row = len(rows) - 1 - i
        height[own.index] = row + _side_by_side(own)
        if own.notna().any():
            ax.plot([own.median()] * 2, [row - 0.4, row + 0.4], color="0.15", lw=1.5, zorder=6)
    top = len(rows) - (0 if sources else 0.4)
    if sources:
        ax.axvspan(*MORB, color="0.88", lw=0, zorder=0)
        ax.axvline(SEAWATER, color=_GRAY, lw=1, ls="--", zorder=0)
        for x, text in ((0, "MORB"), (SEAWATER, "Present seawater sulfate")):
            ax.annotate(text, (x, 1), xycoords=ax.get_xaxis_transform(), xytext=(0 if x == 0 else -4, -3), textcoords="offset points", ha="center" if x == 0 else "right", va="top", fontsize=8, color=_GRAY)
    mark_reference(ax)
    by_group(ax, df, values, height, group_col, legend=False)
    ax.set_xlim(*_view(values, *([0, SEAWATER] if sources else [])), auto=True)
    ax.set_ylim(-0.6, top, auto=True)
    ax.set_yticks(range(len(rows)), [str(n) for n in reversed(rows)])
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("δ$^{34}$S (‰, VCDT)")
    ax.set_title("Sulfur isotopes" + (" by group" if grouped else ""))
    fig._groups_on_axis = True                       # no legend
    fig.tight_layout()
    return fig


def mercury(df: pd.DataFrame, group_col: str = None, figsize=None) -> plt.Figure:
    """
    Δ199Hg against δ202Hg: mass-independent and mass-dependent fractionation. With Δ201Hg, a second
    panel compares the two odd isotopes with the slopes that light gives.
    """
    df = df.reset_index(drop=True)
    heavy, first, second = mercury_places(df)
    fig, axes = plt.subplots(1, 1 if second is None else 2, figsize=figsize or ((7, 6) if second is None else (11, 5)), squeeze=False)
    ax = axes[0][0]
    ax.axhline(0, color="0.6", lw=0.8)
    ax.axvline(0, color="0.6", lw=0.8)
    mark_reference(ax)
    by_group(ax, df, heavy, first, group_col)
    both = heavy.notna() & first.notna()
    _finish(ax, _view(heavy[both]), _view(first[both], 0))
    ax.set_xlabel("δ$^{202}$Hg (‰)")
    ax.set_ylabel("Δ$^{199}$Hg (‰)")
    if second is not None:
        ax = axes[0][1]
        both = second.notna() & first.notna()
        seen_x, seen_y = _view(second[both], 0), _view(first[both], 0)
        for (name, slope), style in zip(BY_LIGHT.items(), ("-", "--")):
            ax.plot(seen_x, [slope * v for v in seen_x], color="0.3", lw=1, ls=style, label=f"{name}, slope {slope:.2f}")
        mark_reference(ax)
        by_group(ax, df, second, first, group_col, legend=False)
        ax.legend(frameon=False)
        _finish(ax, seen_x, seen_y)
        ax.set_xlabel("Δ$^{201}$Hg (‰)")
        ax.set_ylabel("Δ$^{199}$Hg (‰)")
    if second is None:
        ax.set_title("Mercury isotopes")
    else:
        fig.suptitle("Mercury isotopes")
    fig.tight_layout()
    return fig
