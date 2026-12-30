"""
Meteorites: the three isotopes of oxygen, the 26Al-26Mg clock, and the hydrogen of the matrices.

Errors: read in the column that follows the value. Without a level in its header they count for 2σ, as ion probe
tables give them.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .isochron import Line, york
from .recognizer import _coerce_numeric
from .stable import _SMALL, stable, stable_columns
from .uncertainty import _parse

# Slope of the terrestrial fractionation line
TERRESTRIAL = 0.52
# 26Al/27Al of the first solids, 5.25e-5 (Larsen et al. 2011); half-life in Ma (Nishiizumi 2004); 26Mg/24Mg (Catanzaro et al. 1966)
CANONICAL, HALF_LIFE, MG26_MG24 = 5.25e-5, 0.705, 0.13932
# Exponent of the mass fractionation of magnesium (Davis et al. 2015)
BETA = 0.5128

_RATIO = re.compile(r"^(?:.*[\s_(])?27\s?al\s?/\s?24\s?mg\b|^al27[\s_/]*mg24")
_DELTA_MG = r"(?<![a-z])\(?\s?(?:d|δ|delta|Δ|cap)[\s_-]*(?:mg[\s_-]*)?{}(?:[\s_-]*mg)?(?!\d)\s?\)?"
_STAR = re.compile(_DELTA_MG.format(26) + r"[\s_]*(?:\*|xs|ex|excess|star|rad)|(?:^|[\s_])26mg\s?\*|Δ[\s_-]*26[\s_-]*mg")
_MG26, _MG25 = (re.compile(_DELTA_MG.format(n)) for n in (26, 25))
_MG_NUMBER = re.compile(r"^(?:mg\s?(?:#|number|no\.?|n°|nb)|x?mg#|fo(?:rsterite)?(?:\s?/\s?en)?|x?fo|fo\s?#)[a-z]?(?:\s*[(\[](?:mol|%|mol\s?%)[)\]])?$")
_WATER = re.compile(r"^(?:h2o|water)(?![a-z])")


def _text(header) -> str:
    return re.sub(r"\.\d+$", "", str(header)).translate(_SMALL).replace("Δ", "\0").lower().replace("\0", "Δ").strip()


def _numbers(column: pd.Series) -> pd.Series:
    return (column if pd.api.types.is_numeric_dtype(column) else _coerce_numeric(column, file_comma="decimal")).astype(float)


def _error_column(df: pd.DataFrame, column) -> tuple[object, float, bool] | None:
    """(header, by how much to multiply it to have 1σ, in % of the value) of the error that follows a column."""
    after = list(df.columns)[list(df.columns).index(column) + 1:][:1]
    found = _parse(after[0]) if after else None
    if not found:
        return None
    base, how = found
    same = re.sub(r"[^a-z0-9]", "", base.lower())
    if same and same not in re.sub(r"[^a-z0-9]", "", _text(column)):
        return None
    return after[0], 1 / (how.level or 2), how.relative


def _with_error(df: pd.DataFrame, column) -> tuple[pd.Series, pd.Series]:
    values, held = _numbers(df[column]), _error_column(df, column)
    if held is None:
        return values, pd.Series(np.nan, df.index)
    error = _numbers(df[held[0]]).abs() * held[1]
    return values, error * values.abs() / 100 if held[2] else error


def _named(df: pd.DataFrame, pattern: re.Pattern, but=()) -> object | None:
    """The first column with this name that is not an error."""
    return next((c for c in df.columns if c not in but and pattern.search(_text(c)) and not (_parse(c) and _parse(c)[0] != _text(c))), None)


# ── Oxygen ────────────────────────────────────────────────────────────────────

def oxygen(df: pd.DataFrame) -> pd.DataFrame:
    """x = δ18O, y = δ17O, excess = Δ17O and their errors sx, sy, se at 1σ (‰). Two of the three give the third."""
    out = pd.DataFrame(np.nan, df.index, ["x", "sx", "y", "sy", "excess", "se"])
    found = {}
    for (value, error), isotope in zip((("x", "sx"), ("y", "sy"), ("excess", "se")), ("18O", "17O", "Δ17O")):
        if (column := stable(df, isotope)) is not None:
            found[isotope] = column.column
            out[value], out[error] = _with_error(df, column.column)
    if len(found) < 2:
        raise ValueError("Columns required: " + " and ".join([f"δ{i}" for i in ("17O", "18O") if i not in found][: 2 - len(found)]))
    line = TERRESTRIAL * out["x"]
    out["excess"] = out["excess"].fillna(out["y"] - line)
    out["y"] = out["y"].fillna(out["excess"] + line)
    out["x"] = out["x"].fillna((out["y"] - out["excess"]) / TERRESTRIAL)
    if out[["x", "y"]].isna().any(axis=1).all():
        raise ValueError("No analysis has all these values")
    return out


def mg_number(df: pd.DataFrame) -> pd.Series:
    """Mg# (mol %) as the table gives it, or from its MgO and its iron as FeO; the Fo of an olivine is its Mg#."""
    column = _named(df, _MG_NUMBER)
    if column is not None:
        values = _numbers(df[column])
        return values * 100 if values.max() <= 1 else values
    if "MgO" in df and {"FeOT", "FeO"} & set(df.columns):
        iron = df["FeOT"].fillna(df["FeO"]) if {"FeOT", "FeO"} <= set(df.columns) else df["FeOT" if "FeOT" in df else "FeO"]
        magnesium = df["MgO"] / 40.304
        return 100 * magnesium / (magnesium + iron / 71.844)
    raise ValueError("Columns required: Mg#, or MgO and FeO")


