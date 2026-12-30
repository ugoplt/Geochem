"""Crystals and the liquid they grew from: pressures, temperatures and tests of equilibrium. The compositions are invented."""
from math import exp, log

import numpy as np
import pandas as pd
import pytest

from geochem import equilibrium as eq
from geochem.minerals import cations

CPX = dict(SiO2=51.3, TiO2=0.6, Al2O3=3.1, FeOT=7.4, MnO=0.18, MgO=16.0, CaO=20.4, Na2O=0.32, Cr2O3=0.25)
OPX = dict(SiO2=54.7, TiO2=0.25, Al2O3=1.6, FeOT=12.0, MnO=0.30, MgO=28.6, CaO=1.7, Na2O=0.04, Cr2O3=0.08)
LIQUID = dict(SiO2=51.0, TiO2=1.2, Al2O3=17.0, FeOT=8.9, MnO=0.17, MgO=6.2, CaO=10.0, Na2O=3.1, K2O=0.8, P2O5=0.2)
OLIVINE = dict(SiO2=39.0, FeOT=19.0, MnO=0.3, MgO=41.6, CaO=0.2)
PLAGIOCLASE = dict(SiO2=50.4, Al2O3=31.2, FeOT=0.6, CaO=14.1, Na2O=3.3, K2O=0.1)
RHYOLITE = dict(SiO2=74.0, TiO2=0.2, Al2O3=13.5, FeOT=1.6, MnO=0.05, MgO=0.2, CaO=1.0, Na2O=3.8, K2O=4.6, P2O5=0.05)


def table(**rows):
    return pd.DataFrame([{"Sample": name.rstrip("_1234"), **row} for name, row in rows.items()])


def liquid(row):
    f = cations(pd.DataFrame([row]), 1).iloc[0]
    return f / f.sum()


def of_pyroxene(row):
    c = cations(pd.DataFrame([row]), 6).iloc[0]
    four = 2 - c["Si"]
    six = c["Al"] - four
    jadeite = min(c["Na"], six)
    tschermak = max(six - c["Na"], 0)
    diopside = c["Ca"] - tschermak - max((four - tschermak) / 2, 0) - c["Cr"] / 2
    return c, four, six, jadeite, diopside, (c["Fe"] + c["Mg"] - diopside) / 2


def test_which_analyses_are_liquids():
    df = table(a=CPX, a_1=LIQUID, a_2=OLIVINE, a_3=PLAGIOCLASE, a_4=RHYOLITE, b=OPX, c={**LIQUID, "SiO2": 20.0}, d={**LIQUID, "Na2O": np.nan})
    assert list(eq.is_liquid(df)) == [False, True, False, False, True, False, False, False]


def test_a_table_of_rocks_with_one_of_minerals():
    """Two files together: the minerals are those of the file of minerals, even when the rocks are more."""
    df = pd.concat([table(**{f"r_{i}": {**LIQUID, "Zr": 120} for i in range(4)}).assign(Fichier="rocks"), table(a=CPX, b=CPX).assign(Fichier="probe")], ignore_index=True)
    assert eq.is_liquid(df).sum() == 4 and eq.clinopyroxenes(df).sum() == 2
    assert eq.clinopyroxenes(df.drop(columns="Fichier")).sum() == 0                      # who can tell a pyroxenite from a pyroxene


