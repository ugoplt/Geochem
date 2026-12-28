"""
Structural formulas of minerals, from analyses in wt% of oxides (electron microprobe), and
which mineral each analysis is: feldspar, pyroxene, olivine, spinel or garnet.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .iron import total_feo

# oxide: (cation, cations, oxygens) of one formula unit, and its molar mass (g/mol)
OXIDES = {"SiO2": ("Si", 1, 2), "TiO2": ("Ti", 1, 2), "Al2O3": ("Al", 2, 3), "Cr2O3": ("Cr", 2, 3), "FeO": ("Fe", 1, 1), "MnO": ("Mn", 1, 1),
          "MgO": ("Mg", 1, 1), "NiO": ("Ni", 1, 1), "CaO": ("Ca", 1, 1), "Na2O": ("Na", 2, 1), "K2O": ("K", 2, 1)}
MASS = {"SiO2": 60.084, "TiO2": 79.866, "Al2O3": 101.961, "Cr2O3": 151.990, "FeO": 71.844, "MnO": 70.937, "MgO": 40.304, "NiO": 74.692,
        "CaO": 56.077, "Na2O": 61.979, "K2O": 94.196}


def _oxides(df: pd.DataFrame) -> pd.DataFrame:
    """The oxides in wt%, all the iron as FeO, 0 for one that was not analyzed."""
    iron = total_feo(df)
    found = {oxide: iron if oxide == "FeO" else df.get(oxide) for oxide in OXIDES}
    return pd.DataFrame({oxide: 0.0 if v is None else pd.to_numeric(v, errors="coerce").fillna(0).clip(lower=0) for oxide, v in found.items()},
                        index=df.index)


def cations(df: pd.DataFrame, oxygens: float) -> pd.DataFrame:
    """Cations for this number of oxygens, all the iron being Fe2+. NaN for an empty analysis."""
    moles = _oxides(df).to_numpy(float) / np.array([MASS[oxide] for oxide in OXIDES])
    _, count, oxygen = zip(*OXIDES.values())
    total = moles @ np.array(oxygen, float)
    total[total <= 0] = np.nan
    return pd.DataFrame(moles * np.array(count) * (oxygens / total)[:, None], index=df.index, columns=[name for name, *_ in OXIDES.values()])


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
    if not {"MgO", "CaO", "Al2O3"} & set(df.columns):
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
    return names


def _between(values, low, high):
    return (values >= low) & (values <= high)


def mineral_of(df: pd.DataFrame) -> pd.Series:
    """The mineral whose formula each analysis fits, NaN when it fits none: a rock, a glass, another mineral."""
    return pd.Series(_names(df), index=df.index, dtype=object).where(lambda v: v.notna(), np.nan)


def mostly_minerals(df: pd.DataFrame) -> bool:
    """True when half of the analyses at least are those of one of these minerals."""
    analyzed = _oxides(df).sum(axis=1) > 0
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
    if "Spinel" in some:
        f = spinel_formula(df)
        found["Cr#"] = 100 * f["Cr"] / (f["Cr"] + f["Al"]).where(lambda v: v > 0)
        found["Mg# (spinel)"] = 100 * f["Mg"] / (f["Mg"] + f["Fe2"]).where(lambda v: v > 0)
        found["Fe3+/ΣFe (spinel)"] = f["Fe3"] / (f["Fe2"] + f["Fe3"]).where(lambda v: v > 0)
    return found
