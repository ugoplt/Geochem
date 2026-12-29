"""n, mean, scatter of each value, by group."""
import numpy as np
import pandas as pd
import pytest

from geochem.summary import summary

DF = pd.DataFrame({"Sample": list("abcde"), "Rock_type": ["Granite", "Basalt", "Granite", "Granite", None],
                   "SiO2": [70.0, 50, 72, 74, 60], "Au": [np.nan, 1, np.nan, np.nan, 2], "Latitude": [1.0, 2, 3, 4, 5]})


def test_one_line_per_group_and_value():
    found = summary(DF, "Rock_type")
    assert list(found.columns) == ["group", "column", "n", "mean", "sd", "median", "min", "max"]
    granite = found[(found.group == "Granite") & (found.column == "SiO2")].iloc[0]
    assert granite[["n", "mean", "sd", "median", "min", "max"]].tolist() == [3, 72, 2, 72, 70, 74]
    assert list(dict.fromkeys(found.group)) == ["Granite", "Basalt"]           # in the order of the table, nameless left out


def test_a_value_alone_has_no_scatter_and_an_absent_one_no_line():
    found = summary(DF, "Rock_type").set_index(["group", "column"])
    assert found.loc[("Basalt", "Au"), "n"] == 1 and np.isnan(found.loc[("Basalt", "Au"), "sd"])
    assert ("Granite", "Au") not in found.index
    assert "Latitude" not in found.index.get_level_values("column")


def test_equal_values_do_not_scatter():
    """0.1 + 0.2 is not 0.3 for a computer."""
    found = summary(pd.DataFrame({"Zn": [0.1 + 0.2, 0.3, 0.3]}))
    assert found["sd"].iloc[0] == 0


def test_without_a_group_all_the_analyses_count():
    found = summary(DF)
    assert set(found.group) == {""} and found.set_index("column").loc["SiO2", "n"] == 5


def test_what_is_calculated_can_be_added():
    found = summary(DF, "Rock_type", pd.DataFrame({"Mg#": [1.0, 2, 3, 5, 9], "TAS": list("xyzxy")}))
    assert found.set_index(["group", "column"]).loc[("Granite", "Mg#"), "mean"] == pytest.approx(3)
    assert "TAS" not in set(found.column)
