"""
Ages of detrital grains and their distribution.

One age for each grain: 206Pb/238U when it is young, 207Pb/206Pb when it is old, none when the
two clocks disagree. Kernel density: Vermeesch (2012), Chemical Geology 312-313, with the
bandwidth of Botev et al. (2010) made narrower in the peaks as in Abramson (1982).
Age of the youngest grains, that bounds the deposit: Dickinson & Gehrels (2009), EPSL 288,
and the maximum likelihood age of Vermeesch (2021), Geoscience Frontiers 12.
"""
from __future__ import annotations

from typing import NamedTuple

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


# ── The youngest grains ─────────────────────────────────────────────────────────

YOUNGEST = ("yc2s", "yc1s", "ysg", "mla")
_CLUSTER = {"yc2s": 3, "yc1s": 2}   # grains, at least
_95 = 1.96


class Youngest(NamedTuple):
    age: float
    error: float               # at 95 %, of the measurements alone
    n: int                     # grains it is made of
    mswd: float | None


def youngest_age(ages, errors, method: str = "yc2s") -> Youngest | None:
    """
    Maximum depositional age (Ma) of a sediment, from the ages of its grains and their errors at 1σ.

    "yc2s": weighted mean of the youngest three grains or more that overlap at 2σ;
    "yc1s": of the youngest two or more that overlap at 1σ;
    "ysg": the youngest single grain; "mla": the maximum likelihood age, of all the grains.
    None when the grains do not give one. Those without an error are not used.
    """
    if method not in YOUNGEST:
        raise ValueError(f"method is one of {', '.join(YOUNGEST)}")
    ages, errors = np.asarray(ages, float), np.asarray(errors, float)
    good = (ages > 0) & (errors > 0) & np.isfinite(ages + errors)
    ages, errors = ages[good], errors[good]
    if method == "ysg":
        if not len(ages):
            return None
        i = np.argmin(ages)
        return Youngest(float(ages[i]), float(_95 * errors[i]), 1, None)
    if len(ages) < _CLUSTER.get(method, 3):
        return None
    if method == "mla":
        age, error = _minimum_age(np.log(ages), errors / ages)
        return Youngest(float(np.exp(age)), float(_95 * error * np.exp(age)), len(ages), None)

    reach = errors * (2 if method == "yc2s" else 1)
    order = np.argsort(ages + reach, kind="stable")              # a vague old grain does not come among the young
    ages, errors, reach = ages[order], errors[order], reach[order]
    for first in range(len(ages) - _CLUSTER[method] + 1):
        apart = ages[first:] - reach[first:] > ages[first] + reach[first]
        n = int(np.argmax(apart)) if apart.any() else len(apart)
        if n >= _CLUSTER[method]:
            here, weights = ages[first:first + n], errors[first:first + n] ** -2.0
            mean = np.sum(weights * here) / weights.sum()
            return Youngest(float(mean), float(_95 / np.sqrt(weights.sum())), n,
                            float(np.sum(weights * (here - mean) ** 2) / (n - 1)))
    return None


# ── Their mean ──────────────────────────────────────────────────────────────────

class Mean(NamedTuple):
    age: float
    error: float               # half of the 95 % interval, of the measurements alone
    mswd: float
    scattered: bool            # the ages leave the mean by more than their errors
    n: int
    kept: np.ndarray           # which of the ages it is made of


def weighted_mean(ages, errors, reject: bool = True) -> Mean | None:
    """
    Mean of the ages, each with the weight 1/σ². errors: at 1σ; ages without one do not count.

    When the scatter is larger than the errors allow (less than 5 % chance), the error grows with
    the square root of the MSWD. reject: leave out by the criterion of Chauvenet, an age so far
    from the median that less than half of such an age is expected in the set. The distance is in
    errors, and in units of the median distance when that one is larger. None below two ages.
    """
    from scipy.stats import chi2, norm, t                        # 10 MB that a browser only loads for this

    ages, errors = np.asarray(ages, float), np.asarray(errors, float)
    kept = (ages > 0) & (errors > 0) & np.isfinite(ages + errors)
    if kept.sum() < 2:
        return None
    if reject and kept.sum() > 2:
        far = np.abs(ages - np.median(ages[kept])) / errors
        usual = max(1.0, 1.4826 * np.median(far[kept]))
        kept &= kept.sum() * 2 * norm.sf(far / usual) >= 0.5
    here, weights = ages[kept], errors[kept] ** -2.0
    n = len(here)
    if n < 2:
        return None
    mean = np.sum(weights * here) / weights.sum()
    mswd = float(np.sum(weights * (here - mean) ** 2) / (n - 1))
    scattered = bool(chi2.sf(mswd * (n - 1), n - 1) < 0.05)
    width = t.ppf(0.975, n - 1) * mswd ** 0.5 if scattered else norm.ppf(0.975)
    return Mean(float(mean), float(width / weights.sum() ** 0.5), mswd, scattered, n, kept)


def _minimum_age(z, s) -> tuple[float, float]:
    """
    The minimum age model with three parameters, on the logarithms of the ages: a share of the
    grains has the minimum age, the others follow a normal law cut below it. Value and error at 1σ.
    """
    from scipy.optimize import minimize
    from scipy.special import log_expit, log_ndtr

    def misfit(parameters):
        least, share, spread = parameters
        spread = np.exp(spread)
        total = spread ** 2 + s ** 2
        # between the two laws, the true age of a grain: (z - least) shrunk by its error, never below 0
        beyond = log_ndtr((z - least) * spread / (s * np.sqrt(total)))
        young = log_expit(share) - np.log(s) - ((z - least) / s) ** 2 / 2
        others = log_expit(-share) + np.log(2) + beyond - np.log(total) / 2 - (z - least) ** 2 / total / 2
        return -np.sum(np.logaddexp(young, others))

    extent = max(np.ptp(z), s.min())
    starts = [(least, share, np.log(extent / cut)) for least in np.quantile(z, [0, 0.05, 0.15, 0.3]) for share in (-2, 0) for cut in (2, 6)]
    found = min((minimize(misfit, start, method="Nelder-Mead", options={"maxiter": 4000, "xatol": 1e-7, "fatol": 1e-9})
                 for start in starts), key=lambda fit: fit.fun).x
    steps = np.diag([0.05 * s.min(), 0.01, 0.01])
    curved = np.array([[(misfit(found + a + b) - misfit(found + a - b) - misfit(found - a + b) + misfit(found - a - b))
                        / (4 * a.max() * b.max()) for b in steps] for a in steps])
    try:
        variance = np.linalg.inv(curved)[0, 0] if np.all(np.linalg.eigvalsh(curved) > 0) else 1 / curved[0, 0]
    except np.linalg.LinAlgError:
        variance = 1 / curved[0, 0]
    # grains of one age say nothing of the others: the weighted mean bounds the error from below
    return found[0], float(np.sqrt(max(variance, 1 / np.sum(s ** -2.0))))