@pytest.mark.parametrize("barometer", ["putirka2008", "neave2017"])
def test_clinopyroxene_and_liquid(barometer):
    found = eq.clinopyroxene_liquid(table(a=CPX, a_1=LIQUID), water=2, barometer=barometer)
    c, four, six, jd, dihd, enfs = of_pyroxene(CPX)
    x, water = liquid(LIQUID), 2.0
    p, t = found["P"][0], found["T"][0] + 273.15
    # both equations hold at the answer
    ln_k = log(jd / (x["Na"] * x["Al"] * x["Si"] ** 2))
    exchange = log(jd * x["Ca"] * (x["Fe"] + x["Mg"]) / (dihd * x["Na"] * x["Al"]))
    alkalis, mg = x["Na"] + x["K"], x["Mg"] / (x["Mg"] + x["Fe"])
    assert 1e4 / t == pytest.approx(7.53 - 0.14 * exchange + 0.07 * water - 14.9 * x["Ca"] * x["Si"] - 0.08 * log(x["Ti"]) - 3.62 * alkalis
                                    - 1.1 * mg - 0.18 * log(enfs) - 0.027 * p, abs=2e-4)
    if barometer == "putirka2008":
        wanted = (-40.73 + 358 * t / 1e4 + 21.69 * t / 1e4 * ln_k - 105.7 * x["Ca"] - 165.5 * alkalis ** 2 - 50.15 * x["Si"] * (x["Fe"] + x["Mg"])
                  - 3.178 * log(dihd) - 2.205 * log(enfs) + 0.864 * log(c["Al"]) + 0.3962 * water)
    else:
        wanted = -26.2712 + 39.16138 * t * ln_k / 1e4 - 4.21676 * log(dihd) + 78.43463 * x["Al"] + 393.8126 * alkalis ** 2
    assert p == pytest.approx(wanted, abs=0.15)
    assert 1100 < found["T"][0] < 1200 and 0 < p < 12
    assert found["liquids"][0] == 1 and np.isnan(found["T"][1])


def test_only_the_liquids_in_equilibrium():
    df = table(a=CPX, a_1=LIQUID, a_2=RHYOLITE)
    alone = eq.clinopyroxene_liquid(table(a=CPX, a_1=LIQUID))
    both = eq.clinopyroxene_liquid(df)
    assert both["T"][0] == pytest.approx(alone["T"][0]) and both["liquids"][0] == 1       # the rhyolite is too rich in iron for it
    assert eq.clinopyroxene_liquid(table(a=CPX, a_2=RHYOLITE))["T"].isna().all()
    twice = eq.clinopyroxene_liquid(table(a=CPX, a_1=LIQUID, a_2={**LIQUID, "MgO": 6.8}))
    assert twice["liquids"][0] == 2 and twice["T_sd"][0] > 0


def test_every_component_tested():
    """Di-Hd, En-Fs and Ca-Ts close to what the liquid would give, besides iron and magnesium."""
    df = table(a=CPX, a_1=LIQUID, b={**CPX, "CaO": 13.5, "MgO": 20.5}, b_1=LIQUID)
    loose, strict = eq.clinopyroxene_liquid(df), eq.clinopyroxene_liquid(df, strict=True)
    assert loose["liquids"].sum() >= strict["liquids"].sum() and strict["liquids"].max() <= 2


def test_with_the_liquids_of_the_same_sample():
    df = table(a=CPX, a_1=LIQUID, b={**CPX, "MgO": 15.6}, b_1={**LIQUID, "MgO": 6.6})
    every, own = eq.clinopyroxene_liquid(df), eq.clinopyroxene_liquid(df, sample="Sample")
    assert list(every["liquids"][[0, 2]]) == [2, 2] and list(own["liquids"][[0, 2]]) == [1, 1]
    assert eq.shared_columns(df, eq.clinopyroxenes(df), eq.is_liquid(df)) == ["Sample"]


def test_two_pyroxenes():
    found = eq.two_pyroxenes(table(a=CPX, a_1=OPX))
    c, *_, dihd, enfs = of_pyroxene(CPX)
    o = cations(pd.DataFrame([OPX]), 6).iloc[0]
    four = 2 - o["Si"]
    six = o["Al"] - four
    fm = (o["Fe"] + o["Mg"] + o["Mn"] - o["Ti"] - max(six - o["Na"] - o["Cr"], 0) - o["Ca"]) / 2
    share = o["Mg"] / (o["Mg"] + o["Fe"] + o["Mn"])
    p, t = found["P"][0], found["T"][0]
    assert 1e4 / t == pytest.approx(11.2 - 1.96 * log(enfs / fm) - 3.3 * c["Ca"] - 25.8 * c["Cr"] / 2 + 33.2 * o["Mn"] - 23.6 * o["Na"]
                                    - 2.08 * fm * share - 8.33 * o["Ca"] * share - 0.05 * p, abs=2e-3)
    assert 950 < t < 1200 and np.isnan(found["T"][1])
    assert found["liquids"][0] == 1
    assert eq.two_pyroxenes(table(a=CPX, a_1={**OPX, "FeOT": 24.0, "MgO": 20.0}))["T"].isna().all()                     # 1.09 ± 0.14


