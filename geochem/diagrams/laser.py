"""The raw signal of the laser, to choose what to integrate and to see the inclusions."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..laser import channels, named, parts, risen, time_of
from ..style import shared_legend

MOST = 10                         # isotopes, when none is chosen
PANELS = 12
_LINES = ("-", "--", ":", "-.")


def _numbers(column) -> np.ndarray:
    return pd.to_numeric(column, errors="coerce").to_numpy(float)


def laser_signal(df: pd.DataFrame, group_col: str = None, isotopes=None, colors=None, limits: bool = True, figsize=None) -> plt.Figure:
    """
    Counts per second against time, on a log scale. A panel per group when each one is an analysis,
    as when several files are opened together.

    isotopes : columns to draw; by default the ten that rise most above the gas blank
    limits   : shade what is found to be the gas blank and the ablation
    """
    found, time = channels(df), time_of(df)
    if not found:
        raise ValueError("The raw signal of a laser is required: a time, and isotopes in counts per second")
    chosen = [c for c in found if c in (isotopes or ())]
    groups = [(name, df.loc[index]) for name, index in df.groupby(group_col, sort=False).groups.items()] if group_col and group_col in df.columns else [(None, df)]
    groups = [(name, own) for name, own in groups if np.all(np.diff(_numbers(own[time])[~np.isnan(_numbers(own[time]))]) > 0) and len(own) > 1]
    if not groups:
        raise ValueError("A time that goes up is required in each group")
    runs = []
    for name, own in groups[:PANELS]:
        x = _numbers(own[time])
        own, x = own[~np.isnan(x)], x[~np.isnan(x)]
        counts = np.column_stack([_numbers(own[c]) for c in found])
        runs.append((name, x, counts, parts(x, counts)))
    if not chosen:
        rises = [risen(counts, _during(x, seen[0]), _during(x, seen[1])) for _, x, counts, seen in runs if seen]
        score = np.max(rises, axis=0) if rises else np.nanmax([np.nanmax(counts, axis=0) for _, _, counts, _ in runs], axis=0)
        best = set(np.argsort(score)[::-1][:MOST])
        chosen = [c for i, c in enumerate(found) if i in best]

    across = min(3, len(runs)) if len(runs) != 4 else 2
    down = -(-len(runs) // across)
    fig, axes = plt.subplots(down, across, figsize=figsize or ((9, 5.5) if len(runs) == 1 else (4.2 * across, 3 * down)), squeeze=False, sharey=True)
    colors = colors or [f"C{i}" for i in range(8)]
    where = [found.index(c) for c in chosen]
    drawn = np.concatenate([counts[:, where].ravel() for _, _, counts, _ in runs])
    drawn = drawn[drawn > 0]
    if not drawn.size:
        raise ValueError("Counts above zero are required")
    low, high = drawn.min() / 1.5, drawn.max() * 5
    for ax, (name, x, counts, seen) in zip(axes.flat, runs):
        ax.set_yscale("log")
        for i, (c, k) in enumerate(zip(chosen, where)):
            # nothing counted: down to the axis, which is not a gap in the measurements
            ax.plot(x, np.where(counts[:, k] > 0, counts[:, k], np.where(np.isnan(counts[:, k]), np.nan, low / 10)), _LINES[i // len(colors) % len(_LINES)],
                    lw=1, color=colors[i % len(colors)], label=named(c))
        if limits and seen:
            for ends, said, color in zip(seen, ("Gas blank", "Ablation"), ("#9aa5b1", "#f0b429")):
                if ends:
                    ax.axvspan(*ends, color=color, alpha=0.15, lw=0, zorder=0, gid="reference")
                    ax.text(np.mean(ends), 0.985, said, transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=8, color="0.35")
        ax.set_xlim(x.min(), x.max())
        ax.set_ylim(low, high)
        if name is not None:
            ax.set_title(str(name), fontsize=9)
    for ax in axes.flat[len(runs):]:
        ax.set_visible(False)
    unit = "min" if "min" in str(time).lower() else "s"
    for ax in axes[-1]:
        ax.set_xlabel(f"Time ({unit})")
    for ax in axes[:, 0]:
        ax.set_ylabel("Counts per second")
    if len(runs) == 1:
        axes[0, 0].legend(frameon=False, loc="upper left", bbox_to_anchor=(1.01, 1), borderaxespad=0, ncols=1 + len(chosen) // 21)
        if groups[0][0] is None:
            axes[0, 0].set_title("Laser ablation signal")
    else:
        shared_legend(fig, fontsize=9)
    fig._own_colors = fig._legend_beside = True
    fig.tight_layout()
    return fig


def _during(x, ends) -> np.ndarray:
    return np.zeros(len(x), bool) if ends is None else (x >= ends[0]) & (x <= ends[1])
