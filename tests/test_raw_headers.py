"""Headers met in real files that were not read: two errors for one value, volatiles, and the pair of axes to begin with. Values are invented."""
import pandas as pd
import pytest

import geochem
from geochem.diagrams.free import default_axes
from geochem.diagrams.stats import _auto_xy


def load(tmp_path, text):
    path = tmp_path / "t.csv"
    path.write_text(text, encoding="utf-8")
    return geochem.load(path)


@pytest.mark.parametrize("minus, plus", [("206Pb_238U_Age_Unc_Minus", "206Pb_238U_Age_Unc_Plus"), ("206Pb_238U_Age err -", "206Pb_238U_Age err +"),
                                         ("206Pb_238U_Age_2s_minus", "206Pb_238U_Age_2s_plus")])
def test_an_error_below_and_one_above_give_their_mean(tmp_path, minus, plus):
    data = load(tmp_path, f"Sample,U (ppm),206Pb_238U_Age,{minus},{plus}\nA,100,500,18,22\nB,120,510,10,10\nC,90,520,12,\n")
    level = 2 if "2s" in minus else 1
    errors = data.errors()["206Pb/238U age"] * level
    assert list(errors) == pytest.approx([20, 10, 12])                    # the one that is there, when the other is missing


def test_one_error_alone_is_read_as_it_is(tmp_path):
    data = load(tmp_path, "Sample,U (ppm),206Pb_238U_Age,206Pb_238U_Age_Unc_Plus\nA,100,500,22\nB,120,510,10\nC,90,520,12\n")
    assert list(data.errors()["206Pb/238U age"]) == [22, 10, 12]


def test_the_absolute_error_of_an_isotope_ratio(tmp_path):
    data = load(tmp_path, "Sample,Hf176Hf177,Hf176Hf177UncAbs,Lu176Hf177,Lu176Hf177UncAbs\nA,0.28177,0.00002,0.001,0.00003\nB,0.28178,0.00003,0.0002,0.000002\n")
    errors = data.errors()
    assert list(errors["176Hf/177Hf"]) == pytest.approx([2e-5, 3e-5]) and list(errors["176Lu/177Hf"]) == pytest.approx([3e-5, 2e-6])


def test_water_and_carbon_dioxide(tmp_path):
    df = load(tmp_path, "Sample,SiO2 (wt%),MgO (wt%),H2O (wt%),CO2 (ppm),H2O+ (wt%),S (ppm)\nA,50,8,2.1,300,1,900\nB,52,7,2.4,500,1,800\nC,54,5,3,700,1,600\n").canonical_df()
    assert list(df["H2O"]) == [2.1, 2.4, 3] and list(df["CO2"]) == pytest.approx([0.03, 0.05, 0.07])


def test_the_water_of_a_sediment_is_not_that_of_a_rock(tmp_path):
    for name in ("%_water", "Water depth (m)", "H2O temp (C)"):
        assert "H2O" not in load(tmp_path, f"Sample,SiO2 (wt%),{name}\nA,50,8\nB,52,7\nC,54,5\n").canonical_df()


@pytest.mark.parametrize("columns, expected", [
    (("Latitude", "Longitude", "Zr", "Hf"), {"Zr", "Hf"}), (("B", "V", "Cr", "Ni"), {"Cr", "Ni"}), (("Li", "U", "Th", "Pb"), {"Th", "U"}),
    (("SiO2", "MgO", "Zr"), {"SiO2", "MgO"}), (("Latitude", "Longitude"), {"Latitude", "Longitude"}),
])
def test_the_axes_to_begin_with_mean_something(columns, expected):
    df = pd.DataFrame({name: [float(i + k * k) for k in range(5)] for i, name in enumerate(columns)})
    assert set(default_axes(df)) == expected


def test_the_density_does_not_begin_with_coordinates():
    df = pd.DataFrame({"Latitude": [1., 2, 3, 4], "Longitude": [1., 2, 3, 4], "Cu": [5., 7, 6, 9], "Zn": [8., 9, 7, 12]})
    assert set(_auto_xy(df, None, None)) == {"Cu", "Zn"}


def test_the_page_says_what_both_errors_are():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parents[1] / "web"))
    from studio import Studio
    text = "Sample,U (ppm),206Pb_238U_Age,206Pb_238U_Age_Unc_Minus,206Pb_238U_Age_Unc_Plus\nA,100,500,18,22\nB,120,510,10,10\nC,90,520,12,14\n"
    columns = {c["raw"]: c.get("beside") for c in Studio.read("t.csv", text.encode()).describe()["columns"]}
    assert columns["206Pb_238U_Age_Unc_Minus"] == columns["206Pb_238U_Age_Unc_Plus"] == "Erreur de 206Pb/238U age"
