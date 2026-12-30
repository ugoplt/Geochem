"""
Structural formulas of minerals, from analyses in wt% of oxides (electron microprobe), and
which mineral each analysis is: feldspar, pyroxene, olivine, spinel, garnet, amphibole, mica or
chlorite; or a sulfide, from its elements.
"""
from __future__ import annotations

from contextlib import contextmanager
from functools import wraps

import numpy as np
import pandas as pd

from .iron import total_feo

_answers: list | None = None


@contextmanager
def unchanged():
    """Inside, no table changes: what the analyses of each one are is only worked out once."""
    global _answers
    before, _answers = _answers, []
    try:
        yield
    finally:
        _answers = before


def once(answer):
    """answer(df), kept inside unchanged()."""
    @wraps(answer)
    def kept(df):
        if _answers is None:
            return answer(df)
        for asked, table, found in _answers:
            if asked is answer and table is df:
                return found
        found = answer(df)
        _answers.append((answer, df, found))
        return found
    return kept

# oxide: (cation, cations, oxygens) of one formula unit, and its molar mass (g/mol)
OXIDES = {"SiO2": ("Si", 1, 2), "TiO2": ("Ti", 1, 2), "Al2O3": ("Al", 2, 3), "Cr2O3": ("Cr", 2, 3), "FeO": ("Fe", 1, 1), "MnO": ("Mn", 1, 1),
          "MgO": ("Mg", 1, 1), "NiO": ("Ni", 1, 1), "CaO": ("Ca", 1, 1), "Na2O": ("Na", 2, 1), "K2O": ("K", 2, 1)}
MASS = {"SiO2": 60.084, "TiO2": 79.866, "Al2O3": 101.961, "Cr2O3": 151.990, "FeO": 71.844, "MnO": 70.937, "MgO": 40.304, "NiO": 74.692,
        "CaO": 56.077, "Na2O": 61.979, "K2O": 94.196}


def _oxides(df: pd.DataFrame) -> pd.DataFrame:
    """The oxides in wt%, all the iron as FeO, from the elements when there are no oxides, 0 for one that was not analyzed."""
    iron = total_feo(df)
    found = {oxide: iron if oxide == "FeO" else df.get(oxide) for oxide in OXIDES}
    for oxide, (element, atoms, oxygens) in OXIDES.items():         # a probe may give the elements, in ppm here
        if found[oxide] is None and element in df.columns:
            whole = MASS[oxide]
            found[oxide] = pd.to_numeric(df[element], errors="coerce") / 1e4 * whole / (whole - 15.999 * oxygens)
    return pd.DataFrame({oxide: 0.0 if v is None else pd.to_numeric(v, errors="coerce").fillna(0).clip(lower=0) for oxide, v in found.items()},
                        index=df.index)


def cations(df: pd.DataFrame, oxygens: float) -> pd.DataFrame:
    """Cations for this number of oxygens, all the iron being Fe2+. NaN for an empty analysis."""
    moles = _oxides(df).to_numpy(float) / np.array([MASS[oxide] for oxide in OXIDES])
    _, count, oxygen = zip(*OXIDES.values())
    total = moles @ np.array(oxygen, float)
    total[total <= 0] = np.nan
    return pd.DataFrame(moles * np.array(count) * (oxygens / total)[:, None], index=df.index, columns=[name for name, *_ in OXIDES.values()])


def like_an_amphibole(df: pd.DataFrame) -> pd.Series:
    """The cations of a calcic amphibole, whatever the total."""
    f = cations(df, 23)
    small = f.sum(axis=1) - f["Ca"] - f["Na"] - f["K"]
    return (f["Ca"] >= 1.2) & small.between(12.85, 13.95) & f["Si"].between(5.6, 8.2)


