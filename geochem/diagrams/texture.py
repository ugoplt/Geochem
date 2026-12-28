"""Sediments and soils named by their sand, silt and clay."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ..style import mark_reference
from ..texture import FOLK, SOIL, USDA, grain_shares
from .free import by_group, triangle

# Where a name does not fit at the middle of its field: sand, silt, clay
_FOLK_PLACES = {"Sand": (93, 3.5, 3.5), "Clayey sand": (60, 6.7, 33.3), "Muddy sand": (60, 20, 20), "Silty sand": (60, 33.3, 6.7)}
_USDA_PLACES = {"Clay": (22, 18, 60), "Sandy loam": (65, 26, 9), "Silt loam": (22, 65, 13), "Loam": (41, 41, 18), "Sandy clay loam": (60, 13, 27),
                "Silt": (6, 88, 6), "Sand": (92, 4.5, 3.5), "Loamy sand": (82, 11, 7)}
_SMALL = ("Clayey sand", "Muddy sand", "Silty sand", "Loamy sand", "Sand", "Silty clay", "Silty clay loam")


def _texture(df, shares, group_col, figsize, polygons, places, corners, order, title):
    small = _SMALL if polygons is FOLK else (*_SMALL, "Sandy clay")
    fig, ax, where = triangle(*corners, figsize, grid=False)
    for name, field in polygons.items():
        ax.add_patch(plt.Polygon([where(*(corner[i] for i in order)) for corner in field], fill=False, edgecolor="0.45", lw=0.8, zorder=1))
        spot = places.get(name) or np.mean(field, axis=0)
        ax.text(*where(*(spot[i] for i in order)), name.replace(" ", "\n") if name in small else name, ha="center", va="center",
                fontsize=7 if name in small else 8, color="0.4", style="italic", zorder=1)
    mark_reference(ax)
    by_group(ax, df, *where(*(shares[i] for i in order)), group_col)
    ax.set_title(title)
    fig.tight_layout()
    return fig


def folk_texture(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 7)) -> plt.Figure:
    """Sand, silt, clay triangle of Folk (1954), for sediments. Gravel is left out."""
    return _texture(df, grain_shares(df), group_col, figsize, FOLK, _FOLK_PLACES, ("Sand", "Clay", "Silt"), (0, 2, 1), "Sediment texture (Folk 1954)")


def usda_texture(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 7)) -> plt.Figure:
    """Clay, sand, silt triangle of the USDA, for soils. Gravel is left out."""
    return _texture(df, grain_shares(df, SOIL), group_col, figsize, USDA, _USDA_PLACES, ("Clay", "Sand", "Silt"), (2, 0, 1), "Soil texture (USDA)")
