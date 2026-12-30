"""
Temperatures and pressures: rocks and minerals among the lines of equal temperature.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from .. import thermometers as found
from ..style import mark_reference
from .free import by_group

_GRAY = "0.4"


def _isotherms(ax, curve, x, top, temperatures):
    """curve(T, x) of each temperature that crosses the view, named where it leaves it: on the right, or inside the top."""
    beside, above = [], []
    for celsius in temperatures:
        y = curve(celsius, x)
        inside = y <= top
        if inside.sum() < 2:
            continue
        ax.plot(x, y, color="0.55", lw=0.8, zorder=1)
        end = np.flatnonzero(inside)[-1]
        if inside[-1]:
            place, spot = y[-1] / top, dict(xy=(x[-1], y[-1]), xytext=(4, 0), ha="left", va="center")
            taken = beside
        else:
            place, spot = (x[end] - x[0]) / (x[-1] - x[0]), dict(xy=(x[end], top), xytext=(0, -3), ha="center", va="top")
            taken = above
            if place > 0.97:                                       # would touch those on the right
                continue
        if any(abs(place - other) < (0.03 if taken is beside else 0.06) for other in taken):
            continue
        taken.append(place)
        ax.annotate(f"{celsius:g}", textcoords="offset points", fontsize=8, color=_GRAY, annotation_clip=False,
                    bbox=dict(boxstyle="square,pad=0.1", fc="white", ec="none"), **spot)


def _across(values, low, high, room=0.08):
    """The part of the calibration to show: the samples and some room."""
    margin = max(room * np.ptp(values), 0.04 * (high - low))
    return max(low, values.min() - margin), min(high, values.max() + margin)


def _usable(needed, *values):
    some = pd.concat(values, axis=1).notna().all(axis=1)
    if not some.any():
        raise ValueError(f"{needed} required")
    return some


def zircon_saturation(df: pd.DataFrame, group_col: str = None, method: str = "boehnke2013", figsize=(8, 6)) -> plt.Figure:
    """
    Zr against M = (Na + K + 2Ca)/(Al Si) of igneous rocks, with the temperatures of zircon saturation.
    method : "boehnke2013" or "watson1983"
    """
    if method not in found.ZIRCON:
        raise ValueError(f"method is one of {', '.join(found.ZIRCON)}")
    if "Zr" not in df:
        raise ValueError("Required columns missing: ['Zr']")
    df = df.reset_index(drop=True)
    m, zr = found.melt_m(df), df["Zr"].where(df["Zr"] > 0)
    said, *_, (low, high) = found.ZIRCON[method]
    some = _usable("Igneous rocks within the range of the experiments", found.zircon_temperature(df, method))
    left, right = _across(m[some], low, high)
    top = 1.25 * zr[some].max()
    fig, ax = plt.subplots(figsize=figsize)
    _isotherms(ax, lambda t, x: found.saturated_zirconium(t, x, method), np.linspace(left, right, 80), top, range(600, 1251, 50))
    mark_reference(ax)
    by_group(ax, df, m.where(some), zr.where(some), group_col)
    ax.set_xlim(left, right, auto=True)
    ax.set_ylim(0, top, auto=True)
    ax.set_xlabel("M = (Na + K + 2 Ca) / (Al × Si), cations")
    ax.set_ylabel("Zr (ppm)")
    ax.set_title(f"Zircon saturation, °C ({said})")
    fig.tight_layout()
    return fig


def apatite_saturation(df: pd.DataFrame, group_col: str = None, figsize=(8, 6)) -> plt.Figure:
    """P2O5 against SiO2 of igneous rocks, with the temperatures of apatite saturation (Harrison & Watson 1984)."""
    df = df.reset_index(drop=True)
    some = _usable("Igneous rocks within the range of the experiments", found.apatite_temperature(df))
    left, right = _across(df["SiO2"][some], *found.SILICA)
    top = 1.25 * df["P2O5"][some].max()
    fig, ax = plt.subplots(figsize=figsize)
    _isotherms(ax, found.saturated_phosphate, np.linspace(left, right, 80), top, range(650, 1301, 50))
    mark_reference(ax)
    by_group(ax, df, df["SiO2"].where(some), df["P2O5"].where(some), group_col)
    ax.set_xlim(left, right, auto=True)
    ax.set_ylim(0, top, auto=True)
    ax.set_xlabel("SiO$_2$ (wt%)")
    ax.set_ylabel("P$_2$O$_5$ (wt%)")
    ax.set_title("Apatite saturation, °C (Harrison & Watson 1984)")
    fig.tight_layout()
    return fig


def amphibole_pt(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 6.5)) -> plt.Figure:
    """Pressure (Mutch et al. 2016) and temperature (Putirka 2016) of calcic amphiboles, the surface on top."""
    df = df.reset_index(drop=True)
    pressure, celsius = found.amphibole_conditions(df)
    _usable("Analyses of calcic amphiboles", pressure, celsius)
    fig, ax = plt.subplots(figsize=figsize)
    by_group(ax, df, celsius, pressure, group_col)
    ax.set_ylim(1.12 * pressure.max(), 0, auto=True)
    ax.xaxis.set_major_locator(MaxNLocator(6))
    ax.set_xlabel("Temperature (°C, Putirka 2016)")
    ax.set_ylabel("Pressure (kbar, Mutch et al. 2016)")
    ax.set_title("Pressure and temperature of calcic amphiboles")
    fig.tight_layout()
    return fig


def clinopyroxene_t(df: pd.DataFrame, group_col: str = None, pressure: float = 5, figsize=(8, 6)) -> plt.Figure:
    """Temperature of clinopyroxenes at a given pressure in kbar (Putirka 2008, equation 32d), against their Mg#."""
    df = df.reset_index(drop=True)
    celsius = found.clinopyroxene_temperature(df, pressure)
    _usable("Analyses of clinopyroxenes", celsius)
    f = found.minerals.cations(df, 6)
    fig, ax = plt.subplots(figsize=figsize)
    by_group(ax, df, (100 * f["Mg"] / (f["Mg"] + f["Fe"])).where(celsius.notna()), celsius, group_col)
    ax.set_xlabel("Mg# (all iron as Fe$^{2+}$)")
    ax.set_ylabel(f"Temperature at {pressure:g} kbar (°C)")
    ax.set_title("Temperature of clinopyroxenes (Putirka 2008)")
    fig.tight_layout()
    return fig


