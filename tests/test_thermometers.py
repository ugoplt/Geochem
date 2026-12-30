"""Temperatures and pressures: saturation of zircon and apatite, amphibole, clinopyroxene, garnet and biotite."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.diagrams import amphibole_pt, apatite_saturation, clinopyroxene_t, garnet_biotite, zircon_saturation
from geochem.thermometers import (
    amphibole_conditions, apatite_temperature, biotites_of_garnets, clinopyroxene_temperature, garnet_biotite_temperature, melt_m, sample_column, zircon_temperature,
)


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def words(fig):
    return "\n".join(t.get_text() for ax in fig.axes for t in ax.texts) + "\n".join(ax.get_title() + ax.get_xlabel() + ax.get_ylabel() for ax in fig.axes)


GRANITE = {"SiO2": 71.0, "TiO2": 0.3, "Al2O3": 14.5, "FeOT": 2.2, "MgO": 0.7, "CaO": 1.8, "Na2O": 3.6, "K2O": 4.1, "P2O5": 0.10, "Zr": 150.0}


def test_m_by_hand():
    moles = {"Si": 71 / 60.084, "Ti": 0.3 / 79.866, "Al": 2 * 14.5 / 101.961, "Fe": 2.2 / 71.844, "Mg": 0.7 / 40.304, "Ca": 1.8 / 56.077, "Na": 2 * 3.6 / 61.979, "K": 2 * 4.1 / 94.196}
    all_ = sum(moles.values())
    x = {k: v / all_ for k, v in moles.items()}
    wanted = (x["Na"] + x["K"] + 2 * x["Ca"]) / (x["Al"] * x["Si"])
    assert melt_m(pd.DataFrame([GRANITE]))[0] == pytest.approx(wanted, rel=2e-3) and 1.2 < wanted < 1.5


def test_zircon_saturation():
    df = pd.DataFrame([GRANITE])
    m = melt_m(df)[0]
    pure = 91.224 / 183.31 * 1e6
    assert zircon_temperature(df)[0] == pytest.approx(10108 / (np.log(pure / 150) + 1.16 * (m - 1) + 1.48) - 273.15, abs=0.5)
    assert zircon_temperature(df, "watson1983")[0] == pytest.approx(12900 / (np.log(pure / 150) + 0.85 * (m - 1) + 3.80) - 273.15, abs=0.5)
    hotter = zircon_temperature(pd.DataFrame([GRANITE, {**GRANITE, "Zr": 400}, {**GRANITE, "Zr": 0}, {**GRANITE, "SiO2": 48, "CaO": 11, "MgO": 9}]))
    assert hotter[1] > hotter[0] and hotter[2:].isna().all()                             # a basalt is outside the calibration


def test_apatite_saturation():
    df = pd.DataFrame([GRANITE, {**GRANITE, "P2O5": 0}, {**GRANITE, "SiO2": 78}])
    s = 0.71 - 0.5
    found = apatite_temperature(df)
    assert found[0] == pytest.approx((8400 + 26400 * s) / (np.log(42 / 0.10) + 3.1 + 12.4 * s) - 273.15, abs=0.1) and 850 < found[0] < 950
    assert found[1:].isna().all()


HORNBLENDE = {"SiO2": 44.14, "TiO2": 1.41, "Al2O3": 9.6, "FeOT": 19.18, "MnO": 0.35, "MgO": 10.04, "CaO": 10.42, "Na2O": 1.57, "K2O": 1.02}


def test_amphibole():
    p, t = amphibole_conditions(pd.DataFrame([HORNBLENDE, GRANITE]))
    assert p[0] == pytest.approx(3.7, abs=0.4) and np.isnan(p[1])
    from geochem.minerals import cations
    f = cations(pd.DataFrame([HORNBLENDE]), 23).iloc[0]
    assert t[0] == pytest.approx(1781 - 132.74 * f["Si"] + 116.6 * f["Ti"] - 69.41 * f["Fe"] + 101.62 * f["Na"])


AUGITE = {"SiO2": 52.7, "TiO2": 0.46, "Al2O3": 2.2, "FeOT": 6.7, "MnO": 0.2, "MgO": 18.2, "CaO": 18.2, "Na2O": 0.35, "Cr2O3": 0.7}


def test_clinopyroxene():
    df = pd.DataFrame([AUGITE, {"SiO2": 55.0, "Al2O3": 1.5, "FeOT": 9.0, "MgO": 32.0, "CaO": 1.6}, GRANITE])
    cold, hot = clinopyroxene_temperature(df, 0), clinopyroxene_temperature(df, 10)
    assert 1050 < cold[0] < 1300 and hot[0] / cold[0] > 1 and cold[1:].isna().all()       # an orthopyroxene is not one
    assert (hot[0] + 273.15) / (cold[0] + 273.15) == pytest.approx((93100 + 5440) / 93100)


GARNET = {"SiO2": 37.4, "Al2O3": 21.2, "FeOT": 34.0, "MnO": 1.5, "MgO": 4.2, "CaO": 1.5}
BIOTITE = {"SiO2": 35.2, "TiO2": 2.4, "Al2O3": 19.0, "FeOT": 19.0, "MgO": 10.0, "Na2O": 0.25, "K2O": 9.2}


def schist():
    rows = [{"Sample": s, **{k: v * f for k, v in m.items()}} for s, f in (("A", 1), ("B", 1.002)) for m in (GARNET, GARNET, BIOTITE)]
    return pd.DataFrame([*rows, {"Sample": "C", **GARNET}])


def test_garnet_and_biotite_of_the_same_sample():
    df = schist()
    garnet, biotite = biotites_of_garnets(df, "Sample")
    assert garnet.notna().tolist() == [True, True, False, True, True, False, False] == biotite.notna().tolist()
    ratio = lambda m: (m["MgO"] / 40.304) / (m["FeOT"] / 71.844)
    assert garnet[0] == pytest.approx(ratio(GARNET), rel=1e-6) and biotite[0] == pytest.approx(ratio(BIOTITE), rel=1e-6)
    kd = ratio(GARNET) / ratio(BIOTITE)
    wanted = (12454 + 0.057 * 5000) / (4.662 - 3 * 1.987 * np.log(kd)) - 273.15
    assert garnet_biotite_temperature(garnet, biotite, 5)[0] == pytest.approx(wanted) and 500 < wanted < 800
    # the experiments: ln KD = -2109/T + 0.782 at 2.07 kbar
    t = 923.15
    assert garnet_biotite_temperature(np.exp(-2109 / t + 0.782), 1.0, 2.07) == pytest.approx(650, abs=3)


def test_the_column_that_says_the_sample():
    df = schist().assign(Point=[f"p{i}" for i in range(7)])
    assert sample_column(df) == "Sample" and sample_column(df, "Point") == "Sample"       # "Point" has no pair
    assert sample_column(df.drop(columns="Sample")) is None
    named = df.drop(columns="Sample").assign(Rock=df["Sample"])
    assert sample_column(named) == "Rock"


def test_figures():
    rocks = pd.DataFrame([GRANITE, {**GRANITE, "Zr": 90, "SiO2": 74.0, "P2O5": 0.05}])
    assert "700" in words(zircon_saturation(rocks)) and "Boehnke" in words(zircon_saturation(rocks)) and "Watson" in words(zircon_saturation(rocks, method="watson1983"))
    assert "900" in words(apatite_saturation(rocks))
    fig = amphibole_pt(pd.DataFrame([HORNBLENDE, {**HORNBLENDE, "Al2O3": 8}]))
    assert fig.axes[0].yaxis_inverted() and "kbar" in words(fig)
    assert "5 kbar" in words(clinopyroxene_t(pd.DataFrame([AUGITE]), pressure=5))
    fig = garnet_biotite(schist(), pressure=6)
    assert "6 kbar" in words(fig) and "600" in words(fig)


@pytest.mark.parametrize("figure", [zircon_saturation, apatite_saturation, amphibole_pt, clinopyroxene_t, garnet_biotite])
def test_without_what_it_needs(figure):
    with pytest.raises(ValueError):
        figure(pd.DataFrame({"SiO2": [50.0]}))


def test_among_the_calculated_values():
    from geochem.calculated import calculated
    rock = calculated(pd.DataFrame([GRANITE]))
    assert rock["T zircon saturation (°C)"][0] == pytest.approx(zircon_temperature(pd.DataFrame([GRANITE]))[0])
    assert rock["T apatite saturation (°C)"][0] == pytest.approx(apatite_temperature(pd.DataFrame([GRANITE]))[0])
    df = pd.concat([schist(), pd.DataFrame([{"Sample": "D", **HORNBLENDE}, {"Sample": "D", **AUGITE}])], ignore_index=True)
    found = calculated(df, pressure=6)
    assert found["P amphibole (kbar)"].notna().tolist() == [False] * 7 + [True, False]
    assert found["T amphibole (°C)"][7] == pytest.approx(amphibole_conditions(df)[1][7])
    assert found["T clinopyroxene, 6 kbar (°C)"][8] == pytest.approx(clinopyroxene_temperature(df, 6)[8])
    garnet, biotite = biotites_of_garnets(df, "Sample")
    assert found["T garnet-biotite, 6 kbar (°C)"][0] == pytest.approx(garnet_biotite_temperature(garnet, biotite, 6)[0])
    assert "T zircon saturation (°C)" not in found


def test_a_mineral_is_not_a_melt():
    df = pd.DataFrame([{**GRANITE}, {**BIOTITE, "SiO2": 36, "CaO": 0.1, "Zr": 300, "P2O5": 0.1}, {"SiO2": 60.0, "Al2O3": 25.0, "CaO": 6.5, "Na2O": 7.7, "K2O": 0.5, "Zr": 20.0, "P2O5": 0.05}])
    assert zircon_temperature(df).notna().tolist() == apatite_temperature(df).notna().tolist() == [True, False, False]


def test_a_rock_that_looks_like_a_mineral_is_still_a_rock():
    df = pd.DataFrame([GRANITE, {**GRANITE, "SiO2": 70}, {"SiO2": 60.0, "Al2O3": 25.0, "CaO": 6.5, "Na2O": 7.7, "K2O": 0.5, "Zr": 20.0, "P2O5": 0.05}, HORNBLENDE, GRANITE])
    assert apatite_temperature(df).notna().tolist() == [True, True, True, False, True]
    assert amphibole_conditions(df)[0].isna().all() and clinopyroxene_temperature(df).isna().all() and sample_column(df) is None