def ferric(formula: pd.DataFrame, oxygens: float, ideal: float) -> pd.DataFrame:
    """
    The formula with Fe2 and Fe3 in place of Fe, brought back to the `ideal` number of cations:
    Fe3+ = 2 oxygens (1 - ideal / found), the charge balance of Droop (1987). It takes in all
    the errors of the analysis.
    """
    found = formula.sum(axis=1).where(formula.notna().all(axis=1))
    scaled = formula.mul(ideal / found, axis=0)
    three = (2 * oxygens * (1 - ideal / found)).clip(lower=0)
    three = three.where(~(three > scaled["Fe"]), scaled["Fe"])
    return scaled.drop(columns="Fe").assign(Fe2=scaled["Fe"] - three, Fe3=three)


def _names(df: pd.DataFrame) -> np.ndarray:
    """mineral_of(), without its index."""
    names = np.full(len(df), None, dtype=object)
    if not {"MgO", "CaO", "Al2O3", "Mg", "Ca", "Al"} & set(df.columns):
        return names
    total = _oxides(df).to_numpy().sum(axis=1)
    per_oxygen = {name: v.to_numpy() for name, v in cations(df, 1).items()}
    every = sum(per_oxygen.values())
    whole = _between(total, 94, 104)

    def balanced(oxygens, ideal):
        """The formula for the ideal number of cations, its Fe3+, and True where the iron there is can balance it."""
        found = every * oxygens
        three = 2 * oxygens * (1 - ideal / found)
        fits = (found > 0.985 * ideal) & ((found < 1.01 * ideal) | (three <= per_oxygen["Fe"] * oxygens))
        return {name: v * ideal / every for name, v in per_oxygen.items()}, np.clip(three, 0, None), fits

    with np.errstate(invalid="ignore", divide="ignore"):
        f = {name: 8 * v for name, v in per_oxygen.items()}
        names[whole & _between(f["Si"] + f["Al"], 3.9, 4.1) & _between(f["Ca"] + f["Na"] + f["K"], 0.9, 1.1) & (f["Mg"] + f["Fe"] < 0.1)] = "Feldspar"

        f, _, fits = balanced(6, 4)
        names[whole & fits & _between(f["Si"], 1.6, 2.05) & (f["Al"] < 1.05) & (f["K"] < 0.01)] = "Pyroxene"

        f = {name: 4 * v for name, v in per_oxygen.items()}
        names[whole & _between(f["Si"], 0.93, 1.05) & _between(f["Mg"] + f["Fe"] + f["Mn"] + f["Ca"] + f["Ni"], 1.9, 2.12) & (f["Al"] < 0.05)] = "Olivine"
        names[_between(total, 85, 104) & (f["Si"] < 0.1) & (f["Ca"] < 0.1) & (f["Na"] + f["K"] < 0.05) & _between(4 * every, 2.93, 4.05)] = "Spinel"

        f, three, fits = balanced(12, 8)
        # much ferric iron goes with calcium (andradite); without it, this is an olivine rich in iron
        fits = fits & ((three < 0.6) | (f["Ca"] > 1.5))
        names[whole & fits & _between(f["Si"], 2.8, 3.12) & _between(f["Al"] + f["Cr"] + f["Ti"] + three, 1.7, 2.4)
              & (f["Na"] + f["K"] < 0.1)] = "Garnet"

        # Minerals with water: their oxides do not come to 100 %
        nameless = np.array([n is None for n in names], dtype=bool)
        f = {name: 23 * v for name, v in per_oxygen.items()}
        small = 23 * every - f["Ca"] - f["Na"] - f["K"]          # what fills the tetrahedra and the M1-M3 sites: 13 at least
        calcic = (f["Ca"] >= 1.2) & _between(small, 12.85, 13.95) & _between(f["Si"], 5.6, 8.2)
        others = (f["Ca"] < 1.3) & (small > 13.3) & _between(small + f["Ca"], 14.6, 15.2) & _between(f["Si"], 6, 8.25) & (f["K"] < 0.3)
        # a pyroxene has 7.67 Si here, and nothing is missing from its total
        wet = nameless | (names == "Pyroxene") & (total < 99) & (f["Si"] + f["Al"] > 7.87)
        rock = (df["P2O5"].fillna(0) >= 0.1).to_numpy() if "P2O5" in df else np.zeros(len(df), dtype=bool)          # a picrite has these cations too
        names[_between(total, 92, 99.8) & wet & (calcic | others) & _between(23 * every, 14.7, 16.2) & ~rock] = "Amphibole"

        f = {name: 22 * v for name, v in per_oxygen.items()}
        alkalis, small = f["Na"] + f["K"], 22 * every - f["Ca"] - f["Na"] - f["K"]
        mica = nameless & _between(total, 88, 98.5) & _between(alkalis + f["Ca"], 1.4, 2.15) & (f["Ca"] < 0.3)
        names[mica & _between(f["Si"], 4.8, 6.6) & (f["K"] > 1.2) & _between(small, 13, 14.3) & (f["Mg"] + f["Fe"] > 2.5)] = "Biotite"
        names[mica & _between(f["Si"], 5.7, 7.2) & _between(small, 11.7, 12.6) & (f["Al"] > 3)] = "Muscovite"

        f = {name: 28 * v for name, v in per_oxygen.items()}
        names[nameless & _between(total, 80, 92) & _between(f["Si"], 4.6, 7) & _between(f["Al"], 2, 7) & _between(28 * every, 18.8, 20.4)
              & (f["Ca"] + f["Na"] + f["K"] < 0.4)] = "Chlorite"
    return names


