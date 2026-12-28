"""
The CIPW norm: the anhydrous minerals that the major elements of an igneous rock would give.

The steps are those of Cross, Iddings, Pirsson & Washington (1902) as they are taught since, on
the major elements only. When only the total of the iron is known, it is split with the ratio of
Le Maitre (1976), whose coefficients are those transcribed in pyrolite (MIT licence, © CSIRO).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .iron import FEO_PER_FE2O3, total_feo

# {symbol: name}, light minerals first
MINERALS = {
    "Q": "Quartz", "C": "Corundum", "Or": "Orthoclase", "Ab": "Albite", "An": "Anorthite", "Lc": "Leucite", "Ne": "Nepheline",
    "Kp": "Kaliophilite", "Ac": "Acmite", "Ns": "Sodium metasilicate", "Ks": "Potassium metasilicate", "Di": "Diopside", "Wo": "Wollastonite",
    "Hy": "Hypersthene", "Ol": "Olivine", "Cs": "Dicalcium silicate", "Mt": "Magnetite", "Hm": "Hematite", "Il": "Ilmenite",
    "Tn": "Titanite", "Pf": "Perovskite", "Ru": "Rutile", "Ap": "Apatite"}

NEEDED = ("SiO2", "Al2O3", "MgO", "CaO", "Na2O", "K2O")
_MASS = {"SiO2": 60.083, "TiO2": 79.865, "Al2O3": 101.961, "Fe2O3": 159.687, "FeO": 71.844, "MnO": 70.937, "MgO": 40.304,
         "CaO": 56.077, "Na2O": 61.979, "K2O": 94.195, "P2O5": 141.943}


def ferric_split(df: pd.DataFrame, plutonic: bool = False) -> tuple[pd.Series, pd.Series]:
    """
    FeO and Fe2O3 (wt%): as measured where a row has both, else the total split with the ratio of
    Le Maitre (1976) for volcanic, or plutonic, rocks.
    """
    total = total_feo(df)
    if total is None:
        raise ValueError("Iron required")
    alkalis = df["Na2O"] + df["K2O"]
    share = (.88 - .0016 * df["SiO2"] - .027 * alkalis) if plutonic else (.93 - .0042 * df["SiO2"] - .022 * alkalis)
    share = share.clip(0, 1)                                   # FeO/(FeO + Fe2O3), in weight
    both = total / (share + (1 - share) * FEO_PER_FE2O3)
    feo, fe2o3 = both * share, both * (1 - share)
    if {"FeO", "Fe2O3"} <= set(df):
        measured = df["FeO"].notna() & df["Fe2O3"].notna()
        feo, fe2o3 = feo.mask(measured, df["FeO"]), fe2o3.mask(measured, df["Fe2O3"])
    return feo, fe2o3


def cipw(df: pd.DataFrame, plutonic: bool = False) -> pd.DataFrame:
    """The normative minerals (wt%, 100 in all) of each row, NaN where a major element is missing."""
    missing = [name for name in NEEDED if name not in df]
    if missing:
        raise ValueError(f"{', '.join(missing)} required")
    wt = {name: df[name] for name in NEEDED}
    wt["FeO"], wt["Fe2O3"] = ferric_split(df, plutonic)
    for name in ("TiO2", "MnO", "P2O5"):
        wt[name] = df[name].fillna(0) if name in df else pd.Series(0.0, index=df.index)
    n = {name: np.clip(values.to_numpy(float), 0, None) / _MASS[name] for name, values in wt.items()}
    with np.errstate(divide="ignore", invalid="ignore"):
        weights = _minerals(n)
        total = sum(weights.values())
        lost = weights.pop("lost")
        # not a silicate rock: its bases ask for more silica than there is
        out = {name: np.where(np.abs(lost) < 1e-3 * total, 100 * weights[name] / total, np.nan) for name in MINERALS}
    return pd.DataFrame(out, index=df.index)


def _minerals(n: dict) -> dict:
    """The weights of the minerals from the moles of the oxides, and "lost", the silica that is short."""
    def take(wanted, *left):
        """As much as asked for and as there is."""
        return np.minimum.reduce([wanted, *left])

    m = {}
    iron = n["FeO"] + n["MnO"]                                 # manganese goes with ferrous iron
    fe_mass = np.where(iron > 0, (n["FeO"] * _MASS["FeO"] + n["MnO"] * _MASS["MnO"]) / np.where(iron > 0, iron, 1), _MASS["FeO"])
    m["Ap"] = take(n["P2O5"], .3 * n["CaO"])
    lime = n["CaO"] - m["Ap"] / .3
    m["Il"] = take(n["TiO2"], iron)
    iron, titanium = iron - m["Il"], n["TiO2"] - m["Il"]
    alumina, soda, ferric = n["Al2O3"], n["Na2O"], n["Fe2O3"]
    m["Or"] = take(n["K2O"], alumina)
    m["Ks"], alumina = n["K2O"] - m["Or"], alumina - m["Or"]
    m["Ab"] = take(soda, alumina)
    soda, alumina = soda - m["Ab"], alumina - m["Ab"]
    m["Ac"] = take(soda, ferric)
    m["Ns"], ferric = soda - m["Ac"], ferric - m["Ac"]
    m["An"] = take(alumina, lime)
    m["C"], lime = alumina - m["An"], lime - m["An"]
    m["Tn"] = take(titanium, lime)
    m["Ru"], lime = titanium - m["Tn"], lime - m["Tn"]
    m["Mt"] = take(ferric, iron)
    m["Hm"], iron = ferric - m["Mt"], iron - m["Mt"]
    mafic = iron + n["MgO"]
    mafic_mass = np.where(mafic > 0, (iron * fe_mass + n["MgO"] * _MASS["MgO"]) / np.where(mafic > 0, mafic, 1), _MASS["MgO"])
    m["Di"] = take(lime, mafic)
    m["Wo"], m["Hy"] = lime - m["Di"], mafic - m["Di"]

    # the silica: what is over is quartz, what is short is taken back in this order
    silica = {"Tn": 1, "Ac": 4, "Ks": 1, "Ns": 1, "Or": 6, "Ab": 6, "An": 2, "Di": 2, "Wo": 1, "Hy": 1}
    over = n["SiO2"] - sum(k * m[name] for name, k in silica.items())
    m["Q"], short = np.clip(over, 0, None), np.clip(-over, 0, None)
    for name in ("Ol", "Pf", "Ne", "Lc", "Cs", "Kp"):
        m[name] = np.zeros_like(over)
    for source, saved, gives in (("Hy", 1 / 2, {"Ol": 1 / 2}), ("Tn", 1, {"Pf": 1}), ("Ab", 4, {"Ne": 1}), ("Or", 2, {"Lc": 1}),
                                 ("Wo", 1 / 2, {"Cs": 1 / 2}), ("Di", 1, {"Ol": 1 / 2, "Cs": 1 / 2}), ("Lc", 2, {"Kp": 1})):
        turned = take(short / saved, m[source])
        m[source], short = m[source] - turned, short - saved * turned
        for name, share in gives.items():
            m[name] = m[name] + share * turned

    o = _MASS
    mass = {"Q": o["SiO2"], "C": o["Al2O3"], "Or": o["K2O"] + o["Al2O3"] + 6 * o["SiO2"], "Ab": o["Na2O"] + o["Al2O3"] + 6 * o["SiO2"],
            "An": o["CaO"] + o["Al2O3"] + 2 * o["SiO2"], "Lc": o["K2O"] + o["Al2O3"] + 4 * o["SiO2"],
            "Ne": o["Na2O"] + o["Al2O3"] + 2 * o["SiO2"], "Kp": o["K2O"] + o["Al2O3"] + 2 * o["SiO2"],
            "Ac": o["Na2O"] + o["Fe2O3"] + 4 * o["SiO2"], "Ns": o["Na2O"] + o["SiO2"], "Ks": o["K2O"] + o["SiO2"],
            "Di": o["CaO"] + mafic_mass + 2 * o["SiO2"], "Wo": o["CaO"] + o["SiO2"], "Hy": mafic_mass + o["SiO2"],
            "Ol": 2 * mafic_mass + o["SiO2"], "Cs": 2 * o["CaO"] + o["SiO2"], "Mt": fe_mass + o["Fe2O3"], "Hm": o["Fe2O3"],
            "Il": fe_mass + o["TiO2"], "Tn": o["CaO"] + o["TiO2"] + o["SiO2"], "Pf": o["CaO"] + o["TiO2"], "Ru": o["TiO2"],
            "Ap": o["CaO"] / .3 + o["P2O5"]}
    return {**{name: m[name] * mass[name] for name in MINERALS}, "lost": -short * o["SiO2"]}
