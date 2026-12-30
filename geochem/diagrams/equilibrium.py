"""
What a crystal says of the liquid it grew from: pressure, temperature, exchange of iron and magnesium.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from .. import equilibrium as found
from ..minerals import cations
from ..style import mark_reference
from .free import by_group


def _some(needed, found_it):
    if not found_it.notna().any():
        raise ValueError(f"{needed} required")


def _wet(water):
    return f", {water:g} wt% H$_2$O" if water else ""


def _calibration(ax, dx=None, dy=None, said=""):
    """The uncertainty of the equation, drawn in the free corner under the data."""
    (left, right), (bottom, top) = ax.get_xlim(), ax.get_ylim()
    x = right - dx - 0.04 * (right - left) if dx else right - 0.08 * (right - left)
    y = bottom + (0.04 * (top - bottom) + np.sign(top - bottom) * dy if dy else 0)
    ax.errorbar([x], [y], xerr=dx, yerr=dy, color="0.45", lw=1, capsize=3, zorder=2, gid="reference")
    ax.annotate(said, (x, y), textcoords="offset points", xytext=(-6, 6), ha="right", va="bottom", fontsize=8, color="0.4")


def _pressure_temperature(df, values, group_col, error, title, said, figsize):
    fig, ax = plt.subplots(figsize=figsize)
    by_group(ax, df, values["T"], values["P"], group_col)
    t, p = values["T"].dropna(), values["P"].dropna()
    dx, dy = error
    ax.set_xlim(t.min() - 0.08 * max(np.ptp(t), 60), max(t.max() + 0.08 * max(np.ptp(t), 60), t.min() + 3.2 * dx), auto=True)
    ax.set_ylim(p.max() + 0.3 * max(np.ptp(p), 1) + 2.2 * dy, min(0, p.min() - 0.5), auto=True)       # the surface on top
    _calibration(ax, dx, dy, f"± {dx:g} °C\n± {dy:g} kbar")
    if p.min() < 0:
        ax.axhline(0, color="0.6", lw=0.8, zorder=1, gid="reference")
    ax.xaxis.set_major_locator(MaxNLocator(7))
    ax.set_xlabel(f"Temperature (°C, {said[0]})")
    ax.set_ylabel(f"Pressure (kbar, {said[1]})")
    ax.set_title(title)
    fig.tight_layout()
    return fig


def clinopyroxene_liquid_pt(df: pd.DataFrame, group_col: str = None, water: float = 0, barometer: str = "putirka2008", sample: str = None,
                            strict: bool = False, ferric: float = 0, figsize=(8, 6.5)) -> plt.Figure:
    """
    Pressure and temperature of each clinopyroxene, mean over the glasses or rocks it could be in equilibrium with.
    See equilibrium.clinopyroxene_liquid().

    sample : column that says which liquids go with a crystal, found when it is not given; "*" for every liquid
    """
    df = df.reset_index(drop=True)
    crystals, liquids = found.clinopyroxenes(df), found.is_liquid(df)
    if not crystals.any() or not liquids.any():
        raise ValueError("Analyses of clinopyroxene and of a glass or a rock required")
    values = found.clinopyroxene_liquid(df, water, barometer, found.pairing(df, crystals, liquids, sample), strict, ferric)
    _some("A liquid in equilibrium with one of the clinopyroxenes", values["T"])
    said, kbar = found.BAROMETERS[barometer]
    return _pressure_temperature(df, values, group_col, (found.ERRORS["clinopyroxene"], kbar), f"Clinopyroxene and liquid{_wet(water)}", ("Putirka 2008", said), figsize)


def two_pyroxene_pt(df: pd.DataFrame, group_col: str = None, sample: str = None, figsize=(8, 6.5)) -> plt.Figure:
    """Pressure and temperature of each clinopyroxene, mean over the orthopyroxenes in equilibrium with it (Putirka 2008, equations 36 and 39)."""
    df = df.reset_index(drop=True)
    crystals, others = found.clinopyroxenes(df), found.orthopyroxenes(df)
    if not crystals.any() or not others.any():
        raise ValueError("Analyses of clinopyroxene and of orthopyroxene required")
    values = found.two_pyroxenes(df, found.pairing(df, crystals, others, sample))
    _some("An orthopyroxene in equilibrium with one of the clinopyroxenes", values["T"])
    return _pressure_temperature(df, values, group_col, found.ERRORS["two_pyroxenes"], "Clinopyroxene and orthopyroxene", ("Putirka 2008",) * 2, figsize)


def _against(df, across, celsius, group_col, error, title, xlabel, pressure, figsize):
    fig, ax = plt.subplots(figsize=figsize)
    by_group(ax, df, across.where(celsius.notna()), celsius, group_col)
    t = celsius.dropna()
    ax.set_ylim(t.min() - 0.15 * np.ptp(t) - 2.4 * error, t.max() + 0.1 * np.ptp(t) + 10, auto=True)
    ax.set_xlim(*ax.get_xlim(), auto=True)
    _calibration(ax, dy=error, said=f"± {error:g} °C")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(f"Temperature at {pressure:g} kbar (°C)")
    ax.set_title(title)
    fig.tight_layout()
    return fig


def olivine_liquid_t(df: pd.DataFrame, group_col: str = None, pressure: float = 5, water: float = 0, sample: str = None, ferric: float = 0,
                     figsize=(8, 6)) -> plt.Figure:
    """Temperature of each olivine and the liquids in equilibrium with it at a given pressure (Putirka 2008, equation 22), against its forsterite."""
    df = df.reset_index(drop=True)
    crystals, liquids = found.olivines(df), found.is_liquid(df)
    if not crystals.any() or not liquids.any():
        raise ValueError("Analyses of olivine and of a glass or a rock required")
    celsius = found.olivine_liquid(df, pressure, water, found.pairing(df, crystals, liquids, sample), ferric)["T"]
    _some("A liquid in equilibrium with one of the olivines", celsius)
    f = cations(df, 4)
    return _against(df, 100 * f["Mg"] / (f["Mg"] + f["Fe"]), celsius, group_col, found.ERRORS["olivine"], f"Olivine and liquid{_wet(water)} (Putirka 2008)", "Fo (mol%)", pressure, figsize)


def plagioclase_liquid_t(df: pd.DataFrame, group_col: str = None, pressure: float = 5, water: float = 0, sample: str = None, figsize=(8, 6)) -> plt.Figure:
    """Temperature of each plagioclase and the liquids in equilibrium with it at a given pressure (Putirka 2008, equation 24a), against its anorthite."""
    df = df.reset_index(drop=True)
    crystals, liquids = found.plagioclases(df), found.is_liquid(df)
    if not crystals.any() or not liquids.any():
        raise ValueError("Analyses of plagioclase and of a glass or a rock required")
    celsius = found.plagioclase_liquid(df, pressure, water, found.pairing(df, crystals, liquids, sample))["T"]
    _some("A liquid in equilibrium with one of the plagioclases", celsius)
    f = cations(df, 8)
    return _against(df, 100 * f["Ca"] / (f["Ca"] + f["Na"] + f["K"]), celsius, group_col, found.ERRORS["plagioclase"], f"Plagioclase and liquid{_wet(water)} (Putirka 2008)",
                    "An (mol%)", pressure, figsize)


def plagioclase_water(df: pd.DataFrame, group_col: str = None, celsius: float = None, pressure: float = 2, sample: str = None, figsize=(8, 6)) -> plt.Figure:
    """
    Water of the liquids in equilibrium with each plagioclase (Waters & Lange 2015), against its anorthite.

    celsius : temperature of the magma; without it, that of equation 24a of Putirka (2008), solved together with the water
    """
    df = df.reset_index(drop=True)
    crystals, liquids = found.plagioclases(df), found.is_liquid(df)
    if not crystals.any() or not liquids.any():
        raise ValueError("Analyses of plagioclase and of a glass or a rock required")
    water = found.plagioclase_water(df, celsius, pressure, found.pairing(df, crystals, liquids, sample))["H2O"]
    _some("A liquid in equilibrium with one of the plagioclases", water)
    f, error = cations(df, 8), found.WATER_ERRORS[celsius is None]
    fig, ax = plt.subplots(figsize=figsize)
    by_group(ax, df, (100 * f["Ca"] / (f["Ca"] + f["Na"] + f["K"])).where(water.notna()), water, group_col)
    h = water.dropna()
    ax.set_ylim(-0.03 * max(h.max(), 3 * error), 1.12 * max(h.max(), 3 * error), auto=True)
    left, right = ax.get_xlim()
    ax.set_xlim(left, right + 0.2 * (right - left), auto=True)                        # room for the uncertainty beside the data
    _calibration(ax, dy=error, said=f"± {error:g} wt%")
    ax.set_xlabel("An (mol%)")
    ax.set_ylabel("H$_2$O of the liquid (wt%, Waters & Lange 2015)")
    ax.set_title("Plagioclase and liquid, " + (f"at {celsius:g} °C" if celsius else "temperature of equation 24a of Putirka (2008)"))
    fig.tight_layout()
    return fig


def rhodes(df: pd.DataFrame, group_col: str = None, mineral: str = None, sample: str = None, ferric: float = 0, figsize=(7.5, 7)) -> plt.Figure:
    """
    Mg# of the olivines, or of the clinopyroxenes, against that of the glass or rock of their sample, with
    the band where both are in equilibrium (Rhodes et al. 1979; Putirka 2008). Above it, a crystal grew
    from a more magnesian liquid; below it, from a more evolved one.

    mineral : "Olivine" or "Clinopyroxene", the first that the table has when None
    ferric : % of the iron of the liquid that is Fe3+
    """
    df = df.reset_index(drop=True)
    liquids = found.is_liquid(df)
    tests = {"Olivine": found.olivines, "Clinopyroxene": found.clinopyroxenes}
    if mineral is None:
        mineral = next((m for m, test in tests.items() if test(df).any()), "Olivine")
    crystals = tests[mineral](df)
    if not crystals.any() or not liquids.any():
        raise ValueError(f"Analyses of {mineral.lower()} and of a glass or a rock required")
    column = found.pairing(df, crystals, liquids, None if sample == found.EVERY else sample)
    if column is None and liquids.sum() > 1:
        raise ValueError("A column that names the sample of each crystal and of its liquid required")
    values = found.exchange(df, mineral, column, ferric)
    _some("A crystal and a liquid of the same sample", values["crystal"])
    x, y = values["liquid"], values["crystal"]
    middle, around = found.EXCHANGE[mineral]
    left, right = max(1, x.min() - 6), min(99, x.max() + 6)
    across = np.linspace(left, right, 120)
    fig, ax = plt.subplots(figsize=figsize)
    low, high = (found.equilibrium_line(across, middle + side * around) for side in (1, -1))
    ax.fill_between(across, low, high, color="0.9", zorder=0, lw=0)
    ax.plot(across, found.equilibrium_line(across, middle), color="0.35", lw=1.1, zorder=1)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    ax.set_xlim(left, right, auto=True)
    ax.set_ylim(min(low[0], y.min()) - 2, min(100, max(high[-1], y.max()) + 2), auto=True)
    ax.set_xlabel("100 Mg/(Mg + Fe$^{2+}$) of the liquid" if ferric else "100 Mg/(Mg + Fe) of the liquid")
    ax.set_ylabel(f"100 Mg/(Mg + Fe) of the {mineral.lower()}")
    ax.set_title(f"{mineral} and liquid, equilibrium for K$_D$ = {middle:.2f} ± {around:.2f}")
    fig.tight_layout()
    return fig
