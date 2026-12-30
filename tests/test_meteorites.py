"""
Three oxygen isotopes, Al-Mg chronology, hydrogen and water of meteorites. The measured values are those of
Siron et al. (2021), doi:10.1016/j.gca.2020.10.025, and of Zhang et al. (2024), doi:10.1016/j.gca.2024.06.018.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem import meteorites
from geochem.diagrams import al_mg_isochron, oxygen_excess, oxygen_three, water_hydrogen

CHONDRULES = """Chondrule,n,Type,δ18O,Unc.,δ17O,Unc.,Δ17O,Unc.,Mg#
c51,7,II-PO,3.89,0.34,2.21,0.25,0.18,0.16,87
c61,7,I-POP,3.96,0.47,2.21,0.27,0.15,0.12,95
c143,8,II-PO,4.83,0.36,2.75,0.21,0.24,0.09,84
c17,8,I-PP,3.45,0.36,1.36,0.32,-0.44,0.23,93
c87,8,II-PO,3.59,0.33,1.54,0.22,-0.33,0.13,83
"""
ALMG = """Mineral,No.,27Al/24Mg,2SE,(δ26Mg)*,2SE
Ol,#1,6.00E-03,1.07E-03,0.05,0.15
Ol,#2,4.15E-03,7.37E-04,0.00,0.15
Sp,#1,2.57,2.62E-02,-0.11,0.15
Sp,#2,2.58,2.63E-02,0.01,0.15
Sp,#3,2.57,2.62E-02,-0.02,0.15
Pl,#1,33.2,0.42,1.33,0.81
Pl,#2,31.1,0.39,0.83,0.81
Pl,#3,37.5,0.49,2.08,0.81
Pl,#4,44.6,0.54,2.11,1.06
Pl,#6,34.1,0.40,1.25,0.75
Pl,#8,37.8,0.46,1.49,0.75
Pl,#9,40.5,0.52,2.53,0.81
"""


def table(tmp_path, text):
    (tmp_path / "t.csv").write_text(text, encoding="utf-8")
    data = geochem.load(tmp_path / "t.csv")
    return data.canonical_df(keep=meteorites.meteorite_columns(data.df))


def test_the_three_oxygen_isotopes_and_their_errors_are_read(tmp_path):
    found = meteorites.oxygen(table(tmp_path, CHONDRULES))
    assert found["x"].tolist() == [3.89, 3.96, 4.83, 3.45, 3.59] and found["y"].iloc[0] == 2.21
    assert found["excess"].iloc[3] == -0.44
    assert found.loc[0, ["sx", "sy", "se"]].tolist() == pytest.approx([0.17, 0.125, 0.08])


def test_the_excess_is_calculated_when_the_table_does_not_give_it(tmp_path):
    df = table(tmp_path, "Sample,d18O (permil),d17O (permil)\na,3.89,2.21\nb,-44.59,-46.60\n")
    assert meteorites.oxygen(df)["excess"].tolist() == pytest.approx([0.187, -23.413], abs=0.001)


@pytest.mark.parametrize("names", ["δ¹⁸O,δ¹⁷O,Δ¹⁷O", "d18O_VSMOW,d17O_VSMOW,D17O", "delta18O,delta17O,Cap17O", "δ18O (‰),δ17O (‰),∆17O (‰)"])
def test_the_ways_to_write_them(tmp_path, names):
    df = table(tmp_path, f"Sample,{names}\na,3.89,2.21,0.18\nb,2.0,1.0,-0.05\n")
    assert meteorites.oxygen(df).loc[0, ["x", "y", "excess"]].tolist() == [3.89, 2.21, 0.18]


def test_without_17o_the_columns_are_asked():
    with pytest.raises(ValueError, match="required: δ17O"):
        meteorites.oxygen(pd.DataFrame({"δ18O": [1.0, 2]}))


def test_mg_number_comes_from_its_column_or_from_the_oxides(tmp_path):
    assert meteorites.mg_number(table(tmp_path, CHONDRULES)).tolist() == [87, 95, 84, 93, 83]
    df = table(tmp_path, "Sample,SiO2,MgO,FeO\na,40,45,10\n")
    assert meteorites.mg_number(df)[0] == pytest.approx(88.9, abs=0.1)
    assert meteorites.mg_number(pd.DataFrame({"Fo": [0.87, 0.9]})).tolist() == pytest.approx([87, 90])


def test_the_al_mg_isochron_is_the_published_one(tmp_path):
    data = meteorites.al_mg(table(tmp_path, ALMG))
    found = meteorites.fit_al_mg(data)
    assert found.n == 12 and found.ratio == pytest.approx(6.3e-6, abs=0.1e-6) and found.ratio_error == pytest.approx(1.2e-6, abs=0.1e-6)
    assert found.mswd == pytest.approx(1.6, abs=0.05) and (found.start, found.start_error) == pytest.approx((-0.08, 0.07), abs=0.006)
    assert meteorites.after_cai(found.ratio) == pytest.approx(2.15, abs=0.006)
    without = meteorites.fit_al_mg(data[data["x"].sub(2.57).abs() > 0.1])
    assert without.ratio == pytest.approx(6.2e-6, abs=0.1e-6)


@pytest.mark.parametrize("ratio, after", [(7.33e-6, 2.00), (8.29e-6, 1.88), (8.90e-6, 1.80), (6.26e-6, 2.16)])
def test_the_time_after_cai_is_the_published_one(ratio, after):
    assert meteorites.after_cai(ratio) == pytest.approx(after, abs=0.006)


def test_the_slope_gives_the_initial_ratio():
    assert meteorites.initial_ratio(0.0526) == pytest.approx(7.33e-6, abs=0.005e-6)


def test_the_excess_of_26mg_is_calculated_from_the_deltas():
    df = pd.DataFrame({"27Al/24Mg": [1.0, 50.0], "δ25Mg": [1.0, 2.0], "δ26Mg": [1.951, 6.905]})
    assert meteorites.al_mg(df)["y"].tolist() == pytest.approx([0, 3.0], abs=0.01)


def test_three_oxygen_figure(tmp_path):
    fig = oxygen_three(table(tmp_path, CHONDRULES))
    assert [t.get_text() for t in fig.axes[0].get_legend().get_texts()] == ["TF", "CCAM", "PCM", "Y&R"]
    assert len(fig.axes[0].collections[-1].get_offsets()) == 5
    plt.close("all")


def test_excess_against_mg_number(tmp_path):
    ax = oxygen_excess(table(tmp_path, CHONDRULES)).axes[0]
    assert "Mg#" in ax.get_xlabel()
    with pytest.raises(ValueError, match="required"):
        oxygen_excess(pd.DataFrame({"δ18O": [1.0, 2], "δ17O": [0.5, 1]}))
    plt.close("all")


def test_the_isochron_figure_says_the_ratio_and_the_time(tmp_path):
    fig = al_mg_isochron(table(tmp_path, ALMG))
    said = " ".join(t.get_text() for t in fig.axes[0].texts)
    assert "(6.4 ± 1.2) × 10$^{-6}$" in said and "2.15" in said and "Ma after CAI" in said
    plt.close("all")


def test_an_isochron_per_group(tmp_path):
    df = table(tmp_path, ALMG)
    df["g"] = ["a", "b"] * 6
    said = " ".join(t.get_text() for t in al_mg_isochron(df, group_col="g", by_group=True).axes[0].texts)
    assert "a: " in said and "b: " in said
    plt.close("all")


def test_no_isochron_without_a_spread_of_al_mg():
    with pytest.raises(ValueError, match="3"):
        al_mg_isochron(pd.DataFrame({"27Al/24Mg": [2.5, 2.6], "δ26Mg*": [0.0, 0.1]}))


def test_hydrogen_and_water(tmp_path):
    df = table(tmp_path, "Sample,H2O (wt%),2s,dD (permil),2s\nA,1.2,0.1,-120,20\nA,2.2,0.1,-90,20\nB,0.4,0.1,50,40\n")
    ax = water_hydrogen(df).axes[0]
    assert np.asarray(ax.collections[-1].get_offsets()).tolist() == [[1.2, -120], [2.2, -90], [0.4, 50]]
    assert "wt%" in ax.get_xlabel() and "δD" in ax.get_ylabel()
    ppm = table(tmp_path, "Sample,H2O_ppm,dD (permil)\nA,120,-120\nA,220,-90\n")
    assert "ppm" in water_hydrogen(ppm).axes[0].get_xlabel()
    plt.close("all")