def test_olivine_and_liquid():
    dry, wet = (eq.olivine_liquid(table(a=OLIVINE, a_1=LIQUID), pressure=5, water=h)["T"][0] for h in (0, 4))
    f, x = liquid(OLIVINE), liquid(LIQUID)
    nf = 3.5 * log(1 - x["Al"]) + 7 * log(1 - x["Ti"])
    under = 8.048 + 2.8352 * log(f["Mg"] / x["Mg"]) + 2.097 * log(1.5 * (x["Mg"] + x["Fe"] + x["Ca"] + x["Mn"])) + 2.575 * log(3 * x["Si"]) - 1.41 * nf + 0.5 * 0.5
    assert dry == pytest.approx((15294.6 + 1318.8 * 0.5 + 2.4834 * 0.25) / under, abs=0.1)
    assert wet < dry - 60
    assert eq.olivine_liquid(table(a=OLIVINE, a_1=RHYOLITE))["T"].isna().all()


def test_plagioclase_and_liquid():
    found = eq.plagioclase_liquid(table(a=PLAGIOCLASE, a_1=LIQUID), pressure=5, water=2)
    f, x = cations(pd.DataFrame([PLAGIOCLASE]), 8).iloc[0], liquid(LIQUID)
    an, ab = (f[k] / (f["Ca"] + f["Na"] + f["K"]) for k in ("Ca", "Na"))
    under = (6.4706 + 0.3128 * log(an / (x["Ca"] * x["Al"] ** 2 * x["Si"] ** 2)) - 8.103 * x["Si"] + 4.872 * x["K"] + 1.5346 * ab ** 2
             + 8.661 * x["Si"] ** 2 - 3.341e-2 * 5 + 0.18047 * 2)
    assert found["T"][0] == pytest.approx(1e4 / under - 273.15, abs=0.1) and 1050 < found["T"][0] < 1250
    assert eq.plagioclase_liquid(table(a={**PLAGIOCLASE, "CaO": 1.0, "Na2O": 10.5, "Al2O3": 21.0, "SiO2": 67.0}, a_1=LIQUID))["T"].isna().all()


def test_ferric_iron_of_the_liquid():
    df = table(a=OLIVINE, a_1=LIQUID)
    every = eq.exchange(df, "Olivine")["KD"][0]
    assert eq.exchange(df, "Olivine", ferric=20)["KD"][0] == pytest.approx(every / 0.8)


def test_exchange_with_the_sample():
    df = table(a=OLIVINE, a_1=LIQUID, a_2={**LIQUID, "MgO": 7.0}, b=OLIVINE)
    found = eq.exchange(df, "Olivine", sample="Sample")
    assert found["crystal"][0] == pytest.approx(79.6, abs=0.3) and np.isnan(found["liquid"][3])
    assert 55 < found["liquid"][0] < 60
    with pytest.raises(ValueError, match="required"):
        eq.exchange(df, "Clinopyroxene")


def test_prediction_of_the_exchange():
    assert eq.expected_exchange(1150 + 273.15) == pytest.approx(exp(-0.107 - 1719 / (1150 + 273.15)))
    assert eq.equilibrium_line(np.array([60.0]), 0.30)[0] == pytest.approx(100 / (1 + 0.30 * 40 / 60))


def test_the_same_sample_written_otherwise():
    df = table(a=CPX, b=LIQUID, c={**LIQUID, "MgO": 6.8}).assign(Sample=["MI-19-MT4", "MI19-MT4", "MI19-MT5"])
    assert eq.clinopyroxene_liquid(df, sample="Sample")["liquids"][0] == 1
    numbers = df.assign(Sample=["1", "1", "2"])
    crystals, liquids = eq.clinopyroxenes(df), eq.is_liquid(df)
    assert eq.shared_columns(numbers, crystals, liquids) == []
    assert eq.pairing(df, crystals, liquids) == "Sample" and eq.pairing(df, crystals, liquids, eq.EVERY) is None


def test_a_bad_analysis_among_minerals_is_no_liquid():
    probe = table(**{f"a_{i}": CPX for i in range(5)}, b={**LIQUID, "CaO": 11.5}).assign(Fichier="pyroxenes")
    df = pd.concat([probe, table(a=LIQUID).assign(Fichier="glasses")], ignore_index=True)
    assert list(np.flatnonzero(eq.is_liquid(df))) == [6]
