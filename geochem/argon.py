"""
40Ar/39Ar step heating: the steps of an export, the age of their plateau, their integrated age and their inverse isochron.

Plateau: Schaen et al. (2021), at least five consecutive steps with more than half of the 39Ar, ages that agree within
their errors and do not slope; three steps are enough in Fleck et al. (1977). Line: York et al. (2004).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from math import erfc, exp, lgamma, log, sqrt

import numpy as np
import pandas as pd

from .isochron import Line, york
from .recognizer import _coerce_numeric

# 40Ar/36Ar of the air, and decay constant of 40K (per year)
AIR = {"lee2006": 298.56, "nier1950": 295.5}
DECAY = {"min2000": 5.463e-10, "steiger1977": 5.543e-10}
LEAST, SHARE = 5, 0.5                    # steps, part of the 39Ar
FEWEST = 3                               # steps of a run

_SMALL = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹−", "0123456789-")
_39 = r"(?:ar\s?39|39\s?ar|39)\s?(?:\(?k\)?)?"
_36 = r"(?:ar\s?36|36\s?ar|36)\s?(?:\((?:a|t|atm|air)\))?"
_40 = r"(?:ar\s?40|40\s?ar|40)\s?(?:\((?:a\s?\+\s?r|r\s?\+\s?a|t|tot(?:al)?)\))?"
_UNIT = r"(?:\s*[\(\[]?\s*(?:fa|v|volts?|na|cps|mol(?:es)?|10\^?-?\d+\s?mol|%)\s*[\)\]]?)?"
_NAMES = {name: re.compile(pattern) for name, pattern in {
    "age": r"(?:apparent |step )?age(?:\s*[\(\[]?(?:ma|ka)[\)\]]?)?",
    "gas": rf"{_39}(?: released)?{_UNIT}|mol(?:es)?\s?{_39}",
    "x": rf"(?:isoch\s?)?{_39}\s?(?:over|/)\s?{_40}", "y": rf"(?:isoch\s?)?{_36}\s?(?:over|/)\s?{_40}",
    "between": rf"(?:isoch\s?)?i?{_39}\s?(?:over|/)\s?{_36}",
    "j": r"j(?:[\s-]?value)?(?:abs)?",
}.items()}
_RUN = re.compile(r"(?:run|argon|lab|analysis|step)[\s_]*(?:id|no|n°|#|number)?|experiment|identifier", re.I)
_LETTERED = re.compile(r"^(.*\d)[-_ ]?([A-Za-z]{1,2})$")
_STEP = re.compile(r"\bstep\b|temp|power|pwr|laser|watt|palier", re.I)
_ERROR = re.compile(r"[12]?\s?σ|±|\+/-|\b(?:er|err|error|unc|uncertainty|sigma|sd|se|stdev|[12]\s?s(?:igma|e|d)?)\b")
_PERCENT = re.compile(r"\bpct\b|%")
_ASIDE = re.compile(r"\bj\b|full|external|bkgd|blank|moles? er")


@dataclass
class Plateau:
    first: int               # of the steps of the run, in their order
    last: int
    age: float               # Ma
    error: float             # half of the 95 % interval
    mswd: float
    share: float             # of the 39Ar

    @property
    def n(self) -> int:
        return self.last - self.first + 1


@dataclass
class Inverse:
    n: int
    age: float               # Ma
    age_error: float         # half of the 95 % interval, like the next one
    trapped: float           # 40Ar/36Ar
    trapped_error: float
    mswd: float
    scattered: bool
    line: Line


def _words(header) -> str:
    return re.sub(r"\s+", " ", str(header).translate(_SMALL).lower().replace("_", " ")).strip()


def _held(df: pd.DataFrame) -> dict[str, tuple[str, float, bool]]:
    """{"age", "age error", "gas", "x", "x error"...: (header, by how much to multiply it, whether it is a percentage)}."""
    held, before = {}, None
    for header in df.columns:
        text = _words(header)
        fault = _ERROR.search(text)
        if not fault:
            name = next((n for n, pattern in _NAMES.items() if pattern.fullmatch(text)), None)
            if name and name not in held:
                held[name] = (header, 1e-3 if name == "age" and "ka" in text else 1, False)
            before = name
            continue
        if _ASIDE.search(text) and not text.startswith("j"):
            continue
        percent = bool(_PERCENT.search(text))
        bare = _ERROR.sub(" ", _PERCENT.sub(" ", text))
        bare = re.sub(r"\s+", " ", re.sub(r"\(\s*\)", " ", re.sub(r"\bi(?=ar|\d)", "", bare))).strip()
        name = next((n for n, pattern in _NAMES.items() if pattern.fullmatch(bare)), None) or (before if bare in ("", "ma", "(ma)", "ka", "(ka)") else None)
        if name and f"{name} error" not in held:
            factor = (0.5 if re.search(r"\b2|±\s?2", text) else 1) * (1e-3 if name == "age" and "ka" in text else 1)
            held[f"{name} error"] = (header, factor, percent)
    return held


def _runs(df: pd.DataFrame) -> pd.Series | None:
    """The run each step belongs to: "2718-01C" is the third step of 2718-01."""
    for header in df.columns:
        if _RUN.fullmatch(_words(header)):
            split = df[header].astype(str).str.strip().str.extract(_LETTERED)
            if split[0].notna().mean() > 0.5:
                return split[0]
            if any(_STEP.search(_words(c)) for c in df.columns if c != header):
                return df[header].where(df[header].notna()).astype(str)
    if "Sample" in df and any(_STEP.search(_words(c)) for c in df.columns if c != "Sample"):
        return df["Sample"].where(df["Sample"].notna()).astype(str)
    return None


def argon_columns(df: pd.DataFrame) -> list[str]:
    """The headers of the steps of a table, none when it has no step heating."""
    held = _held(df)
    if not {"age", "gas"} <= set(held):
        return []
    return [*dict.fromkeys(header for header, _, _ in held.values()), *[c for c in df.columns if _RUN.fullmatch(_words(c)) or _STEP.search(_words(c))]]


def steps(df: pd.DataFrame) -> pd.DataFrame:
    """
    run, age, error (Ma), gas (39Ar), x = 39Ar/40Ar, sx, y = 36Ar/40Ar, sy, r, j, j_error on the rows of df, errors at 1σ.
    Runs with fewer than three steps, the total fusions, are left out: their run is missing.
    """
    held, runs = _held(df), _runs(df)
    if gone := [said for name, said in (("age", "ages"), ("age error", "their errors"), ("gas", "39Ar")) if name not in held]:
        raise ValueError(f"Step heating: {', '.join(gone)} required")
    if runs is None:
        raise ValueError("Step heating: a column that names the steps required")

    def column(name):
        if name not in held:
            return pd.Series(np.nan, df.index)
        header, factor, _ = held[name]
        values = df[header] if pd.api.types.is_numeric_dtype(df[header]) else _coerce_numeric(df[header], file_comma="decimal")
        return values.astype(float).where(lambda v: v > -9998) * factor

    def error(name, of):
        found = column(f"{name} error").abs()
        return found * of.abs() / 100 if held.get(f"{name} error", (0, 0, False))[2] else found

    age, x, y, j = map(column, ("age", "x", "y", "j"))
    out = pd.DataFrame({"run": runs, "age": age, "error": error("age", age), "gas": column("gas").clip(lower=0), "x": x, "sx": error("x", x), "y": y, "sy": error("y", y),
                        "j": j, "j_error": error("j", j)})
    # 39/40 and 36/40 share their 40Ar: the error of 39/36 says how much
    a, b, c = out["sx"] / x.abs(), out["sy"] / y.abs(), column("between error").abs() / 100
    out["r"] = ((a ** 2 + b ** 2 - c ** 2) / (2 * a * b)).clip(-0.999, 0.999).fillna(0.0)
    whole = out[["age", "error", "gas"]].notna().all(axis=1) & (out["error"] > 0)
    counted = out["run"].where(whole).map(out["run"][whole].value_counts())
    out["run"] = out["run"].where(counted >= FEWEST)
    if out["run"].isna().all():
        raise ValueError(f"Step heating: at least {FEWEST} steps of the same run required")
    return out


def released(own: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Where each step of a run starts and ends, in part of the 39Ar released."""
    ends = own["gas"].to_numpy(float).cumsum() / own["gas"].sum()
    return np.concatenate([[0], ends[:-1]]), ends


