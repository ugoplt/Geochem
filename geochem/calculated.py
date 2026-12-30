"""What is usually calculated from an analysis, in one table: names, indices, ratios, temperatures."""
from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.path import Path

from .diagrams.fertility import _is_zircon, is_apatite
from .diagrams.major import TAS_FIELDS
from .diagrams.sediments import cia
from .diagrams.zircon import delta_fmq, ti_in_zircon
from .formula import FormulaError, read
from .grain_size import grain_statistics
from .hafnium import hafnium
from .minerals import described
from .molybdenite import model_age
from .neodymium import model_ages
from .norm import cipw
from .organic import _held, organic
from . import equilibrium, thermometers
from . import mantle as melting
from .texture import SOIL, folk_name, grain_shares, usda_name

# {column: formula}, see formula.py
ROCK = {"Mg#": "Mg#", "Fe*": "FeOT/(FeOT + MgO)", "Na2O + K2O": "Na2O + K2O", "A/CNK": "A/CNK", "A/NK": "A/NK", "CIA": "CIA", "AI": "AI", "CCPI": "CCPI"}
RARE_EARTHS = {"(La/Yb)N": "(La/Yb)N", "(La/Sm)N": "(La/Sm)N", "(Gd/Yb)N": "(Gd/Yb)N", "Eu/Eu*": "Eu/Eu*", "Ce/Ce*": "Ce/Ce*", "La/Yb": "La/Yb"}
RATIOS = {name: name for name in ("Sr/Y", "Rb/Sr", "Th/U", "Nb/Ta", "Zr/Hf", "Zr/Y", "Nb/Y", "Th/Yb", "Nb/Yb", "Ti/V")}
ORGANIC = {"HI": "HI (mg HC/g TOC)", "OI": "OI (mg CO2/g TOC)", "C/N": "C/N (atomic)"}
OF_A_ROCK = {"Nb/Ta", "Zr/Hf", "Zr/Y", "Nb/Y", "Th/Yb", "Nb/Yb", "Ti/V", "Rb/Sr"}


def tas_name(silica: pd.Series, alkalis: pd.Series) -> pd.Series:
    """The field of the TAS where each analysis falls, NaN outside all of them."""
    names = pd.Series(np.nan, index=silica.index, dtype=object)
    some = silica.notna() & alkalis.notna()
    places = np.column_stack([silica[some], alkalis[some]])
    for name, corners in TAS_FIELDS.items():
        # a hair to the left and below: a limit belongs to the field on its right
        inside = Path([*corners, corners[0]]).contains_points(places + 1e-9) if len(places) else []
        names.loc[names[some].index[np.asarray(inside, bool)]] = name
    return names


def _temperatures(df, mineral, pressure, sample, method) -> dict[str, pd.Series]:
    """Of a rock its saturation in zircon and apatite, of minerals what they say of their pressure and temperature."""
    found = {}
    if not mineral:
        for name, answer in (("T zircon saturation (°C)", lambda: thermometers.zircon_temperature(df, method)), ("T apatite saturation (°C)", lambda: thermometers.apatite_temperature(df))):
            try:
                found[name] = answer()
            except ValueError:                             # a column is missing
                pass
        return found
    found["P amphibole (kbar)"], found["T amphibole (°C)"] = thermometers.amphibole_conditions(df)
    found[f"T clinopyroxene, {pressure:g} kbar (°C)"] = thermometers.clinopyroxene_temperature(df, pressure)
    if column := thermometers.sample_column(df, sample):
        found[f"T garnet-biotite, {pressure:g} kbar (°C)"] = thermometers.garnet_biotite_temperature(*thermometers.biotites_of_garnets(df, column), pressure)
    return found


def calculated(df: pd.DataFrame, carbonates: bool = False, plutonic: bool = False, initial=(),
               pressure: float = 5, sample: str = None, zircon_saturation: str = "boehnke2013",
               liquid: dict = None, mantle: dict = None) -> pd.DataFrame:
    """One row per row of df, one column per value that at least one analysis allows. carbonates : see sediments.cia(), plutonic : see norm.cipw(), initial : see hafnium(). pressure (kbar), sample, zircon_saturation : see thermometers, liquid : what equilibrium.columns() is given, mantle : what mantle.columns() is."""
    zircon = _is_zircon(df)
    if df.attrs.get("water"):
        return pd.DataFrame(index=df.index)
    found = {} if zircon else described(df)
    mineral = zircon or is_apatite(df) or bool(found)
    if not mineral and {"SiO2", "Na2O", "K2O"} <= set(df):
        found["TAS"] = tas_name(df["SiO2"], df["Na2O"] + df["K2O"])
    for name, formula in {**({} if mineral else ROCK), **RARE_EARTHS, **RATIOS}.items():
        if mineral and name in OF_A_ROCK:
            continue
        try:
            found[name] = read(formula, df).values
        except FormulaError:
            pass
    if carbonates and "CIA" in found:
        found["CIA"] = cia(df, True)
    if not mineral:
        try:
            norm = cipw(df, plutonic)
        except ValueError:                             # without every major element
            pass
        else:
            found |= {f"{name} (norm)": norm[name] for name in norm if norm[name].max() > 0}
    found |= _temperatures(df, mineral, pressure, sample, zircon_saturation)
    if not zircon:
        found |= equilibrium.columns(df, pressure, **(liquid or {}))
        found |= melting.columns(df, **(mantle or {}))
    if zircon:
        if "Ti" in df:
            found["T Ti-in-zircon (°C)"] = ti_in_zircon(df["Ti"])
        if {"Ce", "U", "Ti"} <= set(df):
            found["ΔFMQ"] = delta_fmq(df)
    try:
        grains = hafnium(df, initial)
    except ValueError:                                     # no Hf isotopes, or no age
        pass
    else:
        found |= {"εHf(t)": grains["value"], "Hf TDM (Ma)": grains["tdm"], "Hf TDM2 (Ma)": grains["tdm2"]}
    try:
        rocks = model_ages(df, initial)
    except ValueError:                                     # no Nd isotopes
        pass
    else:
        found |= {"εNd(t)": rocks["value"], "Nd TDM (Ma)": rocks["tdm"], "Nd TDM2 (Ma)": rocks["tdm2"]}
    shales = organic(df)
    given = {name for name, _ in _held(df).values()}
    found |= {said: shales[name] for name, said in ORGANIC.items() if name in shales and (name not in given or name == "C/N")}
    try:
        found["Re-Os model age (Ma)"] = model_age(df)
    except ValueError:                                     # not molybdenites
        pass
    try:
        found |= grain_statistics(df)
    except ValueError:                                     # no classes of sizes
        pass
    try:
        grains = grain_shares(df)
    except ValueError:                                     # no sand, silt and clay
        pass
    else:
        found |= {"Texture (Folk)": folk_name(*grains), "Texture (USDA)": usda_name(*grain_shares(df, SOIL))}
    return pd.DataFrame(found, index=df.index).dropna(axis=1, how="all")
