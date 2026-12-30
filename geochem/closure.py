"""
What a date is the date of: the closure temperature of a mineral, the path of a rock that cools through several of them, and
whether the ages across a crystal were set by diffusion or by a front of fluid.

Closure temperature: Dodson (1973). Diffusion coefficients: table 5 of Schaen et al. (2021) for argon, Cherniak et al. for
lead. The ages of helium and of fission tracks need a closure temperature in the table.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import argon, uncertainty
from .recognizer import _coerce_numeric
from .spectrum import grain_ages, has_ages

R, ZERO = 8.314462, 273.15
YEAR = 365.25 * 86400
GEOMETRY = {"sphere": 55, "cylinder": 27, "plane": 8.7}
# System: D0 (m²/s), activation energy (kJ/mol), geometry
SYSTEMS = {
    "Clinopyroxene Ar-Ar": (1.4e-4, 379, "sphere"),              # Cassata et al. (2011), like the next one
    "Orthopyroxene Ar-Ar": (5.7e-2, 370, "sphere"),
    "Hornblende Ar-Ar": (2.4e-6, 268, "sphere"),                 # Harrison (1981)
    "Muscovite Ar-Ar": (2.0e-3, 264, "sphere"),                  # Harrison et al. (2009)
    "Phlogopite Ar-Ar": (7.5e-5, 242, "cylinder"),               # Giletti (1974)
    "Biotite Ar-Ar": (4.0e-5, 211, "cylinder"),                  # Grove & Harrison (1996), 29 % of phlogopite
    "Sanidine Ar-Ar": (4.5e-5, 220, "sphere"),                   # Cassata & Renne (2013), like plagioclase
    "Plagioclase Ar-Ar": (3.1e-5, 209, "sphere"),
    "K-feldspar Ar-Ar": (9.8e-7, 183, "sphere"),                 # orthoclase, Foland (1994)
    "Zircon U-Pb": (0.11, 550, "sphere"),                        # Cherniak & Watson (2001)
    "Monazite U-Pb": (0.94, 592, "sphere"),                      # Cherniak et al. (2004)
    "Titanite U-Pb": (1.1e-4, 328, "sphere"),                    # Cherniak (1993)
    "Rutile U-Pb": (3.9e-10, 250, "sphere"),                     # Cherniak (2000)
    "Apatite U-Pb": (1.27e-8, 228.4, "sphere"),                  # Cherniak et al. (1991)
}
SHORT = {"Clinopyroxene": "Cpx", "Orthopyroxene": "Opx", "Hornblende": "Hbl", "Muscovite": "Ms", "Phlogopite": "Phl", "Biotite": "Bt", "Sanidine": "Sa", "Plagioclase": "Pl",
         "K-feldspar": "Kfs", "Zircon": "Zrn", "Monazite": "Mnz", "Titanite": "Ttn", "Rutile": "Rt", "Apatite": "Ap"}
_MINERALS = {
    "Clinopyroxene": "clinopyroxene|cpx|augite|diopside", "Orthopyroxene": "orthopyroxene|opx|enstatite", "Hornblende": "hornblende|hbl?|hbd|hb|amphiboles?|amp|amph",
    "Muscovite": "muscovites?|ms|musc?|phengite|white mica|wm|sericite|mica blanc", "Phlogopite": "phlogopite|phl", "Biotite": "biotites?|bt|bio?t?", "Sanidine": "sanidines?|sa|sani|san",
    "Plagioclase": "plagioclases?|pl|plag", "K-feldspar": "k[- ]?feldspars?|kfs|kspar|k-?spar|orthoclase|or|microcline|alkali feldspar|feldspath k|feldspath potassique",
    "Zircon": "zircons?|zrn?|zirc", "Monazite": "monazites?|mnz|mon", "Titanite": "titanites?|sphenes?|ttn|spn|sphène", "Rutile": "rutiles?|rt|rut", "Apatite": "apatites?|ap|apt",
}
_MINERALS = {name: re.compile(rf"(?:{words})(?:[\s_-]*\d+)?", re.I) for name, words in _MINERALS.items()}
_AR = re.compile(r"ar\s?[-/]\s?ar|k\s?[-/]\s?ar|\d\s?ar\s?/|argon", re.I)
_PB = re.compile(r"u(?:[- ]?th)?\s?[-/]\s?pb|\d\s?pb\s?/|pb\s?[-/]\s?pb|(?:id-)?tims|la-?icp", re.I)
_HE = re.compile(r"\bhe\b|[az]he|\(u-?th|u-?th\)?\s?/\s?he|helium", re.I)
# Without a method, the usual one of the mineral; an apatite is dated in too many ways
_USUAL = {name: system for system in SYSTEMS for name in [system.split(" ")[0]] if name != "Apatite"}
_RADIUS = re.compile(r"(?:grain|crystal|domain|diffusion)?[\s_]*(radius|size|diameter|width|rayon|taille|diam[eè]tre)(?:[\s_]*(?:of )?(?:grain|crystal|domain))?", re.I)
_GRAINY = re.compile(r"grain|crystal|domain|cristal|radius|rayon", re.I)
_TC = re.compile(r"^(?:[Tt]c|(?i:closure[\s_]*(?:temp\w*|t)|temp[\wé]*[\s_]*(?:de )?(?:closure|fermeture)))\b")        # "T C" is a temperature in °C
_ROCK = re.compile(r"(?:rock|sample|roche|[eé]chantillon|outcrop|affleurement|locality|unit|unit[eé])(?:[\s_-]*(?:name|id|no|nom|n°|number))?|rock type", re.I)
_CRYSTAL = re.compile(r"(?:crystal|cristal|grain|mineral grain|muscovite|biotite|mica|zircon|apatite|titanite|rutile)(?:[\s_-]*(?:name|id|no|nom|n°|number))?", re.I)
_METHOD = re.compile(r"method|system|chronometer|technique|dating|m[eé]thode|syst[eè]me", re.I)
FIRST_RATE, RADIUS = 10.0, 100.0         # °C/Ma, µm
_SLOWEST, _FASTEST = 0.1, 1000.0         # °C/Ma, what a rate can be when two ages are too close


# ── Closure ───────────────────────────────────────────────────────────────────

def dodson(d0: float, energy: float, geometry: str, radius, rate):
    """Closure temperature (°C) of Dodson (1973). d0: m²/s; energy: kJ/mol; radius: µm; rate: °C/Ma."""
    radius, speed = np.asarray(radius, float) * 1e-6, np.asarray(rate, float) / (1e6 * YEAR)
    kelvin, e = np.full(np.broadcast(radius, speed).shape, 800.0), energy * 1e3
    for _ in range(60):
        kelvin = e / (R * np.log(GEOMETRY[geometry] * d0 / radius ** 2 * R * kelvin ** 2 / (e * speed)))
    return kelvin - ZERO if kelvin.ndim else float(kelvin - ZERO)


def closure(system: str, radius=RADIUS, rate=FIRST_RATE):
    """Closure temperature (°C) of one of SYSTEMS."""
    return dodson(*SYSTEMS[system], radius, rate)


def mineral_of(name) -> str | None:
    text = re.sub(r"[\s_]+", " ", str(name)).strip()
    return next((mineral for mineral, words in _MINERALS.items() if words.fullmatch(text)), None)


def system_of(mineral, method=None) -> str | None:
    """'biotite' → 'Biotite Ar-Ar'. method: how it was dated, when the table says it."""
    name = mineral_of(mineral)
    if name is None:
        return None
    if method is None or pd.isna(method) or not str(method).strip():
        return _USUAL.get(name)
    said = str(method)
    kind = "(U-Th)/He" if _HE.search(said) else "Ar-Ar" if _AR.search(said) else "U-Pb" if _PB.search(said) else None
    return f"{name} {kind}" if f"{name} {kind}" in SYSTEMS else None


def _rock_of(name: str) -> str:
    """The sample without the mineral that ends its name: "10KL76 Bt" is of 10KL76, but "CH-01" and "CH-02" are two rocks."""
    pieces = re.split(r"([\s_./-]+)", name)
    end = next((i for i in range(2, len(pieces), 2) if mineral_of(pieces[i])), None)
    return "".join(pieces[:end - 1]) if end else name


def _text_columns(df):
    return [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]


def _named(df, pattern):
    """The first column with this name whose values come back."""
    return next((c for c in df.columns if pattern.fullmatch(re.sub(r"[\s_]+", " ", str(c)).strip()) and 0 < df[c].nunique() < df[c].notna().sum()), None)


def _dated(df) -> pd.Series:
    """Age of each row, Ma. A sample heated by steps has one age, that of its plateau, on the first step of it."""
    try:
        found = argon.steps(df)
    except ValueError:                                                            # not heated by steps
        return grain_ages(df, discordance=None)["age"]
    age = pd.Series(np.nan, df.index)
    for _, own in found.groupby("run", sort=False):
        if level := argon.plateau(own):
            age[own.index[level.first]] = level.age
    return age


def _numbers(column):
    return (column if pd.api.types.is_numeric_dtype(column) else _coerce_numeric(column, file_comma="decimal")).astype(float)


def _where(df: pd.DataFrame) -> dict:
    """{"mineral", "method", "radius", "tc": header}, what the table has."""
    found = {}
    for column in _text_columns(df):
        filled = df[column].dropna().unique()[:200]
        if len(filled) and "mineral" not in found and np.mean([mineral_of(v) is not None for v in filled]) >= 0.5:
            found["mineral"] = column
        elif len(filled) and "method" not in found and (_METHOD.search(str(column)) or np.mean([bool(_AR.search(str(v)) or _HE.search(str(v))) for v in filled]) > 0.5):
            found["method"] = column
    for column in df.columns:
        name = re.sub(r"[\s_]+", " ", str(column)).strip()
        if "tc" not in found and _TC.search(name):
            found["tc"] = column
        elif "radius" not in found and _RADIUS.search(name) and _GRAINY.search(name) and not uncertainty._parse(column):
            found["radius"] = column
    return found


def cooling_columns(df: pd.DataFrame) -> list[str]:
    """The headers of the mineral, of the method, of the grain size and of the closure temperature; none without a mineral or a temperature."""
    found = _where(df)
    return list(found.values()) if {"mineral", "tc"} & set(found) else []


def _radii(df, column) -> pd.Series:
    values = _numbers(df[column])
    if re.search(r"\bmm\b", str(column), re.I):
        values = values * 1000
    return values if re.search(r"radius|rayon", str(column), re.I) else values / 2


def cooling(df: pd.DataFrame, by: str = None, radius: float = RADIUS, method: str = None, rate: float = None) -> pd.DataFrame:
    """
    path, system, age (Ma), celsius and rate (°C/Ma, where the mineral closed) on the rows of df.

    The closure temperature depends on the rate, which depends on the closure temperatures: both are calculated again until
    they agree. by: the column of the rocks, "Sample" or the like by default. radius: µm, for the grains whose size is not in the table.
    method: how the minerals were dated when no column says it. rate: °C/Ma, to keep the same everywhere.
    """
    if not has_ages(df):
        raise ValueError("Ages required")
    held = _where(df)
    if not {"mineral", "tc"} & set(held):
        raise ValueError("A column with the minerals, or with their closure temperatures, required")
    nothing = pd.Series(np.nan, df.index)
    given = _numbers(df[held["tc"]]) if "tc" in held else nothing
    minerals = df[held["mineral"]] if "mineral" in held else pd.Series(None, df.index, dtype=object)
    methods = df[held["method"]] if "method" in held else pd.Series(method, df.index, dtype=object)
    systems = pd.Series([system_of(m, w) for m, w in zip(minerals, methods)], df.index, dtype=object)
    sizes = (_radii(df, held["radius"]) if "radius" in held else nothing).where(lambda v: v > 0).fillna(radius)
    by = by if by in df else "Sample" if "Sample" in df else _named(df, _ROCK)
    paths = df[by].astype(str).where(df[by].notna()) if by else pd.Series("", df.index)
    if by == "Sample":
        paths = paths.map(_rock_of, na_action="ignore")
    age = _dated(df)
    known = age.notna() & (given.notna() | systems.notna())
    if not known.any():
        raise ValueError("Ages of minerals whose closure temperature is known required: " + ", ".join(sorted({s.split(" ")[0].lower() for s in SYSTEMS})) + ", or a column Tc (°C)")
    out = pd.DataFrame({"path": paths.where(known), "system": systems, "age": age.where(known), "celsius": np.nan, "rate": np.nan, "radius": sizes})
    for _, own in out[known].groupby("path", sort=False):
        label = [(s, round(r, 3), t) for s, r, t in zip(own["system"], own["radius"], given[own.index].fillna(-1))]
        steps = {name: own.index[[v == name for v in label]] for name in dict.fromkeys(label)}
        ages = np.array([out.loc[rows, "age"].mean() for rows in steps.values()])
        order, rates = np.argsort(-ages, kind="stable"), np.full(len(steps), rate or FIRST_RATE)
        for _ in range(100):
            heat = np.array([t if t >= 0 else closure(s, r, v) for (s, r, t), v in zip(steps, rates)])
            if rate or len(steps) < 2:
                break
            before = rates
            t, a = heat[order], ages[order]
            falls = (t[:-1] - t[1:]) / np.maximum(a[:-1] - a[1:], 1e-3)
            middle = np.concatenate([falls[:1], (t[:-2] - t[2:]) / np.maximum(a[:-2] - a[2:], 1e-3), falls[-1:]])
            rates = np.empty(len(order))
            rates[order] = np.clip(middle, _SLOWEST, _FASTEST)
            if np.allclose(rates, before, rtol=1e-4):
                break
        for rows, celsius, speed in zip(steps.values(), heat, rates):
            out.loc[rows, "celsius"], out.loc[rows, "rate"] = celsius, speed if rate or len(steps) > 1 else np.nan
    return out


# ── Ages across a crystal ─────────────────────────────────────────────────────

LEAST = 5                                # analyses
APART = 6                                # of χ²: one model is twenty times as likely as the other


@dataclass
class Across:
    """Ages across one crystal. Lengths in µm from the rim."""
    rows: np.ndarray
    x: np.ndarray
    age: np.ndarray
    error: np.ndarray                    # 1σ
    end: str                             # the rim: "first", "last" or "both"
    length: float                        # √(D t) of the diffusion model
    between: tuple                       # at 95 %
    rim: float                           # Ma, of this model
    core: float
    edge: float                          # of the front, µm
    front: tuple                         # Ma, on both sides of it
    chi: tuple                           # χ² of diffusion, of the front, of a single age
    better: str | None                   # "diffusion", "front", "single" or None

    @property
    def free(self) -> int:
        return max(len(self.x) - 3, 1)


def falls(found: pd.DataFrame) -> bool:
    """Whether a rock of cooling() has minerals that closed at different temperatures."""
    return bool((found.dropna(subset=["celsius"]).groupby("path")["celsius"].agg(np.ptp) > 1).any())


def scattered(found: pd.DataFrame) -> bool:
    """Whether the ages of one mineral in one rock of cooling() are far apart, as those of the grains of a sediment: they did not cool together."""
    groups = [own for _, own in found.dropna(subset=["celsius"]).groupby(["path", "celsius"])["age"] if len(own) >= 3]
    return bool(groups) and float(np.median([(own.quantile(0.75) - own.quantile(0.25)) / own.median() for own in groups])) > 0.25


def _erf(x):
    """Error function, within 1.2e-7 (Numerical Recipes), without the 10 MB of scipy."""
    t = 1 / (1 + 0.5 * np.abs(x))
    terms = (-1.26551223, 1.00002368, 0.37409196, 0.09678418, -0.18628806, 0.27886807, -1.13520398, 1.48851587, -0.82215223, 0.17087277)
    tail = t * np.exp(-x ** 2 + sum(c * t ** i for i, c in enumerate(terms)))
    return np.where(x >= 0, 1 - tail, tail - 1)


def _shape(x, length, spot):
    """0 at the rim, 1 in the core, over the width of the spot."""
    at = x[:, None] + spot * (np.arange(9) - 4) / 9
    return _erf(np.maximum(at, 0) / (2 * length)).mean(axis=1)


def _share(x, edge, spot):
    return np.clip((x - edge) / spot + 0.5, 0, 1) if spot else (x >= edge).astype(float)


def _line(shape, age, weight):
    """Least squares of rim + (core - rim) shape: (χ², rim, core)."""
    a, b = np.average(shape, weights=weight), np.average(age, weights=weight)
    spread = np.sum(weight * (shape - a) ** 2)
    slope = np.sum(weight * (shape - a) * (age - b)) / spread if spread > 1e-9 else 0
    rim = b - slope * a
    return float(np.sum(weight * (age - rim - slope * shape) ** 2)), float(rim), float(rim + slope)


def model(x, across: Across, spot: float = 0):
    """Ages of both models at x: (diffusion, front)."""
    x = np.asarray(x, float)
    return (across.rim + (across.core - across.rim) * _shape(x, across.length, spot),
            across.front[0] + (across.front[1] - across.front[0]) * _share(x, across.edge, spot))


def fit_across(x, age, error, rows=None, spot: float = 0) -> Across:
    """
    The two ways to make a rim younger, or older, than the core: diffusion from the edge of a wide crystal, age = rim + (core − rim) erf(x / 2√(Dt)), or
    a front behind which the crystal is new, with one age on each side. spot: µm, the width of an analysis.
    """
    x, age, error = (np.asarray(v, float) for v in (x, age, error))
    typical = np.nanmedian(error) if np.isfinite(error).any() else 0.02 * np.median(age)
    error = np.where(np.isfinite(error) & (error > 0), error, typical)
    weight, best = 1 / error ** 2, None
    low, high = x.min(), x.max()
    for end, at in (("first", x), ("last", high + low - x), ("both", np.minimum(x, high + low - x))):
        if low < 0 or end != "first":
            at = at - at.min() + (low if 0 <= low < 0.2 * high else 0)
        lengths = np.geomspace(max(at.max(), 1e-6) / 200, at.max(), 160)
        slow = [_line(_shape(at, length, spot), age, weight) for length in lengths]
        places = np.unique(at)
        edges = (places[:-1] + places[1:]) / 2
        sharp = [_line(_share(at, edge, spot), age, weight) for edge in edges]
        i, k = int(np.argmin([s[0] for s in slow])), int(np.argmin([s[0] for s in sharp]))
        least = min(slow[i][0], sharp[k][0])
        # two rims are more than one has to suppose: they are kept when they are clearly better
        if best is None or least < best[0] - (APART if end == "both" else 1e-9):
            best = least, end, at, lengths, slow, i, edges[k], sharp[k]
    _, end, at, lengths, slow, i, edge, step = best
    chi, free = np.array([s[0] for s in slow]), max(len(x) - 3, 1)
    inside = lengths[chi <= chi[i] + 3.84 * max(chi[i] / free, 1)]
    single = _line(np.zeros(len(x)), age, weight)[0]
    grown = max(min(chi[i], step[0]) / free, 1)                                  # a scatter larger than the errors
    if single - min(chi[i], step[0]) < 2 * APART * grown:
        better = "single"
    else:
        apart = (step[0] - chi[i]) / grown
        better = "diffusion" if apart > APART else "front" if apart < -APART else None
    return Across(np.arange(len(x)) if rows is None else np.asarray(rows), at, age, error, end, float(lengths[i]), (float(inside[0]), float(inside[-1])), slow[i][1], slow[i][2],
                  float(edge), step[1:], (float(chi[i]), step[0], single), better)


def crystals(df: pd.DataFrame, by: str = None) -> dict[str, np.ndarray]:
    """{crystal: its rows}, with five dated places at least."""
    if "Distance" not in df or not has_ages(df):
        return {}
    known = pd.to_numeric(df["Distance"], errors="coerce").notna() & grain_ages(df, discordance=None)["age"].notna()
    by = by if by in df else _named(df, _CRYSTAL)
    ways = [df[by].astype(str)] if by else []
    if not ways and "Sample" in df:
        names = df["Sample"].astype(str)
        ways = [names, names.map(uncertainty.stem)]
    for way in (*ways, pd.Series("", df.index)):
        found = {str(name): np.flatnonzero((way == name) & known) for name in pd.unique(way[known])}
        if found := {name: rows for name, rows in found.items() if len(rows) >= LEAST}:
            return found
    return {}


def age_profiles(df: pd.DataFrame, by: str = None, spot: float = 0, only=None) -> dict[str, Across]:
    """{crystal: its two models}."""
    df = df.reset_index(drop=True)
    x, dated = pd.to_numeric(df["Distance"], errors="coerce").to_numpy(float) if "Distance" in df else None, None
    out = {}
    for name, rows in crystals(df, by).items():
        if not only or name in only:
            dated = grain_ages(df, discordance=None) if dated is None else dated
            out[name] = fit_across(x[rows], dated["age"].to_numpy(float)[rows], dated["error"].to_numpy(float)[rows], rows, spot)
    return out


def duration(length: float, system: str, celsius: float) -> float:
    """Ma that diffusion takes over √(D t) = length (µm) at this temperature."""
    d0, energy, _ = SYSTEMS[system]
    return (length * 1e-6) ** 2 / (d0 * np.exp(-energy * 1e3 / (R * (celsius + ZERO)))) / (1e6 * YEAR)
