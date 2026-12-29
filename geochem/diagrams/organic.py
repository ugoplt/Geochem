"""
Organic matter of sediments and source rocks: petroleum potential, type of kerogen, maturity (Peters & Cassa 1994),
source of the organic matter (Meyers 1994, Lamb et al. 2006), carbon and sulfur (Berner & Raiswell 1983).
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from ..organic import needed, organic
from ..style import mark_reference, no_minor_ticks
from .free import by_group
from .stable import _finish, _side_by_side, _view

_GRAY, _LINE = "0.35", "0.55"
_CLEAR = {"fc": "white", "ec": "none", "pad": 0.8, "alpha": 0.8}
POTENTIAL = ("Poor", "Fair", "Good", "Very good", "Excellent")
CARBON, YIELD = (0.5, 1, 2, 4), (2.5, 5, 10, 20)                       # wt% of TOC, S2 in mg/g of rock
# mg of hydrocarbons per g of TOC, from the lowest
KEROGEN = {"Type IV": 0, "Type III": 50, "Type II/III": 200, "Type II": 300, "Type I": 600}
MATURITY = {"Immature": -np.inf, "Early": 435, "Peak and late": 445, "Postmature": 470}       # Tmax, °C
ALGAE, LAND = 10, 20                                                    # C/N, in atoms
PHOTOSYNTHESIS = {"C$_3$ land plants": (-32, -21), "C$_4$ land plants": (-17, -9)}            # ‰
NORMAL_MARINE = 2.8                                                      # C/S by weight, ± 0.8

_plain = FuncFormatter(lambda v, _: f"{v:g}")


def _note(ax, text, xy, coords, offset=(0, 0), **kw):
    ax.annotate(text, xy, xycoords=coords, xytext=offset, textcoords="offset points", **{"fontsize": 8, "color": _GRAY, "annotation_clip": True, **kw})


def _middles(limits, view, log=False):
    """Where to write between limits, in what is seen: None for a space too narrow for a word."""
    edges = [view[0], *(min(max(v, view[0]), view[1]) for v in limits), view[1]]
    scale = np.log10 if log else np.asarray
    whole = scale(view[1]) - scale(view[0])
    for low, high in zip(edges, edges[1:]):
        room = (scale(high) - scale(low)) / whole
        yield (float(np.sqrt(low * high)) if log else (low + high) / 2) if room > 0.03 else None


def source_rock(df: pd.DataFrame, group_col: str = None, figsize=(8, 6.5)) -> plt.Figure:
    """S2 against total organic carbon, with the classes of petroleum potential of Peters & Cassa (1994) and lines of equal hydrogen index."""
    df = df.reset_index(drop=True)
    x, y = (v.where(v > 0) for _, v in needed(df, "TOC", "S2").items())
    both = x.notna() & y.notna()
    if not both.any():
        raise ValueError("Values above zero are required")
    seen_x = min(0.1, x[both].min() / 1.5), max(10, x[both].max() * 1.5)
    seen_y = min(0.1, y[both].min() / 1.5), max(100, y[both].max() * 1.5)
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xscale("log")
    ax.set_yscale("log")
    for limit in CARBON:
        ax.axvline(limit, color=_LINE, lw=0.7, zorder=1)
    for limit in YIELD:
        ax.axhline(limit, color=_LINE, lw=0.7, zorder=1)
    for name, at in zip(POTENTIAL, _middles(CARBON, seen_x, log=True)):
        if at:
            _note(ax, name, (at, 0), ax.get_xaxis_transform(), (0, 4), ha="center", va="bottom", bbox=_CLEAR)
    for name, at in zip(POTENTIAL, _middles(YIELD, seen_y, log=True)):
        if at:
            _note(ax, name, (0, at), ax.get_yaxis_transform(), (4, 0), ha="left", va="center", bbox=_CLEAR)
    for index in (50, 200, 300, 600):
        carbon = np.array([max(seen_x[0], 100 * seen_y[0] / index), min(seen_x[1], 100 * seen_y[1] / index)])
        ax.plot(carbon, index * carbon / 100, color=_LINE, lw=0.8, ls="--", zorder=1)
        inside = 100 * seen_y[1] / index < seen_x[1]
        _note(ax, f"HI = {index}", (carbon[1], index * carbon[1] / 100), "data", (-3, -4) if inside else (-4, -2), ha="right", va="top", fontsize=7, bbox=_CLEAR)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    ax.set_xlim(*seen_x)
    ax.set_ylim(*seen_y)
    ax.xaxis.set_major_formatter(_plain)
    ax.yaxis.set_major_formatter(_plain)
    ax.set_xlabel("Total organic carbon (wt%)")
    ax.set_ylabel("S2 (mg HC/g rock)")
    ax.set_title("Petroleum potential")
    fig.tight_layout()
    return fig


def _by_kerogen(ax, seen_y):
    limits = list(KEROGEN.values())[1:]
    for limit in limits:
        if limit < seen_y[1]:
            ax.axhline(limit, color=_LINE, lw=0.7, zorder=1)
    for name, at in zip(KEROGEN, _middles(limits, seen_y)):
        if at is not None:
            _note(ax, name, (1, at), ax.get_yaxis_transform(), (-4, 0), ha="right", va="center")


def hydrogen_tmax(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """Hydrogen index against Tmax: type of kerogen and thermal maturity."""
    df = df.reset_index(drop=True)
    heat, index = (v for _, v in needed(df, "Tmax", "HI").items())
    both = heat.notna() & index.notna()
    seen_x = _view(heat[both], 420, 475, room=0.05)
    seen_y = 0, max(700, 1.1 * index[both].max())
    fig, ax = plt.subplots(figsize=figsize)
    limits = list(MATURITY.values())[1:]
    for limit in limits:
        ax.axvline(limit, color=_LINE, lw=0.7, ls="--", zorder=1)
    for name, at in zip(MATURITY, _middles(limits, seen_x)):
        if at is not None:
            _note(ax, name, (at, 1), ax.get_xaxis_transform(), (0, -4), ha="center", va="top")
    _by_kerogen(ax, seen_y)
    mark_reference(ax)
    by_group(ax, df, heat, index, group_col)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel("T$_{max}$ (°C)")
    ax.set_ylabel("Hydrogen index (mg HC/g TOC)")
    ax.set_title("Type and maturity of organic matter")
    fig.tight_layout()
    return fig


def hydrogen_oxygen(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """Hydrogen index against oxygen index (modified van Krevelen diagram), with the limits of the types of kerogen."""
    df = df.reset_index(drop=True)
    oxygen, index = (v for _, v in needed(df, "OI", "HI").items())
    both = oxygen.notna() & index.notna()
    seen_x, seen_y = (0, max(150, 1.1 * oxygen[both].max())), (0, max(700, 1.1 * index[both].max()))
    fig, ax = plt.subplots(figsize=figsize)
    _by_kerogen(ax, seen_y)
    mark_reference(ax)
    by_group(ax, df, oxygen, index, group_col)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel("Oxygen index (mg CO$_2$/g TOC)")
    ax.set_ylabel("Hydrogen index (mg HC/g TOC)")
    ax.set_title("Type of organic matter")
    fig.tight_layout()
    return fig


@no_minor_ticks
def carbon_nitrogen(df: pd.DataFrame, group_col: str = None, figsize=None) -> plt.Figure:
    """
    δ13C of organic matter against its C/N, in atoms: algae below 10, vascular land plants above 20 (Meyers 1994),
    and the δ13C of C3 and C4 plants (Lamb et al. 2006). Without δ13C, the C/N of each group on its own row.
    """
    df = df.reset_index(drop=True)
    alone = "d13C" not in organic(df)
    grouped = bool(group_col) and group_col in df.columns
    if alone:
        x = needed(df, "C/N")["C/N"]
        names = list(pd.unique(df[group_col][x.notna()].dropna())) if grouped else [""]
        if not names:
            raise ValueError("No analysis has all these values")
        names = sorted(names, key=str)
        y = pd.Series(np.nan, index=df.index)
        for row, name in enumerate(names):
            own = x[df[group_col] == name] if grouped else x
            y[own.index] = row + _side_by_side(own)
        seen_y = -0.7, len(names) - 0.1
        fig, ax = plt.subplots(figsize=figsize or (8, min(max(3.5, 1.6 + 0.5 * len(names)), 12)))
    else:
        x, y = (v for _, v in needed(df, "C/N", "d13C").items())
        both = x.notna() & y.notna()
        seen_y = _view(y[both], -33, -20)
        fig, ax = plt.subplots(figsize=figsize or (8, 6))
    seen_x = 0, max(30, 1.08 * x[y.notna()].max())
    for limit in (ALGAE, LAND):
        ax.axvline(limit, color=_LINE, lw=0.8, ls="--", zorder=1)
    for name, at in zip(("Algae", "Mixed", "Vascular land plants"), _middles((ALGAE, LAND), seen_x)):
        _note(ax, name, (at, 1), ax.get_xaxis_transform(), (0, -4), ha="center", va="top")
    if not alone:
        for name, (low, high) in PHOTOSYNTHESIS.items():
            if low < seen_y[1] and high > seen_y[0]:
                ax.axhspan(low, high, color="0.94", lw=0, zorder=0)
                _note(ax, name, (1, max(low, seen_y[0])), ax.get_yaxis_transform(), (-4, 4), ha="right", va="bottom")
    mark_reference(ax)
    by_group(ax, df, x, y, group_col, legend=not alone)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel("C/N (atomic)")
    if alone:
        ax.set_yticks(range(len(names)), [str(n) for n in names])
        ax.tick_params(axis="y", length=0)
        fig._groups_on_axis = True                       # no legend
    else:
        ax.set_ylabel("δ$^{13}$C$_{org}$ (‰, VPDB)")
    ax.set_title("Source of organic matter")
    fig.tight_layout()
    return fig


def carbon_sulfur(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """Total sulfur against total organic carbon, with the ratio of sediments under normal, oxygenated seawater (C/S = 2.8 ± 0.8)."""
    df = df.reset_index(drop=True)
    x, y = (v for _, v in needed(df, "TOC", "TS").items())
    both = x.notna() & y.notna()
    seen_x, seen_y = (0, 1.1 * max(x[both].max(), 1)), (0, 1.15 * max(y[both].max(), 0.4))
    fig, ax = plt.subplots(figsize=figsize)
    ends = np.array([0, seen_x[1]])
    ax.fill_between(ends, ends / (NORMAL_MARINE + 0.8), ends / (NORMAL_MARINE - 0.8), color="0.93", lw=0, zorder=0)
    ax.plot(ends, ends / NORMAL_MARINE, color="0.3", lw=1, zorder=1)
    at = min(seen_x[1], NORMAL_MARINE * seen_y[1])
    _note(ax, "Normal marine\nC/S = 2.8", (at, at / NORMAL_MARINE), "data", (-30, -6), ha="right", va="top")
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    _finish(ax, seen_x, seen_y)
    ax.set_xlabel("Total organic carbon (wt%)")
    ax.set_ylabel("Total sulfur (wt%)")
    ax.set_title("Carbon and sulfur")
    fig.tight_layout()
    return fig
