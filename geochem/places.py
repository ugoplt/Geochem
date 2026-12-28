"""Where the samples come from."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .units import clean_text

_PART = r"(\d+(?:[.,]\d+)?)"
_DEGREES_RE = re.compile(rf"([nsewo])?\s*([+-]?){_PART}\s*(?:°|º|deg|d|\s)?\s*(?:{_PART}\s*(?:['′’]|min|m|\s)?\s*(?:{_PART}\s*(?:\"|″|''|”|sec|s(?=\s+[nsewo]))?)?)?\s*([nsewo])?")
_EAST_RE = re.compile(r"(?:utm[\s_]*)?(?:e|east|easting|est|x)(?:[\s_]*\(?(?:m|utm)\)?)?")
_NORTH_RE = re.compile(r"(?:utm[\s_]*)?(?:n|north|northing|nord|y)(?:[\s_]*\(?(?:m|utm)\)?)?")


def degrees(cells: pd.Series) -> pd.Series:
    """Decimal degrees from 44.5, "48°44'56\\"N" or "73.6 W". West and south are negative."""
    def read(cell):
        if isinstance(cell, (int, float, np.number)):
            return float(cell)
        found = _DEGREES_RE.fullmatch(clean_text(cell).replace("″", '"'))
        if not found:
            return np.nan
        before, sign, *parts, after = found.groups()
        whole, minutes, seconds = (float(p.replace(",", ".")) if p else 0.0 for p in parts)
        if minutes >= 60 or seconds >= 60:
            return np.nan
        value = whole + minutes / 60 + seconds / 3600
        return -value if sign == "-" or (after or before or "") in tuple("swo") else value
    return cells.map(read, na_action="ignore").astype(float)


def _grid(df) -> tuple | None:
    """The columns of a grid in metres."""
    def first(form):
        return next((c for c in df.columns if form.fullmatch(clean_text(c)) and len(clean_text(c)) > 1), None)
    return (east, north) if (east := first(_EAST_RE)) is not None and (north := first(_NORTH_RE)) is not None else None


def coordinates(df: pd.DataFrame) -> tuple[pd.Series, pd.Series, str]:
    """
    (x, y, "degrees" or "km") of each row, NaN where there is no place. The longitudes go past 180° when
    the samples are on both sides of the date line. ValueError without two places.
    """
    from .recognizer import _coerce_numeric

    if {"Latitude", "Longitude"} <= set(df.columns):
        x, y, unit = df["Longitude"].astype(float), df["Latitude"].astype(float), "degrees"
        right = y.between(-90, 90) & x.between(-180, 360) & ~((x == 0) & (y == 0))
        x = x.where(x <= 180, x - 360)
    elif found := _grid(df):
        x, y = (_coerce_numeric(df[c]) for c in found)
        right, unit = (x > 1000) & (y > 1000), "km"
        x, y = x / 1000, y / 1000
    else:
        raise ValueError("Latitude and Longitude are required")
    x, y = x.where(right), y.where(right)
    if len(set(zip(x[right], y[right]))) < 2:
        raise ValueError("At least two different places are required")
    if unit == "degrees" and np.ptp(x[right]) > 180 and np.ptp(x[right] % 360) < np.ptp(x[right]):
        x = x % 360
    return x, y, unit
