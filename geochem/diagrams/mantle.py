"""Pressure and temperature of melting of the mantle, from the basalts it gave."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from .. import mantle as found
from ..style import mark_reference
from .free import by_group

POTENTIAL = (1350, 1450, 1550)                # °C, of the adiabats


def mantle_melting(df: pd.DataFrame, group_col: str = None, method: str = "lee2009", forsterite: float = 90, exchange: float = None, ferric: float = 15,
                   water: float = 0, least: float = found.LEAST, solidus: bool = True, figsize=(7.5, 7)) -> plt.Figure:
    """
    Pressure and temperature at which each basalt was last in equilibrium with the mantle, once the olivine it lost is given
    back (see mantle.conditions()), beside the dry solidus of peridotite and three adiabats.
    """
    df = df.reset_index(drop=True)
    values = found.conditions(df, method, forsterite, exchange, ferric, water, least)
    if values["T"].isna().all():
        raise ValueError(f"Basalts with at least {least:g} wt% MgO required")
    t, p = values["T"].dropna(), values["P"].dropna()
    name, dp, dt = found.METHODS[method]
    fig, ax = plt.subplots(figsize=figsize)
    deepest = max(p.max() + 2.6 * dp, 2.5)
    shallowest = min(0, p.min() - 0.2)
    if solidus:
        across = np.linspace(0, deepest, 100)
        ax.plot(found.solidus(across), across, color="0.25", lw=1.4, zorder=1)
        for potential in POTENTIAL:
            ax.plot(found.adiabat(potential, across), across, color="0.6", lw=0.9, ls=(0, (5, 4)), zorder=1)
            ax.annotate(f"{potential} °C", (potential, 0), textcoords="offset points", xytext=(0, 3), ha="center", va="bottom", fontsize=8, color="0.45", annotation_clip=False)
        if shallowest < 0:
            ax.axhline(0, color="0.6", lw=0.8, zorder=1)
    mark_reference(ax)
    by_group(ax, df, values["T"], values["P"], group_col)
    ax.set_xlim(min(t.min() - 40, 1100 if solidus else np.inf), max(t.max() + 40, 1600 if solidus else t.min() + 3.2 * dt), auto=True)
    ax.set_ylim(deepest, shallowest, auto=True)                                  # the surface on top
    if solidus:
        at = min(0.4 * deepest, 1)
        ax.annotate("Dry solidus", (found.solidus(at), at), textcoords="offset points", xytext=(-7, 0), ha="right", va="center", fontsize=8.5, color="0.25")
    # the uncertainty of the equations, in the corner that is colder than the solidus
    x, y = ax.get_xlim()[0] + 1.6 * dt, deepest - 1.7 * dp
    ax.errorbar([x], [y], xerr=dt, yerr=dp, color="0.45", lw=1, capsize=3, zorder=2, gid="reference")
    ax.annotate(f"± {dt:g} °C, ± {dp:g} GPa", (x, y - dp), textcoords="offset points", xytext=(0, 5), ha="center", va="bottom", fontsize=8, color="0.4")
    ax.xaxis.set_major_locator(MaxNLocator(7))
    ax.set_xlabel(f"Temperature (°C, {name})")
    ax.set_ylabel(f"Pressure (GPa, {name})")
    ax.set_title("Melting of the mantle", pad=18)
    fig.tight_layout()
    return fig
