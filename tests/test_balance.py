"""The mass balance of a crystallization: parent = daughter + minerals."""

import numpy as np
import pandas as pd
import pytest

from geochem.balance import MINERALS, OXIDES, balance, best_balances, bulk_coefficients, composition, default_minerals

DAUGHTER = pd.Series(dict(SiO2=56.0, TiO2=1.0, Al2O3=17.0, FeOT=8.0, MgO=4.0, MnO=0.15, CaO=7.5, Na2O=3.8, K2O=1.8, P2O5=0.25))
CUMULATE = {"olivine": 0.10, "clinopyroxene": 0.15, "plagioclase": 0.20, "magnetite": 0.04}


def parent():
    solid = {name: composition(name, value) for name, value in dict(olivine=80, clinopyroxene=82, plagioclase=70, magnetite=30).items()}
    daughter = DAUGHTER / DAUGHTER.sum() * 100
    return sum(share * solid[name].reindex(OXIDES).fillna(0) for name, share in CUMULATE.items()) + daughter.reindex(OXIDES) * (1 - sum(CUMULATE.values()))


def test_the_minerals_are_minerals():
    for name in MINERALS:
        one = composition(name)
        assert one.sum() == pytest.approx(100, abs=0.01) and (one >= 0).all(), name
    olivine = composition("olivine", 100)
    assert olivine["MgO"] == pytest.approx(57.29, abs=0.05) and olivine["SiO2"] == pytest.approx(42.71, abs=0.05)
    albite, anorthite = composition("plagioclase", 0), composition("plagioclase", 100)
    assert albite["Na2O"] == pytest.approx(11.82, abs=0.05) and anorthite["CaO"] == pytest.approx(20.16, abs=0.05)
    assert composition("magnetite", 0)["FeOT"] == pytest.approx(100) and composition("ilmenite")["TiO2"] == pytest.approx(52.65, abs=0.1)


def test_what_was_put_in_is_found_again():
    found = balance(parent(), DAUGHTER, dict(olivine=80, clinopyroxene=82, plagioclase=70, magnetite=30))
    assert found.melt == pytest.approx(51, abs=0.05) and found.residual == pytest.approx(0, abs=1e-6)
    for name, share in CUMULATE.items():
        assert found.minerals[name] == pytest.approx(100 * share, abs=0.05)
    assert found.kind == "crystallization"


def test_the_anorthite_can_be_found_too():
    found = balance(parent(), DAUGHTER, dict(olivine=80, clinopyroxene=82, plagioclase=None, magnetite=30))
    assert found.compositions["plagioclase"] == pytest.approx(70, abs=0.5) and found.melt == pytest.approx(51, abs=0.2)


def test_a_mineral_that_does_not_fit_gets_nothing():
    found = balance(parent(), DAUGHTER, dict(olivine=80, clinopyroxene=82, plagioclase=70, magnetite=30, quartz=None))
    assert found.minerals["quartz"] == pytest.approx(0, abs=0.05)


def test_the_table_of_the_oxides():
    found = balance(parent() + pd.Series({"K2O": 0.5}).reindex(OXIDES).fillna(0), DAUGHTER, dict(olivine=80, clinopyroxene=82, plagioclase=70, magnetite=30))
    assert list(found.oxides.columns) == ["parent", "calculated", "difference"] and found.oxides.loc["K2O", "difference"] > 0.2
    assert found.residual == pytest.approx((found.oxides["difference"] ** 2).sum())
    assert found.freedom == 5            # 10 oxides brought to 100, 5 unknowns


def test_the_best_sets_come_first():
    ranked = best_balances(parent(), DAUGHTER)
    assert ranked[0].residual <= ranked[1].residual + 1e-9 or len(ranked[0].minerals) < len(ranked[1].minerals)
    assert ranked[0].residual < 0.3 and all(min(b.minerals.values()) > 0.1 for b in ranked)


