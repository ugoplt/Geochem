"""
Distributions of grain sizes: one column per class, as a laser or a column of sieves gives them.

A size alone in its header ("0.297") is the middle of a class, the way lasers write it. A size with
its unit ("63 µm", "4 phi") is the lower limit of the class, what a sieve keeps.
Statistics of Folk & Ward (1957), sizes of Wentworth (1922). φ = -log2 of the size in mm.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .units import clean_text

_NUMBER = r"([+-]?\d+(?:[.,]\d+)?(?:e[+-]?\d+)?)"
_LENGTH = r"(um|microns?|micrometers?|micrometres?|mm)(?![a-z])"
_PHI_RE = re.compile(rf"{_NUMBER}[\s_]*(?:phi|[φϕ])(?![a-z])|(?<![a-z])(?:phi|[φϕ])[\s_=]*{_NUMBER}")
_BETWEEN_RE = re.compile(rf"(?<![\d.,]){_NUMBER.replace('[+-]?', '', 1)}\s*(?:{_LENGTH})?\s*(?:-|–|to|à|a)\s*{_NUMBER}\s*{_LENGTH}")
_OPEN_RE = re.compile(rf"([<>])\s*=?\s*{_NUMBER}\s*{_LENGTH}")
_ALONE_RE = re.compile(rf"(?<![\d.,]){_NUMBER.replace('[+-]?', '', 1)}\s*{_LENGTH}")
_BARE_RE = re.compile(rf"\s*{_NUMBER}\s*")
_MASS_RE = re.compile(r"\((?:g|mg)\)|\[(?:g|mg)\]|mass|weight|masse|poids|[_ ]g$")

_MESH_RE = re.compile(r"(?:#|\bno\.?\s*|\bn°\s*)(\d+)\b|\b(\d+)[\s_-]*mesh\b")
_PAN_RE = re.compile(r"(?:bottom[\s_]*)?pan(?:[\s_]*(?:\(g\)|\(%\)|g|%))?|fond")
# Openings of the American sieves (ASTM E11), in µm
MESH = {4: 4750, 5: 4000, 6: 3350, 7: 2800, 8: 2360, 10: 2000, 12: 1700, 14: 1400, 16: 1180, 18: 1000, 20: 850, 25: 710, 30: 600, 35: 500,
        40: 425, 45: 355, 50: 300, 60: 250, 70: 212, 80: 180, 100: 150, 120: 125, 140: 106, 170: 90, 200: 75, 230: 63, 270: 53, 325: 45,
        400: 38, 450: 32, 500: 25, 635: 20}

FEWEST = 5                  # classes
FEWEST_BARE = 10            # numbers alone, with nothing that says what they are


@dataclass
class Distribution:
    """low, high : limits of the classes in µm, from the finest (0 and inf where open). share : % in each, one row per row."""
    low: np.ndarray
    high: np.ndarray
    share: pd.DataFrame

    def finer(self) -> tuple[np.ndarray, np.ndarray]:
        """(sizes in µm, % finer than each, one row per row)"""
        total = np.cumsum(self.share.to_numpy(float), axis=1)
        some = np.isfinite(self.high)
        sizes, passing = self.high[some], total[:, some]
        if self.low[0] > 0:
            sizes, passing = np.r_[self.low[0], sizes], np.column_stack([np.where(np.isnan(total[:, :1]), np.nan, 0), passing])
        return sizes, passing

    def percentiles(self, *asked) -> np.ndarray:
        """Sizes in µm that these % are finer than, one row per row. NaN in an open class."""
        sizes, passing = self.finer()
        found = np.full((len(passing), len(asked)), np.nan)
        for i, row in enumerate(passing):
            if not np.isnan(row).any():
                found[i] = np.exp(np.interp(asked, row, np.log(sizes), left=np.nan, right=np.nan))
        return found

    def between(self, *limits) -> np.ndarray:
        """% between these sizes in µm, below the first and above the last, one row per row."""
        sizes, passing = self.finer()
        at = np.array([np.interp(np.log(limits), np.log(sizes), row, left=0, right=100) for row in passing])
        return np.diff(np.column_stack([np.zeros(len(at)), at, np.full(len(at), 100.0)]), axis=1)


def _number(text) -> float:
    return float(text.replace(",", "."))


def _um(text, unit) -> float:
    return _number(text) * (1000 if unit == "mm" else 1)


def _class_of(header) -> tuple[float, float] | None:
    """(lower, upper limit in µm); None for the upper one of a size alone."""
    text = clean_text(header)
    if m := _BETWEEN_RE.search(text):
        ends = sorted((_um(m[1], m[2] or m[4]), _um(m[3], m[4])))
        return tuple(ends) if ends[0] < ends[1] else None
    if m := _OPEN_RE.search(text):
        size = _um(m[2], m[3])
        return (0.0, size) if m[1] == "<" else (size, np.inf)
    if m := _PHI_RE.search(text):
        return 1000 * 2.0 ** -_number(m[1] or m[2]), None
    if m := _ALONE_RE.search(text):
        return _um(m[1], m[2]), None
    if (m := _MESH_RE.search(text)) and (size := MESH.get(int(m[1] or m[2]))):
        return float(size), None
    return None


def _classes(df) -> tuple[list, np.ndarray, np.ndarray, bool]:
    """(columns, low, high, whether each one is a size alone), from the finest class."""
    found = {c: limits for c in df.columns if (limits := _class_of(c)) and limits[0] < 1e7}
    alone = {c: low for c, (low, high) in found.items() if high is None}
    if len(alone) >= 2:
        ends = sorted(set(alone.values()))
        after = dict(zip(ends, [*ends[1:], np.inf]))
        kept = {c: (low, after[low]) for c, low in alone.items()}
        kept |= {c: limits for c, limits in found.items() if limits == (0.0, ends[0])}       # what is left under the sieves
        kept |= {c: (0.0, ends[0]) for c in _pan(df)}
        return *_sorted(kept), True
    kept = {}
    for c, (low, high) in sorted(found.items(), key=lambda item: (item[1][1] or 0) - item[1][0]):
        if high and all(high <= a or low >= b for a, b in kept.values()):                     # not a sum of smaller classes
            kept[c] = low, high
    if len(kept) >= FEWEST:
        return *_sorted(kept), False
    bare = [c for c in df.columns if _BARE_RE.fullmatch(clean_text(c))]
    sizes = np.array([_number(clean_text(c)) for c in bare])
    if len(bare) >= FEWEST_BARE and (sizes > 0).all():
        steps = np.sign(np.diff(sizes))
        if steps[0] and (steps == steps[0]).all():
            order = np.argsort(sizes)
            sizes = np.log(sizes[order] * (1000 if sizes.max() <= 64 else 1))
            limits = np.r_[1.5 * sizes[0] - 0.5 * sizes[1], (sizes[1:] + sizes[:-1]) / 2, 1.5 * sizes[-1] - 0.5 * sizes[-2]]
            return [bare[i] for i in order], np.exp(limits[:-1]), np.exp(limits[1:]), False
    return [], np.array([]), np.array([]), False


def _pan(df) -> list:
    """What went through every sieve."""
    return [c for c in df.columns if _PAN_RE.fullmatch(clean_text(c))]


def _sorted(kept):
    names = sorted(kept, key=lambda c: kept[c])
    return names, np.array([kept[c][0] for c in names]), np.array([kept[c][1] for c in names])


def size_columns(df) -> list:
    """The columns of the classes, whatever is in them."""
    return _classes(df)[0]


def distribution(df: pd.DataFrame) -> Distribution:
    """
    The share of each class, brought to 100 %, from percentages, shares of 1, cumulative percentages (finer
    or coarser) or, when the headers say so, masses. ValueError without any.
    """
    from .recognizer import _coerce_numeric

    columns, low, high, alone = _classes(df)
    if len(columns) < FEWEST:
        raise ValueError("The columns of the grain sizes are required, at least 5 classes")
    values = pd.DataFrame({c: _coerce_numeric(df[c]) for c in columns}, index=df.index).astype(float)
    given = values.notna().any(axis=1)
    values = values.where((values.fillna(0) >= 0).all(axis=1))
    whole = values.sum(axis=1, min_count=1)
    filled = values.notna().any(axis=1)
    percent = whole.between(85, 105) | whole.between(0.85, 1.05)
    if all(_MASS_RE.search(clean_text(c)) for c in columns) or set(_pan(df)) & set(columns):     # the pan: nothing is missing
        right = whole > 0
    elif percent.sum() >= 0.5 * given.sum() > 0:
        right = percent
    else:
        rows = values.to_numpy(float)
        steps, top = np.diff(rows, axis=1), np.nanmax(np.where(np.isnan(rows), -np.inf, rows), axis=1, initial=-np.inf)
        full = np.where(top > 1.05, 100.0, 1.0)
        rising, falling = (steps >= -1e-6 * full[:, None]).all(axis=1), (steps <= 1e-6 * full[:, None]).all(axis=1)
        right = pd.Series(alone & (rising ^ falling) & (top >= 0.95 * full) & (top <= 1.005 * full), index=df.index) & filled
        if right.sum() >= 0.5 * given.sum() > 0:               # each one is the % finer, or coarser, than its size
            passing = np.where(rising[:, None], rows, full[:, None] - rows) / full[:, None]
            values = pd.DataFrame(np.diff(np.column_stack([np.zeros(len(rows)), passing, np.ones(len(rows))]), axis=1), index=df.index)
            low, high = np.r_[0.0, low], np.r_[low, np.inf]
        else:
            right = right & False
    if not right.any():
        raise ValueError("The grain sizes do not add up to 100 % in any row")
    values = values.fillna(0).where(right)
    return Distribution(low, high, 100 * values.div(values.sum(axis=1, min_count=1), axis=0))


def has_grain_sizes(df) -> bool:
    try:
        return not distribution(df).share.empty
    except ValueError:
        return False


SORTING = ((0.35, "Very well sorted"), (0.5, "Well sorted"), (0.71, "Moderately well sorted"), (1, "Moderately sorted"),
           (2, "Poorly sorted"), (4, "Very poorly sorted"), (np.inf, "Extremely poorly sorted"))
SIZES = ((-1, "Gravel"), (0, "Very coarse sand"), (1, "Coarse sand"), (2, "Medium sand"), (3, "Fine sand"), (4, "Very fine sand"),
         (5, "Coarse silt"), (6, "Medium silt"), (7, "Fine silt"), (8, "Very fine silt"), (np.inf, "Clay"))


def _names(values: pd.Series, classes) -> pd.Series:
    ends, names = [end for end, _ in classes], np.array([name for _, name in classes], dtype=object)
    return pd.Series(names[np.searchsorted(ends, values.fillna(0), side="right").clip(max=len(names) - 1)], index=values.index).where(values.notna())


def grain_statistics(df: pd.DataFrame) -> pd.DataFrame:
    """D10, D50, D90 in µm, then the graphic mean, sorting, skewness and kurtosis of Folk & Ward (1957), in φ."""
    found = distribution(df)
    sizes = pd.DataFrame(found.percentiles(10, 50, 90, 5, 16, 25, 75, 84, 95), index=df.index, columns=[10, 50, 90, 5, 16, 25, 75, 84, 95])
    # the φ of n % coarser is that of 100 - n % finer
    f5, f16, f25, f50, f75, f84, f95 = (-np.log2(sizes[100 - n] / 1000) for n in (5, 16, 25, 50, 75, 84, 95))
    out = pd.DataFrame({"D10 (µm)": sizes[10], "D50 (µm)": sizes[50], "D90 (µm)": sizes[90],
                        "Mean size (φ)": (f16 + f50 + f84) / 3, "Sorting (φ)": (f84 - f16) / 4 + (f95 - f5) / 6.6,
                        "Skewness": (f16 + f84 - 2 * f50) / (2 * (f84 - f16)) + (f5 + f95 - 2 * f50) / (2 * (f95 - f5)),
                        "Kurtosis": (f95 - f5) / (2.44 * (f75 - f25))})
    out["Size class"], out["Sorting"] = _names(out["Mean size (φ)"], SIZES), _names(out["Sorting (φ)"], SORTING)
    return out
