"""40Ar/39Ar step heating: the age spectrum of each run, and its inverse isochron."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.patches import Rectangle
from matplotlib.ticker import MaxNLocator

from .. import argon
from ..style import mark_reference
from .isotopes import _with_error

PANELS = 9
_FLAT = "#d1495b"


def why_not(df: pd.DataFrame, only=None, ratios: bool = False) -> str | None:
    """Why there is nothing to draw, None when there is something."""
    try:
        found = argon.steps(df)
    except ValueError as e:
        return str(e)
    if only and not found["run"].isin(only).any():
        return "One of the runs of the table required"
    if ratios and not any(len(argon.usable(own)) >= argon.FEWEST for name, own in found.groupby("run") if not only or name in only):
        return "Step heating: 36Ar/40Ar, 39Ar/40Ar and their errors required"
    return None


def _panels(df, only, ratios, figsize):
    """(the steps, {run: its steps}, the axes of the first nine, how many are not drawn, the name of each)."""
    df = df.reset_index(drop=True)
    if why := why_not(df, only, ratios):
        raise ValueError(why)
    found = argon.steps(df)
    runs = {name: found[found["run"] == name].dropna(subset=["age", "error", "gas"]) for name in pd.unique(found["run"].dropna()) if not only or name in only}
    if ratios:
        runs = {name: own for name, own in runs.items() if len(argon.usable(own)) >= argon.FEWEST}
    shown = dict(list(runs.items())[:PANELS])
    n = len(shown)
    across = 1 if n == 1 else 2 if n in (2, 4) else 3
    down = -(-n // across)
    fig, axes = plt.subplots(down, across, squeeze=False, figsize=figsize or ((7.5, 5.6) if n == 1 else (4.5 * across, 3.8 * down)))
    for ax in axes.flat[n:]:
        ax.remove()
    names = {}
    for name, own in shown.items():
        of = df.loc[own.index[0]]
        more = [str(of[c]) for c in df.columns if str(c).lower() in ("sample", "material", "mineral") and pd.notna(of[c]) and str(of[c]) != name]
        names[name] = ", ".join([name, *more[:2]])
    return df, shown, fig, list(axes.flat[:n]), len(runs) - n, names


def _seen(own, flat) -> tuple[float, float]:
    """The ages the axis shows: a step with little gas and a large error does not crush the others."""
    age, twice = own["age"].to_numpy(float), 2 * own["error"].to_numpy(float)
    part = own["gas"].to_numpy(float) / own["gas"].sum()
    order = np.argsort(age, kind="stable")
    middle, a, b = np.interp((0.5, 0.15, 0.85), part[order].cumsum() - part[order] / 2, age[order])
    near = np.abs(age - middle) <= 4 * max(b - a, np.median(twice))
    much = (part >= min(0.03, np.sort(part)[-2])) & near if (near & (part >= 0.03)).any() else near
    vague = 2.5 * np.median(twice[much])
    low, high = np.min(age[much] - np.minimum(twice[much], vague)), np.max(age[much] + np.minimum(twice[much], vague))
    if flat:
        low, high = min(low, flat.age - 4 * flat.error), max(high, flat.age + 4 * flat.error)
    return low, high


def argon_spectrum(df: pd.DataFrame, group_col: str = None, least: int = argon.LEAST, only=None, figsize=None) -> plt.Figure:
    """
    Age of each heating step against the 39Ar released, one panel per run, with its plateau and its integrated age.

    least : steps of a plateau at least, 5 in Schaen et al. (2021), 3 in Fleck et al. (1977)
    only : the runs to draw, the first nine by default
    """
    df, runs, fig, axes, left, names = _panels(df, only, False, figsize)
    for i, (ax, (name, own)) in enumerate(zip(axes, runs.items())):
        start, end = argon.released(own)
        age, twice = own["age"].to_numpy(float), 2 * own["error"].to_numpy(float)
        flat = argon.plateau(own, least)
        for k in range(len(own)):
            inside = flat and flat.first <= k <= flat.last
            ax.add_patch(Rectangle((100 * start[k], age[k] - twice[k]), 100 * (end[k] - start[k]), 2 * twice[k], fc="#f2c4ca" if inside else "0.88", ec="0.25", lw=0.7, zorder=2, gid="reference"))
        places = np.full((2, len(df)), np.nan)                          # a place per row of the table
        places[:, own.index] = 50 * (start + end), age
        ax.scatter(*places, s=12, zorder=5, color="#0072B2")
        low, high = _seen(own, flat)
        tall = high - low or 1
        total, spread = argon.integrated(own)
        said = [f"Integrated: {_with_error(total, 1.96 * spread)} Ma"]
        if flat:
            a, b = 100 * start[flat.first], 100 * end[flat.last]
            up = high + 0.1 * tall
            ax.annotate("", (a, up), (b, up), arrowprops={"arrowstyle": "<->", "color": _FLAT, "lw": 1.2, "shrinkA": 0, "shrinkB": 0}, zorder=6)
            ax.axhline(flat.age, color=_FLAT, lw=0.9, ls=(0, (4, 3)), zorder=3, gid="reference")
            said = [f"Plateau: {_with_error(flat.age, flat.error)} Ma", f"{100 * flat.share:.0f} % of $^{{39}}$Ar, {flat.n} steps, MSWD = {flat.mswd:.2g}", *said]
        else:
            said = ["No plateau", *said]
        ax.set_xlim(0, 100)
        words = 0.075 * len(said) * (1 if len(axes) > 1 else 0.7) + 0.05
        ax.set_ylim(low - 0.06 * tall, low + (1.16 if flat else 1.06) * tall / (1 - words))
        for k, line in enumerate(said):
            ax.annotate(line, (0.025, 1), xytext=(0, -5 - 12 * k), xycoords="axes fraction", textcoords="offset points", ha="left", va="top", fontsize=8.5 if len(axes) > 1 else 9.5, zorder=7,
                        color=_FLAT if flat and k == 0 else "0.25", fontweight="bold" if k == 0 else "normal")
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.ticklabel_format(axis="y", useOffset=False)
        ax.set_title(names[name], fontsize=10 if len(axes) > 1 else 12)
    _around(fig, "$^{39}$Ar released (%)", "Apparent age (Ma)", "Boxes: 2σ; plateau at 95 %, without the error of J" + (f"\n{left} more runs not drawn" if left else ""), len(axes))
    return fig


def argon_isochron(df: pd.DataFrame, group_col: str = None, least: int = argon.LEAST, every: bool = False, only=None, figsize=None) -> plt.Figure:
    """
    36Ar/40Ar against 39Ar/40Ar of the steps, one panel per run: the line gives the age and the 40Ar/36Ar of the argon
    that was trapped, to compare with that of the air.

    every : the line goes through all the steps, and not those of the plateau only when there is one
    least, only : see argon_spectrum()
    """
    df, runs, fig, axes, left, names = _panels(df, only, True, figsize)
    for ax, (name, own) in zip(axes, runs.items()):
        flat = None if every else argon.plateau(own, least)
        used = own.iloc[flat.first:flat.last + 1] if flat and len(argon.usable(own.iloc[flat.first:flat.last + 1])) >= argon.FEWEST else own
        found, points = argon.isochron(used), argon.usable(own)
        air = argon.clock(own)[2]
        ax.axhline(1 / air, color="0.55", lw=0.9, ls=(0, (4, 3)), zorder=1)
        ax.annotate(f"Air, {air:g}", (0.98, 1 / air), xycoords=ax.get_yaxis_transform(), xytext=(0, 3), textcoords="offset points", ha="right", va="bottom", fontsize=8, color="0.4")
        x, y, sx, sy = (points[c].to_numpy(float) for c in ("x", "y", "sx", "sy"))
        clear = sy < 0.5 / air
        ends = [((a - 2 * s, b), (a + 2 * s, b)) for a, b, s in zip(x[clear], y[clear], sx[clear])] + [((a, b - 2 * s), (a, b + 2 * s)) for a, b, s in zip(x[clear], y[clear], sy[clear])]
        ax.add_collection(LineCollection(ends, colors="0.7", linewidths=0.8, zorder=2), autolim=False)
        far = np.max(x[clear]) if clear.any() else np.max(x)
        if found:
            zero = -found.line.intercept / found.line.slope
            ax.plot([0, zero], [found.line.intercept, 0], color=_FLAT, lw=1.3, zorder=3)
            far = max(far, zero)
        mark_reference(ax)
        places = np.full((2, 2, len(df)), np.nan)
        inside = points.index.isin(used.index)
        for k, chosen in enumerate((inside, ~inside)):
            places[k][:, points.index[chosen]] = x[chosen], y[chosen]
        ax.scatter(*places[0], s=26, zorder=5, color="#0072B2")
        if (~inside).any():
            ax.scatter(*places[1], s=26, zorder=5, color="0.6", label="_left out")
        said = ["No line towards the air"] if not found else [
            f"{_with_error(found.age, found.age_error)} Ma", f"$^{{40}}$Ar/$^{{36}}$Ar = {_with_error(found.trapped, found.trapped_error)}",
            f"MSWD = {found.mswd:.2g}, {found.n} steps" + (" of the plateau" if flat and used is not own else "")]
        ax.text(0.97, 0.97, "\n".join(said), transform=ax.transAxes, ha="right", va="top", fontsize=8.5 if len(axes) > 1 else 9.5, zorder=7,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1.5})
        ax.set_xlim(0, 1.06 * far)
        ax.set_ylim(0, 1.45 * max(1 / air, found.line.intercept if found else 0))
        ax.xaxis.set_major_locator(MaxNLocator(5))
        ax.set_title(names[name], fontsize=10 if len(axes) > 1 else 12)
    _around(fig, "$^{39}$Ar/$^{40}$Ar", "$^{36}$Ar/$^{40}$Ar", "Bars: 2σ; results at 95 %" + (f"\n{left} more runs not drawn" if left else ""), len(axes))
    return fig


def _around(fig, x, y, said, n):
    size = plt.rcParams["axes.labelsize"]
    if n == 1:
        fig.axes[0].set(xlabel=f"{x}", ylabel=y)
        fig.axes[0].annotate(said, (1, 0), xytext=(0, -34), xycoords="axes fraction", textcoords="offset points", ha="right", va="top", fontsize=8, color="0.3")
    else:
        fig.supylabel(y, fontsize=size)
        fig.supxlabel(x, fontsize=size)
        fig.text(0.99, 0.005, said, ha="right", va="bottom", fontsize=8, color="0.3")
    fig.tight_layout()
