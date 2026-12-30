"""
From a basalt to the mantle it came from: the olivine it lost, and the pressure and temperature of its last equilibrium
with a peridotite.

Olivine in equilibrium with the magma is added little by little until it is that of the mantle (Fo 90). The iron and
magnesium exchange is that of Tamura et al. (2000), as in Lee et al. (2009), or a number. Fe3+ stays in the magma.
Temperature and pressure: Lee et al. (2009), equations 2 and 3, or Plank & Forsyth (2016), equations 1 to 3, both for a
magma in equilibrium with olivine and orthopyroxene. Solidus: Hirschmann (2000). Adiabats: Katz et al. (2003).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .iron import total_feo
from .equilibrium import is_liquid
from .thermometers import ZERO

# {method: (its name, ± GPa, ± °C)}. Lee et al. give 0.2 GPa and 3 %
METHODS = {"lee2009": ("Lee et al. 2009", 0.2, 40), "plank2016": ("Plank & Forsyth 2016", 0.24, 39)}
OXIDES = {"SiO2": 60.084, "TiO2": 79.866, "Al2O3": 101.961, "Fe2O3": 159.688, "FeO": 71.844, "MnO": 70.937, "MgO": 40.304, "CaO": 56.077,
          "Na2O": 61.979, "K2O": 94.196, "P2O5": 141.945, "Cr2O3": 151.990, "H2O": 18.015}
CATIONS = {"Al2O3": 2, "Fe2O3": 2, "Na2O": 2, "K2O": 2, "P2O5": 2, "Cr2O3": 2, "H2O": 2}
NEEDED = ("SiO2", "Al2O3", "MgO", "CaO", "Na2O", "K2O")
LEAST = 8.5                            # wt% MgO: below, more than olivine has crystallized
SILICA = (40, 54)                      # wt%, the basalts
MOST = 40                              # % of olivine added
_STEP = 0.0005


def _basalts(df: pd.DataFrame, least: float) -> tuple[pd.DataFrame, pd.Series]:
    """(the oxides, dry and brought to 100 %, all the iron as FeO; the rows that are basalts with nothing but olivine lost)"""
    iron = total_feo(df)
    gone = [c for c in NEEDED if c not in df] + ["FeOT"] * (iron is None)
    if gone:
        raise ValueError(f"Required columns missing: {gone}")
    found = pd.DataFrame({c: pd.to_numeric(df[c], errors="coerce") if c in df else np.nan for c in OXIDES}, index=df.index)
    found["FeO"], found["Fe2O3"], found["H2O"] = iron, 0.0, 0.0
    whole = (found[[*NEEDED, "FeO"]] > 0).all(axis=1) & is_liquid(df)
    found = found.fillna(0)
    found = 100 * found.div(found.sum(axis=1), axis=0)
    return found, whole & (found["MgO"] >= least) & found["SiO2"].between(*SILICA)


def _forsterite(oxides: dict, exchange) -> np.ndarray:
    """Mg/(Mg + Fe2+) of the olivine in equilibrium with this magma."""
    cations = {c: oxides[c] / mass * CATIONS.get(c, 1) for c, mass in OXIDES.items()}
    if exchange is None:
        total = sum(cations.values())
        exchange = 0.25324 + 0.0033663 * 100 * (cations["MgO"] + 0.33 * cations["FeO"]) / total          # Tamura et al. (2000)
    return 1 / (1 + exchange * cations["FeO"] / cations["MgO"])


def primary(df: pd.DataFrame, forsterite: float = 90, exchange: float = None, ferric: float = 15, water: float = 0, least: float = LEAST) -> pd.DataFrame:
    """
    The magma that left the mantle: its oxides (wt%, 100 % with the water), FeOT, and `olivine`, % of olivine in it that was
    added. NaN for what is no basalt, has less MgO than `least`, or has more magnesium than that magma already.

    forsterite : Fo of the olivine of the mantle. exchange : KD(Fe-Mg) of olivine and magma, that of Tamura et al. (2000) when None
    ferric : % of the iron that is Fe3+. water : wt% H2O of the lava
    """
    dry, kept = _basalts(df, least)
    now = {c: dry[c].where(kept).to_numpy(float).copy() for c in OXIDES}
    now["Fe2O3"] = now["FeO"] * ferric / 100 * OXIDES["Fe2O3"] / (2 * OXIDES["FeO"])
    now["FeO"] = now["FeO"] * (1 - ferric / 100)
    now["H2O"] = np.where(kept, float(water), np.nan)
    whole = sum(now.values())
    now = {c: 100 * v / whole for c, v in now.items()}
    target, added = forsterite / 100, np.where(kept, 0.0, np.nan)
    with np.errstate(invalid="ignore"):
        left = _forsterite(now, exchange) < target
        started = left.copy()
        while left.any():
            fo = _forsterite(now, exchange)
            left &= fo < target
            olivine = {"SiO2": OXIDES["SiO2"], "MgO": 2 * fo * OXIDES["MgO"], "FeO": 2 * (1 - fo) * OXIDES["FeO"]}
            mass = sum(olivine.values())
            for c in now:
                now[c] = np.where(left, (now[c] + _STEP * 100 * olivine.get(c, 0) / mass) / (1 + _STEP), now[c])
            added = np.where(left, added + _STEP, added)
            left &= added / (1 + added) < MOST / 100
        done = started & (_forsterite(now, exchange) >= target)
    out = pd.DataFrame(now, index=df.index)
    out["FeOT"] = out["FeO"] + out["Fe2O3"] * 2 * OXIDES["FeO"] / OXIDES["Fe2O3"]
    out["olivine"] = 100 * added / (1 + added)
    return out.where(pd.Series(done, index=df.index), np.nan)


def _species(magma: pd.DataFrame, dry: bool) -> pd.DataFrame:
    """The parts of the melt written on 8 oxygens, in mol% (Lee et al. 2009, appendix A)."""
    n = pd.DataFrame({c: magma[c] / mass for c, mass in OXIDES.items() if not dry or c != "H2O"})
    found = pd.DataFrame({
        "Si": (n["SiO2"] - (n["FeO"] + n["MgO"] + n["CaO"] + n["MnO"]) / 2 - n["Na2O"] - n["K2O"]) / 4, "Al": (n["Al2O3"] - n["Na2O"]) * 3 / 8,
        "Fe": n["FeO"] / 4, "Fe3": n["Fe2O3"] * 3 / 8, "Mg": n["MgO"] / 4, "Ca": n["CaO"] / 4, "Na": n["Na2O"], "K": n["K2O"],
        "Ti": n["TiO2"] / 4, "Mn": n["MnO"] / 4, "Cr": n["Cr2O3"] * 3 / 8, "P": n["P2O5"] * 5 / 8})
    total = found.sum(axis=1)
    if not dry:
        found["H"] = n["H2O"] / 8
    return 100 * found.div(total, axis=0)


def conditions(df: pd.DataFrame, method: str = "lee2009", forsterite: float = 90, exchange: float = None, ferric: float = 15, water: float = 0,
               least: float = LEAST) -> pd.DataFrame:
    """P (GPa) and T (°C) of the last equilibrium with the mantle, and `olivine` and `MgO` of the primary magma. See primary()."""
    magma = primary(df, forsterite, exchange, ferric, water, least)
    x = _species(magma, dry=method == "plank2016")
    with np.errstate(invalid="ignore", divide="ignore"):
        silica = np.log(x["Si"].where(x["Si"] > 0))
        if method == "lee2009":
            kelvin = 916.45 + 13.68 * x["Mg"] + 4580 / x["Si"] - 0.509 * x["H"] * x["Mg"] + ZERO
            pressure = (silica - 4.019 + 0.0165 * x["Fe"] + 0.0005 * x["Ca"] ** 2) / (-770 / kelvin + 0.0058 * np.sqrt(kelvin) - 0.003 * x["H"])
        elif method == "plank2016":
            h = magma["H2O"]
            kelvin = 1264.5 + 7.85 * x["Mg"] + 8545 / x["Si"] - 5.96 * x["Al"] - (40.4 * h - 2.97 * h ** 2 + 0.0761 * h ** 3)
            top = silica - 4.045 + 0.0114 * x["Fe"] + 0.00052 * x["Ca"] ** 2 + 0.0024 * x["Mg"]

            def at(kelvin):
                return top / (-336.3 / kelvin - 0.0007 * np.sqrt(kelvin))

            pressure = at(kelvin)
            deep = pressure > 2                     # with CO2, that the silica gives away
            kelvin = kelvin.where(~deep, kelvin - (50.3 - 100 * magma["SiO2"] / (100 - h)) / 0.12804)
            pressure = at(kelvin)
        else:
            raise ValueError(f"method: {', '.join(METHODS)}")
    return pd.DataFrame({"P": pressure, "T": kelvin - ZERO, "olivine": magma["olivine"], "MgO": magma["MgO"]}).astype(float)


def solidus(pressure):
    """°C at which a dry fertile peridotite starts to melt, from 0 to 10 GPa (Hirschmann 2000)."""
    return 1120.661 + 132.899 * pressure - 5.104 * pressure ** 2


def adiabat(potential: float, pressure):
    """°C of a solid mantle of this potential temperature: expansion 4e-5 /K, 3300 kg/m3, 1000 J/kg/K (Katz et al. 2003)."""
    return (potential + ZERO) * np.exp(4e-5 * pressure * 1e9 / (3300 * 1000)) - ZERO


def columns(df: pd.DataFrame, **given) -> dict[str, pd.Series]:
    """What calculated() adds to the table of a basalt."""
    try:
        found = conditions(df, **given)
    except ValueError:
        return {}
    if found["T"].isna().all():
        return {}
    return {"Olivine added (%)": found["olivine"], "MgO of the primary magma (wt%)": found["MgO"], "P mantle melting (GPa)": found["P"], "T mantle melting (°C)": found["T"]}