def garnet_biotite(df: pd.DataFrame, group_col: str = None, pressure: float = 5, sample: str = None, figsize=(8, 6)) -> plt.Figure:
    """
    Mg/Fe of each garnet against the mean Mg/Fe of the biotites of its sample, with the temperatures
    of Ferry & Spear (1978) at this pressure (kbar).

    sample : the column that says the sample, found when it is not given
    """
    df = df.reset_index(drop=True)
    column = found.sample_column(df, sample)
    if column is None:
        raise ValueError("Garnet and biotite of the same sample required, and a column that names it")
    garnet, biotite = found.biotites_of_garnets(df, column)
    _usable("Garnet and biotite of the same sample", garnet, biotite)
    across, up = 1.2 * biotite.max(), 1.25 * garnet.max()
    fig, ax = plt.subplots(figsize=figsize)
    _isotherms(ax, lambda t, x: found.garnet_over_biotite(t, pressure) * x, np.linspace(0, across, 200), up, range(400, 1001, 50))
    mark_reference(ax)
    by_group(ax, df, biotite, garnet, group_col)
    ax.set_xlim(0, across, auto=True)
    ax.set_ylim(0, up, auto=True)
    ax.set_xlabel("Mg/Fe of biotite (mean of the sample)")
    ax.set_ylabel("Mg/Fe of garnet")
    ax.set_title(f"Garnet and biotite at {pressure:g} kbar, °C (Ferry & Spear 1978)")
    fig.tight_layout()
    return fig
