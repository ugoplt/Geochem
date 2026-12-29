"""Every rock through every classification at once."""

import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.catalog import DIAGRAMS
from geochem.classified import IGNEOUS, QUESTIONS, SEDIMENTARY, agreement, certainty, classified
from geochem.diagrams.granite import FIELDS, _granite          # noqa: F401
from geochem.diagrams.trace import WF77_LABELS

BASALT = dict(SiO2=50.0, TiO2=1.4, Al2O3=15.0, FeOT=10.5, MgO=7.5, CaO=11.5, Na2O=2.6, K2O=0.15, P2O5=0.13, Zr=90, Nb=3.0, Y=30, Yb=3.0, Th=0.2, V=300, La=3.5, Sr=120, Rb=2, Ta=0.2)
GRANITE = dict(SiO2=73.0, TiO2=0.2, Al2O3=14.2, FeOT=1.6, MgO=0.45, CaO=1.6, Na2O=3.7, K2O=4.2, P2O5=0.06, Zr=120, Nb=8.0, Y=12, Yb=1.2, Th=14.0, V=20, La=32, Sr=280, Rb=140, Ta=0.8)
ROCKS = pd.DataFrame([BASALT, GRANITE])


def test_a_basalt_and_a_granite():
    found = classified(ROCKS)
    basalt, granite = found.iloc[0], found.iloc[1]
    assert basalt["TAS"] == "Basalt" and granite["TAS"] == "Rhyolite"
    assert basalt["K₂O vs SiO₂"] == "Low-K" and granite["K₂O vs SiO₂"] in ("Medium-K", "High-K")
    assert basalt["AFM"] == basalt["Tholéiitique ou calco-alcalin (Miyashiro)"].replace("Calc-alkaline", "Tholeiitic") == "Tholeiitic" or basalt["AFM"] == "Tholeiitic"
    assert granite["AFM"] == "Calc-alkaline" and granite["Tholéiitique ou calco-alcalin (Miyashiro)"] == "Calc-alkaline"
    assert granite["Indice de Shand"] == "Peraluminous" and basalt["Indice de Shand"] == "Metaluminous"
    assert granite["Ferreux ou magnésien (Frost)"] == "Magnesian"
    assert basalt["Zr/TiO₂ vs Nb/Y"] in ("Sub-alkaline basalt", "Andesite / basalt")
    assert basalt["Th/Yb vs Nb/Yb (Pearce)"] == "MORB-OIB array" and granite["Th/Yb vs Nb/Yb (Pearce)"] == "Above the array"
    assert basalt["Contexte des basaltes (Ti, V)"] == "Mid-ocean ridge and back-arc" and pd.isna(granite["Contexte des basaltes (Ti, V)"])
    assert granite["Contexte des granites (Rb, Y + Nb)"] == "Volcanic arc" and pd.isna(basalt["Contexte des granites (Rb, Y + Nb)"])


def test_the_names_are_those_of_the_figures():
    assert set(IGNEOUS) | set(SEDIMENTARY) <= set(DIAGRAMS)
    assert {name for asked in QUESTIONS.values() for name in asked} <= set(IGNEOUS)


@pytest.mark.parametrize("name, x_of, y_of", [("rb_ynb", ("Y", "Nb"), "Rb"), ("nb_y", ("Y",), "Nb"), ("rb_ybta", ("Yb", "Ta"), "Rb"), ("ta_yb", ("Yb",), "Ta")])
def test_the_place_where_a_field_of_the_granites_is_written_belongs_to_it(name, x_of, y_of):
    column = {"rb_ynb": "Contexte des granites (Rb, Y + Nb)", "nb_y": "Contexte des granites (Nb, Y)", "rb_ybta": "Contexte des granites (Rb, Yb + Ta)", "ta_yb": "Contexte des granites (Ta, Yb)"}[name]
    for field, x, y in FIELDS[name]:
        row = {**{c: x / len(x_of) for c in x_of}, "SiO2": 72.0}
        row[y_of] = y
        if name == "nb_y":
            row = {"Y": x, "Nb": y, "SiO2": 72.0}
        found = classified(pd.DataFrame([row]))[column].iloc[0]
        assert found.replace(" and syn-collision", "").lower() in field.replace("\n", " ").lower().replace(" and syn-collision", ""), (field, found)


def test_the_place_where_a_field_of_winchester_and_floyd_is_written_belongs_to_it():
    for name, x, y in WF77_LABELS:
        row = {"Nb": x * 10, "Y": 10.0, "TiO2": 1.0, "Zr": y * 1e4}
        assert classified(pd.DataFrame([row]))["Zr/TiO₂ vs Nb/Y"].iloc[0] == name.replace("-\n", "-").replace("\n", " ")


def test_what_the_figures_say_together():
    said = agreement(classified(ROCKS))
    assert said["Tholeiitic or calc-alkaline"].iloc[1].startswith("Calc-alkaline")
    assert said["Setting of a granite"].iloc[1] == "Volcanic arc (4 of 4)" and pd.isna(said["Setting of a granite"].iloc[0])
    mixed = classified(ROCKS)
    mixed.loc[1, "AFM"] = "Tholeiitic"
    assert "of 3)" in agreement(mixed)["Tholeiitic or calc-alkaline"].iloc[1] and "(3 of 3)" not in agreement(mixed)["Tholeiitic or calc-alkaline"].iloc[1]


def test_a_rock_on_a_limit_is_uncertain():
    edge = {**BASALT, "SiO2": 52.05}
    far = {**BASALT, "SiO2": 48.5}
    sure = certainty(pd.DataFrame([edge, far]))
    assert 0.3 < sure["TAS"].iloc[0] < 0.75 and sure["TAS"].iloc[1] > 0.99
    none = certainty(pd.DataFrame([edge, far]), pd.DataFrame({"SiO2": [1e-6, 1e-6]}))
    assert none["TAS"].iloc[0] > 0.99                                          # the errors of the table come first


def test_the_same_answer_twice():
    a, b = certainty(ROCKS), certainty(ROCKS)
    pd.testing.assert_frame_equal(a, b)


def test_sediments_have_their_own_names():
    sand = pd.DataFrame([dict(SiO2=78.0, Al2O3=10.0, FeOT=2.5, K2O=3.0, Na2O=2.0), dict(SiO2=95.0, Al2O3=1.5, FeOT=0.6, K2O=0.4, Na2O=0.05)])
    found = classified(sand, "sedimentary")
    assert list(found.columns) == list(SEDIMENTARY)
    assert found["Grès et argilites (Herron)"].iloc[1] == "Quartz arenite" == found["Grès (Pettijohn)"].iloc[1]


def test_minerals_and_poor_tables_have_none():
    assert classified(pd.DataFrame({"Zn": [1.0, 2]})).empty
    zircon = pd.DataFrame({"Hf": [10000.0, 11000], "Y": [500.0, 600], "Nb": [2.0, 3]})
    assert classified(zircon).empty


@pytest.mark.parametrize("example", ["grand_canyon", "arizona_granites", "oman_ophiolite"])
def test_real_rocks(example):
    df = geochem.load(f"examples/published/{example}.csv").canonical_df()
    found = classified(df)
    assert len(found) == len(df) and found.notna().any(axis=None)
    sure = certainty(df)
    assert list(sure.columns) == list(found.columns) and (sure.notna() == found.notna()).all(axis=None)
    assert ((sure > 0) | sure.isna()).mean().mean() > 0.95 and np.nanmax(sure.to_numpy()) <= 1
