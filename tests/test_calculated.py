"""The table of what is calculated from the analyses. Every sample here is invented."""
import numpy as np
import pandas as pd
import pytest

from geochem.calculated import calculated, tas_name

ROCKS = pd.DataFrame({
    "Sample": list("abc"), "SiO2": [50., 72, 50], "Al2O3": [15., 14, 15], "FeO": [10., 2, 10], "MgO": [8., 0.5, 8], "CaO": [11., 1.5, 11],
    "Na2O": [2.5, 3.5, 2.5], "K2O": [0.5, 4.5, np.nan], "La": [4., 40, 4], "Yb": [3., 2, 3], "Sr": [150., 200, 150], "Y": [30., 20, 0]})


def test_names_of_the_tas():
    silica, alkalis = pd.Series([50, 59, 72, 50, 65, 20, np.nan]), pd.Series([3, 5, 8, 6, 10, 2, 3])
    assert list(tas_name(silica, alkalis).fillna("")) == ["Basalt", "Andesite", "Rhyolite", "Trachybasalt", "Trachyte / Trachydacite", "", ""]


def test_what_the_columns_allow_is_calculated():
    found = calculated(ROCKS)
    assert {"TAS", "Mg#", "Fe*", "A/CNK", "CIA", "La/Yb", "(La/Yb)N", "Sr/Y"} <= set(found) and "Eu/Eu*" not in found and "Th/U" not in found
    assert list(found["TAS"][:2]) == ["Basalt", "Rhyolite"] and pd.isna(found["TAS"][2])
    assert found["Sr/Y"][0] == 5 and np.isnan(found["Sr/Y"][2])
    assert found["Fe*"][0] == pytest.approx(10 / 18)
    assert list(found.index) == list(ROCKS.index)


def test_a_zircon_has_its_own_values():
    grain = pd.DataFrame({"Zr": [480000.] * 3, "Hf": [9000.] * 3, "Ti": [10., 5, np.nan], "Ce": [20.] * 3, "U": [200.] * 3, "Th": [100.] * 3,
                          "Y": [500.] * 3, "Yb": [200.] * 3})
    found = calculated(grain)
    assert {"T Ti-in-zircon (°C)", "ΔFMQ", "Th/U"} <= set(found) and not {"TAS", "Mg#", "Zr/Y"} & set(found)
    assert found["T Ti-in-zircon (°C)"][0] > found["T Ti-in-zircon (°C)"][1]


def test_nothing_to_calculate_gives_an_empty_table():
    assert calculated(pd.DataFrame({"Sample": ["a"], "SiO2": [50.]})).empty