def test_nothing_crystallized_to_go_back():
    found = balance(DAUGHTER, parent(), dict(olivine=80, clinopyroxene=82, plagioclase=70, magnetite=30))
    assert found.residual > 1 or found.melt > 95


def test_what_the_traces_ask_for():
    traces = bulk_coefficients(pd.Series(dict(Rb=20.0, Ni=100.0, Sr=400.0, K2O=1.0)), pd.Series(dict(Rb=40.0, Ni=20.0, Sr=400.0, K2O=2.0)), 50)
    assert traces["Rb"] == pytest.approx(0) and traces["Sr"] == pytest.approx(1) and traces["Ni"] == pytest.approx(1 + np.log(0.2) / np.log(0.5))
    assert "K2O" not in traces


def test_the_usual_compositions_follow_the_parent():
    usual = default_minerals(pd.Series(dict(FeOT=10.0, MgO=8.0)))
    ratio = (10 / 71.844) / (8 / 40.304)
    assert usual["olivine"] == pytest.approx(100 / (1 + 0.30 * ratio), abs=1) and 70 < usual["clinopyroxene"] < 92


@pytest.mark.parametrize("gone", ["SiO2", "CaO", "MgO"])
def test_a_rock_without_a_major_element_is_refused(gone):
    with pytest.raises(ValueError, match=gone):
        balance(parent().drop(gone), DAUGHTER, dict(olivine=80))


def test_no_alkali_feldspar_out_of_a_basalt():
    basalt = pd.Series({"SiO2": 50, "TiO2": 1, "Al2O3": 14, "FeOT": 10, "MnO": .2, "MgO": 12, "CaO": 10, "Na2O": 1.5, "K2O": 1.2, "P2O5": .2})
    poorer = pd.Series({"SiO2": 51, "TiO2": 1.3, "Al2O3": 16, "FeOT": 11, "MnO": .2, "MgO": 7, "CaO": 11, "Na2O": 2, "K2O": .5, "P2O5": .2})
    assert not {name for one in best_balances(basalt, poorer) for name in one.minerals} & {"K-feldspar", "biotite"}


def test_the_minerals_of_the_table():
    """The mean of the crystals analyzed beside the rocks, in the place of the ideal ones."""
    from pathlib import Path
    from geochem import load
    from geochem.balance import measured
    found = measured(load(Path(__file__).parents[1] / "examples" / "published" / "misti_volcano.csv").canonical_df())
    assert {"olivine", "clinopyroxene", "orthopyroxene", "plagioclase", "hornblende"} <= set(found) and found["clinopyroxene"][1] == 754
    augite, _ = found["clinopyroxene"]
    assert 1 < augite["Al2O3"] < 4 and augite["CaO"] > 17                                          # an ideal one has no aluminum
    assert measured(pd.DataFrame([DAUGHTER, parent()])) == {}


def test_the_best_balance_with_measured_minerals():
    crystals = {name: composition(name, share) for name, share in dict(olivine=80, clinopyroxene=82, plagioclase=70, magnetite=30).items()}
    ranked = best_balances(parent(), DAUGHTER, crystals)
    assert set(ranked[0].minerals) == set(CUMULATE) and ranked[0].residual < 1e-6 and ranked[0].compositions == {}


def test_the_oxides_measured_too():
    """Magnetites are among the spinels, a chromite is no magnetite."""
    from geochem.balance import measured
    columns = ["SiO2", "TiO2", "Al2O3", "Cr2O3", "FeOT", "MnO", "MgO", "CaO"]
    found = measured(pd.DataFrame([[0.06, 9.03, 1.98, 0.06, 78.17, 0.59, 2.34, 0.01], [0.05, 38.78, 0.22, 0.02, 52.45, 0.5, 3.4, 0.05], [0.1, 0.3, 14, 52, 20, 0.3, 12.5, 0]], columns=columns))
    assert {name: n for name, (_, n) in found.items()} == {"magnetite": 1, "ilmenite": 1}
