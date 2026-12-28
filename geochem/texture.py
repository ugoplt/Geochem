"""
Grain size: sand, silt and clay of a sediment or of a soil, and the name they give it.

Folk (1954, 1974) sets the amount of sand (90, 50, 10 %) against the ratio of silt to clay (2:1, 1:2).
The limits of the soils are those of the Soil Survey Manual of the USDA.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .grain_size import distribution
from .units import clean_text

_KINDS = {"sand": r"sands?|sables?", "silt": r"silts?|limons?", "clay": r"clays?|argiles?", "gravel": r"gravels?|graviers?"}
_SIZE = r"(?:very|tr[eè]s|fine?s?|coarse|medium|moyens?|grossiers?)"
_LIMITS = re.compile(r"[(\[][^)\]]*\d[^)\]]*[)\]]")          # "Sand (2-0.05 mm)"
_AROUND = re.compile(r"percentage|percent|pct|content|fraction|total|teneur|wt|g/kg|[^a-zà-ÿ]+")


def _columns(df) -> dict[str, list]:
    """{"sand": its column, or the several that share it}"""
    whole, parts = {}, {}
    for c in df.columns:
        words = _AROUND.sub(" ", _LIMITS.sub(" ", clean_text(c))).split()
        for kind, names in _KINDS.items():
            if len(words) == 1 and re.fullmatch(names, words[0]):
                whole.setdefault(kind, [c])
            elif len(words) > 1 and sum(bool(re.fullmatch(names, w)) for w in words) == 1 \
                    and all(re.fullmatch(f"{names}|{_SIZE}", w) for w in words):
                parts.setdefault(kind, []).append(c)
    return parts | whole


def grain_columns(df) -> dict:
    """{column: "gravel", "sand", "silt" or "clay"}, empty without the last three."""
    found = _columns(df)
    return {c: kind for kind, names in found.items() for c in names} if {"sand", "silt", "clay"} <= set(found) else {}


# Upper limits of clay, silt and sand in µm, for what is read from a distribution of sizes
SEDIMENT, SOIL = (1000 / 2 ** 8, 62.5, 2000), (2, 50, 2000)


def grain_shares(df: pd.DataFrame, limits=SEDIMENT) -> tuple[pd.Series, pd.Series, pd.Series]:
    """
    Sand, silt and clay in % of their sum, on the rows of df, whatever they are written in (%, g/kg, shares
    of 1), or read from a distribution of sizes. Gravel is left out. A row that does not add up to a whole is NaN. ValueError without any.
    """
    from .recognizer import _coerce_numeric

    columns = _columns(df)
    if not {"sand", "silt", "clay"} <= set(columns):
        try:
            found = pd.DataFrame(distribution(df).between(*limits), index=df.index, columns=["clay", "silt", "sand", "gravel"])
        except ValueError:                             # what is missing is said below
            pass
        else:
            shares = 100 * found.div(found[["sand", "silt", "clay"]].sum(axis=1).where(lambda whole: whole > 0), axis=0)
            return shares["sand"], shares["silt"], shares["clay"]
    if missing := [kind for kind in ("sand", "silt", "clay") if kind not in columns]:
        raise ValueError(f"The columns {', '.join(missing)} are required")
    found = {kind: sum(_coerce_numeric(df[c]) for c in names) for kind, names in columns.items()}
    grains = pd.DataFrame({kind: found[kind] for kind in ("sand", "silt", "clay")})
    grains = grains.where((grains >= 0).all(axis=1))
    whole = grains.sum(axis=1, min_count=3)
    everything = whole + found["gravel"].fillna(0) if "gravel" in found else whole
    adds_up = np.logical_or.reduce([everything.between(0.85 * full, 1.05 * full) for full in (1, 100, 1000)]) & (whole > 0)
    if not adds_up.any():
        raise ValueError("Sand, silt and clay do not add up to 100 % in any row")
    shares = 100 * grains.where(pd.Series(adds_up, index=df.index)).div(whole, axis=0)
    return shares["sand"], shares["silt"], shares["clay"]


# ── Names, and the corners of their fields: sand, silt, clay ────────────────────

def _band(low, high, start, end):
    """Sand from low to high, silt from start to end of the rest."""
    return [(sand, (100 - sand) * share, (100 - sand) * (1 - share)) for sand, share in ((low, start), (low, end), (high, end), (high, start))]


FOLK = {"Sand": _band(90, 100, 0, 1)}
for _low, _high, _names in ((50, 90, ("Clayey sand", "Muddy sand", "Silty sand")), (10, 50, ("Sandy clay", "Sandy mud", "Sandy silt")),
                            (0, 10, ("Clay", "Mud", "Silt"))):
    FOLK |= {name: _band(_low, _high, i / 3, (i + 1) / 3) for i, name in enumerate(_names)}

USDA = {name: [(100 - silt - clay, silt, clay) for silt, clay in corners] for name, corners in {
    "Clay": [(0, 100), (0, 55), (15, 40), (40, 40), (40, 60)],
    "Silty clay": [(40, 60), (40, 40), (60, 40)],
    "Sandy clay": [(0, 55), (0, 35), (20, 35), (15, 40)],
    "Clay loam": [(15, 40), (28, 27), (53, 27), (40, 40)],
    "Silty clay loam": [(40, 40), (53, 27), (73, 27), (60, 40)],
    "Sandy clay loam": [(0, 35), (0, 20), (28, 20), (28, 27), (20, 35)],
    "Loam": [(28, 27), (28, 20), (41, 7), (50, 7), (50, 27)],
    "Silt loam": [(50, 27), (50, 0), (80, 0), (80, 12), (88, 12), (73, 27)],
    "Silt": [(80, 12), (80, 0), (100, 0), (88, 12)],
    "Sandy loam": [(0, 20), (0, 15), (30, 0), (50, 0), (50, 7), (41, 7), (28, 20)],
    "Loamy sand": [(0, 15), (0, 10), (15, 0), (30, 0)],
    "Sand": [(0, 10), (0, 0), (15, 0)],
}.items()}


def _named(index, rules) -> pd.Series:
    """The first rule that holds."""
    names = pd.Series(np.nan, index=index, dtype=object)
    for name, holds in rules:
        names[names.isna() & holds] = name
    return names


def folk_name(sand: pd.Series, silt: pd.Series, clay: pd.Series) -> pd.Series:
    silty, clayey = silt > 2 * clay, clay > 2 * silt
    rules = [("Sand", sand >= 90)]
    for low, names in ((50, ("Silty sand", "Clayey sand", "Muddy sand")), (10, ("Sandy silt", "Sandy clay", "Sandy mud")), (0, ("Silt", "Clay", "Mud"))):
        rules += [(name, (sand >= low) & kind) for name, kind in zip(names, (silty, clayey, sand.notna()))]
    return _named(sand.index, rules)


def usda_name(sand: pd.Series, silt: pd.Series, clay: pd.Series) -> pd.Series:
    return _named(sand.index, [
        ("Sand", silt + 1.5 * clay < 15), ("Loamy sand", silt + 2 * clay < 30),
        ("Silty clay", (clay >= 40) & (silt >= 40)), ("Clay", (clay >= 40) & (sand <= 45)), ("Sandy clay", (clay >= 35) & (sand > 45)),
        ("Silty clay loam", (clay >= 27) & (sand <= 20)), ("Clay loam", (clay >= 27) & (sand <= 45)),
        ("Sandy clay loam", (clay >= 20) & (silt < 28) & (sand > 45)),
        ("Silt", (silt >= 80) & (clay < 12)), ("Silt loam", silt >= 50), ("Loam", (clay >= 7) & (sand <= 52)), ("Sandy loam", sand.notna()),
    ])
