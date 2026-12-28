"""
Series and settings of volcanic and plutonic rocks: tholeiitic or calc-alkaline (Miyashiro 1974),
ferroan or magnesian (Frost & Frost 2008), Ti-V (Shervais 1982), cation plot (Jensen 1976).
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..formula import read
from ..iron import total_feo
from ..style import log_scale, mark_reference
from .fertility import _require_whole_rock
from .free import by_group, triangle
from .sediments import _need, _some, fields

MAX_SIO2 = 60       # in every rock: Ti-V was made for basalts, and titanomagnetite takes Ti and V away

# Jensen (1976), Ontario Div. Mines Misc. Pap. 66, (Fe + Ti, Al, Mg) in % of cations: corners
# transcribed in pyrolite (MIT licence, © CSIRO). (T) tholeiitic, (CA) calc-alkaline.
JENSEN = {
    "High-Fe\nbasalt (T)": [(85, 15, 0), (70, 15, 15), (35, 31.5, 31.5), (25, 50, 25), (29, 52, 19), (50, 50, 0)],
    "Komatiitic\nbasalt": [(85, 0, 15), (40, 0, 60), (0, 40, 60), (0, 50, 50), (70, 15, 15)],
    "Komatiite": [(40, 0, 60), (0, 0, 100), (0, 40, 60)],
    "Andesite (T)": [(50, 50, 0), (29, 52, 19), (25, 60, 15), (40, 60, 0)],
    "Dacite (T)": [(40, 60, 0), (25, 60, 15), (20, 70, 10), (30, 70, 0)],
    "Rhyolite (T)": [(20, 70, 10), (30, 70, 0), (10, 90, 0)],
    "Rhyolite\n(CA)": [(10, 90, 0), (15, 80, 5), (0, 80, 20), (0, 100, 0)],
    "Dacite (CA)": [(0, 80, 20), (15, 80, 5), (20, 70, 10), (0, 70, 30)],
    "Andesite (CA)": [(0, 70, 30), (20, 70, 10), (25, 60, 15), (0, 60, 40)],
    "Basalt (CA)": [(0, 60, 40), (25, 60, 15), (29, 52, 19), (25, 50, 25), (12, 52, 36), (0, 50, 50)],
    "High-Mg\nbasalt (T)": [(0, 50, 50), (12, 52, 36), (25, 50, 25), (35, 31.5, 31.5)],
}


def miyashiro_places(df):
    """(SiO2, FeOT/MgO)"""
    _need(df, "SiO2", "MgO", iron=True)
    _require_whole_rock(df)
    ratio = total_feo(df) / df["MgO"].where(df["MgO"] > 0)
    _some(df["SiO2"], ratio)
    return df["SiO2"], ratio


def fe_number_places(df):
    """(SiO2, FeOT/(FeOT + MgO))"""
    _need(df, "SiO2", "MgO", iron=True)
    _require_whole_rock(df)
    iron = total_feo(df)
    number = iron / (iron + df["MgO"]).where(lambda total: total > 0)
    _some(df["SiO2"], number)
    return df["SiO2"], number


def require_basalts(df):
    if "SiO2" in df.columns and df["SiO2"].min() > MAX_SIO2:
        raise ValueError(f"This diagram is for basalts, and every rock here has more than {MAX_SIO2} % SiO2")


def ti_v_places(df):
    """(Ti/1000, V) in ppm"""
    _need(df, "V")
    _require_whole_rock(df)
    require_basalts(df)
    titanium = read("Ti", df).values / 1000
    _some(titanium, df["V"])
    return titanium, df["V"]


def jensen_places(df):
    """(Fe + Ti, Al, Mg) in moles of cations"""
    _need(df, "Al2O3", "MgO", "TiO2", iron=True)
    _require_whole_rock(df)
    places = total_feo(df) / 71.844 + df["TiO2"] / 79.865, 2 * df["Al2O3"] / 101.961, df["MgO"] / 40.304
    _some(*places)
    return places


def _sio2_figure(df, figsize):
    """The axes of a figure against SiO2, wide enough for all the rocks."""
    fig, ax = plt.subplots(figsize=figsize)
    low, high = min(45, df["SiO2"].min() - 1), max(78, df["SiO2"].max() + 1)
    ax.set_xlim(low, high)
    ax.set_xlabel("SiO$_2$ (wt%)")
    return fig, ax


def miyashiro(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 6)) -> plt.Figure:
    """FeOT/MgO against SiO2: tholeiitic above the line of Miyashiro (1974), calc-alkaline below."""
    silica, ratio = miyashiro_places(df)
    fig, ax = _sio2_figure(df, figsize)
    x = np.linspace(45, 78, 60)
    ax.plot(x, 0.157 * x - 6.719, color="0.35", lw=1.1, zorder=1)
    ax.text(50.5, 3.9, "Tholeiitic", ha="center", fontsize=11, color="0.4", style="italic")
    ax.text(68, 1, "Calc-alkaline", ha="center", fontsize=11, color="0.4", style="italic")
    mark_reference(ax)
    by_group(ax, df, silica, ratio, group_col)
    seen = ratio[silica.notna() & (ratio > 0)]
    if len(seen) and seen.max() > 12:              # a rock almost without MgO would flatten all the others
        log_scale(ax, "y")
        ax.set_ylim(min(0.2, 0.8 * seen.min()), 1.3 * seen.max())
    else:
        ax.set_ylim(0, max([5.8, *(1.08 * seen)]))
    ax.set_ylabel("FeO$_T$/MgO")
    ax.set_title("Tholeiitic and calc-alkaline series (Miyashiro 1974)")
    fig.tight_layout()
    return fig


def fe_number(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 6)) -> plt.Figure:
    """Fe* = FeOT/(FeOT + MgO) against SiO2: ferroan above the line of Frost & Frost (2008), magnesian below."""
    silica, number = fe_number_places(df)
    fig, ax = _sio2_figure(df, figsize)
    x = np.array([48, 80])
    ax.plot(x, 0.46 + 0.005 * x, color="0.35", lw=1.1, zorder=1)
    ax.text(53, 0.94, "Ferroan", ha="center", fontsize=11, color="0.4", style="italic")
    ax.text(73, 0.52, "Magnesian", ha="center", fontsize=11, color="0.4", style="italic")
    mark_reference(ax)
    by_group(ax, df, silica, number, group_col)
    ax.set_ylim(min(0.4, number.min() - 0.03), 1.0)
    ax.set_ylabel("Fe* = FeO$_T$/(FeO$_T$ + MgO)")
    ax.set_title("Ferroan and magnesian rocks (Frost & Frost 2008)")
    fig.tight_layout()
    return fig


def ti_v(df: pd.DataFrame, group_col: str = None, figsize=(7, 6.5)) -> plt.Figure:
    """V against Ti/1000 of basalts, with the Ti/V ratios of Shervais (1982)."""
    titanium, vanadium = ti_v_places(df)
    fig, ax = plt.subplots(figsize=figsize)
    right, top = max(25, 1.1 * titanium.max()), max(600, 1.1 * vanadium.max())
    for ratio in (10, 20, 50, 100):
        x = min(right, top * ratio / 1000)
        ax.plot([0, x], [0, 1000 * x / ratio], color="0.45", lw=0.9, zorder=1)
        inside = 0.95 * x
        ax.text(inside, 1000 * inside / ratio, f"{ratio}", ha="center", va="center", fontsize=9, color="0.35",
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1}, zorder=2)
    for name, ratio in (("Arc", 14.5), ("Mid-ocean ridge\nand back-arc", 31), ("Alkaline", 71)):
        x = min(0.8 * right, 0.8 * top * ratio / 1000)
        ax.text(x, 1000 * x / ratio, name, ha="center", va="center", fontsize=9, color="0.4", style="italic", zorder=1)
    mark_reference(ax)
    by_group(ax, df, titanium, vanadium, group_col)
    ax.set(xlim=(0, right), ylim=(0, top))
    ax.set_xlabel("Ti/1000 (ppm)")
    ax.set_ylabel("V (ppm)")
    ax.set_title("Tectonic setting of basalts, lines of equal Ti/V (Shervais 1982)")
    fig.tight_layout()
    return fig


def jensen(df: pd.DataFrame, group_col: str = None, figsize=(8, 8)) -> plt.Figure:
    """Cation plot of Jensen (1976): komatiites, tholeiitic and calc-alkaline series."""
    places = jensen_places(df)
    fig, ax, place = triangle("Fe$_T$ + Ti", "Al", "Mg", figsize, grid=False)
    fields(ax, {name: [place(*corner) for corner in corners] for name, corners in JENSEN.items()}, fontsize=7.5)
    mark_reference(ax)
    by_group(ax, df, *place(*places), group_col)
    ax.set_title("Volcanic rocks in % of cations (Jensen 1976)")
    fig.tight_layout()
    return fig