def excess_places(df: pd.DataFrame) -> pd.DataFrame:
    """x = Mg#, y = Δ17O, sy."""
    values = oxygen(df)
    out = pd.DataFrame({"x": mg_number(df), "y": values["excess"], "sy": values["se"]})
    if out[["x", "y"]].isna().any(axis=1).all():
        raise ValueError("No analysis has all these values")
    return out


# ── Aluminium and magnesium ───────────────────────────────────────────────────

@dataclass
class AlMg:
    n: int
    ratio: float            # initial 26Al/27Al
    ratio_error: float      # half of the 95 % interval, like the next one
    start: float            # δ26Mg* without aluminium, ‰
    start_error: float
    mswd: float
    scattered: bool
    line: Line


def initial_ratio(slope):
    """Initial 26Al/27Al from the slope of δ26Mg* (‰) against 27Al/24Mg."""
    return slope * MG26_MG24 / 1000


def after_cai(ratio) -> float:
    """Ma after the first solids, if 26Al was everywhere the same."""
    return float(np.log(CANONICAL / ratio) * HALF_LIFE / np.log(2))


def al_mg(df: pd.DataFrame, x_error: float = 2.0, y_error: float = 0.5) -> pd.DataFrame:
    """
    x = 27Al/24Mg, y = δ26Mg* (‰) and their errors sx, sy at 1σ. Without δ26Mg* in the table it comes from δ25Mg and δ26Mg.

    x_error (%), y_error (‰) : errors at 2σ, for the analyses whose table gives none
    """
    ratio = _named(df, _RATIO)
    if ratio is None:
        raise ValueError("Columns required: 27Al/24Mg")
    x, sx = _with_error(df, ratio)
    star = _named(df, _STAR)
    if star is not None:
        y, sy = _with_error(df, star)
    else:
        heavy = _named(df, _MG26)
        light = _named(df, _MG25)
        if heavy is None or light is None:
            raise ValueError("Columns required: δ26Mg*, or δ25Mg and δ26Mg")
        (a, sa), (b, sb) = _with_error(df, heavy), _with_error(df, light)
        y = ((1 + a / 1000) - (1 + b / 1000) ** (1 / BETA)) * 1000
        sy = np.hypot(sa, sb / BETA)
    out = pd.DataFrame({"x": x, "sx": sx.fillna(x.abs() * x_error / 200), "y": y, "sy": sy.fillna(y_error / 2)})
    out.loc[out[["x", "y"]].isna().any(axis=1), ["x", "y"]] = np.nan
    if out["x"].isna().all():
        raise ValueError("No analysis has all these values")
    return out


def datable(data: pd.DataFrame) -> pd.DataFrame | None:
    """The analyses for a line: three at least, that do not all have the same 27Al/24Mg."""
    points = data.dropna(subset=["x", "y"])
    return points if len(points) >= 3 and np.ptp(points["x"]) > 0.05 * points["x"].abs().max() else None


def fit_al_mg(data: pd.DataFrame) -> AlMg | None:
    """Line of York et al. (2004) through al_mg(); when the points leave it by more than their errors, its error grows with them."""
    from scipy.stats import chi2, norm, t                                         # 10 MB that a browser only loads for this
    points = datable(data)
    if points is None:
        return None
    line = york(*(points[c] for c in ("x", "sx", "y", "sy")))
    scattered = bool(chi2.sf(line.mswd * line.df, line.df) < 0.05)
    width = t.ppf(0.975, line.df) * line.mswd ** 0.5 if scattered else norm.ppf(0.975)
    return AlMg(len(points), float(initial_ratio(line.slope)), float(initial_ratio(width * line.slope_se)), line.intercept, float(width * line.intercept_se), line.mswd, scattered, line)


# ── Hydrogen ──────────────────────────────────────────────────────────────────

def hydrogen_places(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """x = water, y = δD (‰) and their errors at 1σ, and the unit of the water."""
    column = stable(df, "2H")
    water = _named(df, _WATER)
    if gone := [name for name, held in (("δD", column), ("H2O", water)) if held is None]:
        raise ValueError("Columns required: " + ", ".join(gone))
    out = pd.DataFrame(dict(zip(("x", "sx", "y", "sy"), (*_with_error(df, water), *_with_error(df, column.column)))))
    if out[["x", "y"]].isna().any(axis=1).all():
        raise ValueError("No analysis has all these values")
    unit = "ppm" if re.search(r"ppm|µg/g|μg/g", _text(water)) else "wt%"
    if unit == "wt%" and out["x"].max() < 0.2:                                     # nominally anhydrous
        out[["x", "sx"]], unit = out[["x", "sx"]] * 1e4, "ppm"
    return out, unit


def meteorite_columns(df: pd.DataFrame) -> list[str]:
    """The headers of the values above and of their errors."""
    held = stable_columns(df)
    held += [c for c in (_named(df, p) for p in (_RATIO, _STAR, _MG26, _MG25, _MG_NUMBER, _WATER)) if c is not None and c not in held]
    return [name for c in held for name in (c, *(_error_column(df, c) or ())[:1])]
