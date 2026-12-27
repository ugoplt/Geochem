"""
U-Pb ages: concordia, discordia and its two intercepts, concordia age.

Decay constants: Jaffey et al. (1971). 238U/235U = 137.818: Hiess et al. (2012).
Line with correlated errors: York et al. (2004). Concordia age: Ludwig (1998),
doi:10.1016/S0016-7037(98)00059-3.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .isochron import york
from .recognizer import CORRELATION, ERROR, PB6U8, PB7PB6, PB7U5, U8PB6

L238, L235 = 1.55125e-4, 9.8485e-4      # per Ma
U_RATIO = 137.818
OLDEST = 4567                           # Ma: the Earth has no older intercept
_FIRST, _LAST = -1000, 5000             # ages where the intercepts are looked for; below 0 is within the error of 0


def wetherill(age):
    """207Pb/235U and 206Pb/238U of the concordia at this age (Ma)."""
    age = np.asarray(age, float)
    return np.expm1(L235 * age), np.expm1(L238 * age)


def tera_wasserburg(age):
    """238U/206Pb and 207Pb/206Pb of the concordia at this age (Ma)."""
    x, y = wetherill(age)
    return 1 / y, x / y / U_RATIO


def age_of(ratio: str, value):
    """Age (Ma) of a ratio, NaN when it has none."""
    value = np.asarray(value, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        if ratio == PB6U8:
            return np.log1p(np.where(value > 0, value, np.nan)) / L238
        if ratio == U8PB6:
            return np.log1p(np.where(value > 0, 1 / value, np.nan)) / L238
        if ratio == PB7U5:
            return np.log1p(np.where(value > 0, value, np.nan)) / L235
    low, high = np.full(value.shape, 1e-3), np.full(value.shape, float(_LAST))
    possible = (value > tera_wasserburg(1e-3)[1]) & (value < tera_wasserburg(_LAST)[1])
    for _ in range(60):                                          # grows with the age: halve the interval
        middle = (low + high) / 2
        above = tera_wasserburg(middle)[1] > value
        low, high = np.where(above, low, middle), np.where(above, middle, high)
    return np.where(possible, (low + high) / 2, np.nan)


# ── The points ──────────────────────────────────────────────────────────────────

def concordia_data(df: pd.DataFrame, error_68: float = 2.0, error_76: float = 1.0) -> pd.DataFrame:
    """
    The points on both concordias, whichever two of the ratios the table gives. Same rows as df.

    x, y : 207Pb/235U, 206Pb/238U; sx, sy, r : their errors at 1σ and correlation
    u, v : 238U/206Pb, 207Pb/206Pb; su, sv, q : the same
    given : whether the errors come from the table
    error_68, error_76 : in % at 2σ, where the table gives none

    Without a correlation in the table, it comes from the errors of the three ratios; with
    two, those of 206Pb/238U and 207Pb/206Pb are taken as independent.
    """
    nothing = pd.Series(np.nan, index=df.index)

    def ratio(name):
        values = df[name].astype(float) if name in df else nothing
        values = values.where(values > 0)
        error = df[name + ERROR].astype(float) if name + ERROR in df else nothing
        return values, error.where(error > 0) / values / 2       # relative, at 1σ

    def correlation(name):
        values = df[name + CORRELATION].astype(float) if name + CORRELATION in df else nothing
        return values.where(values.abs() < 1)

    (r68, e68), (r86, e86), (r75, e75), (r76, e76) = map(ratio, (PB6U8, U8PB6, PB7U5, PB7PB6))
    r68, e68 = r68.fillna(1 / r86), e68.fillna(e86)
    r68 = r68.fillna(r75 / r76 / U_RATIO)
    r76 = r76.fillna(r75 / r68 / U_RATIO)
    r75 = r75.fillna(r76 * r68 * U_RATIO)
    if not any((r68.notna() & r76.notna()).values):
        found = [name for name in (PB6U8, U8PB6, PB7U5, PB7PB6) if name in df]
        if len(found) < 2 or set(found) == {PB6U8, U8PB6}:
            raise ValueError(f"Two U-Pb ratios are required: {PB6U8} (or {U8PB6}) with {PB7U5} or {PB7PB6}")
    given = e68.notna() & (e75.notna() | e76.notna())
    e68 = e68.fillna(error_68 / 200)
    direct, inverse = correlation(PB6U8), correlation(U8PB6)

    # c: covariance of ln(206/238) and ln(207/206), as 207/235 is their product
    alone = e76.isna() & e75.notna()                             # nothing but the errors of 207/235 and 206/238
    known = direct.fillna((e68 / e75).clip(upper=0.95).where(alone))
    c = known * e75 * e68 - e68 ** 2
    e76 = e76.fillna(np.sqrt((e75 ** 2 + e68 ** 2 - 2 * known * e75 * e68).clip(lower=1e-12)))
    e76 = e76.fillna(error_76 / 200)
    c = c.fillna(-inverse * e68 * e76).fillna((e75 ** 2 - e68 ** 2 - e76 ** 2) / 2).fillna(0)
    limit = 0.99 * e68 * e76
    c = c.clip(-limit, limit)
    e75 = e75.fillna(np.sqrt(e68 ** 2 + e76 ** 2 + 2 * c))
    r = direct.fillna(((e68 ** 2 + c) / (e68 * e75)).clip(-0.999, 0.999))
    return pd.DataFrame({"x": r75, "sx": r75 * e75, "y": r68, "sy": r68 * e68, "r": r,
                         "u": 1 / r68, "su": e68 / r68, "v": r76, "sv": r76 * e76,
                         "q": inverse.fillna(-c / (e68 * e76)), "given": given})


def usable_points(data: pd.DataFrame) -> pd.DataFrame:
    return data[data[["x", "sx", "y", "sy", "r"]].notna().all(axis=1)]


# ── Discordia ───────────────────────────────────────────────────────────────────

@dataclass
class Discordia:
    n: int
    upper: float            # Ma, NaN when the line meets the concordia after 4567 Ma, or never
    upper_error: float      # half of the 95 % interval, like the others
    lower: float            # below 0 within its error: lead lost recently
    lower_error: float
    common: float           # 207Pb/206Pb without uranium: the common lead, when it is what mixes with the old one
    common_error: float
    mswd: float
    scattered: bool         # the points leave the line by more than their errors
    slope: float            # of the line on the concordia of Wetherill
    intercept: float


def fit_discordia(data: pd.DataFrame) -> Discordia | None:
    """
    The line through the points of concordia_data() and where it meets the concordia, or None
    with fewer than 3 different points. The errors of the decay constants are not included.
    """
    from scipy.stats import chi2, norm, t        # 10 MB that a browser only loads for this

    points = usable_points(data)
    if len(points) < 3 or np.ptp(points["x"]) == 0:
        return None
    line = york(*(points[c] for c in ("x", "sx", "y", "sy", "r")))
    scattered = bool(chi2.sf(line.mswd * line.df, line.df) < 0.05)
    width = t.ppf(0.975, line.df) * line.mswd ** 0.5 if scattered else norm.ppf(0.975)

    def gap(age):
        x, y = wetherill(age)
        return line.intercept + line.slope * x - y

    ages = np.linspace(_FIRST, _LAST, 6001)
    above = gap(ages) > 0
    found = {"lower": (np.nan, np.nan), "upper": (np.nan, np.nan)}
    for i in np.flatnonzero(above[1:] != above[:-1]):
        low, high = ages[i], ages[i + 1]
        for _ in range(50):
            middle = (low + high) / 2
            low, high = (middle, high) if (gap(middle) > 0) == above[i] else (low, middle)
        x, y = wetherill(low)
        spread = np.hypot(line.level_se, (x - line.center) * line.slope_se)
        error = spread / abs(line.slope * L235 * (1 + x) - L238 * (1 + y))
        # between the two intercepts the concordia is above the line
        found["lower" if above[i] else "upper"] = (low, width * error)
    if found["upper"][0] > OLDEST:
        found["upper"] = (np.nan, np.nan)
    common = 1 / line.slope / U_RATIO if line.slope > 0 else np.nan
    return Discordia(n=len(points), upper=found["upper"][0], upper_error=found["upper"][1],
                     lower=found["lower"][0], lower_error=found["lower"][1],
                     common=common, common_error=width * common * line.slope_se / line.slope if line.slope > 0 else np.nan,
                     mswd=line.mswd, scattered=scattered, slope=line.slope, intercept=line.intercept)


# ── Concordia age ───────────────────────────────────────────────────────────────

@dataclass
class ConcordiaAge:
    n: int
    age: float
    age_error: float        # half of the 95 % interval
    mswd: float             # of concordance and equivalence together
    on_curve: bool          # the mean of the points is on the concordia (χ² test at 5 %)
    scattered: bool         # the points differ from one another by more than their errors

    @property
    def concordant(self) -> bool:
        return self.on_curve and not self.scattered


def concordia_age(data: pd.DataFrame) -> ConcordiaAge | None:
    """The single age closest to all the points (Ludwig 1998), and whether they allow it."""
    from scipy.stats import chi2, norm, t

    points = usable_points(data)
    if points.empty:
        return None
    x, sx, y, sy, r = (points[c].to_numpy(float) for c in ("x", "sx", "y", "sy", "r"))
    weights = np.linalg.inv(np.stack([np.stack([sx ** 2, r * sx * sy], 1), np.stack([r * sx * sy, sy ** 2], 1)], 1))
    places = np.stack([x, y], 1)
    total = weights.sum(axis=0)
    mean = np.linalg.solve(total, np.einsum("nij,nj->i", weights, places))

    def misfit(place):
        return float(np.einsum("ni,nij,nj->", places - place, weights, places - place))

    age = float(np.clip(np.median(age_of(PB6U8, y)), 0.01, _LAST))
    for _ in range(100):
        here = np.array(wetherill(age))
        speed = np.array([L235, L238]) * (1 + here)              # how fast the curve goes by
        step = speed @ total @ (mean - here) / (speed @ total @ speed)
        age = float(np.clip(age + step, age / 2, 2 * age))
        if abs(step) < 1e-9 * age:
            break
    n, among = len(points), misfit(mean)
    together = misfit(np.array(wetherill(age)))
    free = 2 * n - 1
    mswd = together / free
    scattered = bool(n > 1 and chi2.sf(together, free) < 0.05)
    width = t.ppf(0.975, free) * mswd ** 0.5 if scattered else norm.ppf(0.975)
    return ConcordiaAge(n=n, age=age, age_error=width * (speed @ total @ speed) ** -0.5, mswd=mswd,
                        on_curve=bool(chi2.sf(max(together - among, 0), 1) >= 0.05), scattered=scattered)