def _between(values, low, high):
    return (values >= low) & (values <= high)


# g/mol
ATOMIC_MASS = {"S": 32.06, "Fe": 55.845, "Cu": 63.546, "Zn": 65.38, "Pb": 207.2, "As": 74.922, "Sb": 121.76, "Ni": 58.693, "Co": 58.933, "Mo": 95.95,
               "Ag": 107.868, "Cd": 112.414, "Se": 78.971, "Sn": 118.71, "Bi": 208.98, "Te": 127.6, "Hg": 200.592, "Mn": 54.938}


def _atoms(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Shares of the atoms (0 to 1) of sulfur and of its metals, and what they weigh together (wt%)."""
    iron = total_feo(df)
    grams = {e: (iron * 1e4 * 55.845 / 71.844 if e == "Fe" and iron is not None else df.get(e)) for e in ATOMIC_MASS}
    grams = pd.DataFrame({e: 0.0 if v is None else pd.to_numeric(v, errors="coerce").fillna(0).clip(lower=0) for e, v in grams.items()}, index=df.index)
    moles = grams / pd.Series(ATOMIC_MASS)
    return moles.div(moles.sum(axis=1).where(lambda v: v > 0), axis=0), grams.sum(axis=1) / 1e4


def _sulfide_names(df: pd.DataFrame) -> pd.Series:
    names = pd.Series(np.nan, index=df.index, dtype=object)
    if "S" not in df.columns:
        return names
    a, weight = _atoms(df)
    whole, metal, sulfur = _between(weight, 94, 104), a["Fe"] + a["Ni"] + a["Co"], a["S"] + a["Se"]

    def near(**shares):
        found = whole
        for element, share in shares.items():
            found = found & _between({"M": metal, "X": sulfur}.get(element, a.get(element)), share - .03, share + .03)
        return found

    for name, fits in {
        "Pyrite": _between(sulfur + a["As"], .64, .69) & near(M=1 / 3) & (a["As"] < .1),
        "Pyrrhotite": near(M=.48, X=.52) & (a["Ni"] < .1),
        "Pentlandite": near(M=9 / 17, X=8 / 17) & (a["Ni"] >= .1),
        "Chalcopyrite": near(Cu=.25, M=.25, X=.5),
        "Cubanite": near(Cu=1 / 6, M=1 / 3, X=.5),
        "Bornite": near(Cu=.5, M=.1, X=.4),
        "Chalcocite": whole & _between(a["Cu"] + a["Ag"], .6, .69) & _between(sulfur, .31, .4) & (a["Fe"] < .03),
        "Covellite": near(Cu=.5, X=.5),
        "Sphalerite": whole & _between(sulfur, .47, .53) & (a["Zn"] > .25) & _between(a["Zn"] + a["Fe"] + a["Cd"] + a["Mn"], .46, .53),
        "Galena": near(Pb=.5, X=.5),
        "Arsenopyrite": near(M=1 / 3) & _between(a["As"], .27, .39) & _between(a["S"], .27, .39),
        "Molybdenite": near(Mo=1 / 3, X=2 / 3),
        "Tetrahedrite-tennantite": near(X=13 / 29) & _between(a["As"] + a["Sb"], .11, .165) & (a["Cu"] + a["Ag"] > .25),
    }.items():
        names[(whole & fits).to_numpy(bool)] = name
    return names


@once
def mineral_of(df: pd.DataFrame) -> pd.Series:
    """The mineral whose formula each analysis fits, NaN when it fits none: a rock, a glass, another mineral."""
    names = pd.Series(_names(df), index=df.index, dtype=object).where(lambda v: v.notna(), np.nan)
    return names.where(names.notna(), _sulfide_names(df))


@once
def mostly_minerals(df: pd.DataFrame) -> bool:
    """True when half of the analyses at least are those of one of these minerals."""
    analyzed = _oxides(df).sum(axis=1) + (df["S"].fillna(0) if "S" in df else 0) > 0
    return bool(analyzed.any()) and mineral_of(df)[analyzed].notna().mean() >= 0.5


def of(df: pd.DataFrame, mineral: str) -> pd.Series:
    """True for the analyses of this mineral. ValueError when the table is not one of minerals, or has none."""
    found = mineral_of(df) == mineral
    if not found.any() or not mostly_minerals(df):
        raise ValueError(f"No analyses of {mineral.lower()}")
    return found


# ── What each mineral is described by ───────────────────────────────────────────

def _percent(*parts) -> list[pd.Series]:
    whole = sum(parts)
    return [100 * p / whole.where(whole > 0) for p in parts]


def feldspar_shares(df) -> list[pd.Series]:
    """An, Ab, Or (mol%)"""
    f = cations(df, 8).where(of(df, "Feldspar"))
    return _percent(f["Ca"], f["Na"], f["K"])


def pyroxene_shares(df) -> list[pd.Series]:
    """Wo, En, Fs (mol%) of the Ca-Mg-Fe pyroxenes; NaN for a sodic one. Fs holds all the iron, and Mn."""
    f = cations(df, 6).where(of(df, "Pyroxene"))
    quad = f["Ca"] + f["Mg"] + f["Fe"]
    f = f.where(quad / (quad + 2 * f["Na"]) > 0.8)               # Morimoto et al. (1988)
    return _percent(f["Ca"], f["Mg"], f["Fe"] + f["Mn"])


def forsterite(df) -> pd.Series:
    f = cations(df, 4).where(of(df, "Olivine"))
    return 100 * f["Mg"] / (f["Mg"] + f["Fe"])


def garnet_shares(df) -> list[pd.Series]:
    """Mg, Fe2+ + Mn, Ca (mol%)"""
    f = ferric(cations(df, 12).where(of(df, "Garnet")), 12, 8)
    return _percent(f["Mg"], f["Fe2"] + f["Mn"], f["Ca"])


def amphibole_formula(df) -> pd.DataFrame:
    """
    The amphiboles for 23 oxygens, with Fe2, Fe3, and what fills the sites: CaB, NaB, NaKA.

    Their Fe3+ is not known, only between two limits, and this takes the middle of them, as Leake
    et al. (1997) advise. It makes the oxygens fewer than 23 before it is counted, thus the cations fewer
    by the same factor. The least iron keeps Si under 8, the total under 16, and what is neither Na
    nor K under 15; the most fills the 8 tetrahedra, the 13 small sites, and the 15 that are not A.
    """
    f = cations(df, 23).where(of(df, "Amphibole"))
    total, small = f.sum(axis=1), f.drop(columns=["Ca", "Na", "K"]).sum(axis=1)
    iron = 1 - f["Fe"] / 46                                         # all the iron ferric
    least = pd.concat([8 / f["Si"], 16 / total, 15 / (small + f["Ca"])], axis=1).min(axis=1).clip(upper=1)
    most = pd.concat([8 / (f["Si"] + f["Al"]), 13 / small, 15 / (total - f["K"]), iron], axis=1).max(axis=1).clip(upper=1)
    scale = (least + pd.concat([least, most], axis=1).min(axis=1)) / 2
    three = 46 * (1 - scale)
    f = f.mul(scale, axis=0)
    three = three.where(~(three > f["Fe"]), f["Fe"])
    small = small * scale
    calcium = f["Ca"].clip(upper=2)
    sodium = pd.concat([(15 - small - f["Ca"]).clip(0), f["Na"]], axis=1).min(axis=1).where(f["Na"].notna())
    return f.drop(columns="Fe").assign(Fe2=f["Fe"] - three, Fe3=three, CaB=calcium, NaB=sodium, NaKA=f["Na"] - sodium + f["K"])


def calcic_amphiboles(df) -> pd.DataFrame:
    """Si, Mg/(Mg + Fe2+), NaKA and the rest of the formula of the calcic amphiboles; NaN for another one."""
    f = amphibole_formula(df)
    f = f.where((f["CaB"] + f["NaB"] >= 1) & (f["NaB"] < 0.5) & (f["CaB"] >= 1.5 - 1e-9))
    return f.assign(Mg_number=f["Mg"] / (f["Mg"] + f["Fe2"]))


def amphibole_names(df) -> pd.Series:
    """The name of each calcic amphibole (Leake et al. 1997), NaN for another mineral."""
    f = calcic_amphiboles(df).round(6)
    si, mg, magnesian = f["Si"], f["Mg_number"], f["Mg_number"] >= 0.5
    full = f["NaKA"] >= 0.5
    aluminous = f["Al"] - (8 - si).clip(0) >= f["Fe3"]              # AlVI against Fe3+
    names = pd.Series(np.nan, index=df.index, dtype=object)

    def give(where, rich, poor):
        names[where & magnesian] = rich
        names[where & ~magnesian] = poor

    known = si.notna() & mg.notna()
    give(known & ~full & (si >= 7.5), "Actinolite", "Ferro-actinolite")
    names[known & ~full & (si >= 7.5) & (mg >= 0.9)] = "Tremolite"
    give(known & ~full & _between(si, 6.5, 7.499999), "Magnesiohornblende", "Ferrohornblende")
    give(known & ~full & (si < 6.5), "Tschermakite", "Ferrotschermakite")
    give(known & full & _between(si, 6.5, 7.5), "Edenite", "Ferro-edenite")
    low = known & full & _between(si, 5.5, 6.499999)
    give(low & aluminous, "Pargasite", "Ferropargasite")
    give(low & ~aluminous, "Magnesiohastingsite", "Hastingsite")
    give(low & (f["Ti"] >= 0.5), "Kaersutite", "Ferrokaersutite")
    return names


def amphibole_places(df) -> tuple[pd.Series, pd.Series]:
    """Si and Mg/(Mg + Fe2+) of the calcic amphiboles."""
    f = calcic_amphiboles(df)
    return f["Si"].where(f["Mg_number"].notna()), f["Mg_number"].where(f["Si"].notna())


def dark_mica_places(df) -> tuple[pd.Series, pd.Series]:
    """Fe/(Fe + Mg) and tetrahedral Al for 11 oxygens."""
    f = cations(df, 11).where(of(df, "Biotite"))
    return f["Fe"] / (f["Fe"] + f["Mg"]), 4 - f["Si"]


def white_mica_places(df) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Si and Al for 11 oxygens, and Na/(Na + K)."""
    f = cations(df, 11).where(of(df, "Muscovite"))
    return f["Si"], f["Al"], f["Na"] / (f["Na"] + f["K"])


def sulfide_shares(df) -> list[pd.Series]:
    """Cu, Fe, S (% of the atoms) of the sulfides that are made of them, NaN for the others and for a rock."""
    if not {"Cu", "S"} <= set(df.columns) and mineral_of(df).isin(["Pyrite", "Pyrrhotite"]).sum() == 0:
        raise ValueError("No analyses of sulfides of copper and iron")
    a, weight = _atoms(df)
    here = (a["Cu"] + a["Fe"] + a["S"] >= .9) & _between(a["S"], .25, .72) & _between(weight, 90, 106)
    if not here.any():
        raise ValueError("No analyses of sulfides of copper and iron")
    return _percent(*(a[e].where(here) for e in ("Cu", "Fe", "S")))


def spinel_formula(df) -> pd.DataFrame:
    return ferric(cations(df, 4).where(of(df, "Spinel")), 4, 3)


def olivine_places(df) -> tuple[pd.Series, pd.Series]:
    """Fo (mol%) and NiO (wt%), NaN where one is missing."""
    nickel = df["NiO"] if "NiO" in df.columns else df["Ni"] / 7858.4 if "Ni" in df.columns else None
    if nickel is None:
        raise ValueError("Missing: NiO")
    fo = forsterite(df)
    return fo.where(nickel.notna()), nickel.where(fo.notna())


def spinel_places(df) -> tuple[pd.Series, pd.Series]:
    """Mg/(Mg + Fe2+) and Cr/(Cr + Al), NaN where one has no meaning."""
    f = spinel_formula(df)
    mg, cr = f["Mg"] / (f["Mg"] + f["Fe2"]).where(lambda v: v > 0), f["Cr"] / (f["Cr"] + f["Al"]).where(lambda v: v > 1e-6)
    return mg.where(cr.notna()), cr.where(mg.notna())


def described(df: pd.DataFrame) -> dict[str, pd.Series]:
    """{name: values}: the mineral of each analysis, and what it is usually given by. Empty for rocks."""
    if not mostly_minerals(df):
        return {}
    names = mineral_of(df)
    found = {"Mineral (calculated)": names}
    some = set(names.dropna())
    if "Feldspar" in some:
        found |= zip(("An", "Ab", "Or"), feldspar_shares(df))
    if "Pyroxene" in some:
        found |= zip(("Wo", "En", "Fs"), pyroxene_shares(df))
    if "Olivine" in some:
        found["Fo"] = forsterite(df)
    if "Garnet" in some:
        found |= zip(("Prp", "Alm + Sps", "Grs"), garnet_shares(df))
    if "Amphibole" in some:
        found["Amphibole name"] = amphibole_names(df)
        found["Si (amphibole)"], found["Mg# (amphibole)"] = amphibole_places(df)
    if "Biotite" in some:
        found["Fe# (biotite)"], found["Al IV (biotite)"] = dark_mica_places(df)
    if "Muscovite" in some:
        found["Si (white mica)"], found["Al (white mica)"], found["Na/(Na+K) (white mica)"] = white_mica_places(df)
    if "Spinel" in some:
        f = spinel_formula(df)
        found["Cr#"] = 100 * f["Cr"] / (f["Cr"] + f["Al"]).where(lambda v: v > 0)
        found["Mg# (spinel)"] = 100 * f["Mg"] / (f["Mg"] + f["Fe2"]).where(lambda v: v > 0)
        found["Fe3+/ΣFe (spinel)"] = f["Fe3"] / (f["Fe2"] + f["Fe3"]).where(lambda v: v > 0)
    return found
