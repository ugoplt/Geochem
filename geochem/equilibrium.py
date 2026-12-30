"""
A crystal and the liquid it grew from, or two crystals grown together: pressure, temperature, and
whether they could be in equilibrium. The equations are those of Putirka (2008):

    clinopyroxene and liquid      T: 33    P: 31, or Neave & Putirka (2017)
    two pyroxenes                 T: 36    P: 39
    olivine and liquid            T: 22
    plagioclase and liquid        T: 24a    H2O: Waters & Lange (2015)

Each crystal is set against every liquid of the table, or against those of its sample, and the mean
is that of the liquids it could be in equilibrium with. A liquid is a glass, a groundmass or a rock:
that it was one is for whoever reads the figure to judge.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import hygrometer, minerals
from .together import FILE, SHEET

ZERO = 273.15
EVERY = "*"                              # asked for as a sample: every liquid of the table
BAROMETERS = {"putirka2008": ("Putirka 2008", 2.9), "neave2017": ("Neave & Putirka 2017", 1.4)}      # what is said, ± kbar
ERRORS = {"clinopyroxene": 45, "two_pyroxenes": (56, 3.2), "olivine": 29, "plagioclase": 36}          # ± °C, ± kbar, of the calibrations
# wt%: at a known temperature (± 10 °C), then with that of equation 24a, on the 214 experiments of Waters & Lange (2015)
WATER_ERRORS = (0.4, 1.3)
WATER_WITHIN = (699, 1301)                                                            # °C, the experiments went from 750 to 1244
EXCHANGE = {"Olivine": (0.30, 0.05), "Clinopyroxene": (0.28, 0.08)}                                    # KD(Fe-Mg) crystal-liquid, Putirka (2008)
PYROXENES = (1.09, 0.14)                                                                               # KD(Fe-Mg) clinopyroxene-orthopyroxene
_ROCKS = ("LOI", "Zr", "Rb", "Sr", "Y", "Ba", "Nb", "La", "Ce", "Th")
_LIQUID = ("SiO2", "Al2O3", "MgO", "CaO", "Na2O", "K2O")
_NEEDED = "Analyses of {} and of a glass or a rock required"


# ── What is a crystal, what is a liquid ─────────────────────────────────────────

@minerals.once
def kinds(df: pd.DataFrame) -> pd.Series:
    """
    mineral_of(), with nothing in a table of rocks, where one may look like a mineral: a dunite like
    an olivine. A microprobe measures neither the loss on ignition nor the traces of the rocks. Of
    several files or sheets together, each one is a table of rocks or one of minerals.
    """
    names = minerals.mineral_of(df)
    if minerals.mostly_minerals(df):
        return names
    origin = next((df[c].astype(str) for c in (FILE, SHEET) if c in df), pd.Series("", index=df.index))
    of_rocks = df[[c for c in _ROCKS if c in df]].notna().any(axis=1).groupby(origin).transform("any")
    return names.where(~of_rocks | (names.notna().groupby(origin).transform("mean") >= 0.5))


@minerals.once
def is_liquid(df: pd.DataFrame) -> pd.Series:
    """The glasses and the rocks with their major elements, whose composition may be that of a magma."""
    if any(o not in df for o in _LIQUID):
        return pd.Series(False, index=df.index)
    oxides = minerals._oxides(df)
    whole, known = oxides.sum(axis=1), kinds(df)
    if FILE in df or SHEET in df:                        # what is not recognized in a file of minerals is a bad analysis
        origin = df[FILE if FILE in df else SHEET].astype(str)
        known = known.where(known.groupby(origin).transform("count") < 0.8 * origin.groupby(origin).transform("size"), "Mineral")
    if minerals.mostly_minerals(df):                     # an amphibole whose total is a little high; a rock has its traces or its loss on ignition
        rock = df[[c for c in (*_ROCKS, "P2O5") if c in df]].notna().any(axis=1)
        known = known.where(rock | ~minerals.like_an_amphibole(df), "Mineral")
    return ((df[list(_LIQUID)] > 0).all(axis=1) & (oxides["FeO"] > 0) & known.isna() & whole.between(85, 104)
            & (100 * oxides["SiO2"] / whole).between(38, 82) & oxides["Al2O3"].between(5, 26))


def _pyroxenes(df, low, high):
    f = minerals.cations(df, 6)
    calcium = 100 * f["Ca"] / (f["Ca"] + f["Mg"] + f["Fe"] + f["Mn"])
    return (kinds(df) == "Pyroxene") & calcium.between(low, high) & f.sum(axis=1).between(3.95, 4.05)


@minerals.once
def clinopyroxenes(df: pd.DataFrame) -> pd.Series:
    return _pyroxenes(df, 20, 60)


@minerals.once
def orthopyroxenes(df: pd.DataFrame) -> pd.Series:
    return _pyroxenes(df, 0, 6)


@minerals.once
def olivines(df: pd.DataFrame) -> pd.Series:
    return kinds(df) == "Olivine"


@minerals.once
def plagioclases(df: pd.DataFrame) -> pd.Series:
    f = minerals.cations(df, 8)
    return (kinds(df) == "Feldspar") & (f["K"] < 0.15 * (f["Ca"] + f["Na"] + f["K"]))


def _plain(name) -> str:
    """MI-19-MT4 and MI19-MT4 are one sample; 1-12 and 11-2 are not."""
    return re.sub(r"(?<=[^\W\d_])[\W_]+|[\W_]+(?=[^\W\d_])", "", str(name).strip().lower())


def _names(df, column) -> pd.Series:
    names = df[column].astype(object)
    return names.map({v: _plain(v) for v in names.dropna().unique()})


def shared_columns(df: pd.DataFrame, one: pd.Series, other: pd.Series) -> list[str]:
    """The columns that give both the same names, as a sample does, those with the most of such names first."""
    found = {}
    for c in df:
        if c != "Sample" and (pd.api.types.is_numeric_dtype(df[c]) or c in (FILE, SHEET)):
            continue
        names = _names(df, c)
        both = set(names[one].dropna()) & set(names[other].dropna())
        if any(re.search(r"[^\W\d_]", v) for v in both):                          # 1, 2, 3… are numbers of analyses
            found[c] = len(both)
    return sorted(found, key=lambda c: (-found[c], c != "Sample"))


def pairing(df: pd.DataFrame, one: pd.Series, other: pd.Series, asked: str = None) -> str | None:
    """The column that says what goes together: the one asked for if it can be, else the first that can. None with EVERY."""
    if asked == EVERY:
        return None
    columns = shared_columns(df, one, other)
    return asked if asked in columns else columns[0] if columns else None


# ── Compositions ────────────────────────────────────────────────────────────────

def _of_liquids(df, where) -> dict[str, np.ndarray]:
    f = minerals.cations(df[where], 1)
    f = f.div(f.sum(axis=1), axis=0)
    return {c: f[c].to_numpy(float) for c in f}


def _of_pyroxenes(df, where) -> dict[str, np.ndarray]:
    """Cations for 6 oxygens, and the components of Putirka (2008)."""
    f = {c: v.to_numpy(float) for c, v in minerals.cations(df[where], 6).items()}
    four = 2 - f["Si"]
    six = f["Al"] - four
    jadeite = np.clip(np.minimum(f["Na"], six), 0, None)
    tschermak = np.clip(six - f["Na"], 0, None)
    titanium = np.clip((four - tschermak) / 2, 0, None)
    diopside = np.clip(f["Ca"] - tschermak - titanium - f["Cr"] / 2, 0, None)
    ferric = np.clip(f["Na"] + four - six - 2 * f["Ti"] - f["Cr"], 0, f["Fe"])
    return {**f, "IV": four, "VI": six, "Jd": jadeite, "CaTs": tschermak, "CrCaTs": f["Cr"] / 2, "DiHd": diopside,
            "EnFs": (f["Fe"] + f["Mg"] - diopside) / 2, "Fe3": ferric}


def _pairs(df, crystals, others, sample):
    """Every crystal with every liquid, or with those of the same name in this column: two arrays of positions."""
    one, other = np.meshgrid(np.arange(crystals.sum()), np.arange(others.sum()), indexing="ij")
    one, other = one.ravel(), other.ravel()
    if sample:
        code, _ = pd.factorize(_names(df, sample))
        same = (code[crystals][one] == code[others][other]) & (code[crystals][one] >= 0)
        one, other = one[same], other[same]
    return one, other


def _mean(df, crystals, one, kept, **values) -> pd.DataFrame:
    """The mean of each value over the liquids kept for each crystal, how many they are, and how much they differ."""
    found = pd.DataFrame({name: v[kept] for name, v in values.items()}).groupby(one[kept])
    count, mean, spread = found.size(), found.mean(), found.std()
    out = pd.DataFrame(np.nan, index=df.index, columns=[*values, *(f"{n}_sd" for n in values), "liquids"])
    rows = np.flatnonzero(crystals.to_numpy())
    for name in values:
        out.iloc[rows[mean.index], out.columns.get_loc(name)] = mean[name].to_numpy()
        out.iloc[rows[mean.index], out.columns.get_loc(f"{name}_sd")] = spread[name].to_numpy()
    out.iloc[rows, out.columns.get_loc("liquids")] = 0
    out.iloc[rows[count.index], out.columns.get_loc("liquids")] = count.to_numpy()
    return out


def _exchange_of(crystal_fe, crystal_mg, liquid, ferric):
    with np.errstate(all="ignore"):
        return (crystal_fe / crystal_mg) / (liquid["Fe"] * (1 - ferric / 100) / liquid["Mg"])


def expected_exchange(kelvin):
    """KD(Fe-Mg) of clinopyroxene and liquid at this temperature (equation 35)."""
    return np.exp(-0.107 - 1719 / kelvin)


# ── Pressures and temperatures ──────────────────────────────────────────────────

def _empty(df):
    return pd.DataFrame({name: np.nan for name in ("P", "T", "P_sd", "T_sd", "liquids")}, index=df.index)


def clinopyroxene_liquid(df: pd.DataFrame, water: float = 0, barometer: str = "putirka2008", sample: str = None,
                         strict: bool = False, ferric: float = 0) -> pd.DataFrame:
    """
    P (kbar) and T (°C) of each clinopyroxene, mean over the liquids in equilibrium with it, their
    standard deviations and the number of these liquids. NaN for the other rows.

    water : H2O of the liquid (wt%); ferric : % of its iron that is Fe3+
    barometer : "putirka2008" (equation 31) or "neave2017"
    sample : column whose names say which liquids go with the crystal, every one when None
    strict : tests En-Fs, Di-Hd and Ca-Ts as well as the exchange of iron and magnesium
    """
    if barometer not in BAROMETERS:
        raise ValueError(f"barometer is one of {', '.join(BAROMETERS)}")
    crystals, liquids = clinopyroxenes(df), is_liquid(df)
    if not crystals.any() or not liquids.any():
        return _empty(df)
    every, melts = _of_pyroxenes(df, crystals), _of_liquids(df, liquids)
    one, other = _pairs(df, crystals, liquids, sample)
    near = np.abs(_exchange_of(every["Fe"][one], every["Mg"][one], {k: melts[k][other] for k in ("Fe", "Mg")}, ferric) - 0.28) < 0.2
    one, other = one[near], other[near]
    c, x = {k: v[one] for k, v in every.items()}, {k: v[other] for k, v in melts.items()}
    alkalis, iron = x["Na"] + x["K"], x["Fe"] + x["Mg"]
    with np.errstate(all="ignore"):
        jadeite = np.log(c["Jd"] / (x["Na"] * x["Al"] * x["Si"] ** 2))
        to_diopside = np.log(c["Jd"] * x["Ca"] * iron / (c["DiHd"] * x["Na"] * x["Al"]))
        under = (7.53 - 0.14 * to_diopside + 0.07 * water - 14.9 * x["Ca"] * x["Si"] - 0.08 * np.log(x["Ti"]) - 3.62 * alkalis
                 - 1.1 * x["Mg"] / iron - 0.18 * np.log(c["EnFs"]))
        if barometer == "putirka2008":
            fixed = (-40.73 - 105.7 * x["Ca"] - 165.5 * alkalis ** 2 - 50.15 * x["Si"] * iron - 3.178 * np.log(c["DiHd"])
                     - 2.205 * np.log(c["EnFs"]) + 0.864 * np.log(c["Al"]) + 0.3962 * water)
            by_heat = 358e-4 + 21.69e-4 * jadeite
        else:
            fixed = -26.2712 - 4.21676 * np.log(c["DiHd"]) + 78.43463 * x["Al"] + 393.8126 * alkalis ** 2
            by_heat = 39.16138e-4 * jadeite
        p = np.full(len(one), 5.0)
        for _ in range(40):
            t = 1e4 / (under - 0.027 * p)
            p = fixed + by_heat * t
        kept = np.isfinite(p) & np.isfinite(t) & (p > -10) & (p < 60) & (t > 700 + ZERO) & (t < 1800 + ZERO)
        kept &= np.abs(_exchange_of(c["Fe"], c["Mg"], x, ferric) - expected_exchange(t)) <= EXCHANGE["Clinopyroxene"][1]
        if strict:
            kept &= _components_agree(c, x, p, t)
    return _mean(df, crystals, one, kept, P=p, T=t - ZERO)


def _components_agree(c, x, p, t):
    """En-Fs and Di-Hd of Mollo et al. (2013), Ca-Ts of Putirka (1999), within what Neave et al. (2019) allow."""
    alkalis = x["Na"] + x["K"]
    enstatite = np.exp(0.018 - 9.61 * x["Ca"] + 7.46 * x["Mg"] * x["Si"] - 0.34 * np.log(x["Al"]) - 3.78 * alkalis - 3737.3 * c["DiHd"] ** 2 / t - 46.8 * p / t)
    diopside = np.exp(-2.18 - 3.16 * x["Ti"] - 0.365 * np.log(x["Al"]) + 0.05 * np.log(x["Mg"]) - 3858.2 * c["EnFs"] ** 2 / t + 2107.4 / t - 17.64 * p / t)
    tschermak = np.exp(2.58 + 0.12 * p / t - 9e-7 * p ** 2 / t + 0.78 * np.log(x["Ca"] * x["Al"] ** 2 * x["Si"]) - 4.3e3 * c["DiHd"] ** 2 / t)
    return (np.abs(enstatite - c["EnFs"]) < 0.05) & (np.abs(diopside - c["DiHd"]) < 0.06) & (np.abs(tschermak - c["CaTs"]) < 0.03)


def two_pyroxenes(df: pd.DataFrame, sample: str = None) -> pd.DataFrame:
    """The same of each clinopyroxene, over the orthopyroxenes in equilibrium with it: "liquids" counts them."""
    crystals, others = clinopyroxenes(df), orthopyroxenes(df)
    if not crystals.any() or not others.any():
        return _empty(df)
    every, beside = _of_pyroxenes(df, crystals), _of_pyroxenes(df, others)
    one, other = _pairs(df, crystals, others, sample)
    with np.errstate(all="ignore"):
        near = np.abs((every["Fe"] / every["Mg"])[one] / (beside["Fe"] / beside["Mg"])[other] - PYROXENES[0]) <= PYROXENES[1]
    one, other = one[near], other[near]
    c, o = {k: v[one] for k, v in every.items()}, {k: v[other] for k, v in beside.items()}
    with np.errstate(all="ignore"):
        ferrosilite = (o["Fe"] + o["Mg"] + o["Mn"] - o["Ti"] - np.clip(o["VI"] - o["Na"] - o["Cr"], 0, None) - o["Ca"]) / 2
        share = o["Mg"] / (o["Mg"] + o["Fe"] + o["Mn"])
        enstatite, diopside = ferrosilite * share, o["Ca"] * share
        half, ferrous = 0.5 * o["Mg"], 0.5 * (o["Fe"] - o["Fe3"])
        activity = (half / (ferrous + half + o["Na"] + o["Ca"] + o["Mn"])) * (half / (half + ferrous + o["Ti"] + o["VI"] + o["Cr"] + o["Fe3"]))
        of_diopside = c["Ca"] / (c["Ca"] + 0.5 * c["Mg"] + 0.5 * (c["Fe"] - c["Fe3"]) + c["Mn"] + c["Na"])
        under = (11.2 - 1.96 * np.log(c["EnFs"] / ferrosilite) - 3.3 * c["Ca"] - 25.8 * c["CrCaTs"] + 33.2 * o["Mn"] - 23.6 * o["Na"]
                 - 2.08 * enstatite - 8.33 * diopside)
        fixed = (-94.25 + 187.7 * o["VI"] + 246.8 * ferrosilite - 212.5 * enstatite + 127.5 * activity - 69.4 * c["EnFs"]
                 - 133.9 * of_diopside - 1.66 * (1 - c["Ca"]) / o["Ca"])
        p = np.full(len(one), 5.0)
        for _ in range(60):
            t = 1e4 / (under - 0.05 * p)
            p = fixed + 0.045 * t
        kept = np.isfinite(p) & np.isfinite(t) & (p > -10) & (p < 60) & (t > 600) & (t < 1700)
    return _mean(df, crystals, one, kept, P=p, T=t)


def olivine_liquid(df: pd.DataFrame, pressure: float = 5, water: float = 0, sample: str = None, ferric: float = 0) -> pd.DataFrame:
    """T (°C) of each olivine at this pressure (kbar), over the liquids in equilibrium with it."""
    crystals, liquids = olivines(df), is_liquid(df)
    if not crystals.any() or not liquids.any():
        return _empty(df)
    every, melts = _of_liquids(df, crystals), _of_liquids(df, liquids)         # fractions of the cations, of the crystal too
    one, other = _pairs(df, crystals, liquids, sample)
    c, x = {k: v[one] for k, v in every.items()}, {k: v[other] for k, v in melts.items()}
    middle, around = EXCHANGE["Olivine"]
    with np.errstate(all="ignore"):
        network = 3.5 * np.log(1 - x["Al"]) + 7 * np.log(1 - x["Ti"])
        gpa = pressure / 10
        t = (15294.6 + 1318.8 * gpa + 2.4834 * gpa ** 2) / (
            8.048 + 2.8352 * np.log(c["Mg"] / x["Mg"]) + 2.097 * np.log(1.5 * (x["Mg"] + x["Fe"] + x["Ca"] + x["Mn"])) + 2.575 * np.log(3 * x["Si"])
            - 1.41 * network + 0.222 * water + 0.5 * gpa)
        kept = np.isfinite(t) & (np.abs(_exchange_of(c["Fe"], c["Mg"], x, ferric) - middle) <= around)
    return _mean(df, crystals, one, kept, T=t)


def _plagioclase_pairs(df, crystals, liquids, sample):
    """(position of the crystal, of the liquid, its An and Ab from 0 to 1, the cations of the liquid) of each pair."""
    f, melts = minerals.cations(df[crystals], 8), _of_liquids(df, liquids)
    whole = f["Ca"] + f["Na"] + f["K"]
    one, other = _pairs(df, crystals, liquids, sample)
    return one, other, (f["Ca"] / whole).to_numpy()[one], (f["Na"] / whole).to_numpy()[one], {k: v[other] for k, v in melts.items()}


def _equation_24a(anorthite, albite, x, pressure, water):
    with np.errstate(all="ignore"):
        return 1e4 / (6.4706 + 0.3128 * np.log(anorthite / (x["Ca"] * x["Al"] ** 2 * x["Si"] ** 2)) - 8.103 * x["Si"] + 4.872 * x["K"]
                      + 1.5346 * albite ** 2 + 8.661 * x["Si"] ** 2 - 3.341e-2 * pressure + 0.18047 * water) - ZERO


def _exchange_kept(anorthite, albite, x, t):
    """Putirka (2008): KD(Ab-An) of 0.10 ± 0.05 below 1050 °C, 0.27 ± 0.11 above."""
    with np.errstate(all="ignore"):
        exchange = albite * x["Al"] * x["Ca"] / (anorthite * x["Na"] * x["Si"])
        return np.where(t < 1050, np.abs(exchange - 0.10) <= 0.05, np.abs(exchange - 0.27) <= 0.11)


def plagioclase_liquid(df: pd.DataFrame, pressure: float = 5, water: float = 0, sample: str = None) -> pd.DataFrame:
    """T (°C) of each plagioclase at this pressure (kbar), over the liquids in equilibrium with it."""
    crystals, liquids = plagioclases(df), is_liquid(df)
    if not crystals.any() or not liquids.any():
        return _empty(df)
    one, _, anorthite, albite, x = _plagioclase_pairs(df, crystals, liquids, sample)
    t = _equation_24a(anorthite, albite, x, pressure, water)
    return _mean(df, crystals, one, np.isfinite(t) & _exchange_kept(anorthite, albite, x, t), T=t)


def plagioclase_water(df: pd.DataFrame, celsius: float = None, pressure: float = 2, sample: str = None) -> pd.DataFrame:
    """
    H2O (wt%) of the liquids in equilibrium with each plagioclase, Waters & Lange (2015), at this temperature (°C) and this
    pressure (kbar).

    celsius : None for that of equation 24a of Putirka (2008), both equations solved together. The water is then three times less
        certain: see WATER_ERRORS
    """
    crystals, liquids = plagioclases(df), is_liquid(df)
    if not crystals.any() or not liquids.any():
        return _empty(df).assign(H2O=np.nan)
    one, other, anorthite, albite, x = _plagioclase_pairs(df, crystals, liquids, sample)
    with np.errstate(all="ignore"):                          # those that no temperature could keep need no calculation
        exchange = albite * x["Al"] * x["Ca"] / (anorthite * x["Na"] * x["Si"])
    near = np.flatnonzero((exchange >= 0.05) & (exchange <= 0.38))
    one, other, anorthite, albite, x = one[near], other[near], anorthite[near], albite[near], {k: v[near] for k, v in x.items()}
    oxides = minerals._oxides(df[liquids])
    melts = {("FeOT" if o == "FeO" else o): oxides[o].to_numpy(float)[other] for o in ("SiO2", "TiO2", "Al2O3", "FeO", "MgO", "CaO", "Na2O", "K2O")}

    def wet(t):
        return hygrometer.water(t, pressure, anorthite, albite, melts)

    if celsius is None:
        low, high = np.full(len(near), 1.0), np.full(len(near), 5.0)
        off = low - wet(_equation_24a(anorthite, albite, x, pressure, low))
        with np.errstate(all="ignore"):
            for _ in range(8):                               # secants: almost a straight line
                now = high - wet(_equation_24a(anorthite, albite, x, pressure, high))
                step = np.where(np.abs(now) < 1e-4, 0, now * (high - low) / (now - off))
                low, off, high = high, now, high - np.clip(step, -8, 8)
        h, t = high, _equation_24a(anorthite, albite, x, pressure, high)
        h = np.where(np.abs(now) < 0.01, h, np.nan)
    else:
        t = np.full(len(near), float(celsius))
        h = wet(t)
    # the activities are polynomials of the temperature, that mean nothing far from the experiments
    kept = (t > WATER_WITHIN[0]) & (t < WATER_WITHIN[1]) & (h > -1) & (h < 12) & _exchange_kept(anorthite, albite, x, t)
    found = _mean(df, crystals, one, kept, T=t, H2O=h)
    return found.assign(H2O=found["H2O"].clip(lower=0))


def columns(df: pd.DataFrame, pressure: float = 5, water: float = 0, barometer: str = "putirka2008", sample: str = None,
            strict: bool = False, ferric: float = 0, celsius: float = None) -> dict[str, pd.Series]:
    """Everything above that the table allows, as columns for it. sample : see pairing()."""
    cpx, liquids = clinopyroxenes(df), is_liquid(df)
    found = {}

    def add(crystals, others, values, names, count):
        if crystals.any() and others.any():
            answer = values(pairing(df, crystals, others, sample))
            found.update({name: answer[value] for name, value in {**names, count: "liquids"}.items()} if answer["T"].notna().any() else {})

    add(cpx, liquids, lambda c: clinopyroxene_liquid(df, water, barometer, c, strict, ferric),
        {"P clinopyroxene-liquid (kbar)": "P", "T clinopyroxene-liquid (°C)": "T"}, "Liquids for clinopyroxene")
    add(cpx, orthopyroxenes(df), lambda c: two_pyroxenes(df, c), {"P two pyroxenes (kbar)": "P", "T two pyroxenes (°C)": "T"}, "Orthopyroxenes for clinopyroxene")
    add(olivines(df), liquids, lambda c: olivine_liquid(df, pressure, water, c, ferric), {f"T olivine-liquid, {pressure:g} kbar (°C)": "T"}, "Liquids for olivine")
    add(plagioclases(df), liquids, lambda c: plagioclase_liquid(df, pressure, water, c), {f"T plagioclase-liquid, {pressure:g} kbar (°C)": "T"}, "Liquids for plagioclase")
    add(plagioclases(df), liquids, lambda c: plagioclase_water(df, celsius, pressure, c),
        {f"H2O plagioclase-liquid{f', {celsius:g} °C' if celsius else ''} (wt%)": "H2O"}, "Liquids for water")
    return found


# ── Exchange of iron and magnesium ──────────────────────────────────────────────

def exchange(df: pd.DataFrame, mineral: str = "Olivine", sample: str = None, ferric: float = 0) -> pd.DataFrame:
    """
    100 Mg/(Mg + Fe) of each crystal and of its liquid, the mean of its sample, and their KD(Fe-Mg).
    mineral : "Olivine" or "Clinopyroxene"
    """
    crystals, liquids = (olivines if mineral == "Olivine" else clinopyroxenes)(df), is_liquid(df)
    if not crystals.any() or not liquids.any():
        raise ValueError(_NEEDED.format(mineral.lower()))
    f = minerals.cations(df, 4)
    ratio = f["Fe"] / f["Mg"].where(f["Mg"] > 0)
    melt = ratio.where(liquids) * (1 - ferric / 100)
    names = _names(df, sample) if sample else None
    beside = names.map(melt.groupby(names).mean()).astype(float) if sample else pd.Series(melt.mean(), index=df.index)
    beside = beside.where(crystals)
    crystal = ratio.where(crystals & beside.notna())
    return pd.DataFrame({"crystal": 100 / (1 + crystal), "liquid": 100 / (1 + beside), "KD": crystal / beside})


def equilibrium_line(liquid, exchange):
    """100 Mg# of the crystal in equilibrium with a liquid of this 100 Mg#."""
    return 100 / (1 + exchange * (100 - liquid) / liquid)
