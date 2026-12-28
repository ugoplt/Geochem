"""
Weathering, hydrothermal alteration, and the names of the sandstones.

The corners of the fields of Herron and Pettijohn are those transcribed in pyrolite
(MIT licence, © CSIRO), with the names spelled out.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..iron import total_fe2o3, total_feo
from ..style import mark_reference
from .fertility import _is_zircon, _require_whole_rock, is_apatite
from .free import by_group, triangle

_MASS = {"Al2O3": 101.961, "CaO": 56.077, "Na2O": 61.979, "K2O": 94.195, "P2O5": 141.943}

# Herron (1988), J. Sediment. Petrol. 58, 820-829: log(SiO2/Al2O3), log(Fe2O3T/K2O)
HERRON = {
    "Quartz arenite": [(1.59, -1.0), (1.81, 1.5), (2.5, 1.5), (2.5, -1.0), (1.59, -1.0)],
    "Fe-shale": [(0.71, 1.5), (0.71, 0.6), (0.0, 0.6), (0.0, 1.5), (0.71, 1.5)],
    "Fe-sand": [(0.71, 0.6), (0.71, 1.5), (1.81, 1.5), (1.73, 0.6), (0.71, 0.6)],
    "Shale": [(0.51, -0.3), (0.0, -0.3), (0.0, 0.6), (0.71, 0.6), (0.51, -0.3)],
    "Wacke": [(0.89, 0.6), (0.64, -0.49), (0.51, -0.3), (0.71, 0.6), (0.89, 0.6)],
    "Arkose": [(1.09, 0.05), (0.99, -1.0), (0.64, -0.49), (0.77, 0.05), (1.09, 0.05)],
    "Subarkose": [(0.99, -1.0), (1.09, 0.05), (1.68, 0.05), (1.59, -1.0), (0.99, -1.0)],
    "Sublitharenite": [(1.09, 0.05), (1.14, 0.6), (1.73, 0.6), (1.68, 0.05), (1.09, 0.05)],
    "Litharenite": [(1.14, 0.6), (1.09, 0.05), (0.77, 0.05), (0.89, 0.6), (1.14, 0.6)],
}

# Pettijohn, Potter & Siever (1973), Sand and Sandstone: log(SiO2/Al2O3), log(Na2O/K2O)
PETTIJOHN = {
    "Quartz arenite": [
        (1.77, -1.09), (1.75, -0.99), (1.71, -0.84), (1.69, -0.7), (1.69, -0.58), (1.7, -0.44), (1.72, -0.31),
        (1.76, -0.19), (1.8, -0.1), (1.87, 0.0), (1.93, 0.07), (2.0, 0.03), (2.3, -0.18), (2.52, -0.37), (2.55, -0.42),
        (2.56, -0.49), (2.58, -0.67), (2.57, -0.83), (2.56, -0.97), (2.54, -1.04), (2.5, -1.07), (2.44, -1.09),
        (2.17, -1.09), (1.95, -1.09), (1.77, -1.09)],
    "Greywacke": [
        (1.09, 0.56), (1.05, 0.53), (0.99, 0.49), (0.91, 0.4), (0.87, 0.32), (0.83, 0.21), (0.81, 0.1), (0.81, -0.01),
        (0.77, -0.12), (0.7, -0.21), (0.61, -0.29), (0.53, -0.35), (0.48, -0.38), (0.45, -0.3), (0.39, -0.09),
        (0.37, 0.07), (0.39, 0.23), (0.44, 0.41), (0.51, 0.5), (0.6, 0.6), (0.65, 0.64), (0.74, 0.67), (0.82, 0.69),
        (0.87, 0.68), (1.0, 0.61), (1.09, 0.56)],
    "Arkose": [
        (0.51, -0.47), (0.57, -0.44), (0.65, -0.4), (0.73, -0.34), (0.78, -0.28), (0.83, -0.23), (0.9, -0.18),
        (0.98, -0.16), (1.03, -0.15), (1.02, -0.18), (1.02, -0.34), (1.03, -0.48), (1.05, -0.62), (1.1, -0.77),
        (1.17, -0.98), (1.21, -1.07), (1.07, -1.05), (0.91, -0.99), (0.83, -0.92), (0.69, -0.81), (0.6, -0.68), (0.51, -0.47)],
    "Subarkose": [
        (1.56, 0.31), (1.52, 0.27), (1.45, 0.17), (1.38, 0.06), (1.31, -0.13), (1.27, -0.24), (1.25, -0.39), (1.25, -0.56),
        (1.27, -0.68), (1.3, -0.84), (1.35, -1.0), (1.38, -1.09), (1.27, -1.08), (1.21, -1.07), (1.17, -0.98), (1.1, -0.77),
        (1.05, -0.62), (1.03, -0.48), (1.02, -0.34), (1.02, -0.18), (1.04, -0.05), (1.09, 0.08), (1.15, 0.21), (1.22, 0.32),
        (1.33, 0.44), (1.47, 0.37), (1.56, 0.31)],
    "Sublitharenite": [
        (1.93, 0.07), (1.87, 0.0), (1.8, -0.1), (1.76, -0.19), (1.72, -0.31), (1.7, -0.44), (1.69, -0.58), (1.69, -0.7),
        (1.71, -0.84), (1.75, -0.99), (1.77, -1.09), (1.52, -1.1), (1.38, -1.09), (1.35, -1.0), (1.3, -0.84), (1.27, -0.68),
        (1.25, -0.56), (1.25, -0.39), (1.27, -0.24), (1.31, -0.13), (1.38, 0.06), (1.45, 0.17), (1.52, 0.27), (1.56, 0.31),
        (1.74, 0.2), (1.93, 0.07)],
    "Litharenite": [
        (1.03, -0.15), (0.98, -0.16), (0.9, -0.18), (0.83, -0.23), (0.78, -0.28), (0.73, -0.34), (0.65, -0.4), (0.57, -0.44),
        (0.51, -0.47), (0.51, -0.46), (0.48, -0.38), (0.53, -0.35), (0.61, -0.29), (0.7, -0.21), (0.77, -0.12), (0.81, -0.01),
        (0.81, 0.1), (0.83, 0.21), (0.87, 0.32), (0.91, 0.4), (0.99, 0.49), (1.05, 0.53), (1.09, 0.56), (1.21, 0.5),
        (1.33, 0.44), (1.22, 0.32), (1.15, 0.21), (1.09, 0.08), (1.04, -0.05), (1.03, -0.15)],
}


def _need(df, *cols, iron=False):
    gone = [c for c in cols if c not in df.columns] + ["total iron"] * (iron and total_feo(df) is None)
    if gone:
        raise ValueError(f"Missing: {', '.join(gone)}")


def _some(*values):
    if not np.logical_and.reduce([v.notna() for v in values]).any():
        raise ValueError("No analysis has all the values")


def fields(ax, polygons, places=None, fontsize=8):
    """The fields of a classification, each named at its center or at the place given."""
    for name, corners in polygons.items():
        ax.add_patch(plt.Polygon(corners, fill=False, edgecolor="0.45", lw=0.8, zorder=1))
        x, y = (places or {}).get(name) or np.mean(corners[:-1] if corners[0] == corners[-1] else corners, axis=0)
        ax.text(x, y, name, ha="center", va="center", fontsize=fontsize, color="0.4", style="italic", zorder=1)


# ── Weathering ──────────────────────────────────────────────────────────────────

def weathering_places(df, carbonates=False):
    """Al2O3, CaO* + Na2O and K2O, in moles. ValueError without any analysis to draw."""
    _need(df, "Al2O3", "CaO", "Na2O", "K2O")
    if _is_zircon(df) or is_apatite(df):          # the other minerals are the corners of the triangle
        raise ValueError("This is a whole-rock diagram, and these are analyses of a mineral")
    a, ca, na, k = (df[oxide] / _MASS[oxide] for oxide in ("Al2O3", "CaO", "Na2O", "K2O"))
    if "P2O5" in df.columns:                       # apatite holds 10/3 Ca per P2O5
        ca = (ca - 10 / 3 * df["P2O5"].fillna(0) / _MASS["P2O5"]).clip(lower=0)
    if carbonates:
        ca = ca.where(~(ca > na), na)              # McLennan (1993)
    _some(a, ca + na, k)
    return a, ca + na, k


def cia(df: pd.DataFrame, carbonates: bool = False) -> pd.Series:
    """
    Chemical index of alteration of Nesbitt & Young (1982): 100 Al2O3 / (Al2O3 + CaO* + Na2O + K2O),
    in moles. CaO* is the calcium of the silicates: without that of apatite, and with `carbonates`
    never more than Na2O, the rule of McLennan (1993) for a sediment that holds calcite or dolomite.
    """
    a, cn, k = weathering_places(df, carbonates)
    total = a + cn + k
    return 100 * a / total.where(total > 0)


def a_cn_k(df: pd.DataFrame, group_col: str = None, carbonates: bool = False, figsize=(7, 7)) -> plt.Figure:
    """A-CN-K triangle of Nesbitt & Young (1984), where the height of a point is its CIA. carbonates : see cia()."""
    a, cn, k = weathering_places(df, carbonates)
    fig, ax, place = triangle("A (Al$_2$O$_3$)", "CN (CaO* + Na$_2$O)", "K (K$_2$O)", figsize)
    for share in range(0, 101, 20):                # the scale of the index, along the left side
        x, y = place(share, 100 - share, 0)
        ax.text(x - 0.02, y, share, ha="right", va="center", fontsize=8, color="0.35")
    ax.text(*(np.array(place(78, 22, 0)) + (-0.09, 0)), "CIA", ha="right", va="center", fontsize=10, color="0.35")
    ax.plot(*np.transpose([place(50, 50, 0), place(50, 0, 50)]), color="0.35", lw=0.9, ls="--", zorder=1)
    for name, spot, side in (("Kaolinite", (100, 0, 0), 1), ("Muscovite", (75, 0, 25), 1), ("K-feldspar", (50, 0, 50), 1),
                             ("Plagioclase", (50, 50, 0), -1)):
        x, y = place(*spot)
        ax.plot(x, y, "s", ms=4, color="0.35", zorder=2)
        ax.text(x + (0.03 if side > 0 else -0.06), y + (0 if side > 0 else 0.015), name, fontsize=8, color="0.35", style="italic",
                ha="left" if side > 0 else "right", va="center" if side > 0 else "bottom")
    mark_reference(ax)
    by_group(ax, df, *place(a, cn, k), group_col)
    ax.set_title("Weathering: A-CN-K (Nesbitt & Young 1984)")
    fig.tight_layout()
    return fig


# ── Hydrothermal alteration ─────────────────────────────────────────────────────

def alteration_indices(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """(AI of Ishikawa et al. 1976, CCPI of Large et al. 2001), both in wt% and out of 100."""
    _need(df, "MgO", "K2O", "Na2O", "CaO", iron=True)
    _require_whole_rock(df)
    mg, k, na, ca, fe = df["MgO"], df["K2O"], df["Na2O"], df["CaO"], total_feo(df)
    ai, ccpi = mg + k + na + ca, mg + fe + na + k
    ai, ccpi = 100 * (mg + k) / ai.where(ai > 0), 100 * (mg + fe) / ccpi.where(ccpi > 0)
    _some(ai, ccpi)
    return ai, ccpi


def alteration_box(df: pd.DataFrame, group_col: str = None, figsize=(7, 6.5)) -> plt.Figure:
    """Alteration box plot of Large et al. (2001): where the minerals of an altered volcanic rock pull it."""
    ai, ccpi = alteration_indices(df)
    fig, ax = plt.subplots(figsize=figsize)
    # each at the place that its formula gives it
    for x, y, name, ha, va, dx, dy in (
            (0, 0, "Albite", "left", "bottom", 2, 1.5), (100, 0, "K-feldspar, sericite", "right", "bottom", -2, 1.5),
            (100, 100, "Chlorite, pyrite", "right", "top", -2, -1.5), (42, 100, "Dolomite", "center", "top", 0, -1.5),
            (0, 100, "Epidote, calcite", "left", "top", 2, -1.5)):
        ax.plot(x, y, "s", ms=6, color="0.35", clip_on=False, zorder=3)
        ax.text(x + dx, y + dy, name, ha=ha, va=va, fontsize=9, color="0.35", style="italic")
    mark_reference(ax)
    by_group(ax, df, ai, ccpi, group_col)
    ax.set(xlim=(-3, 103), ylim=(-3, 103))
    ax.set_xlabel("AI = 100 (MgO + K$_2$O) / (MgO + K$_2$O + CaO + Na$_2$O)")
    ax.set_ylabel("CCPI = 100 (MgO + FeO$_T$) / (MgO + FeO$_T$ + Na$_2$O + K$_2$O)")
    ax.set_title("Hydrothermal alteration (Large et al. 2001)")
    fig.tight_layout()
    return fig


# ── Sandstones and shales ───────────────────────────────────────────────────────

def _logs(df, above, below):
    """(log SiO2/Al2O3, log above/below)"""
    _require_whole_rock(df)
    logs = [np.log10((a / b).where((a > 0) & (b > 0))) for a, b in ((df["SiO2"], df["Al2O3"]), (above, below))]
    _some(*logs)
    return logs


def herron_places(df):
    _need(df, "SiO2", "Al2O3", "K2O", iron=True)
    return _logs(df, total_fe2o3(df), df["K2O"])


def pettijohn_places(df):
    _need(df, "SiO2", "Al2O3", "Na2O", "K2O")
    return _logs(df, df["Na2O"], df["K2O"])


def _sandstone(df, group_col, figsize, polygons, places, x, y, label, title, frame):
    fig, ax = plt.subplots(figsize=figsize)
    fields(ax, polygons, places)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    for axis, values, (low, high) in (("x", x, frame[0]), ("y", y, frame[1])):
        getattr(ax, f"set_{axis}lim")(min(low, values.min() - 0.1), max(high, values.max() + 0.1))
    ax.set_xlabel("log(SiO$_2$/Al$_2$O$_3$)")
    ax.set_ylabel(label)
    ax.set_title(title)
    fig.tight_layout()
    return fig


def herron(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """Sandstones and shales named by Herron (1988)."""
    return _sandstone(df, group_col, figsize, HERRON, {"Shale": (0.3, 0.15), "Wacke": (0.69, 0.2), "Arkose": (0.87, -0.35)},
                      *herron_places(df), "log(Fe$_2$O$_{3T}$/K$_2$O)", "Sandstones and shales (Herron 1988)", ((0, 2.5), (-1, 1.5)))


def pettijohn(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """Sandstones named by Pettijohn, Potter & Siever (1973)."""
    return _sandstone(df, group_col, figsize, PETTIJOHN, {"Litharenite": (1.0, 0.17), "Arkose": (0.83, -0.62), "Subarkose": (1.14, -0.32),
                      "Sublitharenite": (1.5, -0.45)}, *pettijohn_places(df), "log(Na$_2$O/K$_2$O)", "Sandstones (Pettijohn et al. 1973)", ((0.2, 2.7), (-1.2, 0.8)))
