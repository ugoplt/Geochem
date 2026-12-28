"""
The raw signal of a laser ablation ICP-MS: counts per second of each isotope against time, as
Agilent, Thermo or PerkinElmer write one file per analysis. Which part is the gas blank, which
part the ablation.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .units import clean_text

_SYMBOLS = ("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb "
            "Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Th Pa U").split()
_ONE = "|".join(sorted(_SYMBOLS, key=len, reverse=True))
# "Al27", "27Al", "Lu175 -> 257" through a reaction cell, "29Si | 45", "7Li (KED)"
_ISOTOPE_RE = re.compile(rf"(?:({_ONE})[\s_-]?(\d{{1,3}})|(\d{{1,3}})[\s_-]?({_ONE}))(?:\s*(?:->|→|➔|\|)\s*(\d{{1,3}}))?(?:\s*[(\[](?!ppm|ppb|wt|%|ug|mg)[^)\]]*[)\]])?")
_TIME_RE = re.compile(r"(?:elapsed[\s_]*)?(?:time|temps)\b")
CPS = " (cps)"
FEWEST = 3                                             # isotopes, or it is another table


def isotope(header) -> tuple[str, int, int | None] | None:
    """'Lu175 -> 257' → ('Lu', 175, 257): the mass measured after the cell, None when it is the same."""
    found = _ISOTOPE_RE.fullmatch(str(header).removesuffix(CPS).strip())
    if not found:
        return None
    mass, after = int(found[2] or found[3]), found[5] and int(found[5])
    return found[1] or found[4], mass, after if after != mass else None


def named(header) -> str:
    """The isotope as a figure writes it."""
    symbol, mass, after = isotope(header)
    return f"$^{{{mass}}}${symbol}" + (f" → {after}" if after else "")


def time_of(df: pd.DataFrame) -> str | None:
    """The column of the time."""
    return next((c for c in df.columns if _TIME_RE.match(clean_text(c))), None)


def channels(df: pd.DataFrame) -> list[str]:
    """The isotopes of a raw signal; none for any other table."""
    found = [c for c in df.columns if str(c).endswith(CPS) and isotope(c)]
    return found if len(found) >= FEWEST and time_of(df) is not None else []


def is_signal(df: pd.DataFrame, numbers) -> bool:
    """True when the first column is a time that only goes up, and the others are isotopes. numbers(column) → values."""
    if df.shape[1] <= FEWEST or not _TIME_RE.match(clean_text(df.columns[0])):
        return False
    time = numbers(df.iloc[:, 0]).dropna()
    return len(time) > 4 and time.is_monotonic_increasing and time.is_unique and sum(isotope(c) is not None for c in df.columns) >= FEWEST


def parts(time, counts) -> tuple[tuple[float, float] | None, tuple[float, float]] | None:
    """
    ((start, end) of the gas blank, (start, end) of the ablation), in the unit of `time`, both without
    the seconds where the signal rises or falls. None when the signal never rises by a factor of 3.

    counts : one row per sweep. The quarter of the isotopes that rise most says when the laser is on.
    """
    time, counts = np.asarray(time, float), np.nan_to_num(np.asarray(counts, float)).clip(0)
    if len(time) < 10:
        return None
    levels = pd.DataFrame(np.log10(counts + 10)).rolling(5, center=True, min_periods=1).median().to_numpy()
    low, high = np.percentile(levels, [3, 97], axis=0)
    rise = high - low
    best = np.argsort(rise)[::-1][:max(1, len(rise) // 4)]
    if rise[best].mean() < np.log10(3):
        return None
    on = ((levels[:, best] - low[best]) / rise[best]).mean(axis=1) > 0.5
    edges = np.flatnonzero(np.diff(np.r_[False, on, False].astype(int)))
    first, last = max(zip(edges[::2], edges[1::2] - 1), key=lambda ends: ends[1] - ends[0])
    margin = max(2, round(0.03 * len(time)))
    if last - first <= 2 * margin:
        return None
    blank = (time[0], time[first - margin]) if first > 2 * margin else None
    return blank, (time[first + margin], time[last - margin] if last < len(time) - 1 else time[last])


def risen(counts, blank, ablation) -> np.ndarray:
    """How many times the signal of each isotope during the ablation is above the gas blank. Both: which sweeps."""
    counts = np.nan_to_num(np.asarray(counts, float)).clip(0)
    return (counts[ablation].mean(axis=0) + 1) / (counts[blank].mean(axis=0) + 1 if np.any(blank) else 1)
