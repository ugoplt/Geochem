"""One table with the structural formula of every analysis of the microprobe."""

import pandas as pd
import pytest

import geochem
from geochem.balance import composition
from geochem.structural import CATIONS, formulas

FORSTERITE = dict(SiO2=40.6, FeO=9.8, MgO=49.2, NiO=0.35, MnO=0.14, CaO=0.05)
ALBITE = dict(SiO2=68.7, Al2O3=19.4, Na2O=11.8, K2O=0.05, CaO=0.02)
MAGNETITE = dict(SiO2=0.05, FeO=92.5, TiO2=0.5, Al2O3=0.2, MgO=0.1)
GLASS = dict(SiO2=60.0, Al2O3=17.0, FeO=5.0, MgO=2.5, CaO=6.0, Na2O=4.0, K2O=3.0)


def of(*rows):
    return formulas(pd.DataFrame(list(rows)))


def test_each_mineral_has_its_own_number_of_oxygens():
    found = of(FORSTERITE, ALBITE, MAGNETITE)
    assert list(found["Mineral"]) == ["Olivine", "Feldspar", "Spinel"] and list(found["Oxygens"]) == [4, 8, 4]
    assert found["Si"].iloc[0] == pytest.approx(1, abs=0.02) and found["Mg"].iloc[0] == pytest.approx(1.80, abs=0.03)
    assert found["Sum of cations"].tolist() == pytest.approx([3, 5, 3], abs=0.03)
    assert found["Na"].iloc[1] == pytest.approx(1, abs=0.02)


def test_the_ferric_iron_and_its_oxide():
    one = of(MAGNETITE, MAGNETITE).iloc[0]
    assert one["Fe3+"] == pytest.approx(2, abs=0.08) and one["Fe2+"] == pytest.approx(1, abs=0.06)
    assert one["Fe2O3 (wt%)"] == pytest.approx(68, abs=2) and one["FeO (wt%)"] == pytest.approx(31, abs=2)
    assert one["Total (wt%)"] == pytest.approx(93.35, abs=0.01) and one["Total with Fe2O3 (wt%)"] == pytest.approx(100, abs=1)


def test_it_ends_with_the_name_and_the_end_members():
    found = of(FORSTERITE, ALBITE)
    assert found["Fo"].iloc[0] == pytest.approx(90, abs=0.5) and found["Ab"].iloc[1] > 98 and pd.isna(found["Ab"].iloc[0])


def test_what_does_not_look_right_is_said():
    bad = {**ALBITE, "SiO2": 64.5}
    found = of(ALBITE, {k: v * 0.965 for k, v in ALBITE.items()}, bad)
    assert found["Remark"].iloc[0] == "" and "total 96" in found["Remark"].iloc[1]
    assert "cations" in found["Remark"].iloc[2] or "total" in found["Remark"].iloc[2]


def test_another_analysis_has_its_total_and_no_formula():
    found = of(FORSTERITE, ALBITE, GLASS)
    assert pd.isna(found["Mineral"].iloc[2]) and pd.isna(found["Si"].iloc[2]) and found["Total (wt%)"].iloc[2] == pytest.approx(97.5)
    assert "no formula" in found["Remark"].iloc[2]


def test_rocks_have_no_formulas():
    assert of(GLASS, GLASS).empty


@pytest.mark.parametrize("example", ["matan_minerals"])
def test_real_minerals(example):
    df = geochem.load(f"examples/published/{example}.csv").canonical_df()
    found = formulas(df)
    known = found["Mineral"].notna()
    assert len(found) == len(df) and known.mean() > 0.6
    assert (found.loc[known, [c for c in CATIONS if c in found]].fillna(0).sum(axis=1) - found.loc[known, "Sum of cations"]).abs().max() < 1e-6
    assert composition("olivine").sum() == pytest.approx(100)
