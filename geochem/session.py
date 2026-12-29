"""
What the reference materials say of a session: the drift of the instrument from one analysis to
the next, and the factor that puts each element back on a material of known composition.
"""
from __future__ import annotations

from typing import NamedTuple

import numpy as np
import pandas as pd

from .from_elements import SHARES
from .reference_materials import MATERIALS, materials_of, shared_elements

_MOST_SCATTER = 0.30              # relative, 1σ: beyond, a factor would only spread noise
_IRON = ("FeO", "Fe2O3", "FeOT", "Fe2O3T")
# Student, 95 % on both sides, by degrees of freedom; about 1.96 + 2.4/n beyond
_T95 = {1: 12.71, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228}


class Correction(NamedTuple):
    factors: pd.DataFrame         # one row per row of the table, one column per corrected column
    left: dict                    # {element with a recommended value, but not corrected: "scattered" or "drift"}
    analyses: int


def recoveries(df: pd.DataFrame, key: str, names_col: str = "Sample") -> pd.DataFrame:
    """Measured / recommended, for the analyses of this material; its index is their rank in the table."""
    mine = np.flatnonzero(materials_of(df, names_col) == key)
    analyses = df.iloc[mine]
    elements = shared_elements(analyses, key)
    found = analyses[elements].astype(float) / pd.Series(MATERIALS[key].values)[elements]
    return found.where(found > 0).set_axis(mine).dropna(axis=1, how="all")


def _line(rank, values) -> tuple[float, float, float]:
    """Slope, value at rank 0, standard error of the slope."""
    x, y = np.asarray(rank, float), np.asarray(values, float)
    slope, start = np.polyfit(x, y, 1)
    spread = np.sum((x - x.mean()) ** 2)
    left = np.sum((y - start - slope * x) ** 2) / max(len(x) - 2, 1)
    return slope, start, np.sqrt(left / spread)


def drift_of(rank, values) -> float | None:
    """The change from the first analysis to the last, as a share of their mean; None when it is not told from the scatter (95 %)."""
    x, y = np.asarray(rank, float), np.asarray(values, float)
    there = np.isfinite(y)
    x, y = x[there], y[there]
    if len(x) < 4 or np.ptp(y) < 1e-9 * abs(y.mean()):
        return None
    slope, _, error = _line(x, y)
    if abs(slope) <= _T95.get(len(x) - 2, 1.96 + 2.4 / (len(x) - 2)) * error:
        return None
    return float(slope * np.ptp(x) / y.mean())


def correction(df: pd.DataFrame, key: str, names_col: str = "Sample", drift: bool = False) -> Correction:
    """
    recommended / measured for each element of this material, to multiply every row by. A constant
    from the mean of its analyses, or, with drift, the line through them in the order of the table.
    An element whose analyses scatter by more than 30 % is left as measured, and so is one
    without a recommended value.
    """
    found = recoveries(df, key, names_col)
    if found.empty:
        raise ValueError(f"Analyses of {key} are required")
    if drift and len(found) < 3:
        raise ValueError(f"Three analyses of {key} are required to follow a drift")
    rank, factors, left = np.arange(len(df)), {}, {}
    for element, column in found.items():
        seen = column.dropna()
        about = seen.mean()
        if drift and len(seen) >= 3:
            slope, start, _ = _line(seen.index, seen)
            about = start + slope * rank
            scatter = np.std(seen - about[seen.index], ddof=2) / seen.mean() if len(seen) > 2 else 0
        else:
            scatter = seen.std() / about if len(seen) > 1 else 0
        if scatter > _MOST_SCATTER:
            left[element] = "scattered"
        elif np.min(about) <= 0.05 * seen.mean():               # a line that comes down to nothing
            left[element] = "drift"
        else:
            factors[element] = np.broadcast_to(1 / about, len(df))
    # the same measurement under another name
    for oxide, (element, _) in SHARES.items():
        for one, other in ((element, oxide), (oxide, element)):
            if one in factors and other in df and other not in found:
                factors[other] = factors[one]
    for iron in _IRON:
        if "FeOT" in factors and iron in df and iron not in factors:
            factors[iron] = factors["FeOT"]
    return Correction(pd.DataFrame(factors, index=df.index), left, len(found))


def recalibrated(df: pd.DataFrame, key: str, names_col: str = "Sample", drift: bool = False) -> pd.DataFrame:
    """The table with every element that `key` allows put back on its recommended value. See correction()."""
    factors = correction(df, key, names_col, drift).factors
    return df.assign(**{c: df[c].astype(float) * factors[c] for c in factors})
