"""
Ages of detrital grains and their distribution.

One age for each grain: 206Pb/238U when it is young, 207Pb/206Pb when it is old, none when the
two clocks disagree. Kernel density: Vermeesch (2012), Chemical Geology 312-313, with the
bandwidth of Botev et al. (2010) made narrower in the peaks as in Abramson (1982).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .concordia import L238, PB6U8, PB7PB6, PB7U5, age_of, concordia_data, tera_wasserburg
from .recognizer import BEST_AGE, ERROR, U8PB6, UPB_AGES, UPB_RATIOS

AGE = {ratio: f"{ratio} age" for ratio in (PB6U8, PB7U5, PB7PB6)}
assert set(AGE.values()) == set(UPB_AGES)


# ── One age for each grain ──────────────────────────────────────────────────────

def has_ages(df: pd.DataFrame) -> bool:
    """Whether grain_ages() finds something to work on, whatever the values."""
    return bool({*AGE.values(), BEST_AGE, "Age", PB6U8, U8PB6, PB7PB6} & set(df.columns))


def grain_ages(df: pd.DataFrame, cutoff: float = 1000.0, discordance: float | None = 10.0) -> pd.DataFrame:
    """
    age, error (1σ, Ma), discordance (%) and kept, on the rows of df.

    The ages of the table, else those of its ratios. cutoff: 206Pb/238U age (Ma) from which
    207Pb/206Pb is taken instead. discordance: the most allowed between 206Pb/238U and 207Pb/206Pb
    above the cutoff, 207Pb/235U below, either way; None keeps every grain. A table with a
    single age ("Best age", "Age") gives it as it is.
    """
    if not has_ages(df):
        raise ValueError("Ages or U-Pb ratios are required")
    nothing = pd.Series(np.nan, index=df.index)

    def column(name):
        return df[name].astype(float) if name in df else nothing

    ages = {ratio: column(name).where(lambda v: v > 0) for ratio, name in AGE.items()}
    errors = {ratio: column(name + ERROR) / 2 for ratio, name in AGE.items()}
    if set(UPB_RATIOS) & set(df.columns):
        for ratio, (found, error) in _ages_of_ratios(df).items():
            errors[ratio] = errors[ratio].where(ages[ratio].notna(), error)
            ages[ratio] = ages[ratio].fillna(found)
    t68, t75, t76 = (ages[ratio] for ratio in (PB6U8, PB7U5, PB7PB6))
    old = (t68 >= cutoff) & t76.notna() | t68.isna()
    age = t76.where(old, t68)
    error = errors[PB7PB6].where(old, errors[PB6U8])
    apart = 100 * (1 - t68 / t76.where(old, t75))
    for name in (BEST_AGE,) if age.notna().any() or BEST_AGE in df else (BEST_AGE, "Age"):
        error = error.where(age.notna(), column(name + ERROR) / 2)
        age = age.fillna(column(name).where(lambda v: v > 0))
    kept = age.notna() & (True if discordance is None else ~(apart.abs() > discordance))
    return pd.DataFrame({"age": age, "error": error.where(error > 0), "discordance": apart, "kept": kept})


def _ages_of_ratios(df) -> dict:
    """{ratio: (ages, their errors at 1σ, NaN when the table gives none)}"""
    try:
        points = concordia_data(df)
        values = {PB6U8: points["y"], PB7U5: points["x"], PB7PB6: points["v"]}
        sigmas = {PB6U8: points["sy"], PB7U5: points["sx"], PB7PB6: points["sv"]}
        sigmas = {ratio: s.where(points["given"]) for ratio, s in sigmas.items()}
    except ValueError:                                           # a single ratio
        values = {ratio: df[ratio].astype(float) for ratio in AGE if ratio in df}
        if U8PB6 in df:
            values.setdefault(PB6U8, 1 / df[U8PB6].astype(float).where(lambda v: v > 0))
        sigmas = {ratio: df[ratio + ERROR] / 2 if ratio + ERROR in df else df.index.to_series() * np.nan for ratio in values}
    out = {}
    for ratio, value in values.items():
        age = age_of(ratio, value)
        if ratio == PB7PB6:
            speed = (tera_wasserburg(age + 0.5)[1] - tera_wasserburg(np.maximum(age - 0.5, 1e-3))[1])
        else:
            speed = (age_of(ratio, value * 1.0001) - age) / (value * 0.0001)
            speed = 1 / speed
        out[ratio] = pd.Series(age, index=df.index), sigmas[ratio] / np.abs(speed)
    return out


# ── Their distribution ──────────────────────────────────────────────────────────

def best_bandwidth(ages, steps: int = 2 ** 12) -> float:
    """
    Bandwidth (Ma) of Botev, Grotowski & Kroese (2010), that does not suppose a single peak;
    the rule of Silverman where it has no solution, with a few grains.
    """
    from scipy.fft import dct                    # 10 MB that a browser only loads for this
    from scipy.optimize import brentq

    ages = np.asarray(ages, float)
    n, extent = len(np.unique(ages)), np.ptp(ages)
    if n < 2:
        return max(0.02 * float(ages[0]), 1e-3)
    low, wide = ages.min() - extent / 10, 1.2 * extent
    counts = np.histogram(ages, bins=steps, range=(low, low + wide))[0] / len(ages)
    squares = np.arange(1, steps, dtype=float) ** 2
    power = (dct(counts, type=2)[1:] / 2) ** 2

    def functional(s, time):
        return 2 * np.pi ** (2 * s) * np.sum(squares ** s * power * np.exp(-squares * np.pi ** 2 * time))

    def gap(time):
        found = functional(7, time)
        for s in range(6, 1, -1):
            odd = np.prod(np.arange(1, 2 * s, 2)) / np.sqrt(2 * np.pi)
            following = (2 * (1 + 0.5 ** (s + 0.5)) / 3 * odd / (n * found)) ** (2 / (3 + 2 * s))
            found = functional(s, following)
        return time - (2 * n * np.sqrt(np.pi) * found) ** -0.4

    with np.errstate(all="ignore"):
        times = np.geomspace(1e-9, 0.1, 60)
        gaps = np.array([gap(time) for time in times])
        change = np.flatnonzero((gaps[:-1] < 0) & (gaps[1:] >= 0) & np.isfinite(gaps[:-1]) & np.isfinite(gaps[1:]))
        if len(change) and n >= 10:
            return float(np.sqrt(brentq(gap, times[change[0]], times[change[0] + 1])) * wide)
    quarters = np.subtract(*np.percentile(ages, [75, 25])) / 1.34
    return float(0.9 * min(s for s in (ages.std(ddof=1), quarters) if s > 0) * len(ages) ** -0.2)


def density(ages, at, width, adaptive: bool | None = None) -> np.ndarray:
    """
    Sum of the normal laws of the ages, at the ages `at`; its area is 1. width: the bandwidth, the
    same for all, or the errors of the ages, one each (probability density plot).
    adaptive: narrower where the grains are many (by default with a single width)
    """
    ages, at = np.asarray(ages, float), np.asarray(at, float)
    each = np.ndim(width) > 0
    widths = np.broadcast_to(np.asarray(width, float), ages.shape)

    def total(places, widths):
        out = np.empty(len(places))
        for i in range(0, len(places), 500):                     # not all at once: a browser has little memory
            z = (places[i:i + 500, None] - ages) / widths
            out[i:i + 500] = np.mean(np.exp(-z ** 2 / 2) / widths, axis=1)
        return out / np.sqrt(2 * np.pi)

    if not each if adaptive is None else adaptive:
        pilot = total(ages, widths)
        widths = widths * np.sqrt(np.exp(np.mean(np.log(pilot))) / pilot)
    return total(at, widths)


def peaks(grid, curve, most: int = 6) -> list[float]:
    """Ages of the tops that stand out by a twentieth of the highest, the highest first."""
    from scipy.signal import find_peaks

    curve = np.asarray(curve, float)
    tops, _ = find_peaks(np.pad(curve, 1), prominence=0.05 * curve.max())
    tops = sorted(tops - 1, key=lambda i: -curve[i])[:most]
    return [float(grid[i]) for i in tops]
