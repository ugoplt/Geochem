"""
The oxides of a rock whose table gives elements only: a portable XRF, an EDS or an ICP writes
Si, Al, K where the diagrams ask for SiO2, Al2O3, K2O.
"""
from __future__ import annotations

import pandas as pd

# {oxide: (element, share of the element in the oxide)}. These instruments give the iron as a whole
SHARES = {"SiO2": ("Si", .46743), "TiO2": ("Ti", .59934), "Al2O3": ("Al", .52925), "FeOT": ("Fe", .77731), "MnO": ("Mn", .77446),
          "MgO": ("Mg", .60304), "CaO": ("Ca", .71469), "Na2O": ("Na", .74185), "K2O": ("K", .83013), "P2O5": ("P", .43642)}
_IRON = ("FeO", "Fe2O3", "FeOT", "Fe2O3T")
_LEAST_SILICA, _LEAST_TOTAL, _MOST_ZIRCONIUM = 20, 45, 1e4        # wt%, wt%, ppm: a zircon is 33 % of silica


def oxides_of(data) -> dict[str, pd.Series]:
    """
    {oxide: wt%} of those that `data` has not, {name: values} with the elements in ppm. Nothing
    when the silica and the total are not those of a silicate: an acid attack, an accessory mineral.
    """
    there = set(data) | ({"FeOT"} if any(iron in data for iron in _IRON) else set())
    found = {oxide: data[element] / share / 1e4 for oxide, (element, share) in SHARES.items() if oxide not in there and element in data}
    if not found or "SiO2" not in (*data, *found):
        return {}
    every = pd.DataFrame({**{name: data[name] for name in (*SHARES, *_IRON) if name in data}, **found})
    whole = every[every["SiO2"].notna()]
    if not (whole["SiO2"].median() >= _LEAST_SILICA and whole.sum(axis=1).median() >= _LEAST_TOTAL) \
            or "Zr" in data and data["Zr"].median() > _MOST_ZIRCONIUM:
        return {}
    return {oxide: values for oxide, values in found.items() if values.notna().any()}
