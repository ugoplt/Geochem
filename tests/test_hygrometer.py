"""The water of a magma from its plagioclase, against the values that the program of its authors gives."""
import numpy as np
import pandas as pd
import pytest

from geochem import equilibrium as eq
from geochem.diagrams import plagioclase_water
from geochem.hygrometer import water

BASALT = {"SiO2": 51, "TiO2": 0.48, "Al2O3": 19, "FeOT": 5.3, "MgO": 4.5, "CaO": 9, "Na2O": 4.2, "K2O": 0.1}
RHYOLITE = {"SiO2": 73.8, "TiO2": 0.27, "Al2O3": 13.2, "FeOT": 2.08, "MgO": 0.27, "CaO": 1.23, "Na2O": 3.99, "K2O": 4.18}
LABRADORITE = {"SiO2": 52.4, "Al2O3": 29.9, "FeOT": 0.6, "CaO": 12.8, "Na2O": 4.1, "K2O": 0.15}


def test_the_values_of_the_authors():
    assert water(1000, 1, 0.5, 0.4, BASALT) == pytest.approx(5.289, abs=0.001)
    for anorthite, expected in ((0.53, 3.917), (0.4, 3.756), (0.3, 3.589), (0.2, 3.362)):
        assert water(852, 1, anorthite, 1 - anorthite, RHYOLITE) == pytest.approx(expected, abs=0.01)


def test_water_goes_down_with_temperature_and_hardly_changes_with_pressure():
    warm, cold = water(np.array([1010, 1000]), 1, 0.5, 0.4, BASALT)
    assert cold - warm == pytest.approx(0.176, abs=0.01) and abs(water(1000, 3, 0.5, 0.4, BASALT) - cold) < 0.1


def table(*rows):
    return pd.DataFrame([dict(r, Sample=name) for name, r in rows])


def test_each_plagioclase_and_the_liquids_in_equilibrium_with_it():
    df = table(("A1", LABRADORITE), ("A1", BASALT), ("A2", {**LABRADORITE, "CaO": 1, "Na2O": 10.5, "Al2O3": 21, "SiO2": 67}))
    given = eq.plagioclase_water(df, 1100, 2)
    assert given["H2O"].notna().tolist() == [True, False, False] and given["T"][0] == 1100 and given["liquids"][0] == 1
    cations = eq.minerals.cations(df, 8).iloc[0]
    whole = cations["Ca"] + cations["Na"] + cations["K"]
    assert given["H2O"][0] == pytest.approx(water(1100, 2, cations["Ca"] / whole, cations["Na"] / whole, BASALT), abs=0.01)


def test_without_a_temperature_both_equations_agree():
    df = table(("A1", LABRADORITE), ("A1", BASALT))
    both = eq.plagioclase_water(df, None, 2).iloc[0]
    assert eq.plagioclase_liquid(df, 2, both["H2O"])["T"][0] == pytest.approx(both["T"], abs=0.5)
    assert eq.plagioclase_water(df, both["T"], 2)["H2O"][0] == pytest.approx(both["H2O"], abs=0.02)


def test_the_figure_says_what_was_supposed():
    df = table(("A1", LABRADORITE), ("A1", BASALT))
    given, solved = plagioclase_water(df, celsius=1100, pressure=2).axes[0], plagioclase_water(df, pressure=2).axes[0]
    assert "1100 °C" in given.get_title() and "24a" in solved.get_title()
    assert any("0.4" in t.get_text() for t in given.texts) and any("1.3" in t.get_text() for t in solved.texts)
    with pytest.raises(ValueError, match="required"):
        plagioclase_water(df.head(1))


def test_a_column_of_the_table():
    df = table(("A1", LABRADORITE), ("A1", BASALT))
    assert any(c.startswith("H2O plagioclase-liquid") for c in eq.columns(df)) and any("1100" in c for c in eq.columns(df, celsius=1100))
