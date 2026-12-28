"""
Two axes, or a triangle, on which anything of the table can be shown: see geochem/formula.py
for what can be typed.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patheffects import withStroke

from ..formula import FormulaError, names_of, read
from ..recognizer import MAJOR_OXIDES
from ..style import log_scale, mark_reference
from .major import afm_to_xy
from .stats import _auto_xy, _chemistry_cols

_MAX_RESULTS = 8                     # lines of text for the fits


def default_axes(df: pd.DataFrame) -> tuple[str, str] | None:
    """A pair to begin with: SiO2, or the first element, and what follows it best."""
    few = [c for c in _chemistry_cols(df) if df[c].notna().sum() > 2]
    if len(few) < 2:
        few = [c for c in names_of(df) if c in df.columns]
    if len(few) < 2:
        return None
    if all(pd.api.types.is_numeric_dtype(df[c]) for c in few):
        oxides = [c for c in few if c in MAJOR_OXIDES]
        x, y = _auto_xy(df[oxides if "SiO2" in oxides and len(oxides) > 1 else few], None, None)
        if x is not None and y is not None:
            return x, y
    return few[0], few[1]


def default_corners(df: pd.DataFrame) -> tuple[str, str, str] | None:
    """(top, left, right) to begin with, all in the same unit."""
    known = names_of(df)
    for corners in (("CaO", "Na2O", "K2O"), ("Th", "La", "Sc"), ("Zr", "Nb", "Y"), ("Ca", "Na", "Mg")):
        if all(c in known for c in corners):
            return corners
    units = {}
    for name in _chemistry_cols(df):
        if name in known:
            units.setdefault(read(name, df).unit, []).append(name)
    three = next((names for unit, names in units.items() if unit and len(names) >= 3), None)
    return tuple(three[:3]) if three else None


def by_group(ax, df, x, y, group_col, legend=True):
    """Every row as a point, one color per group. A group without any point is not in the legend, and keeps its color."""
    if group_col and group_col in df.columns:
        for i, (name, rows) in enumerate(df.groupby(group_col)):
            if (x[rows.index].notna() & y[rows.index].notna()).any():
                ax.scatter(x[rows.index], y[rows.index], label=name, s=35, zorder=5, color=f"C{i}")
        if legend:
            ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")


def _through(x, y, log_x, log_y):
    """Least squares on what the axes show: (slope, intercept, R², n), None below 3 points."""
    u, v = np.log10(x) if log_x else x, np.log10(y) if log_y else y
    some = np.isfinite(u) & np.isfinite(v)
    u, v = np.asarray(u[some], float), np.asarray(v[some], float)
    if len(u) < 3 or np.ptp(u) <= 1e-12 * np.abs(u).max():
        return None
    slope, start = np.polyfit(u, v, 1)
    spread = ((v - v.mean()) ** 2).sum()
    left = ((v - slope * u - start) ** 2).sum()
    return slope, start, 1 - left / spread if spread > 0 else np.nan, len(u)


def _said(found, log_x, log_y) -> str:
    slope, start, share, n = found
    if log_x and log_y:
        line = f"y = {10 ** start:.3g}x$^{{{slope:.3g}}}$"
    else:
        of = "log(x)" if log_x else "x"
        rest = "" if abs(start) < 1e-9 * max(1, abs(slope)) else f" {'+' if start > 0 else '−'} {abs(start):.3g}"
        line = f"{'log(y)' if log_y else 'y'} = {slope:.3g}{of}{rest}".replace("= -", "= −")
    return line + ("" if np.isnan(share) else f", R² = {share:.2g}") + f", n = {n}"


def _follow(ax, model, x, y, df, log_x, log_y):
    """The curve of a model, with a mark every 10 % and its value at one in two."""
    across, up, share = model.places(x, y, df)
    seen = np.isfinite(across) & np.isfinite(up) & ((across > 0) | (not log_x)) & ((up > 0) | (not log_y))
    if not seen.any():
        raise FormulaError("together", "The model has no value on these axes")
    ax.plot(across[seen], up[seen], color="black", lw=1.1, zorder=4, gid="reference")
    marked = seen & np.isin(share, model.marks())
    ax.plot(across[marked], up[marked], "o", ms=3.8, mfc="white", mec="black", mew=1, zorder=4.5, gid="reference")
    for i, (a, b, part) in enumerate(zip(across[marked], up[marked], share[marked])):
        if 0 < part < 1 and i % 2 == (model.kind == "melt"):
            ax.annotate(f"{100 * part:.3g} %", (a, b), xytext=(5, 4), textcoords="offset points", fontsize=8, zorder=6,
                        path_effects=[withStroke(linewidth=2.2, foreground="white")])


def xy(df: pd.DataFrame, group_col: str = None, x: str = None, y: str = None, log_x: bool = False,
       log_y: bool = False, fit: str = None, model=None, figsize=(7.5, 6)) -> plt.Figure:
    """
    y against x, each an element, a sum or a ratio: xy(df, x="SiO2", y="(La/Yb)N", log_y=True).

    fit : "all" draws the least-squares line of all the points, "group" one line per group. It is
          straight on the figure: with two log axes, it is a power law.
    model : a geochem.models.Model, the curve of a mixture, of crystallization or of melting.
    """
    if fit not in (None, "all", "group"):
        raise ValueError("fit is None, 'all' or 'group'")
    chosen = default_axes(df)
    if chosen is None and (x is None or y is None):
        raise ValueError("Need at least 2 numeric columns")
    if x is None or y is None:
        first, second = chosen
        if x is None:
            x = first if first != y else second
        if y is None:
            y = second if second != x else first
    across, up = read(x, df), read(y, df)
    a, b = across.values, up.values
    a, b = a.where(a > 0) if log_x else a, b.where(b > 0) if log_y else b
    both = a.notna() & b.notna()
    if not both.any():
        raise FormulaError("together", "No sample has both values" + (" above zero" if log_x or log_y else ""))
    a, b = a.where(both), b.where(both)

    fig, ax = plt.subplots(figsize=figsize)
    grouped = bool(group_col) and group_col in df.columns
    by_group(ax, df, a, b, group_col)
    if axes := "x" * log_x + "y" * log_y:
        log_scale(ax, axes)
    said = []
    if model is not None:
        _follow(ax, model, x, y, df, log_x, log_y)
        said.append(model.said())
    if fit:
        here = both & df[group_col].notna() if grouped else both
        parts = ([(name, rows.index) for name, rows in df[here].groupby(group_col)] if fit == "group" and grouped
                 else [(None, df.index[here])])
        colors = {str(c.get_label()): c.get_facecolor()[0] for c in ax.collections}
        for name, rows in parts:
            if (found := _through(a[rows], b[rows], log_x, log_y)) is None:
                continue
            ends = np.array([a[rows].min(), a[rows].max()], float)
            ends = np.geomspace(*ends, 2) if log_x else ends
            line = found[1] + found[0] * (np.log10(ends) if log_x else ends)
            drawn, = ax.plot(ends, 10 ** line if log_y else line, lw=1.3, zorder=4,
                             color="black" if name is None else colors[str(name)])
            drawn.set_gid("reference" if name is None else f"group:{name}")
            said.append(("" if name is None else f"{name}: ") + _said(found, log_x, log_y))
        if len(said) > _MAX_RESULTS:
            said = said[:_MAX_RESULTS] + [f"and {len(said) - _MAX_RESULTS} more"]
    if said:                          # above the points
        low, high = ax.transAxes.inverted().transform(ax.transData.transform([(1, v) for v in ax.get_ylim()]))[:, 1]
        top = (high - low) / (1 - 0.05 - 0.034 * len(said))
        ax.set_ylim(top=ax.transData.inverted().transform(ax.transAxes.transform((0, low + top)))[1])
        ax.text(0.02, 0.98, "\n".join(said), transform=ax.transAxes, va="top", fontsize=9, zorder=6,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.8, "pad": 1.5})
    ax.set_xlabel(across.label)
    ax.set_ylabel(up.label)
    ax.set_title(f"{up.name} vs {across.name}")
    fig.tight_layout()
    return fig


def triangle(top: str, left: str, right: str, figsize=(7, 7), grid: bool = True):
    """(figure, axes, where(top, left, right) → x, y) of an empty triangle, its corners named."""
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_aspect("equal")
    ax.axis("off")
    height = np.sqrt(3) / 2
    ax.add_patch(plt.Polygon([[0, 0], [1, 0], [0.5, height]], fill=False, edgecolor="black", lw=1))
    for share in (0.2, 0.4, 0.6, 0.8) if grid else ():
        rest = 1 - share
        for ends in (([share, share], [rest, 0], [0, rest]), ([rest, 0], [share, share], [0, rest]),
                     ([rest, 0], [0, rest], [share, share])):
            ax.plot(*afm_to_xy(*np.array(ends)), color="0.85", lw=0.6, zorder=1)
    ax.text(0.5, height + 0.02, top, ha="center", va="bottom", fontsize=11)
    ax.text(0, -0.03, left, ha="center", va="top", fontsize=11)
    ax.text(1, -0.03, right, ha="center", va="top", fontsize=11)
    ax.set_xlim(-0.12, 1.12)
    ax.set_ylim(-0.12, height + 0.08)

    def where(t, l, r):
        whole = t + l + r
        if isinstance(whole, pd.Series):
            t, l, r = (v.where(whole > 0) for v in (t, l, r))
        return afm_to_xy(l, t, r)

    return fig, ax, where


def ternary(df: pd.DataFrame, group_col: str = None, top: str = None, left: str = None, right: str = None,
            figsize=(7, 7)) -> plt.Figure:
    """Three shares of a sum: ternary(df, top="FeOT", left="Na2O+K2O", right="MgO")."""
    corners = [top, left, right]
    if None in corners:
        chosen = default_corners(df)
        if chosen is None:
            raise ValueError("Need at least 3 columns in the same unit")
        corners = [own or other for own, other in zip(corners, chosen)]
    found = [read(corner, df) for corner in corners]
    units = list(dict.fromkeys(f.unit for f in found if f.unit))
    if len(units) > 1:
        raise FormulaError("corners", f"{units[0]} and {units[1]} cannot be the corners of one triangle", f"{units[0]}, {units[1]}")
    shares = pd.DataFrame({i: f.values for i, f in enumerate(found)})
    shares = shares.where((shares >= 0).all(axis=1) & (shares.sum(axis=1) > 0))
    if shares.isna().any(axis=1).all():
        raise FormulaError("together", "No sample has the three values")

    fig, ax, where = triangle(*(f.name for f in found), figsize)
    mark_reference(ax)
    by_group(ax, df, *where(shares[0], shares[1], shares[2]), group_col)
    ax.set_title(" – ".join(f.name for f in (found[1], found[0], found[2])))
    fig.tight_layout()
    return fig
