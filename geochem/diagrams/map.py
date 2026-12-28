"""
The map of the samples.

The coasts and the borders are the 1:50 000 000 lines of Natural Earth (public domain,
naturalearthdata.com), rounded to 0.01°.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colorbar import make_axes_gridspec
from matplotlib.colors import LogNorm, Normalize
from matplotlib.ticker import FuncFormatter, MaxNLocator
from matplotlib.transforms import Bbox

from ..places import coordinates
from ..style import mark_reference, spans_orders
from .free import by_group

_KM = 111.32                    # in a degree of latitude
_ROUGH = 1.0                    # degrees: on a smaller map, the coasts would be off by more than a point


@lru_cache(maxsize=1)
def _world() -> dict:
    """{"coast" and "border": (places, NaN between two lines)}"""
    with np.load(Path(__file__).parents[1] / "maps" / "world.npz") as stored:
        return {name: np.insert(np.cumsum(stored[name], axis=0) / 100.0, stored[f"{name}_ends"], np.nan, axis=0) for name in ("coast", "border")}


def _lines(ax, west, east, south, north):
    for name, look in (("border", {"color": "0.6", "lw": 0.6, "ls": (0, (4, 2))}), ("coast", {"color": "0.35", "lw": 0.8})):
        for turn in (0, 360, -360):
            x, y = _world()[name].T
            x = x + turn
            near = (x >= west) & (x <= east) & (y >= south) & (y <= north)
            near = near | np.r_[near[1:], False] | np.r_[False, near[:-1]]      # the ends just outside
            if near.any():
                ax.plot(np.where(near, x, np.nan), np.where(near, y, np.nan), label=f"_{name}", zorder=1, **look)


def _bar(ax, west, east, south, north, km):
    """A round length, at the bottom left."""
    wide = (east - west) * km
    size = 10 ** np.floor(np.log10(wide / 4))
    length = max(size * k for k in (1, 2, 5) if size * k <= wide / 4)
    x, y = west + 0.04 * (east - west), south + 0.04 * (north - south)
    ax.plot([x, x + length / km], [y, y], color="black", lw=2.5, solid_capstyle="butt", zorder=3)
    ax.text(x + length / km / 2, y + 0.012 * (north - south), f"{length:g} km" if length >= 1 else f"{1000 * length:g} m", ha="center", va="bottom", fontsize=8, zorder=3)


def _beside(ax):
    """The axes of a colorbar as tall as the map, wherever its proportions put it."""
    def place(*_):
        ax.apply_aspect()
        frame = ax.get_position()
        return Bbox.from_extents(frame.x1 + 0.015, frame.y0, frame.x1 + 0.04, frame.y1)
    bar, _ = make_axes_gridspec(ax)
    bar.set_box_aspect(None)                    # else 20 times as tall as wide, whatever the map
    bar.set_axes_locator(place)
    return bar


def _named(positive, negative):
    def write(value, _):
        value = round((value + 180) % 360 - 180, 6)
        return f"{abs(value):g}°" + (f" {positive if value > 0 else negative}" if value not in (0, -180) else "")
    return FuncFormatter(write)


def sample_map(df: pd.DataFrame, group_col: str = None, color: str = None, scale: str = None, figsize=None) -> plt.Figure:
    """
    Where the samples come from: Latitude and Longitude, or the metres of a grid (Easting, Northing).

    color : an element, a sum or a ratio that colors the points, in place of the groups
    scale : "linear" or "log", else the one that suits the values
    """
    from ..formula import read

    x, y, unit = coordinates(df)
    wanted = read(color, df) if color else None
    middle = (y.min() + y.max()) / 2
    aspect = 1 / np.cos(np.radians(min(abs(middle), 85))) if unit == "degrees" else 1.0
    # a frame neither too flat nor too tall
    wide, tall = max(np.ptp(x.dropna()), 1e-4), aspect * max(np.ptp(y.dropna()), 1e-4)
    wide, tall = max(wide, 0.6 * tall) * 1.16, max(tall, 0.6 * wide) * 1.16
    center = (x.min() + x.max()) / 2
    west, east = center - wide / 2, center + wide / 2
    south, north = middle - 0.58 * tall / aspect, middle + tall / aspect / 2         # the bar is under the samples

    fig, ax = plt.subplots(figsize=figsize or (8, min(max(6.5 * 1.08 * tall / wide + 1, 4.5), 8)))
    if unit == "degrees" and max(east - west, north - south) >= _ROUGH:
        _lines(ax, west, east, south, north)
    _bar(ax, west, east, south, north, _KM / aspect if unit == "degrees" else 1)
    mark_reference(ax)
    if wanted is None:
        by_group(ax, df, x, y, group_col)
    else:
        values = wanted.values.where(x.notna())
        above = values[values > 0]
        log = scale == "log" or (scale is None and len(above) == values.notna().sum() and spans_orders(above.to_numpy(float)))
        shown = above if log else values.dropna()
        if shown.empty:
            raise ValueError(f"No sample with a place has a value of {wanted.name}")
        norm = (LogNorm if log else Normalize)(shown.min(), shown.max() if shown.max() > shown.min() else shown.min() * 1.01 + 1e-9)
        values = values.where(values > 0) if log else values
        if (none := x.notna() & values.isna()).any():
            ax.scatter(x[none], y[none], s=10, color="0.75", zorder=4, gid="reference")
        dots = ax.scatter(x, y, c=values, s=35, zorder=5, norm=norm,
                          cmap=plt.get_cmap("viridis").with_extremes(bad=(0, 0, 0, 0)), plotnonfinite=True)
        dots._by_value = True
        fig.colorbar(dots, cax=_beside(ax), label=wanted.label)
    ax.set(xlim=(west, east), ylim=(south, north), title="Sample map")
    ax.set_aspect(aspect)
    ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.yaxis.set_major_locator(MaxNLocator(6))
    if unit == "degrees":
        ax.xaxis.set_major_formatter(_named("E", "W"))
        ax.yaxis.set_major_formatter(_named("N", "S"))
    ax.set_xlabel("Longitude" if unit == "degrees" else "Easting (km)")
    ax.set_ylabel("Latitude" if unit == "degrees" else "Northing (km)")
    fig.tight_layout()
    return fig
