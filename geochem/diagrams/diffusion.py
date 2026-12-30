"""Profiles across zoned crystals, with the time that diffusion took to give them their shape."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from .. import diffusion as found
from ..style import mark_reference

PANELS = 9
_MODEL = "#d1495b"


def fits(df: pd.DataFrame, by: str = None, celsius: float = 1200, delta_fmq: float = 0, mpa: float = 100, angle: float = 0, shape: str = "best",
         crystals: dict = None, only=None, **errors) -> dict:
    """
    {crystal: (its Fit, else the ValueError that says why there is none; its conditions; its rows)}.

    crystals : {crystal: {"celsius", "delta_fmq", "mpa", "angle", "shape", "edge", "end"}}, what is not the same for all
    """
    df = df.reset_index(drop=True)
    fo, x, answers = found.forsterite(df).to_numpy(float), None, {}
    for name, rows in found.profiles(df, by).items():
        if only and name not in only:
            continue
        x = pd.to_numeric(df["Distance"], errors="coerce").to_numpy(float) if x is None else x
        own = {"celsius": celsius, "delta_fmq": delta_fmq, "mpa": mpa, "angle": angle, "shape": shape,
               **{k: v for k, v in (crystals or {}).get(name, {}).items() if v is not None}}
        try:
            fit = found.fit(x[rows], fo[rows], **own, **errors)
        except ValueError as e:
            fit = e
        answers[name] = fit, own, rows
    return answers


def why_not(df: pd.DataFrame, by: str = None, crystals: dict = None, only=None, celsius: float = 1200, delta_fmq: float = 0, mpa: float = 100, **_) -> str | None:
    """Why no crystal can have a duration, without the model. None when one may."""
    df = df.reset_index(drop=True)
    crossed = found.profiles(df, by)
    if not crossed:
        return f"A distance along the crystal and at least {found.LEAST} analyses of olivine required"
    fo, x, why = found.forsterite(df).to_numpy(float), pd.to_numeric(df["Distance"], errors="coerce").to_numpy(float), "One of the crystals of the table required"
    for name, rows in crossed.items():
        if only and name not in only:
            continue
        own = {"celsius": celsius, "delta_fmq": delta_fmq, "mpa": mpa, **{k: v for k, v in (crystals or {}).get(name, {}).items() if v is not None}}
        why = found.hopeless(x[rows], fo[rows], own["celsius"], own["delta_fmq"], own["mpa"])
        if why is None:
            return None
    return why


def _conditions(own) -> str:
    buffer = "FMQ" + (f"{own['delta_fmq']:+g}".replace("-", "−") if own["delta_fmq"] else "")
    return f"{own['celsius']:g} °C, {buffer}\n{own['angle']:g}° from c"


def _model(ax, fit, own) -> None:
    """How the profile started, and the model that is the closest to it."""
    start = [fit.rim, fit.rim, fit.core, fit.core] if fit.edge else [fit.rim, fit.core, fit.core]
    ax.plot([0, fit.edge, fit.edge, fit.x.max()] if fit.edge else [0, 0, fit.x.max()], start, color="0.55", lw=1, ls=(0, (5, 3)), zorder=2, label="Start")
    ax.plot(*fit.curve, color=_MODEL, lw=1.8, zorder=4, label="Model")
    mark_reference(ax)
    up = fit.rim > fit.core                                          # the free corner, beside the core
    ax.annotate(_conditions(own), (0.97, 0.96 if up else 0.04), xycoords="axes fraction", ha="right", va="top" if up else "bottom", fontsize=8.5, color="0.35", linespacing=1.35)


def olivine_diffusion(df: pd.DataFrame, group_col: str = None, celsius: float = 1200, delta_fmq: float = 0, mpa: float = 100, angle: float = 0,
                      shape: str = "best", crystals: dict = None, only=None, sigma_celsius: float = 10, sigma_fmq: float = 0.3, figsize=None) -> plt.Figure:
    """
    Forsterite across each zoned olivine, from the rim, and how long iron and magnesium diffused at this temperature to give
    this profile. The dashed line is how it started. See diffusion.fit().

    group_col : the column that names the crystals, found when it is not given
    crystals : {crystal: {"celsius": 1240, "angle": 90}}, what is not the same for all of them
    only : the crystals to draw, the first nine by default
    """
    df = df.reset_index(drop=True)
    if why := why_not(df, group_col, crystals, only, celsius, delta_fmq, mpa):
        raise ValueError(why)
    answers = fits(df, group_col, celsius, delta_fmq, mpa, angle, shape, crystals, only, sigma_celsius=sigma_celsius, sigma_fmq=sigma_fmq)
    done = {name: answer for name, answer in answers.items() if isinstance(answer[0], found.Fit)}
    shown = list((done or answers).items())[:PANELS]
    fo, distances = found.forsterite(df).to_numpy(float), pd.to_numeric(df["Distance"], errors="coerce").to_numpy(float)
    across = min(3, len(shown)) if len(shown) != 4 else 2
    down = -(-len(shown) // across)
    fig, axes = plt.subplots(down, across, figsize=figsize or ((7.5, 5.8) if len(shown) == 1 else (4.4 * across, 3.7 * down)), squeeze=False)
    for i, (ax, (name, (fit, own, rows))) in enumerate(zip(axes.flat, shown)):
        none = not isinstance(fit, found.Fit)
        ax.margins(x=0.03, y=0.09)
        ax.xaxis.set_major_locator(MaxNLocator(6))
        ax.set_xlabel(("Distance (µm)" if none else "Distance from the rim (µm)") if i >= len(shown) - across else "")
        ax.set_ylabel("Fo (mol%)" if i % across == 0 else "")
        if not none:
            _model(ax, fit, own)
        places = np.full((2, len(df)), np.nan)                          # a place per row of the table
        places[:, rows if none else rows[fit.rows]] = (distances[rows], fo[rows]) if none else (fit.x, fit.fo)
        dots = ax.scatter(*places, s=24 if len(shown) > 1 else 35, zorder=5, color="#0072B2")
        told = "no duration" if none else f"{found.said(fit.seconds)} ({found.between(*fit.ends)})"
        ax.set_title(f"{name}\n{told}", fontsize=10.5 if len(shown) > 1 else 12)
    for ax in axes.flat[len(shown):]:
        ax.set_visible(False)
    start, model = axes.flat[0].lines[:2] or (None, None)
    if start:
        axes.flat[0].legend([start, model, dots], ["Start", "Model", "Analyses"], frameon=False, fontsize=8.5, loc="center right")
    fig.tight_layout()
    return fig
