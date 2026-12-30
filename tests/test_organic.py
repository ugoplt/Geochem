"""Organic matter: what a pyrolysis and an elemental analyzer give, and the five figures drawn from it."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.text import Text

import geochem
from geochem.diagrams import carbon_nitrogen, carbon_sulfur, hydrogen_oxygen, hydrogen_tmax, source_rock
from geochem.organic import ATOMIC, organic, organic_columns

FIGURES = [source_rock, hydrogen_tmax, hydrogen_oxygen, carbon_nitrogen, carbon_sulfur]
SHALES = pd.DataFrame({"Sample": list("abcd"), "Unit": ["Upper", "Upper", "Lower", "Lower"], "TOC": [0.4, 1.5, 3.0, 6.0], "S": [2000.0, 5000.0, 9000.0, 21000.0],
                       "TN (%)": [0.05, 0.1, 0.25, 0.2], "S1 (mg/g)": [0.1, 0.3, 1.0, 2.0], "S2 (mg/g)": [0.1, 3.0, 12.0, 42.0], "S3 (mg/g)": [0.4, 0.5, 0.3, 0.6],
                       "Tmax (°C)": [428, 437, 441, 450], "d13Corg": [-25.0, -26.5, -28.0, -30.1]})


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def words(fig):
    return "\n".join(t.get_text() for t in fig.findobj(Text))


def loaded(tmp_path, text):
    path = tmp_path / "a.csv"
    path.write_text(text, encoding="utf-8")
    data = geochem.load(path)
    return data, data.canonical_df(keep=organic_columns(data.df))


@pytest.mark.parametrize("header, name", [
    ("Tmax [°C]", "Tmax"), ("TMAX(°C)", "Tmax"), ("T max", "Tmax"), ("Tmax", "Tmax"), ("HI \n[mg HC/g TOC]", "HI"), ("HI", "HI"), ("Hydrogen Index", "HI"), ("IH (mg HC/g COT)", "HI"),
    ("OI \n[mg CO2/g TOC]", "OI"), ("Oxygen index", "OI"), ("S1 \n[mg HC/g]", "S1"), ("S2 (mg/g)", "S2"), ("S2", "S2"), ("S3", "S3"), ("Quant S2 (mg/g)", "S2"),
    ("TN (wt.%)", "TN"), ("Ntot (%)", "TN"), ("Total nitrogen (wt%)", "TN"), ("N (%)", "TN"), ("Azote total (%)", "TN"), ("TS (%)", "TS"), ("Total sulfur (wt%)", "TS"), ("Stot (%)", "TS"),
    ("C/N", "C/N"), ("Corg/Ntot", "C/N"), ("C/N (atomic)", "C/N"), ("TOC/TN", "C/N"), ("δ13C org\n‰,VPDB", "d13C"), ("d13C TOC", "d13C")])
def test_the_headers_of_organic_matter(header, name):
    df = pd.DataFrame({"Sample": ["a", "b"], header: [1.0, 2.0]})
    assert organic_columns(df) == [header]
    assert list(organic(df)[name]) == pytest.approx([ATOMIC, 2 * ATOMIC] if header in ("C/N", "Corg/Ntot", "TOC/TN") else [1, 2])


@pytest.mark.parametrize("header", ["S1 error", "S2 (ppm)", "Tmax 2σ", "TN (mg/L)", "TN", "N", "n", "S3CO (mg/g)", "HI-1", "OI flag", "S2-", "C/N std", "TS", "δ13C carb\n‰,VPDB", "d13C_error", "Ts (°C)"])
def test_headers_that_are_something_else(header):
    assert organic_columns(pd.DataFrame({"Sample": ["a", "b"], header: [1.0, 2.0]})) == []


def test_units_of_nitrogen_and_sulfur():
    df = pd.DataFrame({"TN (mg/kg)": [1000.0], "TS (g/kg)": [12.0]})
    assert organic(df)["TN"][0] == pytest.approx(0.1) and organic(df)["TS"][0] == pytest.approx(1.2)
    assert organic(pd.DataFrame({"S": [12000.0]}))["TS"][0] == pytest.approx(1.2)           # canonical, in ppm


def test_the_indices_are_calculated_when_the_table_does_not_give_them():
    found = organic(SHALES)
    assert found["HI"].tolist() == pytest.approx([25, 200, 400, 700]) and found["OI"].tolist() == pytest.approx([100, 100 / 3, 10, 10])
    assert found["C/N"].tolist() == pytest.approx([8 * ATOMIC, 15 * ATOMIC, 12 * ATOMIC, 30 * ATOMIC]) and ATOMIC == pytest.approx(1.1662, abs=1e-4)
    given = organic(SHALES.assign(HI=[30, 210, np.nan, 690]))
    assert given["HI"].tolist() == pytest.approx([30, 210, 400, 690])          # the gap is filled, what the laboratory gives is kept


def test_no_index_without_carbon():
    found = organic(pd.DataFrame({"TOC": [0.0, 1.0], "S2 (mg/g)": [1.0, 2.0], "TN (%)": [0.1, 0.0]}))
    assert np.isnan(found["HI"][0]) and found["HI"][1] == 200 and "C/N" not in found


def test_plain_carbon_isotopes_are_organic_only_without_oxygen():
    assert "d13C" in organic(pd.DataFrame({"d13C": [-27.0], "TOC": [1.0]}))
    assert "d13C" not in organic(pd.DataFrame({"d13C": [-27.0], "d18O": [-5.0], "TOC": [1.0]}))


def test_the_export_of_a_pyrolysis(tmp_path):
    data, df = loaded(tmp_path, 'Sample Name;"δ13C org\n‰,VPDB";TOC (wt%);"δ13C carb\n‰,VPDB\n70°C";"δ18O \n‰,VPDB\n70°C";TN (wt.%);"HI \n[mg HC/g TOC]";"OI \n[mg CO2/g TOC]";Tmax [°C];"S1 \n[mg HC/g]";"S2 \n[mg HC/g]";S3\n'
                                "A 1;-33.47;0.65;-7.36;-6.81;0.05;170.00;9.00;426.00;0.40;1.41;0.08\nA 2;-29.15;1.76;-2.23;-7.59;0.10;372.06;22.27;439.96;0.95;7.27;0.44\nA 3;-29.1;1.8;-2;-7;;;;;;;\n")
    found = organic(df)
    assert found["d13C"].tolist() == [-33.47, -29.15, -29.1] and found["HI"].tolist()[:2] == [170, 372.06] and found["Tmax"].tolist()[:2] == [426, 439.96]
    for figure in (source_rock, hydrogen_tmax, hydrogen_oxygen, carbon_nitrogen):
        figure(df)


def test_carbon_of_a_pyrolysis_is_in_percent_without_a_unit(tmp_path):
    data, df = loaded(tmp_path, "Sample,TOC,S1,S2,S3,Tmax,HI,OI\na,1.2,0.4,3.1,0.3,432,258,25\nb,2.4,0.5,8.1,0.4,437,338,17\n")
    assert df["TOC"].tolist() == [1.2, 2.4] and not data.without_unit
    data, df = loaded(tmp_path, "Sample,TOC,La (ppm)\na,1.2,30\nb,2.4,40\n")
    assert "TOC" not in df


def test_petroleum_potential_and_its_limits():
    fig = source_rock(SHALES, group_col="Unit")
    ax, text = fig.axes[0], words(fig)
    assert ax.get_xscale() == ax.get_yscale() == "log"
    assert "Total organic carbon (wt%)" in text and "S2 (mg HC/g rock)" in text
    assert all(text.count(name) == 2 for name in ("Poor", "Fair", "Good", "Very good", "Excellent")) and "HI = 300" in text
    drawn = {round(float(line.get_xdata()[0]), 3) for line in ax.lines if len(set(line.get_xdata())) == 1 and len(line.get_xdata()) == 2}
    assert {0.5, 1, 2, 4} <= drawn


def test_kerogen_types_and_maturity():
    text = words(hydrogen_tmax(SHALES))
    assert all(word in text for word in ("Type I", "Type II", "Type II/III", "Type III", "Type IV", "Immature", "Early", "Postmature", "T$_{max}$ (°C)"))
    ax = hydrogen_tmax(SHALES).axes[0]
    assert {435, 445, 470} <= {line.get_xdata()[0] for line in ax.lines if len(line.get_xdata())}
    text = words(hydrogen_oxygen(SHALES))
    assert "Oxygen index (mg CO$_2$/g TOC)" in text and "Type II/III" in text


def test_sources_of_organic_matter():
    fig = carbon_nitrogen(SHALES, group_col="Unit")
    text = words(fig)
    assert "C/N (atomic)" in text and "δ$^{13}$C$_{org}$ (‰, VPDB)" in text and "C$_3$ land plants" in text and "Vascular land plants" in text
    alone = carbon_nitrogen(SHALES.drop(columns="d13Corg"), group_col="Unit")        # without isotopes: C/N of each group on its row
    assert "C/N (atomic)" in words(alone) and [t.get_text() for t in alone.axes[0].get_yticklabels()] == ["Lower", "Upper"]


def test_sulfur_and_carbon_of_marine_sediments():
    text = words(carbon_sulfur(SHALES))
    assert "C/S = 2.8" in text and "Total sulfur (wt%)" in text


@pytest.mark.parametrize("figure", FIGURES)
def test_missing_columns_are_named(figure):
    with pytest.raises(ValueError, match="required"):
        figure(pd.DataFrame({"SiO2": [50.0]}))


@pytest.mark.parametrize("figure", FIGURES)
def test_never_measured_together(figure):
    apart = pd.concat([SHALES[["TOC", "d13Corg"]], SHALES.drop(columns=["TOC", "d13Corg"])], ignore_index=True)
    apart = apart if figure in (source_rock, carbon_sulfur) else pd.DataFrame({"HI": [200, np.nan], "OI": [np.nan, 20.0], "Tmax": [np.nan, 430.0], "C/N": [np.nan, 12.0], "d13Corg": [-25.0, np.nan]})
    with pytest.raises(ValueError):
        figure(apart)


def test_the_calculated_table_has_what_the_laboratory_does_not_give():
    from geochem.calculated import calculated
    table = calculated(SHALES)
    assert table["HI (mg HC/g TOC)"].tolist() == pytest.approx([25, 200, 400, 700]) and "C/N (atomic)" in table and "OI (mg CO2/g TOC)" in table
    assert "HI (mg HC/g TOC)" not in calculated(SHALES.assign(HI=100.0))
