"""
Temperatures and pressures from the composition of rocks and minerals.

Zircon saturation: Boehnke et al. (2013), Watson & Harrison (1983). Apatite saturation: Harrison & Watson (1984).
Amphibole: pressure of Mutch et al. (2016), temperature of Putirka (2016), equation 5. Clinopyroxene: Putirka (2008),
equation 32d. Garnet and biotite: Ferry & Spear (1978).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import minerals

ZERO = 273.15
ZIRCONIUM = 91.224 / 183.31 * 1e6      # ppm in zircon
PHOSPHATE = 42.0                       # wt% P2O5 in apatite

# ln(Zr in zircon / Zr in the melt) = slope / T - by_m (M - 1) - less; and the M of the experiments
ZIRCON = {"boehnke2013": ("Boehnke et al. 2013", 10108, 1.16, 1.48, (0.88, 2.1)), "watson1983": ("Watson & Harrison 1983", 12900, 0.85, 3.80, (0.9, 1.7))}
SILICA = (45, 75)                      # wt%, experiments of Harrison & Watson (1984)
GARNET_BIOTITE = (550, 800)            # °C, those of Ferry & Spear (1978)
ROCK = ("SiO2", "Al2O3", "CaO", "Na2O", "K2O")


# ── Saturation of a melt ────────────────────────────────────────────────────────

def _kinds(df: pd.DataFrame) -> pd.Series:
    """mineral_of(), with nothing in a table of rocks, where one may look like a mineral."""
    names = minerals.mineral_of(df)
    return names if minerals.mostly_minerals(df) else names.where(names.isna())


def _of_a_melt(df: pd.DataFrame) -> pd.Series:
    return _kinds(df).isna()


def melt_m(df: pd.DataFrame) -> pd.Series:
    """M = (Na + K + 2 Ca)/(Al Si), in fractions of cations. NaN for a mineral, or a rock without its majors."""
    if missing := [o for o in ROCK if o not in df]:
        raise ValueError(f"Required columns missing: {missing}")
    f = minerals.cations(df, 1)
    f = f.div(f.sum(axis=1), axis=0).where((df[list(ROCK)] > 0).all(axis=1) & _of_a_melt(df))
    return (f["Na"] + f["K"] + 2 * f["Ca"]) / (f["Al"] * f["Si"])


def saturated_zirconium(celsius, m, method: str = "boehnke2013"):
    """Zr (ppm) of a melt in equilibrium with zircon."""
    _, slope, by_m, less, _ = ZIRCON[method]
    return ZIRCONIUM / np.exp(slope / (celsius + ZERO) - by_m * (m - 1) - less)


def zircon_temperature(df: pd.DataFrame, method: str = "boehnke2013") -> pd.Series:
    """Temperature (°C) of zircon saturation, NaN outside the M of the experiments."""
    m = melt_m(df)
    if "Zr" not in df:
        raise ValueError("Required columns missing: ['Zr']")
    _, slope, by_m, less, (low, high) = ZIRCON[method]
    inside = (m >= low) & (m <= high) & (df["Zr"] > 0)
    return slope / (np.log(ZIRCONIUM / df["Zr"].where(inside)) + by_m * (m - 1) + less) - ZERO


def saturated_phosphate(celsius, silica):
    """P2O5 (wt%) of a melt with this SiO2 (wt%) in equilibrium with apatite."""
    s = silica / 100 - 0.5
    return PHOSPHATE / np.exp((8400 + 26400 * s) / (celsius + ZERO) - 3.1 - 12.4 * s)


def apatite_temperature(df: pd.DataFrame) -> pd.Series:
    """Temperature (°C) of apatite saturation, NaN outside the silica of the experiments."""
    if missing := [o for o in ("SiO2", "P2O5") if o not in df]:
        raise ValueError(f"Required columns missing: {missing}")
    inside = (df["SiO2"] >= SILICA[0]) & (df["SiO2"] <= SILICA[1]) & (df["P2O5"] > 0) & _of_a_melt(df)
    s = df["SiO2"].where(inside) / 100 - 0.5
    return (8400 + 26400 * s) / (np.log(PHOSPHATE / df["P2O5"].where(inside)) + 3.1 + 12.4 * s) - ZERO


# ── Minerals ────────────────────────────────────────────────────────────────────

def amphibole_conditions(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Pressure (kbar) and temperature (°C) of the calcic amphiboles, NaN for the other analyses."""
    if not (_kinds(df) == "Amphibole").any():
        return pd.Series(np.nan, index=df.index), pd.Series(np.nan, index=df.index)
    f = minerals.calcic_amphiboles(df)
    aluminium = f["Al"].where(f["Mg_number"].notna())
    whole = minerals.cations(df, 23).where(aluminium.notna())
    return 0.5 + 0.331 * aluminium + 0.995 * aluminium ** 2, \
        1781 - 132.74 * whole["Si"] + 116.6 * whole["Ti"] - 69.41 * whole["Fe"] + 101.62 * whole["Na"]


