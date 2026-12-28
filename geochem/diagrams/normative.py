"""
Rocks by their normative minerals (CIPW, see geochem/norm.py): what each is made of, and the
saturation in silica of the basalts (Yoder & Tilley 1962).
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..norm import MINERALS, cipw
from ..style import mark_reference, shared_legend
from .fertility import _require_whole_rock
from .free import by_group
from .series import require_basalts

MOST_BARS = 40              # beyond, one bar is the mean of a group
_HEIGHT = np.sqrt(3) / 2
# the base of the tetrahedron of the basalts, opened flat: three triangles side by side
CORNERS = {"Ne": (0, _HEIGHT), "Di": (1, _HEIGHT), "Q": (2, _HEIGHT), "Ol": (.5, 0), "Hy": (1.5, 0)}
COLORS = {"Q": "#E3E3E3", "C": "#8C510A", "Or": "#F4A6B7", "Ab": "#FBE3C0", "An": "#9CC3E6", "Lc": "#D9A6E8", "Ne": "#C9A227", "Kp": "#B07CC6",
          "Ac": "#1B6E5A", "Ns": "#BFBF7A", "Ks": "#A3A35C", "Di": "#4DAF6B", "Wo": "#BEE3B0", "Hy": "#8B7355", "Ol": "#B5CC3A",
          "Cs": "#D7E8C8", "Mt": "#3A3A3A", "Hm": "#B2402E", "Il": "#6F6F86", "Tn": "#E08A2E", "Pf": "#A05A2C", "Ru": "#D1495B", "Ap": "#2F78B7"}


def norm_basalt_places(df: pd.DataFrame, plutonic: bool = False) -> tuple[pd.Series, pd.Series]:
    """Where each rock goes: its Ne, Ol, Di, Hy and Q, brought to 100."""
    require_basalts(df)
    parts = cipw(df, plutonic)[list(CORNERS)]
    shares = parts.div(parts.sum(axis=1).where(lambda total: total > 0), axis=0)
    places = tuple(sum(shares[name] * corner[axis] for name, corner in CORNERS.items()) for axis in (0, 1))
    if places[0].isna().all():
        raise ValueError("At least one analysis with every major element is required")
    return places


def rock_norm(df: pd.DataFrame, plutonic: bool = False) -> pd.DataFrame:
    """The norm of the rows that have one."""
    norm = cipw(df, plutonic).dropna()
    if norm.empty:
        raise ValueError("At least one analysis with every major element is required")
    return norm


def norm_basalt(df: pd.DataFrame, group_col: str = None, plutonic: bool = False, figsize=(9.5, 5.4)) -> plt.Figure:
    """Saturation in silica of the basalts: nepheline, olivine, diopside, hypersthene and quartz of the norm."""
    _require_whole_rock(df)
    x, y = norm_basalt_places(df, plutonic)
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(plt.Polygon([CORNERS[n] for n in ("Ne", "Q", "Hy", "Ol")], fill=False, edgecolor="black", lw=1))
    for ends in (("Di", "Ol"), ("Di", "Hy")):
        ax.plot(*zip(*(CORNERS[n] for n in ends)), color="black", lw=1, zorder=1)
    for three, name in ((("Ne", "Di", "Ol"), "Alkali basalt"), (("Ol", "Di", "Hy"), "Olivine\ntholeiite"), (("Di", "Hy", "Q"), "Quartz\ntholeiite")):
        ax.text(*np.mean([CORNERS[n] for n in three], axis=0), name, ha="center", va="center", fontsize=9, color="0.4", style="italic", zorder=1)
    for name, (a, b) in CORNERS.items():
        ax.text(a, b + (.035 if b else -.035), name, ha="center", va="bottom" if b else "top", fontsize=12)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    ax.set_xlim(-.1, 2.1)
    ax.set_ylim(-.12, _HEIGHT + .12)
    ax.set_title("Normative basalts (Yoder & Tilley 1962)")
    fig.tight_layout()
    return fig


def norm_minerals(df: pd.DataFrame, group_col: str = None, names_col: str = "Sample", plutonic: bool = False, figsize=None) -> plt.Figure:
    """One bar per rock, cut into its normative minerals. Above 40 rocks, one bar per group: the mean of its rocks."""
    _require_whole_rock(df)
    norm = rock_norm(df, plutonic)
    if len(norm) <= MOST_BARS:
        names = [str(n) if pd.notna(n) else "" for n in df[names_col].loc[norm.index]] if names_col in df else [str(i + 1) for i in range(len(norm))]
    elif group_col in df.columns if group_col else False:
        groups = norm.groupby(df[group_col].loc[norm.index].astype(str))
        names = [f"{name} (n = {n})" for name, n in groups.size().items()]
        norm = groups.mean()
    else:
        names, norm = [f"Mean (n = {len(norm)})"], norm.mean().to_frame().T
    fig, ax = plt.subplots(figsize=figsize or (9, min(16, 1.6 + max(.32 * len(norm), 1.2))))
    start = np.zeros(len(norm))
    for mineral in MINERALS:
        width = norm[mineral].to_numpy()
        if width.max() < .05:
            continue
        ax.barh(np.arange(len(norm)), width, left=start, height=.8, color=COLORS[mineral], edgecolor="white", lw=.4, label=MINERALS[mineral])
        start = start + width
    ax.set_yticks(np.arange(len(norm)), names)
    ax.tick_params(axis="y", length=0, which="both")
    ax.set_ylim(len(norm) - .4, -.6)
    ax.set_xlim(0, 100)
    ax.set_xlabel("CIPW norm (wt%)")
    ax.set_title("Normative minerals (CIPW)")
    fig._own_colors = True
    fig.tight_layout()
    shared_legend(fig)                              # below: the bars take the whole width
    return fig
