"""Cooling paths from the closure temperatures of minerals, and ages across a crystal."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.ticker import MaxNLocator

from .. import closure
from ..style import mark_reference
from .free import by_group

PANELS = 9
_MANY = 24                               # points whose mineral is written
_SLOW, _SHARP = "#d1495b", "#00798c"


def cooling_path(df: pd.DataFrame, group_col: str = None, by: str = None, radius: float = closure.RADIUS, method: str = None, rate: float = None, figsize=(8, 6)) -> plt.Figure:
    """
    Closure temperature of each dated mineral against its age, one line per rock, with its cooling rates.

    by : the column of the rocks, "Sample" by default
    radius : µm, of the grains whose size is not in the table
    method : "Ar-Ar" or "U-Pb", when no column of the table says it
    rate : °C/Ma, the same for every closure temperature instead of the one of each rock
    """
    df = df.reset_index(drop=True)
    data = closure.cooling(df, by, radius, method, rate)
    if not closure.falls(data):
        raise ValueError("At least two minerals of the same rock, with different closure temperatures, required")
    fig, ax = plt.subplots(figsize=figsize)
    x, y = data["age"], data["celsius"]
    names = list(pd.unique(data["path"].dropna()))
    for i, name in enumerate(names):
        own = data[data["path"] == name].groupby(["system", "celsius"], dropna=False, sort=False)["age"].mean().reset_index().sort_values("age", ascending=False)
        if len(own) < 2:
            continue
        ax.plot(own["age"], own["celsius"], color="0.6" if group_col else f"C{i}", lw=1.4, zorder=2, gid="reference")
        a, t = own["age"].to_numpy(), own["celsius"].to_numpy()
        if len(names) <= 4:
            for k in range(len(own) - 1):
                if t[k] - t[k + 1] > 5 and a[k] > a[k + 1]:
                    value = (t[k] - t[k + 1]) / (a[k] - a[k + 1])
                    ax.annotate(f"{value:.0f} °C/Ma" if value >= 10 else f"{value:.2g} °C/Ma", ((a[k] + a[k + 1]) / 2, (t[k] + t[k + 1]) / 2), xytext=(8, 4), textcoords="offset points",
                                fontsize=8, color="0.35", zorder=6)
    mark_reference(ax)
    if group_col and group_col in df.columns:
        by_group(ax, df, x, y, group_col)
    elif len(names) > 1:
        by_group(ax, df.assign(_path=data["path"]), x, y, "_path")
    else:
        by_group(ax, df, x, y, None)
    if x.notna().sum() <= _MANY:
        done = set()
        for system, age, celsius in data[["system", "age", "celsius"]].dropna(subset=["system", "age"]).itertuples(index=False):
            if (system, round(celsius)) not in done:
                done.add((system, round(celsius)))
                ax.annotate(closure.SHORT[system.split(" ")[0]], (age, celsius), xytext=(-6, -5), textcoords="offset points", ha="right", va="top", fontsize=8.5, color="0.2", zorder=6)
    span, tall = max(np.ptp(x.dropna()), 0.05 * x.max()), max(np.ptp(y.dropna()), 50)
    ax.set_xlim(x.max() + 0.1 * span, max(x.min() - 0.12 * span, 0))
    ax.set_ylim(max(y.min() - 0.12 * tall, 0), y.max() + 0.1 * tall)
    ax.ticklabel_format(axis="x", useOffset=False)
    ax.set_xlabel("Age (Ma)")
    ax.set_ylabel("Closure temperature (°C)")
    ax.set_title("Cooling path")
    fig.tight_layout()
    return fig


def why_not(df: pd.DataFrame, by: str = None, only=None) -> str | None:
    """Why no crystal can be drawn, None when one can."""
    found = closure.crystals(df.reset_index(drop=True), by)
    if not found:
        return f"A distance along the crystal and at least {closure.LEAST} ages required"
    return "One of the crystals of the table required" if only and not set(only) & set(found) else None


def _time(value) -> str:
    return f"{value * 1e6:.2g} years" if value < 1e-3 else f"{value * 1e3:.2g} ka" if value < 1 else f"{value:.2g} Ma" if value < 100 else f"{value:.0f} Ma" if value < 5000 else "> 5000 Ma"


def _micron(value) -> str:
    return f"{value:.0f}" if value >= 10 else f"{value:.2g}"


def _said(own, system, celsius) -> list[str]:
    lines = [f"√(Dt) = {_micron(own.length)} µm ({_micron(own.between[0])} to {_micron(own.between[1])})"]
    if own.better in ("front", "single"):
        lines = [f"Front at {_micron(own.edge)} µm"] if own.better == "front" else []
    elif system and celsius:
        lines.append(f"{_time(closure.duration(own.length, system, celsius))} at {celsius:g} °C")
    misfits = [f"{v:.0f}" if v >= 10 else f"{v:.2g}" for v in (own.chi[0] / own.free, own.chi[1] / own.free)]
    return [*lines, f"MSWD: diffusion {misfits[0]}, front {misfits[1]}"]


_TITLES = {"diffusion": "diffusion fits better", "front": "a front fits better", "single": "a single age is enough", None: "diffusion or front"}


def age_profile(df: pd.DataFrame, group_col: str = None, spot: float = 0, system: str = None, celsius: float = None, only=None, figsize=None) -> plt.Figure:
    """
    Ages across each crystal from its rim, with the profile that volume diffusion gives and the one of a front of fluid
    behind which the crystal is new.

    group_col : the column of the crystals, found when it is not given
    spot : µm, width of an analysis, over which both models are averaged
    system, celsius : one of closure.SYSTEMS and a temperature, to turn the length of diffusion into a time
    only : the crystals to draw, the first nine by default
    """
    df = df.reset_index(drop=True)
    if why := why_not(df, group_col, only):
        raise ValueError(why)
    found = list(closure.age_profiles(df, group_col, spot, only).items())
    shown = found[:PANELS]
    n = len(shown)
    across = 1 if n == 1 else 2 if n in (2, 4) else 3
    down = -(-n // across)
    fig, axes = plt.subplots(down, across, squeeze=False, figsize=figsize or ((7.5, 5.8) if n == 1 else (4.6 * across, 3.9 * down)))
    for i, (ax, (name, own)) in enumerate(zip(axes.flat, shown)):
        ends = [((a, t - 2 * s), (a, t + 2 * s)) for a, t, s in zip(own.x, own.age, own.error)]
        ax.add_collection(LineCollection(ends, colors="0.7", linewidths=0.8, zorder=2), autolim=False)
        along = np.linspace(0, own.x.max(), 400)
        slow, sharp = closure.model(along, own, spot)
        faint = {"diffusion": (1, 0.35), "front": (0.35, 1)}.get(own.better, (0.8, 0.8))
        ax.plot(along, slow, color=_SLOW, lw=1.8, alpha=faint[0], zorder=4, label="Diffusion")
        ax.plot(along, sharp, color=_SHARP, lw=1.5, ls=(0, (5, 2)), alpha=faint[1], zorder=3.5, label="Front")
        mark_reference(ax)
        places = np.full((2, len(df)), np.nan)                          # a place per row of the table
        places[:, own.rows] = own.x, own.age
        ax.scatter(*places, s=24 if n > 1 else 35, zorder=5, color="#0072B2", label="_ages")
        low, high = np.min(own.age - 2 * own.error), np.max(own.age + 2 * own.error)
        said, down_there = _said(own, system, celsius), own.rim < own.core
        room = (0.075 if n > 1 else 0.05) * len(said) + 0.04
        tall = (high - low) / (1 - room)
        ax.set_ylim((low - 0.04 * tall - room * tall, high + 0.05 * tall) if down_there else (low - 0.05 * tall, high + 0.04 * tall + room * tall))
        ax.annotate("\n".join(said), (0.97, 0.03 if down_there else 0.97), xycoords="axes fraction", ha="right", va="bottom" if down_there else "top", fontsize=8.5, color="0.3", zorder=6)
        ax.set_xlim(-0.03 * own.x.max(), 1.03 * own.x.max())
        ax.yaxis.set_major_locator(MaxNLocator(6))
        ax.ticklabel_format(axis="y", useOffset=False)
        ax.set_xlabel("Distance from the rim (µm)" if i >= n - across else "")
        ax.set_ylabel("Age (Ma)" if i % across == 0 else "")
        ax.set_title(f"{name}\n{_TITLES[own.better]}" if name else _TITLES[own.better].capitalize(), fontsize=10.5 if n > 1 else 12)
    for ax in axes.flat[n:]:
        ax.remove()
    axes.flat[0].legend(frameon=False, fontsize=8.5, loc="center right")
    if len(found) > n:
        fig.text(0.99, 0.005, f"{len(found) - n} more crystals not drawn", ha="right", va="bottom", fontsize=8, color="0.3")
    fig.tight_layout()
    return fig