def by_chance(chi: float, free: int) -> float:
    """Probability of a χ² at least this high. Without scipy, 10 MB that a browser does not have to load for a plateau."""
    half = chi / 2
    if half <= 0:
        return 1.0
    odd = free % 2
    return (erfc(sqrt(half)) if odd else 0) + sum(exp((i + odd / 2) * log(half) - half - lgamma(i + odd / 2 + 1)) for i in range(free // 2))


def plateau(own: pd.DataFrame, least: int = LEAST, share: float = SHARE) -> Plateau | None:
    """
    The consecutive steps with the most 39Ar whose ages agree (χ² test at 5 %) and do not slope along the release
    (99 %), at least `least` of them with more than `share` of the 39Ar. None when there are none.
    """
    start, end = released(own)
    age, weight = own["age"].to_numpy(float), 1 / own["error"].to_numpy(float) ** 2
    middle, best = (start + end) / 2, None
    for i in range(len(age)):
        for k in range(i + max(least, 2) - 1, len(age)):
            part, inside = end[k] - start[i], slice(i, k + 1)
            if part <= share or best and part <= best.share:
                continue
            w, t, u = weight[inside], age[inside], middle[inside]
            mean, free = np.average(t, weights=w), k - i
            misfit = np.sum(w * (t - mean) ** 2)
            if by_chance(misfit, free) < 0.05:
                continue
            away = u - np.average(u, weights=w)
            if free > 1 and np.sum(w * away * t) ** 2 / np.sum(w * away ** 2) > 6.63:
                continue
            best = Plateau(i, k, float(mean), float(1.96 / np.sqrt(w.sum())), float(misfit / free), float(part))
    return best


def integrated(own: pd.DataFrame) -> tuple[float, float]:
    """Age of all the gas together, as in a total fusion, and its error at 1σ (Ma)."""
    decay = DECAY["min2000"] * 1e6
    part = (own["gas"] / own["gas"].sum()).to_numpy(float)
    age = np.log1p(np.sum(part * np.expm1(decay * own["age"].to_numpy(float)))) / decay
    return float(age), float(np.sqrt(np.sum((part * own["error"].to_numpy(float)) ** 2)))


def clock(own: pd.DataFrame) -> tuple[float, float, float]:
    """
    (J, decay constant per Ma, 40Ar/36Ar of the air) that the laboratory used: those of AIR and DECAY that give back the
    ages of the table from its ratios. Without J in the table, the J of these ages.
    """
    age, x, y, given = (own[c].to_numpy(float) for c in ("age", "x", "y", "j"))
    best = None
    for air in AIR.values():
        ratio = (1 - air * y) / x
        good = np.isfinite(ratio) & (ratio > 0) & (age > 0)
        if not good.any():
            continue
        weight = own["gas"].to_numpy(float)[good] + 1e-30
        for decay in DECAY.values():
            implied = np.expm1(decay * 1e6 * age[good]) / ratio[good]
            j = given[good] if np.isfinite(given[good]).all() else np.average(implied, weights=weight)
            miss = np.average(np.abs(np.log(implied / j)), weights=weight)
            if best is None or miss < best[0]:
                best = miss, float(np.average(j * np.ones(good.sum()), weights=weight)), decay * 1e6, air
    if best is None:
        raise ValueError("Step heating: steps with radiogenic argon required")
    return best[1:]


def usable(own: pd.DataFrame) -> pd.DataFrame:
    """The steps that can stand on an inverse isochron."""
    return own[(own["x"] > 0) & (own["sx"] > 0) & (own["sy"] > 0) & own["y"].notna()]


def isochron(own: pd.DataFrame) -> Inverse | None:
    """
    Line through 36Ar/40Ar against 39Ar/40Ar: it meets y = 0 where all the argon is radiogenic, which gives the age, and
    x = 0 at the trapped argon. None with fewer than three steps. The error of J is in the one of the age.
    """
    from scipy.stats import chi2, norm, t
    points = usable(own)
    if len(points) < FEWEST or np.ptp(points["x"]) == 0:
        return None
    line = york(*(points[c] for c in ("x", "sx", "y", "sy", "r")))
    if line.slope >= 0 or line.intercept <= 0:
        return None
    j, decay, _ = clock(own)
    scattered = bool(chi2.sf(line.mswd * line.df, line.df) < 0.05)
    width = t.ppf(0.975, line.df) * line.mswd ** 0.5 if scattered else norm.ppf(0.975)
    ratio = -line.slope / line.intercept                                         # 40Ar*/39Ar
    # the slope and the height of the line at its center do not depend on each other
    height = line.intercept + line.slope * line.center
    ratio_se = np.hypot(height * line.slope_se, line.slope * line.level_se) / line.intercept ** 2
    j_error = own["j_error"].median() if own["j_error"].notna().any() else 0
    relative = np.hypot(width * ratio_se / ratio, 1.96 * j_error / j)
    return Inverse(len(points), float(np.log1p(j * ratio) / decay), float(relative * j * ratio / (1 + j * ratio) / decay),
                   1 / line.intercept, float(width * line.intercept_se / line.intercept ** 2), line.mswd, scattered, line)
