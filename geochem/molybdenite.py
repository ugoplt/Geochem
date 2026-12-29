"""
Molybdenite dated by Re-Os: its contents of 187Re and 187Os.

It takes Re and next to no Os when it grows: all its 187Os comes from 187Re, and each analysis has its age.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .initial import EARTH_AGE, LAMBDA_187RE
from .recognizer import _coerce_numeric
from .units import TO_PPM, clean_text, split_unit

SYSTEM = "Re-Os (molybdenite)"
RE, OS = "187Re (ppm)", "187Os (ppb)"
# 187Re in the mass of Re: 62.60 % of the atoms (IUPAC)
_SHARE = 0.6260 * 186.95575 / 186.207

_HEADERS = {RE: re.compile(r"(?:187\s*re|re[\s_-]*187)$"), OS: re.compile(r"(?:187\s*os|os[\s_-]*187)[\s_]*(?:\*|r|rad(?:iogenic|iog[eé]nique)?)?$")}
_ERROR = re.compile(r"(?:^|[^a-z])(?:[12]\s*[sσ]|sd|se|err)|±|σ")


def _found(df, which) -> tuple[pd.Series, pd.Series] | None:
    """The contents and their error at 2σ (NaN where the table gives none), in ppm for Re and ppb for Os."""
    columns = list(df.columns)
    for place, header in enumerate(columns):
        name, unit = split_unit(header)
        if unit not in TO_PPM or not _HEADERS[which].fullmatch(name.strip(" _")):
            continue
        factor = TO_PPM[unit] * (1 if which == RE else 1e3)
        values = _coerce_numeric(df[header], file_comma="decimal")
        error = pd.Series(np.nan, index=df.index)
        beside = clean_text(columns[place + 1]) if place + 1 < len(columns) else ""
        if _ERROR.search(beside) and not re.search(r"re|os", re.sub(r"error|erreur", "", beside)):
            error = _coerce_numeric(df[columns[place + 1]], file_comma="decimal").abs() * (2 if re.search(r"1\s*[sσ]", beside) else 1)
            error = error * values / 100 if "%" in beside else error
        return values.astype(float) * factor, error.astype(float) * factor
    return None


def molybdenite_columns(df: pd.DataFrame) -> list[str]:
    """The headers that hold these contents, and their errors."""
    kept = []
    for place, header in enumerate(df.columns):
        if any(pattern.fullmatch(split_unit(header)[0].strip(" _")) for pattern in _HEADERS.values()):
            kept += [header, *(c for c in df.columns[place + 1:place + 2] if _ERROR.search(clean_text(c)))]
    return list(dict.fromkeys(kept))


def contents(df: pd.DataFrame) -> pd.DataFrame:
    """re, os, and their errors at 2σ (re_error, os_error). ValueError when a column is missing."""
    osmium = _found(df, OS)
    rhenium = _found(df, RE) or ((df["Re"].astype(float) * _SHARE, pd.Series(np.nan, index=df.index)) if "Re" in df else None)
    if osmium is None or rhenium is None:
        raise ValueError(f"{RE} or Re, and {OS}, are required with their units")
    return pd.DataFrame({"re": rhenium[0], "re_error": rhenium[1], "os": osmium[0], "os_error": osmium[1]})


def model_age(df: pd.DataFrame) -> pd.Series:
    """The age (Ma) of each analysis, as if it had no Os when it grew."""
    found = contents(df)
    age = np.log1p((found["os"] / found["re"].where(found["re"] > 0) / 1e3).clip(lower=-0.5)) / LAMBDA_187RE / 1e6
    return age.where(age.between(0, EARTH_AGE))