def clinopyroxene_temperature(df: pd.DataFrame, pressure: float = 5) -> pd.Series:
    """Temperature (°C) of the clinopyroxenes at this pressure (kbar), NaN for the other analyses."""
    if not (_kinds(df) == "Pyroxene").any():
        return pd.Series(np.nan, index=df.index)
    f = minerals.cations(df, 6).where(minerals.pyroxene_shares(df)[0] >= 20)
    enstatite = (1 - f["Ca"] - f["Na"] - f["K"]) * (1 - 0.5 * (f["Al"] + f["Cr"] + f["Na"] + f["K"]))
    under = 61.1 + 36.6 * f["Ti"] + 10.9 * f["Fe"] - 0.95 * (f["Al"] + f["Cr"] - f["Na"] - f["K"]) + 0.395 * np.log(enstatite.where(enstatite > 0)) ** 2
    return (93100 + 544 * pressure) / under - ZERO


def _mg_over_fe(df: pd.DataFrame, mineral: str) -> pd.Series:
    f = minerals.cations(df, 12).where(minerals.of(df, mineral))
    return f["Mg"] / f["Fe"].where(f["Fe"] > 0)


def sample_columns(df: pd.DataFrame) -> list[str]:
    """The columns that have garnet and biotite under the same name, those with the most of such names first."""
    names = _kinds(df)
    garnet, biotite = names == "Garnet", names == "Biotite"
    if not garnet.any() or not biotite.any():
        return []
    # a column that says the mineral has none
    pairs = {c: len(set(df.loc[garnet, c].dropna()) & set(df.loc[biotite, c].dropna())) for c in df if c == "Sample" or not pd.api.types.is_numeric_dtype(df[c])}
    return sorted((c for c, n in pairs.items() if n), key=lambda c: -pairs[c])


def sample_column(df: pd.DataFrame, asked: str = None) -> str | None:
    """The one asked for if it can be, "Sample", else the first of sample_columns()."""
    columns = sample_columns(df)
    return next((c for c in (asked, "Sample") if c in columns), columns[0] if columns else None)


def biotites_of_garnets(df: pd.DataFrame, sample: str) -> tuple[pd.Series, pd.Series]:
    """Mg/Fe of each garnet, and the mean one of the biotites of the same sample; NaN elsewhere."""
    garnet, biotite = _mg_over_fe(df, "Garnet"), _mg_over_fe(df, "Biotite")
    beside = df[sample].map(biotite.groupby(df[sample]).mean()).astype(float)
    both = garnet.notna() & beside.notna()
    return garnet.where(both), beside.where(both)


def garnet_biotite_temperature(garnet, biotite, pressure: float = 5):
    """Temperature (°C) from the Mg/Fe of both minerals, at this pressure (kbar)."""
    return (12454 + 57 * pressure) / (4.662 - 3 * 1.987 * np.log(garnet / biotite)) - ZERO


def garnet_over_biotite(celsius, pressure: float = 5):
    """KD at this temperature: the slope of an isotherm."""
    return np.exp((4.662 - (12454 + 57 * pressure) / (celsius + ZERO)) / (3 * 1.987))
