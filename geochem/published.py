"""
One's rocks next to those already published: behind the points of a figure, the most alike, and what is out of the ordinary.

published.npz has 26 605 analyses of volcanic, plutonic and sedimentary rocks, of 4 618 studies, chosen by tools/published_rocks.py
in the compilation of Gard, Hasterok & Halpin (2019), https://doi.org/10.5194/essd-11-1553-2019, CC BY 4.0. Three digits are kept.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache, lru_cache
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PathCollection

FILE = Path(__file__).with_name("published.npz")
KINDS = ("volcanic", "plutonic", "sedimentary")
OXIDES = ("SiO2", "TiO2", "Al2O3", "FeOT", "MgO", "MnO", "CaO", "Na2O", "K2O", "P2O5")
COLUMNS = (*OXIDES, *("Sc V Cr Co Ni Cu Zn Ga Rb Sr Y Zr Nb Cs Ba La Ce Pr Nd Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta Pb Th U").split())
ENOUGH = 8                                  # elements, for two rocks to be alike
MANY = 200                                  # rocks, to say what is usual
AROUND = 2.5                                # wt% of SiO2, for rocks of the same sort
_SHARES = (0.9, 0.75, 0.5)                  # of the published rocks, inside each outline


@cache
def _read() -> tuple[pd.DataFrame, pd.DataFrame]:
    with np.load(FILE) as file:
        said = json.loads(file["said"].tobytes().decode())
        values = np.moveaxis(file["values"], 0, 2).copy().view(np.float16)[..., 0].T
        table = pd.DataFrame(values.astype(float), columns=said["columns"])[list(COLUMNS)]
        table["kind"] = np.asarray(said["kinds"], object)[file["kind"]]
        table["name"] = np.asarray(said["names"], object)[file["name"]]
        table["sample"] = np.asarray(said["samples"], object)
        table["study"] = file["study"].astype(int)
        table["latitude"], table["longitude"] = file["latitude"] / 100, file["longitude"] / 100
    return table, pd.DataFrame(said["studies"], columns=["title", "where", "doi"])


def rocks(kind: str = None) -> pd.DataFrame:
    """Oxides in wt%, all the iron as FeOT, elements in ppm, and where each rock is from."""
    table = _read()[0]
    return table if kind is None else table[table["kind"] == kind]


def studies() -> pd.DataFrame:
    return _read()[1]


def _as_published(rock: pd.Series) -> pd.Series:
    """The contents of one rock, named as in the compilation."""
    from .iron import total_feo

    one = pd.DataFrame([rock])
    found = {c: float(one[c].iloc[0]) for c in COLUMNS if c in one and c != "FeOT"}
    iron = total_feo(one)
    if iron is not None:
        found["FeOT"] = float(iron.iloc[0])
    out = pd.Series(found, dtype=float)
    return out[out > 0].reindex([c for c in COLUMNS if c in out.index and out[c] > 0])


def nearest(rock: pd.Series, kind: str = None, n: int = 10) -> pd.DataFrame:
    """
    The published rocks most like this one, the closest first. difference : the typical relative difference, over the elements
    both have (compared): 0.1 when they are 10 % apart. Half of what this rock has must be there. ValueError with too few elements.
    """
    mine = _as_published(rock)
    if len(mine) < ENOUGH:
        raise ValueError(f"The comparison required at least {ENOUGH} elements, this sample has {len(mine)}")
    table = rocks(kind)
    apart = np.log(table[mine.index].to_numpy()) - np.log(mine.to_numpy())
    both = np.isfinite(apart)
    counted = both.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        far = np.expm1(np.sqrt(np.where(both, apart, 0) ** 2 @ np.ones(len(mine)) / counted))
    far[counted < max(ENOUGH, 0.7 * len(mine))] = np.inf
    first = np.argsort(far, kind="stable")[:n]
    first = first[np.isfinite(far[first])]
    found = table.iloc[first].assign(difference=far[first], compared=counted[first])
    about = studies().iloc[found["study"]].set_axis(found.index)
    return found.join(about)


@lru_cache(maxsize=128)
def _same(silica: int, kind: str = None) -> tuple[np.ndarray, np.ndarray, int]:
    """Of the rocks with this silica, give or take 2.5 wt%: each column in order, how many values it has, and the number of rocks."""
    table = rocks(kind)
    same = table.loc[(table["SiO2"] - silica).abs() <= AROUND, list(COLUMNS)].to_numpy()
    return np.sort(same, axis=0), np.isfinite(same).sum(axis=0), len(same)


def _usual(silica: float, kind: str = None) -> dict:
    """{element: the median of the rocks with this silica}, for those that enough of them have."""
    ordered, counts, _ = _same(round(silica), kind)
    return {name: float(ordered[n // 2, i]) for i, (name, n) in enumerate(zip(COLUMNS, counts)) if n >= MANY}


def unusual(rock: pd.Series, kind: str = None, beyond: float = 0.5) -> pd.DataFrame:
    """
    The contents of a rock that fewer than `beyond` % of the published rocks with the same silica (± 2.5 wt%) go past: its value,
    the usual one (median) and its rank, in %. attrs["among"] : how many rocks it is compared with. Empty when nothing is out of
    the ordinary, or with fewer than 200 rocks.
    """
    mine = _as_published(rock)
    out, among = [], 0
    if "SiO2" in mine:
        ordered, counts, among = _same(round(mine["SiO2"]), kind)
        for name, value in mine.drop("SiO2").items():
            i = COLUMNS.index(name)
            n, column = counts[i], ordered[:, i]
            if n < MANY:
                continue
            rank = 50 * (np.searchsorted(column[:n], value) + np.searchsorted(column[:n], value, "right")) / n
            low, high = column[int(beyond / 100 * n)], column[int((1 - beyond / 100) * n) - 1]
            # a digit more or less is not another rock
            if (rank < beyond and value < 0.9 * low) or (rank > 100 - beyond and value > 1.1 * high):
                out.append((name, value, float(column[n // 2]), float(rank)))
    found = pd.DataFrame(out, columns=["element", "value", "usual", "rank"]).set_index("element")
    found.attrs["among"] = among
    return found


# ── Behind the points ───────────────────────────────────────────────────────────

def _shares(places: np.ndarray, cells: int = 110):
    """x, y, the smoothed share of the rocks in each cell of the frame (0 to 1), and the levels that hold 90, 75 and 50 % of them."""
    edges = np.linspace(-0.05, 1.05, cells + 1)
    grid = np.histogram2d(places[:, 1], places[:, 0], bins=(edges, edges))[0]
    width = 2.2
    reach = np.arange(-7, 8)
    bell = np.exp(-reach ** 2 / (2 * width ** 2))
    bell /= bell.sum()
    for axis in (0, 1):
        grid = np.apply_along_axis(np.convolve, axis, grid, bell, "same")
    order = np.sort(grid.ravel())[::-1]
    held = np.cumsum(order) / max(order.sum(), 1)
    levels = [order[min(np.searchsorted(held, share), len(order) - 1)] for share in _SHARES]
    middle = (edges[1:] + edges[:-1]) / 2
    return middle, middle, grid, levels


def _points(fig) -> dict:
    """{axes: the sets of samples there}."""
    return {i: [c for c in ax.collections if isinstance(c, PathCollection) and c.get_gid() not in ("reference", "point")] for i, ax in enumerate(fig.axes)}


def behind(fig, draw, kind: str, color: str = "0.35") -> int:
    """
    Shade, behind the points of `fig`, where the published rocks fall: half of them, 75 % and 90 % inside each outline. draw(df) draws the same
    figure of another table, without groups. Returns how many are in the frame, 0 when the figure does not place rocks. The limits do not move.
    """
    from .customize import all_offsets

    here = {i: sets for i, sets in _points(fig).items() if sets}
    if not here:
        return 0
    try:
        probe = draw(rocks(kind)[list(COLUMNS)].reset_index(drop=True))
    except (ValueError, KeyError, TypeError):                    # what it needs is not in the compilation
        return 0
    most = 0
    try:
        there = _points(probe)
        for i, sets in here.items():
            found = [np.asarray(all_offsets(dots), float) for dots in there.get(i, [])] if len(probe.axes) == len(fig.axes) else []
            if not found:
                continue
            ax, places = fig.axes[i], np.concatenate(found)
            limits = ax.get_xlim(), ax.get_ylim()
            with np.errstate(invalid="ignore", divide="ignore"):
                frame = ax.transAxes.inverted().transform(ax.transData.transform(places))
            frame = frame[np.isfinite(frame).all(axis=1)]
            inside = ((frame >= 0) & (frame <= 1)).all(axis=1).sum()
            if inside < 100:
                continue
            x, y, grid, levels = _shares(np.clip(frame, -1, 2))
            levels = np.unique(levels)
            low = min(dots.get_zorder() for dots in sets)
            shade = ax.contourf(x, y, grid, levels=[*levels, grid.max() * 1.001 + 1e-9], colors=[color], alpha=0.16, transform=ax.transAxes, zorder=low - 0.02, antialiased=True)
            lines = ax.contour(x, y, grid, levels=levels, colors=[color], linewidths=0.7, alpha=0.8, transform=ax.transAxes, zorder=low - 0.01)
            for drawn in (shade, lines):
                drawn.set_gid("published")
            ax.set_xlim(limits[0]), ax.set_ylim(limits[1])
            most = max(most, int(inside))
    finally:
        plt.close(probe)
    return most


# ── A whole table ───────────────────────────────────────────────────────────────

@dataclass
class Review:
    units: dict            # {element: how many times too much the whole column is, as when its unit is another}
    values: pd.DataFrame   # row, element, value, usual, rank: the contents out of the ordinary, one by one
    compared: int          # rocks that could be compared


def review(df: pd.DataFrame, kind: str = None) -> Review:
    """
    What is out of the ordinary in a table of rocks, next to the published ones with the same silica. A column 1000 or 10000 times too
    high or too low from top to bottom is a matter of unit: it is said once.
    """
    from .diagrams.fertility import is_mineral

    nothing = pd.DataFrame(columns=["row", "element", "value", "usual", "rank"])
    if is_mineral(df) or df.attrs.get("water") or "SiO2" not in df:
        return Review({}, nothing, 0)
    mine = [_as_published(row) for _, row in df.iterrows()]
    mine = {i: one for i, one in enumerate(mine) if "SiO2" in one and len(one) > 1}
    usual = {i: known for i, one in mine.items() if (known := _usual(one["SiO2"], kind))}
    units = {}
    for name in COLUMNS:
        times = [one[name] / usual[i][name] for i, one in mine.items() if i in usual and name in one and name in usual[i]]
        if len(times) >= 3 and np.isfinite(times).all():
            middle = float(np.median(times))
            # rocks differ by ten times, seldom by a hundred, and never all of them
            for unit in (1000, 1e4, 1e6, 1e-3, 1e-4, 1e-6):
                if 0.12 < middle / unit < 8 and (middle > 100 or middle < 0.01) and (name not in units or abs(np.log(middle / unit)) < abs(np.log(middle / units[name]))):
                    units[name] = unit
    found = [odd.reset_index().assign(row=i) for i, one in mine.items() if i in usual and not (odd := unusual(one.drop(list(units), errors="ignore"), kind)).empty]
    return Review(units, pd.concat(found, ignore_index=True)[list(nothing)] if found else nothing, len(usual))
