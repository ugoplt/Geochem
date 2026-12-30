"""
The water of a magma from a plagioclase and the liquid beside it: the more water, the more calcic the plagioclase that grows
at a given temperature. Waters & Lange (2015), ± 0.35 wt% H2O on 214 experiments: 750 to 1244 °C, 0 to 3.5 kbar, An 17 to 95,
45 to 80 wt% SiO2, 0 to 8.3 wt% H2O.

An and Ab exchange between the crystal and the liquid. What the energies of pure albite and anorthite do not explain of it is
the effect of water and of the other oxides, fitted on the experiments. The constants are those of the program of the authors.
"""
from __future__ import annotations

import numpy as np

ERROR = 0.35                                                 # wt% H2O, 1σ of the calibration
WITHIN = {"T": (750, 1244), "P": (0, 3.5), "An": (17, 95), "SiO2": (45, 80)}            # °C, kbar, mol%, wt%
_MASSES = {"SiO2": 60.085, "TiO2": 79.899, "Al2O3": 101.961, "FeOT": 71.846, "MgO": 40.304, "CaO": 56.079, "Na2O": 61.979, "K2O": 94.195}
_GAS = 8.3144

# Activities in the crystal: a = Σ (Σ c T^n) X^m, one row per power of X from 4 to 0, each from the highest power of T (°C)
_ANORTHITE = ([-1.0696e-11, 4.945054e-8, -8.207491e-5, 0.05275448, -7.914622],
              [2.19441e-13, -1.06298e-9, 2.00317e-6, -1.82716e-3, 0.811309, -146.951],
              [-2.443527e-16, 1.3185282e-12, -2.8995878e-9, 3.3377181e-6, -2.1408319e-3, 0.73454132, -104.25573],
              [9.642821e-17, -5.482202e-13, 1.280331e-9, -1.57613e-6, 1.084872e-3, -0.3997902, 63.39784],
              [-6.798238e-18, 4.008407e-14, -9.72437e-11, 1.242399e-7, -8.824071e-5, 0.03310392, -5.136283])
_ALBITE = ([3.11852e-11, -1.24156e-7, 1.81664e-4, -0.110128, 19.9603],
           [-6.683324e-11, 2.64682e-7, -3.813719e-4, 0.2230349, -35.75847],
           [4.5560722e-11, -1.7904633e-7, 2.5203154e-4, -0.13902056, 17.479424],
           [-1.038026e-11, 4.046137e-8, -5.510837e-5, 0.02766904, -0.9465208],
           [3.664241e-17, -2.106807e-13, 4.975989e-10, -6.178773e-7, 4.252932e-4, -0.1537074, 22.74359])
_FITTED = {"SiO2": -7.8289140199477, "Al2O3": 50.1063951084878, "FeOT": -14.114740308799, "MgO": -23.9996276026497, "CaO": 15.9003801663855,
           "Na2O": -18.6326909831708, "K2O": -24.0180473651546}


def _activity(terms, celsius, share):
    return sum(np.polyval(term, celsius) * share ** power for power, term in zip((4, 3, 2, 1, 0), terms))


def _fusion(k, melting, heat, disorder, a, b, wrong, c, d):
    """
    ΔG of fusion of a pure feldspar (J/mol) at k kelvins, from ΔCp = a + b/√T + c/T² + d/T³. wrong : c of the enthalpy, that
    is ten times smaller than that of the entropy in the program of the authors, and so in their fit.
    """
    enthalpy = heat + a * (k - melting) + 2 * b * (k ** 0.5 - melting ** 0.5) - wrong * (1 / k - 1 / melting) - d / 2 * (k ** -2.0 - melting ** -2.0)
    entropy = disorder + a * np.log(k / melting) - 2 * b * (k ** -0.5 - melting ** -0.5) - c / 2 * (k ** -2.0 - melting ** -2.0) - d / 3 * (k ** -3.0 - melting ** -3.0)
    return enthalpy - k * entropy


def _compression(k, bars, crystal, expansion, liquid, warmer, reference, softer, stiff):
    """∫ΔV dP of the fusion of a pure feldspar (J/mol)."""
    volume = liquid + warmer * (k - reference) - crystal * np.exp(expansion * (k - 298))
    return 0.1 * volume * (bars - 1) + 0.1 * (softer - stiff) / 2 * bars ** 2


def water(celsius, kbar, anorthite, albite, liquid: dict):
    """
    H2O of the liquid (wt%).

    anorthite, albite : shares of the crystal, 0 to 1. liquid : {oxide: wt%}, with all of the iron as "FeOT"
    """
    celsius = np.asarray(celsius, float)
    k, bars = celsius + 273.15, 1000 * np.asarray(kbar, float)
    x = {o: np.asarray(liquid.get(o, 0), float) / mass for o, mass in _MASSES.items()}
    x["Al2O3"] = x["Al2O3"] - x["K2O"]                       # the rest goes with potassium
    whole = sum(x.values())
    x = {o: value / whole for o, value in x.items()}
    warm = k - 1673
    softer_ab = 4e-4 * (0.75 * -1.843 + 0.125 * (0.685 + 0.0024 * warm) + 0.125 * (-2.384 - 0.0035 * warm))
    softer_an = 4e-4 * (0.50 * -1.906 + 0.25 * -1.665 + 0.25 * (0.295 - 0.00101 * warm))
    squeezed = _compression(k, bars, 100.61, 1.41e-5, 106.3, 0.003708, 1673, softer_an, 1.16e-5) - _compression(k, bars, 100.57, 2.68e-5, 112.715, 0.00382, 1373, softer_ab, 1.67e-5)
    melted = _fusion(k, 1830, 142406, 77.82, -5.77, 3734, 0, 0, -317020000) - _fusion(k, 1373, 64500, 47, -35.64, 2415.5, 789280, 7892800, -1070640000)
    with np.errstate(all="ignore"):
        exchange = (np.log(_activity(_ALBITE, celsius, albite) / _activity(_ANORTHITE, celsius, anorthite))
                    + np.log(64 * x["CaO"] * x["Al2O3"] * x["SiO2"] ** 2) - np.log(18.963 * (x["Na2O"] * x["Al2O3"]) ** 0.5 * x["SiO2"] ** 3))
        return (-17.3204203938587 - 0.389218669342048 * (exchange + squeezed / (_GAS * k) + melted / (_GAS * k)) + 2.98588693659695e4 / k
                + sum(factor * x[o] for o, factor in _FITTED.items()))
