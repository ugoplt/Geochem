"""Curves of grain sizes, and how well the grains are sorted."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..grain_size import SORTING, distribution, grain_statistics
from ..style import log_scale, mark_reference
from .free import by_group

_LIMITS = (3.9, 62.5, 2000)                          # clay, silt, sand, gravel: 8, 4 and -1 φ
_CLASSES = ("Clay", "Silt", "Sand", "Gravel")
_CROWDED = 100
_PAD = 18                                            # above the names of the classes
_LINES = ("-", "--", ":", "-.")                      # past eight groups the colors come back


def _named(ax, limits, names, low, high):
    """The names of the classes on the top of the axes, between their limits (positions along x)."""
    for limit in limits:
        ax.axvline(limit, color="0.75", lw=0.8, zorder=0, gid="reference")
    ax._title_pad = _PAD
    ends = [low, *limits, high]
    log = ax.get_xscale() == "log"
    for name, a, b in zip(names, ends, ends[1:]):
        a, b = max(a, low), min(b, high)
        if a < b:
            ax.text(np.sqrt(a * b) if log else (a + b) / 2, 1.01, name, transform=ax.get_xaxis_transform(), ha="center", va="bottom",
                    fontsize=8, color="0.35")


def _curves(df, sizes, rows, group_col, figsize, ylabel, title):
    fig, ax = plt.subplots(figsize=figsize)
    log_scale(ax, "x")
    rows = pd.DataFrame(rows, index=df.index)
    drawn = rows.notna().any(axis=1)
    style = {"lw": 0.8, "alpha": 0.12 if drawn.sum() > _CROWDED else 0.5}
    groups = df.groupby(group_col).groups.items() if group_col and group_col in df.columns else [("All samples", df.index)]
    for i, (name, index) in enumerate(groups):
        if not drawn[index].any():
            continue
        own, color = rows.loc[index], f"C{i}" if group_col in df.columns else "#0072B2"
        ax.plot(np.tile([*sizes, np.nan], len(own)), np.column_stack([own, np.full(len(own), np.nan)]).ravel(), color=color, gid=f"group:{name}", **style)
        ax.plot(sizes, own.median(), _LINES[i // 8 % len(_LINES)], lw=1.8, color=color, label=str(name), zorder=4)
    some = np.nanmax(rows.to_numpy(float), axis=0) > 1e-3 * np.nanmax(rows.to_numpy(float))
    seen = sizes[some]
    low, high = seen.min() / 1.3, seen.max() * 1.3
    ax.set_xlim(low, high)
    ax.set_ylim(0, None)
    _named(ax, _LIMITS, _CLASSES, low, high)
    ax.legend(frameon=False)
    ax.set_xlabel("Grain size (µm)")
    ax.set_ylabel(ylabel)
    ax.set_title(title, pad=_PAD)
    fig.tight_layout()
    return fig


def grain_curves(df: pd.DataFrame, group_col: str = None, figsize=(9, 5)) -> plt.Figure:
    """Share of each size, in % per φ so that wide and narrow classes compare. The thick curve is the median of the group."""
    found = distribution(df)
    closed = (found.low > 0) & np.isfinite(found.high)
    low, high = found.low[closed], found.high[closed]
    return _curves(df, np.sqrt(low * high), found.share.to_numpy(float)[:, closed] / np.log2(high / low), group_col, figsize,
                   "Frequency (% per φ)", "Grain size distribution")


def grain_cumulative(df: pd.DataFrame, group_col: str = None, figsize=(9, 5)) -> plt.Figure:
    """Cumulative curves: the % finer than each size. The thick curve is the median of the group."""
    sizes, passing = distribution(df).finer()
    fig = _curves(df, sizes, passing, group_col, figsize, "Finer than (%)", "Cumulative grain size")
    fig.axes[0].set_ylim(0, 100)
    return fig


def grain_sorting(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """Mean size and sorting of Folk & Ward (1957), in φ."""
    found = grain_statistics(df)
    x, y = found["Mean size (φ)"], found["Sorting (φ)"]
    if not (x.notna() & y.notna()).any():
        raise ValueError("Grain sizes from the 5th to the 95th percentile are required")
    fig, ax = plt.subplots(figsize=figsize)
    left, right = min(-1.5, x.min() - 0.5), max(8.5, x.max() + 0.5)
    top = max(2.5, y.max() * 1.1)
    ax.set_xlim(left, right)
    ax.set_ylim(0, top)
    low = 0
    for high, name in SORTING:
        if low >= top:
            break
        ax.axhline(high, color="0.8", lw=0.8, zorder=0) if high < top else None
        ax.text(right - 0.1, (low + min(high, top)) / 2, name, ha="right", va="center", fontsize=8, color="0.4", style="italic", zorder=1)
        low = high
    _named(ax, (-1, 4, 8), _CLASSES[::-1], left, right)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    ax.set_xlabel("Mean size (φ)")
    ax.set_ylabel("Sorting (φ)")
    ax.set_title("Mean size and sorting (Folk & Ward 1957)", pad=_PAD)
    fig.tight_layout()
    return fig
