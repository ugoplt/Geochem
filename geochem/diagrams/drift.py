"""The reference materials one after the other: does the instrument drift?"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator, PercentFormatter

from ..reference_materials import ATOMIC_ORDER, MATERIALS, materials_of
from ..session import _line, drift_of, recoveries
from ..style import shared_legend

PANELS = 9
_SHOWN = 6                        # when none is chosen
_COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#000000")


def followed(df: pd.DataFrame, names_col: str = "Sample") -> dict[str, pd.DataFrame]:
    """{material analyzed three times or more: its recoveries}, the most analyzed first."""
    found = {key: recoveries(df, key, names_col) for key in materials_of(df, names_col).value_counts().index}
    return {key: seen for key, seen in found.items() if (seen.notna().sum() >= 3).any()}


def session_drift(df: pd.DataFrame, group_col: str = None, names_col: str = "Sample", elements=None) -> plt.Figure:
    """
    Measured / recommended against the rank in the table, a panel per element, a color per reference
    material. A line is drawn, and its change written, where the drift is told from the scatter (95 %).

    elements : up to nine; by default six, among those the most materials share
    group_col is not used: the colors are the materials.
    """
    if materials_of(df, names_col).isna().all():
        raise ValueError("Analyses of a reference material (NIST 612, BHVO-2…) are required")
    materials = dict(list(followed(df, names_col).items())[:len(_COLORS)])
    if not materials:
        raise ValueError("Three analyses of the same reference material are required")
    count = pd.concat([seen.notna().sum() for seen in materials.values()], axis=1).sum(axis=1)
    count = count[count >= 3]
    chosen = [e for e in ATOMIC_ORDER if e in count and e in (elements or ())][:PANELS]
    if not chosen:                                              # spread over the masses, not the first six
        best = [e for e in ATOMIC_ORDER if e in count and count[e] >= 0.8 * count.max()]
        chosen = [best[i] for i in sorted(set(np.linspace(0, len(best) - 1, _SHOWN).round().astype(int)))]

    across = min(3, len(chosen)) if len(chosen) != 4 else 2
    down = -(-len(chosen) // across)
    fig, axes = plt.subplots(down, across, squeeze=False, sharex=True, figsize=(3.1 * across + 0.6, 2.4 * down + 1))
    rank = np.arange(len(df))
    for ax, element in zip(axes.flat, chosen):
        ax.axhspan(0.9, 1.1, color="0.92", lw=0, zorder=0, gid="reference")
        ax.axhline(1, color="0.4", lw=0.8, zorder=1, gid="reference")
        said = 0
        for (key, seen), color in zip(materials.items(), _COLORS):
            if element not in seen:
                continue
            # every row stays, empty, so that a point can be traced back to its row
            y = seen[element].reindex(rank).to_numpy(float)
            ax.scatter(np.where(np.isfinite(y), rank + 1.0, np.nan), y, s=20, color=color, linewidths=0, zorder=3,
                       label=f"_{MATERIALS[key].name}", plotnonfinite=True)
            drift = drift_of(rank, y)
            if drift is not None:
                ends = np.flatnonzero(np.isfinite(y))[[0, -1]]
                slope, start, _ = _line(rank[np.isfinite(y)], y[np.isfinite(y)])
                ax.plot(ends + 1, start + slope * ends, color=color, lw=1.2, zorder=2, gid="reference")
                ax.annotate(f"{100 * drift:+.0f}%", (1, 1), xytext=(-4 - 40 * said, -4), xycoords="axes fraction", textcoords="offset points",
                            ha="right", va="top", fontsize=8, color=color, zorder=5)
                said += 1
        low, high = ax.get_ylim()
        room = 0.15 * (max(high, 1.12) - min(low, 0.88)) if said else 0         # for the changes, above the points
        ax.set_ylim(min(low, 0.88), max(high, 1.12) + room)
        ax.set_xlim(0, len(df) + 1)
        ax.xaxis.set_major_locator(MaxNLocator(4, integer=True))
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.set_title(element, loc="left", fontsize=10)
    for ax in axes.flat[len(chosen):]:
        ax.remove()
    for key, color in zip(materials, _COLORS):                  # the points of a panel have no name: they are not a group
        axes[0, 0].plot([], [], "o", color=color, markersize=6, label=MATERIALS[key].name, gid="reference")
    shared_legend(fig, fontsize=9)
    fig.suptitle("Drift of the Session")
    fig.supylabel("Measured / recommended", fontsize=plt.rcParams["axes.labelsize"])
    fig.supxlabel("Rank of the analysis", fontsize=plt.rcParams["axes.labelsize"])
    fig.tight_layout()
    fig._own_colors = True
    return fig
