"""
Nd model ages: when the crust that a rock comes from left the depleted mantle.

Depleted mantle of DePaolo (1981): εNd = 0.25 T² - 3 T + 8.5, T in billions of years.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .initial import CHUR_143ND_144ND, CHUR_147SM_144ND, EARTH_AGE, LAMBDA_147SM, ND, SM_ND, epsilon_nd, growth, sm_nd
from .recognizer import MEASURED

CRUST_SM = 0.118          # 147Sm/144Nd of the average continental crust, 40 % less than the chondrites
MAX_SM = 0.165            # above, a rock hardly leaves the line of the mantle, and its model age says nothing

_STEP = 10.0             # Ma, straight lines in between


def mantle(age):
    """εNd of the depleted mantle at this age (Ma)."""
    ga = np.asarray(age, float) / 1e3
    return 0.25 * ga ** 2 - 3 * ga + 8.5


def _left(ratio_at):
    """The first age (Ma) at which each 143Nd/144Nd, followed back in time, is that of the mantle. NaN when it never is."""
    ages = np.arange(0, EARTH_AGE + _STEP, _STEP)
    gap = np.stack([epsilon_nd(ratio_at(age), age) - mantle(age) for age in ages])
    crossed = (gap[:-1] < 0) & (gap[1:] >= 0)
    first = crossed.argmax(axis=0)
    rows = np.arange(gap.shape[1])
    low, high = gap[first, rows], gap[first + 1, rows]
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(crossed.any(axis=0), _STEP * (first + low / (low - high)), np.nan)


def model_ages(df: pd.DataFrame, initial=()) -> pd.DataFrame:
    """
    value: εNd at the age of the rock ("Age", Ma), tdm: from its own Sm/Nd, tdm2: as if it had been an
    average crust before that age. NaN where something is missing, ValueError without any Nd isotope.

    initial : columns already at the age of the rock (RecognizedDataset.initial)
    """
    nothing = pd.Series(np.nan, index=df.index)
    if not {ND, "eNd"} & set(df):
        raise ValueError(f"{ND} or εNd(t) is required")
    ratio = df.get(ND + MEASURED, nothing if ND in initial else df.get(ND, nothing)).astype(float)
    ratio = ratio.where(ratio.between(0.50, 0.52))
    samarium = df.get(SM_ND, nothing).astype(float)
    if {"Sm", "Nd"} <= set(df):
        samarium = samarium.fillna(sm_nd(df["Sm"], df["Nd"].where(df["Nd"] > 0)))
    age = df.get("Age", nothing).astype(float)
    age = age.where(age.between(0, EARTH_AGE))
    start = ratio - samarium * growth(LAMBDA_147SM, age)
    if ND in initial and ND in df:
        start = df[ND].astype(float).fillna(start)
    value = epsilon_nd(start, age)
    if "eNd" in initial and "eNd" in df:
        value = value.fillna(df["eNd"].astype(float).where(age.notna()))
    then = growth(LAMBDA_147SM, age)
    start = (1 + value / 1e4) * (CHUR_143ND_144ND - CHUR_147SM_144ND * then)
    own = samarium.where(samarium < MAX_SM)
    tdm = _left(lambda t: (ratio - own * growth(LAMBDA_147SM, t)).to_numpy())
    tdm2 = _left(lambda t: (start - CRUST_SM * (growth(LAMBDA_147SM, t) - then)).to_numpy())
    return pd.DataFrame({"value": value, "tdm": tdm, "tdm2": np.where(tdm2 >= age, tdm2, np.nan)}, index=df.index)
