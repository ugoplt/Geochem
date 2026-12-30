"""
Stable isotopes: the columns that hold them ("d18O (‰ VSMOW)", "δD", "Δ199Hg"), and their scales.
"""
from __future__ import annotations

import re
from typing import NamedTuple

import pandas as pd

from .recognizer import _coerce_numeric

# IUPAC (Brand et al. 2014), oxygen: VSMOW = 1.03092 VPDB + 30.92
_SLOPE, _SHIFT = 1.03092, 30.92
# What mass-dependent fractionation gives of δ202Hg (Blum & Bergquist 2007)
MERCURY_LAW = {"199Hg": 0.2520, "201Hg": 0.7520}

_SMALL = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹∆△∂−", "0123456789ΔΔδ-")
_PAIRS = {"18O": ("18", "O", "16"), "17O": ("17", "O", "16"), "13C": ("13", "C", "12"), "34S": ("34", "S", "32"), "2H": ("2", "H", "1"),
          "202Hg": ("202", "Hg", "198"), "199Hg": ("199", "Hg", "198"), "201Hg": ("201", "Hg", "198")}
_SIGN = r"(?<![A-Za-z0-9])(?:d|δ|D(?=\s*(?:18|13|34|15)\D)|[Dd]elta|DELTA)[\s_-]*"
_CAPITAL = r"(?<![A-Za-z0-9])(?:Δ|D|[Cc]ap(?:ital)?[\s_-]*(?:[DΔ]|[Dd]elta)?|DELTA)[\s_-]*"


def _patterns() -> dict[str, re.Pattern]:
    found = {}
    for name, (mass, element, under) in _PAIRS.items():
        ways = [rf"{mass}\s*{element}(?:\s*/\s*{under}\s*{element})?(?![a-z]{{0,2}}/)", rf"{element}[\s_-]*{mass}(?!\d)", rf"\(\s*{mass}[_/]{under}\s*\)"]
        if name == "2H":
            ways += [r"D(?:/H)?(?![A-Za-z0-9])", r"\(\s*D[_/]H\s*\)"]
        found[name] = re.compile(_SIGN + f"(?:{'|'.join(ways)})")
    for name in MERCURY_LAW:
        found["Δ" + name] = re.compile(_CAPITAL + rf"{name[:3]}\s*Hg")
    found["Δ17O"] = re.compile(_CAPITAL + r"(?:17\s*O(?![a-z])|O[\s_-]*17(?!\d))")
    return found


_PATTERNS = _patterns()
_NOT_A_VALUE = re.compile(r"(?<![A-Za-z])(?:err(?:or|eur)?s?|s\.?[de]\.?|std\w*|st\.?\s*dev\w*|stdev\w*|sigma|unc\w*|incert\w*|[eé]cart\w*|rsd|n|nb|ci|[12]\s*s[de]?|flag|precision|repro\w*|r[eé]f[eé]rence|accepted|certified|expected)(?![A-Za-z])|σ|±", re.I)
_RAW = re.compile(r"raw|brut|measured|uncorr", re.I)
# "Organic" goes last: the figures are read on carbonates, waters and sulfides
_ASIDE = re.compile(r"org|toc|doc|poc|dic|co2|ch4|phosph|po4", re.I)
_SCALE = re.compile(r"(PDB)|(SMOW)", re.I)


class Stable(NamedTuple):
    values: pd.Series
    scale: str | None      # "VPDB" or "VSMOW", None when the header does not say
    column: str


def to_vsmow(values):
    return _SLOPE * values + _SHIFT


def from_vsmow(values):
    return (values - _SHIFT) / _SLOPE


def _rest(name: str, isotope: str) -> str | None:
    """What a header says beside the isotope, None when it does not hold its values."""
    text = str(name).translate(_SMALL)
    found = _PATTERNS[isotope].search(text)
    if not found:
        return None
    rest = f"{text[:found.start()]} {text[found.end():]}".replace("_", " ")
    return None if _NOT_A_VALUE.search(rest) else rest


def stable(df: pd.DataFrame, isotope: str, skip: str = None) -> Stable | None:
    """
    The column of "18O", "17O", "2H", "13C", "34S", "202Hg", "199Hg" (δ) or "Δ17O", "Δ199Hg", "Δ201Hg".
    Among several: neither raw nor organic, else the first one. skip: a word that its header must not have.
    """
    usable = []
    for column in df.columns:
        rest = _rest(column, isotope)
        if rest is None or skip and re.search(skip, rest, re.I):
            continue
        values = df[column] if pd.api.types.is_numeric_dtype(df[column]) else _coerce_numeric(df[column], file_comma="decimal")
        if values.notna().any() or df[column].isna().all():
            said = _SCALE.search(rest)
            usable.append((values.isna().all(), bool(_ASIDE.search(rest)), bool(_RAW.search(rest)), len(usable),
                           Stable(values.astype(float), said and ("VPDB" if said[1] else "VSMOW"), column)))
    return min(usable, key=lambda x: x[:4])[-1] if usable else None


def stable_columns(df: pd.DataFrame) -> list[str]:
    """The headers that hold the values of a stable isotope."""
    return [c for c in df.columns if any(_rest(c, isotope) is not None for isotope in _PATTERNS)]


def _needed(df, *isotopes, skip=None) -> list[Stable]:
    found = [stable(df, i, skip) for i in isotopes]
    if gone := [i for i, x in zip(isotopes, found) if x is None]:
        raise ValueError("Columns required: " + ", ".join("δD" if i == "2H" else f"δ{i}" for i in gone))
    return found


def _together(*values):
    if not pd.concat(values, axis=1).notna().all(axis=1).any():
        raise ValueError("No analysis has all these values")
    return values


def water_places(df: pd.DataFrame):
    """δ18O and δD, VSMOW."""
    oxygen, hydrogen = _needed(df, "18O", "2H")
    return _together(to_vsmow(oxygen.values) if oxygen.scale == "VPDB" else oxygen.values, hydrogen.values)


def oxygen_scale(oxygen: Stable) -> str:
    """The scale of the δ18O of carbonates: as written, else VSMOW when half of them are above +5 ‰, where VPDB has no common carbonate."""
    return oxygen.scale or ("VSMOW" if oxygen.values.median() > 5 else "VPDB")


def carbonate_places(df: pd.DataFrame, given: str = None, scale: str = "VPDB"):
    """δ18O on the scale asked for and δ13C. given: scale of the table, None to read it in the header, else to guess it."""
    oxygen, carbon = _needed(df, "18O", "13C", skip="org|toc|doc|dic|co2|ch4")
    x, own = oxygen.values, given or oxygen_scale(oxygen)
    if own != scale:
        x = to_vsmow(x) if scale == "VSMOW" else from_vsmow(x)
    return _together(x, carbon.values)


def sulfur_values(df: pd.DataFrame) -> pd.Series:
    return _together(_needed(df, "34S")[0].values)[0]


def mercury_places(df: pd.DataFrame):
    """δ202Hg, Δ199Hg and Δ201Hg (None without it). Δ is calculated when the table gives δ199Hg and δ201Hg only."""
    [heavy] = _needed(df, "202Hg")

    def odd(name):
        if (given := stable(df, "Δ" + name)) is not None:
            return given.values
        found = stable(df, name)
        return None if found is None else found.values - MERCURY_LAW[name] * heavy.values

    first, second = odd("199Hg"), odd("201Hg")
    if first is None:
        raise ValueError("Columns required: Δ199Hg or δ199Hg")
    _together(heavy.values, first)
    return heavy.values, first, second if second is not None and (first.notna() & second.notna()).any() else None
