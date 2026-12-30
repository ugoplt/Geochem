"""Primary magmas and the conditions the mantle melted at. The worked example is that of McNab & Ball (2023), sample UT-09 DV04 of Plank & Forsyth (2016)."""
import numpy as np
import pandas as pd
import pytest

from geochem import mantle
from geochem.diagrams import mantle_melting

DV04 = dict(SiO2=48.47, TiO2=1.89, Al2O3=15.55, FeOT=11.28, MnO=0.18, MgO=8.9, CaO=8.8, Na2O=3.44, K2O=1.12, P2O5=0.39)
S190 = dict(SiO2=48.57, TiO2=2.12, Al2O3=12.44, FeOT=11.2184, MnO=0.17, MgO=12.82, CaO=10.09, Na2O=1.92, K2O=0.39)          # Lee et al. (2009)


def table(*rocks, **more):
    return pd.DataFrame(list(rocks)).assign(Zr=150, **more)


def of_lee(**given):
    """S190 alone has the total and the cations of a kaersutite: it comes with two rocks, as in a table."""
    return mantle.conditions(table(S190, {**DV04, "MgO": 3}, {**DV04, "MgO": 3}), **given).iloc[0]


def test_olivine_is_added_until_the_mantle_would_be_in_equilibrium():
    fixed = mantle.primary(table(DV04), ferric=17, exchange=0.30, water=1.4).iloc[0]
    assert fixed["olivine"] == pytest.approx(13.7, abs=0.2) and fixed["MgO"] == pytest.approx(14.48, abs=0.1) and fixed["SiO2"] == pytest.approx(46.61, abs=0.1)
    free = mantle.primary(table(DV04), ferric=17, water=1.4).iloc[0]
    assert free["olivine"] == pytest.approx(17, abs=0.5)
    ferrous = free["FeOT"] * 0.83 / 71.844
    # the exchange that Tamura et al. (2000) have for the final magma
    assert 0.29 < (0.1 / 0.9) * (free["MgO"] / 40.304) / ferrous < 0.35


def test_the_published_example_of_the_conditions():
    """2.07 GPa and 1370 °C with a constant exchange, 2.29 GPa and 1407 °C with the other one: McNab & Ball (2023), section 2."""
    one = mantle.conditions(table(DV04), "plank2016", water=1.4, ferric=17, exchange=0.30).iloc[0]
    assert (one["P"], one["T"]) == (pytest.approx(2.07, abs=0.02), pytest.approx(1370, abs=3))
    two = mantle.conditions(table(DV04), "plank2016", water=1.4, ferric=17).iloc[0]
    assert (two["P"], two["T"]) == (pytest.approx(2.29, abs=0.03), pytest.approx(1407, abs=4))


def test_the_first_sample_of_lee_and_others():
    """
    Their table gives 2.39 GPa and 1503 °C, with an exchange that it does not bring up to date while olivine is added: 0.32167.
    With the exchange brought up to date, McNab & Ball (2023) find 2.84 GPa and 1544 °C.
    """
    kept, free = of_lee(ferric=5, exchange=0.32167), of_lee(ferric=5)
    assert (kept["P"], kept["T"]) == (pytest.approx(2.39, abs=0.03), pytest.approx(1503, abs=4))
    assert (free["P"], free["T"]) == (pytest.approx(2.84, abs=0.03), pytest.approx(1544, abs=4))
    magma = mantle.primary(table(S190, DV04, DV04), ferric=5, exchange=0.32).iloc[0]
    assert magma["MgO"] == pytest.approx(17.31, abs=0.05) and magma["SiO2"] == pytest.approx(47.65, abs=0.03)


def test_water_and_the_olivine_of_the_mantle_matter():
    dry, wet = (of_lee(water=w)["T"] for w in (0, 2))
    assert wet < dry - 20
    low, high = (of_lee(forsterite=fo)["T"] for fo in (89, 92))
    assert high > low + 40


def test_only_basalts_that_lost_nothing_but_olivine():
    poor, rich, andesite, cumulate = {**DV04, "MgO": 6}, DV04, {**DV04, "SiO2": 57}, {**DV04, "MgO": 38, "Al2O3": 3}
    hole = {**DV04, "CaO": None}
    found = mantle.conditions(table(poor, rich, andesite, cumulate, hole))
    assert found["T"].notna().tolist() == [False, True, False, False, False]
    assert mantle.conditions(table(poor), least=5)["T"].notna().all()
    with pytest.raises(ValueError, match="MgO"):
        mantle.conditions(table(DV04).drop(columns="MgO"))


def test_the_solidus_and_the_adiabat():
    assert mantle.solidus(0) == pytest.approx(1120.7, abs=0.1) and mantle.solidus(2) == pytest.approx(1366, abs=1)
    assert mantle.adiabat(1350, 0) == pytest.approx(1350) and mantle.adiabat(1350, 2) == pytest.approx(1390, abs=3)


def test_the_figure():
    fig = mantle_melting(table(DV04, S190, DV04, group=["A", "B", "A"]), group_col="group")
    ax = fig.axes[0]
    low, high = ax.get_ylim()
    assert low > high and "Temperature" in ax.get_xlabel() and "Pressure" in ax.get_ylabel() and "Lee" in ax.get_ylabel()
    points = np.concatenate([np.ma.filled(c.get_offsets(), np.nan) for c in ax.collections if type(c).__name__ == "PathCollection"])
    assert np.isfinite(points).all(axis=1).sum() == 3
    with pytest.raises(ValueError, match="required"):
        mantle_melting(table({**DV04, "MgO": 3}))


def test_crystals_beside_the_lavas_are_no_basalts():
    from pathlib import Path
    from geochem import load
    misti = load(Path(__file__).parents[1] / "examples" / "published" / "misti_volcano.csv").canonical_df()
    with pytest.raises(ValueError, match="required"):
        mantle_melting(misti)


def test_phosphorus_makes_a_rock_of_what_looks_like_an_amphibole():
    from geochem.minerals import mineral_of
    assert mineral_of(pd.DataFrame([S190])).tolist() == ["Amphibole"] and mineral_of(pd.DataFrame([{**S190, "P2O5": 0.24}])).isna().all()


def test_the_table_and_the_words():
    from geochem.calculated import calculated
    from geochem.captions import details
    from geochem.citations import cited
    found = calculated(table(DV04, {**DV04, "MgO": 3}, {**DV04, "MgO": 3}), mantle={"water": 1.4})
    assert found["Olivine added (%)"].notna().tolist() == [True, False, False] and {"P mantle melting (GPa)", "T mantle melting (°C)"} <= set(found)
    name = "Fusion du manteau (Lee, Plank et Forsyth)"
    said = details(name, {"settings": {"mantle_fo": 91, "mantle_kd": 0.3, "mantle_water": 1.5, "mantle_ferric": 12, "mantle_mgo": 9, "mantle_method": "plank2016"}})
    assert all(word in said for word in ("Fo 91", "0.3", "1.5 wt%", "12%", "9 wt% MgO", "Plank & Forsyth (2016)", "Hirschmann (2000)"))
    assert "Tamura" in details(name, {"settings": {}}) and "Tamura" in details(name, {"settings": {}}, "fr")
    assert [r.short for r in cited(name, {"mantle_method": "plank2016"})][0] == "Plank & Forsyth (2016)"
    assert "Lee et al. (2009)" in [r.short for r in cited(name)]
