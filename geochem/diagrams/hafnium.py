"""
εHf of zircons against their age.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from ..hafnium import crust, hafnium, mantle
from ..style import mark_reference
from .free import by_group

_GRAY = "0.45"


def hf_age(df: pd.DataFrame, group_col: str = None, crust_lines: bool = True, initial=(), figsize=(8, 6)) -> plt.Figure:
    """
    εHf(t) of each zircon against its age, with the depleted mantle, the chondrites (CHUR) and the
    path of an average crust from the time it left the mantle.

    crust_lines : draw these paths
    initial : columns already at the age of the grain (RecognizedDataset.initial)
    """
    df = df.reset_index(drop=True)
    found = hafnium(df, initial)
    some = found["age"].notna() & found["value"].notna()
    if not some.any():
        raise ValueError("No grain has its age, its 176Hf/177Hf and its 176Lu/177Hf")
    ages, values = found["age"].where(some), found["value"].where(some)

    fig, ax = plt.subplots(figsize=figsize)
    room = max(0.08 * (ages.max() - ages.min()), 0.02 * ages.max(), 1)
    left, right = max(0, ages.min() - room), ages.max() + room
    x = np.linspace(left, right, 200)
    bottom, top = min(values.min(), 0), max(values.max(), mantle(x).max())
    margin = 0.06 * (top - bottom)
    bottom, top = bottom - margin, top + margin
    ax.set_ylim(bottom, top)
    if crust_lines:
        _draw_crust(ax, x, bottom)
    ax.plot(x, mantle(x), color="0.15", lw=1.3)
    ax.axhline(0, color="0.15", lw=0.9, ls="--")
    # the mantle goes down to the right: its name stands above the line from the left
    for text, place, y, side in (("Depleted mantle", 0.01, mantle(left), "left"), ("CHUR", 0.99, 0, "right")):
        ax.annotate(text, (place, y), xycoords=ax.get_yaxis_transform(), xytext=(0, 3), textcoords="offset points",
                    ha=side, va="bottom", fontsize=8, color="0.25")
    mark_reference(ax)
    by_group(ax, df, ages, values, group_col)
    ax.set_xlim(left, right, auto=True)                        # room can be made for error bars
    ax.set_ylim(bottom, top, auto=True)
    ax.xaxis.set_major_locator(MaxNLocator(7))
    ax.set_xlabel("Age (Ma)")
    ax.set_ylabel("εHf(t)")
    ax.set_title("Hafnium of zircons: mantle or old crust")
    fig.tight_layout()
    return fig


def _draw_crust(ax, x, bottom) -> None:
    """The crust that left the mantle every 0.5 Ga, named at the right end of its line."""
    for extracted in np.arange(500, 4501, 500):
        if extracted <= x[0]:
            continue
        line = np.where(x <= extracted, crust(x, extracted), np.nan)
        if np.nanmax(line) <= bottom:
            break
        ax.plot(x, line, color=_GRAY, lw=0.6, ls=(0, (6, 4)))
        end = np.flatnonzero(np.isfinite(line))[-1]
        near_chur = end == len(x) - 1 and 0 <= line[end] < 0.07 * (ax.get_ylim()[1] - bottom)
        if not near_chur and line[end] > bottom + 0.03 * (ax.get_ylim()[1] - bottom) and end > 20:
            ax.annotate(f"{extracted / 1000:g} Ga", (x[end], line[end]), xytext=(-10, -4), textcoords="offset points", fontsize=7, color=_GRAY,
                        va="center", ha="right", bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6}, clip_on=True)
