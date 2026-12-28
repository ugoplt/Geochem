"""
Hafnium isotopes of zircons: εHf at the age of the grain, and when its source left the mantle.

A zircon takes much Hf and almost no Lu: it keeps the 176Hf/177Hf of the magma where it grew. Above
the chondrites, that magma came from the depleted mantle or from a crust that had just left it;
below, from an old crust.

Decay constant of Söderlund et al. (2004), chondrites of Bouvier et al. (2008), depleted mantle of
Griffin et al. (2000), average continental crust of Griffin et al. (2002).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .initial import EARTH_AGE, growth
from .quality import PLAUSIBLE_RANGES
from .recognizer import BEST_AGE, ERROR, HF, LU_HF, MEASURED
from .spectrum import grain_ages, has_ages

LAMBDA_176LU = 1.867e-11                                    # per year
CHUR_HF, CHUR_LU = 0.282785, 0.0336
MANTLE_HF, MANTLE_LU = 0.28325, 0.0384
CRUST_LU = 0.015


def chondrites(age):
    return CHUR_HF - CHUR_LU * growth(LAMBDA_176LU, age)


def epsilon_hf(ratio, age=0):
    """Deviation of an initial 176Hf/177Hf from the chondrites of the same age (Ma), in parts per 10,000."""
    return (ratio / chondrites(age) - 1) * 1e4


def mantle(age):
    """εHf of the depleted mantle at this age (Ma)."""
    return epsilon_hf(MANTLE_HF - MANTLE_LU * growth(LAMBDA_176LU, age), age)


def crust(age, extracted):
    """εHf at this age of a crust that left the depleted mantle at `extracted` (Ma)."""
    then, now = growth(LAMBDA_176LU, extracted), growth(LAMBDA_176LU, age)
    return epsilon_hf(MANTLE_HF - MANTLE_LU * then + CRUST_LU * (then - now), age)


def _age(growths):
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.log1p(growths) / LAMBDA_176LU / 1e6


def mantle_age(ratio, lutetium):
    """Model age T_DM (Ma), from the measured ratios: when the grain itself would have had the ratio of the mantle."""
    return _age((MANTLE_HF - ratio) / (MANTLE_LU - lutetium))


def crustal_age(epsilon, age):
    """Two-stage model age T_DM2 (Ma): when the crust that melted at `age` left the mantle. NaN above the mantle."""
    start = (epsilon / 1e4 + 1) * chondrites(age)
    extracted = _age((MANTLE_HF - start - CRUST_LU * growth(LAMBDA_176LU, age)) / (MANTLE_LU - CRUST_LU))
    return np.where(extracted >= np.asarray(age) - 1e-6, extracted, np.nan)[()]


def has_hafnium(df: pd.DataFrame) -> bool:
    return bool({HF, "eHf"} & set(df.columns))


def _ages(df) -> pd.DataFrame:
    """Age of each grain and its error at 1σ: the one its author kept, else from U-Pb, else "Age"."""
    nothing = pd.Series(np.nan, index=df.index)
    out = pd.DataFrame({"age": nothing, "error": nothing})
    dated = grain_ages(df, discordance=None) if has_ages(df.drop(columns="Age", errors="ignore")) else None
    for name in (BEST_AGE, None, "Age"):
        if name is None:
            found, error = (dated["age"], dated["error"]) if dated is not None else (nothing, nothing)
        elif name in df:
            found, error = df[name].astype(float), df[name + ERROR] / 2 if name + ERROR in df else nothing
        else:
            continue
        found = found.where(found.between(0, EARTH_AGE))
        out["error"] = out["error"].where(out["age"].notna(), error)
        out["age"] = out["age"].fillna(found)
    return out


def hafnium(df: pd.DataFrame, initial=()) -> pd.DataFrame:
    """
    age, age_error, value: εHf at this age, error, tdm and tdm2 (Ma), on the rows of df. Errors at 1σ.

    initial : columns already at the age of the grain (RecognizedDataset.initial). A measured
              ratio is corrected for the Lu of the grain; without 176Lu/177Hf, only what is
              already initial can be used. ValueError when a column is missing.
    """
    if not has_hafnium(df):
        raise ValueError(f"{HF} or εHf(t) is required")
    if not {BEST_AGE, "Age"} & set(df.columns) and not has_ages(df):
        raise ValueError("The age of each grain is required")
    nothing = pd.Series(np.nan, index=df.index)
    ages = _ages(df)
    age = ages["age"]
    low, high = PLAUSIBLE_RANGES[HF]                           # a table may hold 0 where the calculation failed
    ratio = {name: v.where(v.between(low, high)) for name in (HF, HF + MEASURED) if name in df for v in (df[name].astype(float),)}
    measured = ratio.get(HF + MEASURED, nothing if HF in initial else ratio.get(HF, nothing))
    lutetium = df.get(LU_HF, nothing).astype(float)
    if HF not in initial and "eHf" not in initial and LU_HF not in df:
        raise ValueError(f"{LU_HF} is required, or a column εHf(t)")
    start = ratio.get(HF, nothing) if HF in initial else nothing
    value = epsilon_hf(start.fillna(measured - lutetium * growth(LAMBDA_176LU, age)), age)
    if "eHf" in initial and "eHf" in df:
        value = value.fillna(df["eHf"].astype(float))
    value = value.where(age.notna())
    error = df[HF + ERROR] / 2 / chondrites(age) * 1e4 if HF + ERROR in df else nothing
    return pd.DataFrame({"age": age, "age_error": ages["error"], "value": value, "error": error.where(value.notna()),
                         "tdm": mantle_age(measured, lutetium), "tdm2": crustal_age(value, age)}, index=df.index)
