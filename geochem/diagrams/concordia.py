"""
U-Pb concordia diagrams, with the discordia or the concordia age of the points.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection

from ..concordia import (
    OLDEST, PB6U8, concordia_age, concordia_data, fit_discordia, tera_wasserburg, wetherill, U_RATIO,
)
from .isotopes import _MAX_RESULTS, _with_error

_ELLIPSE = 5.9915 ** 0.5       # 95 % of a law of two variables, in σ
_VAGUE = 1000                  # Ma: an intercept less precise than this says nothing
_LONG = 28                     # letters of a group name in the results
_STEPS = [s * 10 ** k for k in range(-2, 4) for s in (1, 2, 5)]


def _ellipses(ax, dots, points, columns, color):
    """One polygon for each complete point, that customize() keeps in the color of its point."""
    x, sx, y, sy, r = columns
    turn = np.linspace(0, 2 * np.pi, 121)
    outline = _ELLIPSE * np.stack([np.cos(turn), np.sin(turn)])
    complete = np.flatnonzero(points[list(columns)].notna().all(axis=1))
    shapes = []
    for row in points[list(columns)].to_numpy(float)[complete]:
        px, ex, py, ey, rho = row
        shapes.append(np.stack([px + ex * outline[0], py + ey * (rho * outline[0] + (1 - rho ** 2) ** 0.5 * outline[1])], 1))
    drawn = PolyCollection(shapes, facecolors=[(*color[:3], 0.2)] * len(shapes), edgecolors=[color] * len(shapes),
                           linewidths=0.8, zorder=4)
    drawn._ellipses_of, drawn._samples = dots, list(complete)
    ax.add_collection(drawn, autolim=False)
    return np.concatenate(shapes) if shapes else np.empty((0, 2))


def _scatter_text(found) -> str:
    text = "MSWD < 0.01" if found.mswd < 0.01 else f"MSWD = {found.mswd:.2g}" if found.mswd < 100 else f"MSWD = {found.mswd:.0f}"
    return f"{text}{' (excess scatter)' if found.scattered else ''}, n = {found.n}"


def _told(age, error) -> str | None:
    return f"{_with_error(age, error)} Ma" if error < _VAGUE else None


def _is_clear(line) -> bool:
    """Two intercepts that their errors keep apart, or a single one: any line goes through a cluster."""
    if line is None or not min(line.upper_error, line.lower_error, key=lambda e: e if e == e else np.inf) < _VAGUE:
        return False
    return not line.upper - line.lower <= line.upper_error + line.lower_error


def _results(points, fit):
    """(discordia or None, concordia age or None, whether neither suits) of the points, as `fit` asks."""
    if fit == "discordia":
        return fit_discordia(points), None, False
    age = concordia_age(points)
    if fit == "concordia" or age is not None and age.concordant:
        return None, age, False
    line = fit_discordia(points)
    if _is_clear(line):
        return line, None, False
    return None, age if age is not None and age.on_curve else None, not (age is None or age.on_curve)


def _describe(line, age, neither, name, inverse) -> str | None:
    if name is not None and len(name := str(name)) > _LONG:
        name = name[:_LONG].rstrip() + "…"
    if neither:
        return "No age: not concordant, and no clear line" if name is None else f"{name}: no age, not concordant, no clear line"
    if age is not None:
        said = f"{_told(age.age, age.age_error) or 'not constrained'}" if age.on_curve else "none, not concordant"
        after = f"{_scatter_text(age)}" if age.on_curve else f"n = {age.n}"
        return f"{name}: {said}, {after}" if name is not None else f"Concordia age = {said}\n{after}"
    if line is None:
        return None
    upper, lower = _told(line.upper, line.upper_error), _told(line.lower, line.lower_error)
    if name is not None:
        both = " and ".join(t.removesuffix(" Ma") for t in (lower, upper) if t)
        return f"{name}: {both + ' Ma' if both else 'no intercept'}, {_scatter_text(line)}"
    lines = [f"{side} intercept = {told}" for side, told in (("Upper", upper), ("Lower", lower)) if told]
    if inverse and not upper and lower and 0.5 < line.common < 1.5:
        lines.append("Common $^{207}$Pb/$^{206}$Pb = " + _with_error(line.common, line.common_error))
    return "\n".join([*(lines or ["The line does not meet the concordia"]), _scatter_text(line)])


def _age_marks(ax, curve, start, end):
    """Round ages along the curve, not closer to one another than their labels."""
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    ages = np.linspace(max(start, 0.01), end, 4000)
    x, y = curve(ages)
    seen = ages[(x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)]
    if len(seen) < 2:
        return
    step = next((s for s in _STEPS if (seen[-1] - seen[0]) / s <= 8), _STEPS[-1])
    kept = []
    for age in np.arange(np.ceil(seen[0] / step), np.floor(seen[-1] / step) + 1) * step:
        if age <= 0:
            continue
        place = np.array([float(v) for v in curve(age)])
        share = (place - (x0, y0)) / (x1 - x0, y1 - y0)
        if any(np.hypot(*(share - other)) < 0.05 for other, _, _ in kept) or not ((0.07, 0.05) < share).all() or (share > 0.97).any():
            continue
        kept.append((share, place, age))
    if not kept:
        return
    places = np.array([place for _, place, _ in kept])
    ax.scatter(*places.T, s=16, facecolor="white", edgecolor="black", lw=0.8, zorder=3.5, gid="reference")
    # on the empty side of the curve: left of Wetherill's, below the one of Tera-Wasserburg
    offset = {"xytext": (-4, 4), "ha": "right", "va": "bottom"} if curve is wetherill else {"xytext": (-4, -4), "ha": "right", "va": "top"}
    for _, place, age in kept:
        ax.annotate(f"{age:g}", place, textcoords="offset points", fontsize=8, color="0.35", zorder=3.5, **offset)


def _concordia(df, group_col, inverse, fit, by_group, error_68, error_76, figsize):
    data = concordia_data(df, error_68, error_76)
    columns = ("u", "su", "v", "sv", "q") if inverse else ("x", "sx", "y", "sy", "r")
    px, py = columns[0], columns[2]
    data.loc[data[list(columns)].isna().any(axis=1), data.columns != "given"] = np.nan
    grouped = bool(group_col) and group_col in df.columns
    if grouped:                      # a sample without a group is not drawn: it must not count either
        data = data[df[group_col].notna()]
    if not data[px].notna().any():
        raise ValueError(f"No analysis with two U-Pb ratios ({PB6U8} and another)")
    groups = list(data.groupby(df[group_col])) if grouped else [(None, data)]
    curve = tera_wasserburg if inverse else wetherill

    def seen(age):                   # where an intercept is on the figure
        return np.array([float(v) for v in curve(age)])

    fig, ax = plt.subplots(figsize=figsize)
    colors, outlines = {}, []
    for name, points in groups:
        dots = ax.scatter(points[px], points[py], s=12, zorder=5, **({"label": name} if grouped else {"color": "#0072B2"}))
        colors[name] = tuple(dots.get_facecolor()[0])
        outlines.append(_ellipses(ax, dots, points, columns, colors[name]))
    outlines = np.concatenate(outlines)

    results, corners = [], [outlines.min(axis=0), outlines.max(axis=0)]
    top = data[px].max()
    for name, points in (groups if by_group else [(None, data)]):
        line, age, neither = _results(points, fit) if fit else (None, None, False)
        if said := _describe(line, age, neither, name, inverse):
            results.append(said)
        if line is None:
            continue
        ends = [t for t, e in ((line.lower, line.lower_error), (line.upper, line.upper_error)) if e < _VAGUE]
        # a young intercept is very far on the axis of Tera-Wasserburg
        ends = [seen(t) for t in ends if not inverse or t > 0 and seen(t)[0] < 4 * top]
        corners += ends
        xs = [v for v in (points[px].min(), points[px].max(), *(e[0] for e in ends))]
        x = np.array([min(xs), max(xs)])
        # the same line on both: y = a + bx is v = (1 - au) / (bU)
        y = (1 - line.intercept * x) / (line.slope * U_RATIO) if inverse else line.intercept + line.slope * x
        drawn, = ax.plot(x, y, lw=1.2, zorder=3, color="black" if name is None else colors[name])
        drawn.set_gid("reference" if name is None else f"group:{name}")

    low, high = np.min(corners, axis=0), np.max(corners, axis=0)
    room = np.maximum(0.06 * (high - low), 1e-3 * np.abs(high))
    text = "\n".join(results[:_MAX_RESULTS] + ([f"and {len(results) - _MAX_RESULTS} more"] if len(results) > _MAX_RESULTS else []))
    share = 0.03 + 0.032 * (text.count("\n") + 1) if text else 0
    low, high = np.maximum(low - room, 0), high + room
    high[1] = low[1] + (high[1] - low[1]) / (1 - share)              # room for the text above
    ax.set(xlim=(low[0], high[0]), ylim=(low[1], high[1]))

    start, end = 0.01, OLDEST
    ages = np.unique(np.concatenate([np.linspace(start, end, 3000), np.geomspace(start, end, 3000)]))
    path = np.stack(curve(ages), 1)
    ax.plot(*path.T, color="black", lw=1, zorder=2.5, gid="reference", scalex=False, scaley=False)
    _age_marks(ax, curve, start, end)
    if text:
        ax.text(0.98 if inverse else 0.02, 0.98, text, transform=ax.transAxes, va="top", ha="right" if inverse else "left",
                fontsize=9, zorder=6, bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1.5})
    if grouped:
        ax.legend(frameon=False, loc="lower left" if inverse else "lower right")
    ax.set_xlabel("$^{238}$U/$^{206}$Pb" if inverse else "$^{207}$Pb/$^{235}$U")
    ax.set_ylabel("$^{207}$Pb/$^{206}$Pb" if inverse else "$^{206}$Pb/$^{238}$U")
    ax.set_title(f"{'Tera–Wasserburg' if inverse else 'Wetherill'} Concordia (ages in Ma, 95 % ellipses)")
    fig.tight_layout()
    return fig


def concordia_wetherill(df: pd.DataFrame, group_col: str = None, fit: str | None = "auto", by_group: bool = False,
                        error_68: float = 2.0, error_76: float = 1.0, figsize=(8, 6)) -> plt.Figure:
    """
    ²⁰⁶Pb/²³⁸U vs ²⁰⁷Pb/²³⁵U. Any two of the ratios are enough, the inverse ones included.

    fit : "discordia", the line through the points and its two intercepts; "concordia", the
          single age of points that lie on the curve; "auto", the second when the points allow
          it, else the first when it is clear; None, neither. Intervals at 95 %, without the decay constants.
    by_group : one result for each group of group_col, instead of one for all the points
    error_68, error_76 : errors of ²⁰⁶Pb/²³⁸U and ²⁰⁷Pb/²⁰⁶Pb in % at 2σ, where the table gives none
    """
    return _concordia(df, group_col, False, fit, by_group, error_68, error_76, figsize)


def concordia_tera_wasserburg(df: pd.DataFrame, group_col: str = None, fit: str | None = "auto", by_group: bool = False,
                              error_68: float = 2.0, error_76: float = 1.0, figsize=(8, 6)) -> plt.Figure:
    """²⁰⁷Pb/²⁰⁶Pb vs ²³⁸U/²⁰⁶Pb, for young or lead-rich minerals. Same arguments as concordia_wetherill()."""
    return _concordia(df, group_col, True, fit, by_group, error_68, error_76, figsize)
