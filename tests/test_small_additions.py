"""Nd model ages, molybdenite dated by Re-Os, total organic carbon. Invented values."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.calculated import calculated
from geochem.diagrams import molybdenite_isochron
from geochem.initial import CHUR_143ND_144ND, CHUR_147SM_144ND, LAMBDA_147SM, LAMBDA_187RE, epsilon_nd, growth
from geochem.isochron import fit_isochron, isochron_data
from geochem.neodymium import mantle, model_ages


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


# ── Nd ──

def test_a_rock_that_left_the_mantle_at_a_known_age():
    left = 1500.0
    start = (1 + (0.25 * 1.5 ** 2 - 3 * 1.5 + 8.5) / 1e4) * (CHUR_143ND_144ND - CHUR_147SM_144ND * growth(LAMBDA_147SM, left))
    df = pd.DataFrame({"143Nd/144Nd": start + 0.11 * growth(LAMBDA_147SM, left), "147Sm/144Nd": [0.11], "Age": 300.0})
    found = model_ages(df)
    assert mantle(1500) == pytest.approx(0.25 * 2.25 - 4.5 + 8.5)
    assert found["tdm"][0] == pytest.approx(1500, abs=0.5)
    assert found["value"][0] == pytest.approx(epsilon_nd(df["143Nd/144Nd"][0] - 0.11 * growth(LAMBDA_147SM, 300), 300))


def test_two_stages_do_not_depend_on_what_melting_did_to_sm_and_nd():
    left, melted = 1500.0, 300.0
    start = (1 + mantle(left) / 1e4) * (CHUR_143ND_144ND - CHUR_147SM_144ND * growth(LAMBDA_147SM, left))
    then = start + 0.118 * (growth(LAMBDA_147SM, left) - growth(LAMBDA_147SM, melted))
    sm = np.array([0.09, 0.14, 0.19])
    found = model_ages(pd.DataFrame({"143Nd/144Nd": then + sm * growth(LAMBDA_147SM, melted), "147Sm/144Nd": sm, "Age": melted}))
    assert found["tdm2"].tolist() == pytest.approx([1500] * 3, abs=1)
    assert found["tdm"].notna().tolist() == [True, True, False]       # too close to the mantle: the lines hardly cross


def test_nd_among_the_calculated_values():
    df = pd.DataFrame({"143Nd/144Nd": [0.5122, 0.5131], "Sm": [5.0, 3], "Nd": [28.0, 9], "Age": [300.0, 300]})
    found = calculated(df)
    assert {"εNd(t)", "Nd TDM (Ma)", "Nd TDM2 (Ma)"} <= set(found) and found["Nd TDM2 (Ma)"][0] > 1000
    assert "Nd TDM2 (Ma)" not in calculated(df.drop(columns="Age")) and "Nd TDM (Ma)" in calculated(df.drop(columns="Age"))
    already = calculated(pd.DataFrame({"eNd": [-8.0], "Age": [300.0]}), initial=["eNd"])
    assert already["Nd TDM2 (Ma)"][0] > 1500 and "εNd(t)" in already
    with pytest.raises(ValueError):
        model_ages(pd.DataFrame({"SiO2": [50.0]}))


# ── Molybdenite ──

def ores(age=60.0, re_head="187Re (ppm)", os_head="187Os (ppb)", scale=(1, 1), **more):
    re = np.array([30.0, 85, 140, 260])
    os = re * 1000 * np.expm1(LAMBDA_187RE * age * 1e6)
    return pd.DataFrame({"Sample": list("abcd"), re_head: re / scale[0], os_head: os / scale[1], **more})


@pytest.mark.parametrize("heads, scale", [
    (("187Re (ppm)", "187Os (ppb)"), (1, 1)), (("¹⁸⁷Re ppb", "¹⁸⁷Os* ppt"), (1e-3, 1e-3)), (("187Re [µg/g]", "187Osr (ng/g)"), (1, 1)),
    (("Re187_ppm", "Os187_ppb"), (1, 1)), (("Re (ppm)", "187Os (ppb)"), (186.95575 / 186.207 * 0.6260, 1))])
def test_the_age_of_molybdenite(heads, scale, tmp_path):
    path = tmp_path / "m.csv"
    ores(60, *heads, scale).to_csv(path, index=False)
    data = geochem.load(str(path))
    df = data.canonical_df(keep=list(data.df))
    points = isochron_data(df, "Re-Os (molybdenite)", x_error=1, y_error=1)
    found = fit_isochron(points, "Re-Os (molybdenite)")
    assert found.age == pytest.approx(60, rel=1e-3) and found.initial == pytest.approx(0, abs=0.01)
    assert points["y"][0] == pytest.approx(30 * 1000 * np.expm1(LAMBDA_187RE * 60e6), rel=2e-3)
    fig = molybdenite_isochron(df)
    assert "60" in fig.axes[0].texts[0].get_text() and "ppm" in fig.axes[0].get_xlabel()
    assert calculated(df)["Re-Os model age (Ma)"].tolist() == pytest.approx([60] * 4, rel=1e-3)


def test_errors_beside_the_contents():
    df = ores()
    df.insert(2, "2σ", 0.3)
    df.insert(4, "± 2s", 0.05)
    points = isochron_data(df, "Re-Os (molybdenite)")
    assert points["given"].all() and points["sx"].tolist() == [0.15] * 4 and points["sy"].tolist() == [0.025] * 4


def test_without_what_it_needs():
    for df in (pd.DataFrame({"187Re (ppm)": [1.0, 2, 3]}), ores(re_head="187Re", os_head="187Os"), pd.DataFrame({"187Re/188Os": [1.0], "187Os/188Os": [1.0]})):
        with pytest.raises(ValueError, match="required"):
            isochron_data(df, "Re-Os (molybdenite)")


# ── Organic carbon ──

@pytest.mark.parametrize("header", ["TOC (wt%)", "TOC %", "Total organic carbon (%)", "Corg (wt.%)", "C org (%)", "C_org (%)", "Organic carbon (%)", "TOC (mg/g)", "COT (%)", "Carbone organique total (%)"])
def test_organic_carbon_is_read(header):
    assert recognize(header) == "TOC"


@pytest.mark.parametrize("header", ["TOC", "TOC (mg/L)", "DOC (%)", "d13Corg (‰)", "TOC 2SD (%)", "Dissolved organic carbon (%)", "TIC (%)", "Cot"])
def test_and_not_these(header):
    assert recognize(header) is None


def test_its_unit_is_converted(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("Sample,TOC (mg/g),Hg (ppb)\na,25,80\nb,4,20\n")
    df = geochem.load(str(path)).canonical_df()
    assert df["TOC"].tolist() == [2.5, 0.4]
