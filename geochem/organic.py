"""
Organic matter: total organic carbon, nitrogen and sulfur (elemental analyzer), and what a pyrolysis
gives (Rock-Eval: S1, S2, S3, Tmax, hydrogen and oxygen indices).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .recognizer import _coerce_numeric
from .stable import _rest
from .units import TO_PPM, clean_text, split_unit

ATOMIC = 14.007 / 12.011               # C/N by weight → by atoms

_ASIDE = re.compile(r"[(\[][^)\]]*[)\]]")
_NAMES = {
    "Tmax": r"t[\s_-]?max(?:imum)?|t[\s_-]?peak",
    "HI": r"hi|ih|hydrogen index|indice d['’ ]?\s?hydrog[eè]ne",
    "OI": r"oi|io|oxygen index|indice d['’ ]?\s?oxyg[eè]ne",
    "S1": r"(?:quant\.?\s*)?s1", "S2": r"(?:quant\.?\s*)?s2", "S3": r"(?:quant\.?\s*)?s3",
    "C/N": r"(?:t?oc|c|c[\s_-]?org|corg)\s?[/:]\s?(?:tn|n|n[\s_-]?tot(?:al)?|ntot)(?:[\s_-]?(?:ratio|rapport|atomic|molar|atomique|molaire|weight|mass))*",
}
_NAMES = {name: re.compile(pattern) for name, pattern in _NAMES.items()}
# In %, g/kg or mg/kg of rock: "TN" alone may be the one of a water
_CONTENTS = {"TN": re.compile(r"tn|n|n[\s_-]?tot(?:al)?|total n(?:itrogen)?|nitrogen|azote(?: total)?"),
             "TS": re.compile(r"ts|s[\s_-]?tot(?:al)?|total s(?:ul(?:f|ph)ur)?|soufre total")}
_SOLID = {"wt%", "g/kg", "ppm"}
_YIELD = re.compile(r"mg|g/kg|^\W*$", re.I)      # S1, S2, S3: mg of hydrocarbons per g of rock
_BY_ATOMS = re.compile(r"atom|mol", re.I)
_ORGANIC = re.compile(r"org|toc|poc|(?<![a-z])om(?![a-z])|kerogen|k[ée]rog", re.I)
_OTHER_CARBON = re.compile(r"carb(?!on)|calc|dolom|dic|co2|ch4|inorg|cc(?![a-z])", re.I)


def _named(header) -> tuple[str, float] | None:
    """What a header holds, and what turns its values into wt%, atoms, mg/g."""
    text = re.sub(r"\s+", " ", clean_text(header)).strip()
    if text.endswith("mg/l"):
        return None
    beside = " ".join(_ASIDE.findall(text))
    bare = _ASIDE.sub(" ", text).strip(" _:")
    bare = re.sub(r"[\s_]*(?:°c|mg(?: ?hc| ?co2)?/g(?: ?(?:toc|rock|cot))?)$", "", bare).strip(" _")
    for name, pattern in _NAMES.items():
        if pattern.fullmatch(bare):
            if name in ("S1", "S2", "S3") and not (_YIELD.search(beside) if beside else True):
                return None
            return name, ATOMIC if name == "C/N" and not _BY_ATOMS.search(text) else 1
    name, unit = split_unit(header)
    for element, pattern in _CONTENTS.items():
        if unit in _SOLID and pattern.fullmatch(name.strip(" _")):
            return element, TO_PPM[unit] / 1e4
    return None


def _is_organic_carbon(header, with_oxygen: bool) -> bool:
    """True of the δ13C of organic matter. One that says nothing is the one of carbonates when δ18O is beside it."""
    rest = _rest(header, "13C")
    if rest is None:
        return False
    return bool(_ORGANIC.search(rest)) and "inorg" not in rest.lower() or not with_oxygen and not _OTHER_CARBON.search(rest)


def _held(df: pd.DataFrame) -> dict:
    """{header: (what it holds, factor)}."""
    with_oxygen = any(_rest(c, "18O") is not None for c in df.columns)
    held = {}
    for header in df.columns:
        if found := _named(header):
            held[header] = found
        elif _is_organic_carbon(header, with_oxygen):
            held[header] = "d13C", 1
    return held


def organic_columns(df: pd.DataFrame) -> list:
    """The headers that hold them, beside TOC and S that every table may have."""
    return list(_held(df))


def is_pyrolysis(columns) -> bool:
    """True of the table of a pyrolysis, where carbon is in % without saying so."""
    names = {found[0] for c in columns if (found := _named(c))}
    return "Tmax" in names and bool(names & {"S2", "HI"})


def organic(df: pd.DataFrame) -> pd.DataFrame:
    """
    TOC, TN, TS (wt%), S1, S2, S3 (mg/g), Tmax (°C), HI, OI (mg/g TOC), C/N (atoms) and d13C (‰, organic matter):
    those that the table gives, and the ratios that these allow. The indices of the laboratory are kept.
    """
    found = pd.DataFrame(index=df.index)

    def add(name, values):
        if values.notna().any():
            found[name] = found[name].fillna(values) if name in found else values

    if "TOC" in df.columns:
        add("TOC", pd.to_numeric(df["TOC"], errors="coerce").where(lambda v: v.between(0, 100)))
    for header, (name, factor) in _held(df).items():
        values = df[header] if pd.api.types.is_numeric_dtype(df[header]) else _coerce_numeric(df[header], file_comma="decimal")
        add(name, values.astype(float) * factor)
    if "S" in df.columns:
        add("TS", pd.to_numeric(df["S"], errors="coerce") / 1e4)
    if "TOC" in found:
        carbon = found["TOC"].where(found["TOC"] > 0)
        for index, peak in (("HI", "S2"), ("OI", "S3")):
            if peak in found:
                add(index, 100 * found[peak] / carbon)
        if "TN" in found:
            given = found.pop("C/N") if "C/N" in found else None
            add("C/N", ATOMIC * carbon / found["TN"].where(found["TN"] > 0))
            if given is not None:
                add("C/N", given)
    return found.replace([np.inf, -np.inf], np.nan)


def needed(df: pd.DataFrame, *names) -> pd.DataFrame:
    """The columns asked for. ValueError when one is missing, or when no sample has them all."""
    found = organic(df)
    if gone := [n for n in names if n not in found]:
        raise ValueError("Columns required: " + ", ".join({"d13C": "organic δ13C", "TS": "S"}.get(n, n) for n in gone))
    if not found[list(names)].notna().all(axis=1).any():
        raise ValueError("No analysis has all these values")
    return found[list(names)]
