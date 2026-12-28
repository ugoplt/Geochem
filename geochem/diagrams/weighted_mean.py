"""
Weighted mean of the ages of a sample, one panel for each group.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.ticker import MaxNLocator

from ..spectrum import grain_ages, weighted_mean
from .concordia import _scatter_text
from .isotopes import _with_error
from .spectrum import _MOST_PANELS, _short
from .stats import group_colors


def weighted_mean_age(df: pd.DataFrame, group_col: str = None, reject: bool = True, order: str = "age",
                      cutoff: float = 1000.0, discordance: float | None = 10.0, figsize=None) -> plt.Figure:
    """
    Each age with its error at 2σ, and the band of their weighted mean at 95 %.

    The ages of the table, else from its U-Pb ratios, as in age_spectrum(). Their errors are required.
    reject : leave out the ages too far from the others (see weighted_mean()); a cross marks them
    order : of the points, "age" or "table", where a drift during the session shows
    cutoff, discordance : see grain_ages()
    """
    if order not in ("age", "table"):
        raise ValueError('order is "age" or "table"')
    df = df.reset_index(drop=True)
    grains = grain_ages(df, cutoff, discordance)
    if grains["age"].isna().all():
        raise ValueError("No sample has an age")
    good = grains["kept"] & grains["error"].notna()
    if not good.any():
        raise ValueError("The errors of the ages are required" if grains["error"].isna().all()
                         else f"All ages are discordant by more than {discordance:g} %")

    grouped = bool(group_col and group_col in df.columns)
    colors = group_colors(df, group_col) if grouped else {}
    rows_of = {g: df.index[df[group_col] == g] for g in pd.unique(df[group_col].dropna())} if grouped else {None: df.index}
    means = {g: weighted_mean(grains["age"].where(good)[rows], grains["error"][rows], reject) for g, rows in rows_of.items()}
    found = [g for g, mean in means.items() if mean is not None]
    if not found:
        raise ValueError("At least two ages with an error are required")
    largest = set(sorted(found, key=lambda g: -means[g].n)[:_MOST_PANELS])
    panels = [g for g in found if g in largest]

    n = len(panels)
    across = 1 if n == 1 else 2 if n <= 4 else 3 if n <= 9 else 4
    down = -(-n // across)
    fig, axes = plt.subplots(down, across, squeeze=False, figsize=figsize or ((7.5, 5) if n == 1 else (4 * across if across < 4 else 14, 0.8 + 2.9 * down)))
    small = 9 if n <= 4 else 8
    for ax, group in zip(axes.flat, panels):
        rows, mean = rows_of[group], means[group]
        ages, twice = grains["age"].where(good)[rows].to_numpy(float), 2 * grains["error"][rows].to_numpy(float)
        shown = np.isfinite(ages)
        place = np.full(len(rows), np.nan)
        place[shown] = np.arange(1, shown.sum() + 1) if order == "table" else np.argsort(np.argsort(ages[shown], kind="stable")) + 1
        color = "#0072B2" if group is None else colors[group]
        tag = {} if group is None else {"gid": f"group:{group}", "label": "_samples"}
        dots = ax.scatter(place, ages, s=14 if len(rows) > 60 else 22, color=color, linewidths=0, zorder=5, plotnonfinite=True, **tag)
        dots._own_axes = True                       # as large as in the other figures
        who = np.flatnonzero(shown)
        ends = [[(place[i], ages[i] - twice[i]), (place[i], ages[i] + twice[i])] for i in who]
        bars = LineCollection(ends, linewidths=1.2 if len(who) <= 60 else 0.7, colors=[color], zorder=4, gid="error")
        bars._bars_of, bars._samples = dots, who
        ax.add_collection(bars, autolim=False)
        ax.axhspan(mean.age - mean.error, mean.age + mean.error, color="0.82", zorder=1, lw=0, gid="reference")
        ax.axhline(mean.age, color="0.25", lw=0.9, zorder=2, gid="reference")

        # the frame is that of the ages of the mean; one far away would crush them
        vague = 3 * np.median(twice[mean.kept])
        low = min(np.min(ages[mean.kept] - np.minimum(twice[mean.kept], vague)), mean.age - mean.error)
        high = max(np.max(ages[mean.kept] + np.minimum(twice[mean.kept], vague)), mean.age + mean.error)
        room = 0.75 * (high - low)
        out = shown & ~mean.kept
        near = out & (ages > low - room) & (ages < high + room)
        low, high = min([low, *ages[near]]), max([high, *ages[near]])
        said = [] if group is None else [(_short(group), {"fontweight": "bold"})]
        said += [(f"{_with_error(mean.age, mean.error)} Ma", {}), *((line, {"color": "0.3"}) for line in _counted(mean, int(shown.sum()), int((out & ~near).sum())))]
        # the words stand above the points
        tall, words = high - low, (8 + (small + 4) * len(said)) / (0.78 * fig.get_figheight() * 72 / down)
        ax.set_ylim(low - 0.06 * tall, high + 1.06 * tall * words / (1 - words))
        ax.set_xlim(0.2, shown.sum() + 0.8)
        ax.scatter(place[near], ages[near], marker="x", s=46, color="black", linewidths=1, zorder=6, gid="reference")

        for i, (text, look) in enumerate(said):
            ax.annotate(text, (0.025, 1), xytext=(0, -5 - (small + 4) * i), xycoords="axes fraction", textcoords="offset points",
                        ha="left", va="top", fontsize=small, zorder=7, **look).set_in_layout(False)
        ax.set_xticks([])
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.ticklabel_format(axis="y", useOffset=False)
    for ax in axes.flat[n:]:
        ax.remove()

    said = "Bars: 2σ; band: weighted mean at 95 %"
    if any(means[g].n < good[rows_of[g]].sum() for g in panels):
        said += "; crosses: left out (Chauvenet)"
    if len(found) > n:
        said += f"\n{len(found) - n} smaller groups not drawn"
    if n == 1:
        axes[0, 0]._title_pad = 20 + 11 * said.count("\n")
        axes[0, 0].set_title("Weighted Mean Age", pad=axes[0, 0]._title_pad)
        axes[0, 0].annotate(said, (0.5, 1), xytext=(0, 5), xycoords="axes fraction", textcoords="offset points", ha="center", va="bottom", fontsize=8, color="0.3")
        axes[0, 0].set_ylabel("Age (Ma)")
    else:
        fig.suptitle("Weighted Mean Ages")
        fig.supylabel("Age (Ma)", fontsize=plt.rcParams["axes.labelsize"])
        fig.supxlabel(said, fontsize=8, color="0.3")
    fig.tight_layout()
    return fig


def _counted(mean, dated: int, beyond: int) -> list[str]:
    scatter, count = _scatter_text(mean).rsplit(", ", 1)
    count += (f" of {dated}" if dated > mean.n else "") + (f", {beyond} beyond the frame" if beyond else "")
    return [scatter, count] if mean.scattered or beyond else [f"{scatter}, {count}"]
