"""Closure temperatures (table 5 of Schaen et al. 2021, doi:10.1130/B35560.1, and the papers of the other minerals), cooling paths, ages across a crystal."""
from math import erf

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem import closure
from geochem.diagrams import age_profile, cooling_path


@pytest.mark.parametrize("system, published", [
    ("Hornblende Ar-Ar", 510), ("Phlogopite Ar-Ar", 390), ("Biotite Ar-Ar", 320), ("Sanidine Ar-Ar", 330), ("Plagioclase Ar-Ar", 310), ("K-feldspar Ar-Ar", 280),
    ("Clinopyroxene Ar-Ar", 730), ("Zircon U-Pb", 991), ("Titanite U-Pb", 600)])
def test_the_closure_temperatures_are_the_published_ones(system, published):
    assert closure.closure(system, radius=100, rate=10) == pytest.approx(published, abs=5)


def test_the_worked_example_of_the_usgs():
    # Open-File Report 91-565: D0 1e-4 cm2/s, a 1e-2 cm, E 45000 cal/mol, plane sheet, 10 °C/Ma
    assert closure.dodson(1e-8, 45000 * 4.184e-3, "plane", 100, 10) == pytest.approx(667.6 - 273.15, abs=0.5)


def test_a_larger_grain_and_a_faster_cooling_close_hotter():
    assert closure.closure("Biotite Ar-Ar", 500, 10) > closure.closure("Biotite Ar-Ar", 100, 10) > closure.closure("Biotite Ar-Ar", 100, 1)


@pytest.mark.parametrize("mineral, method, system", [
    ("biotite", None, "Biotite Ar-Ar"), ("Hbl", None, "Hornblende Ar-Ar"), ("amphibole", None, "Hornblende Ar-Ar"), ("muscovite", None, "Muscovite Ar-Ar"),
    ("zircon", None, "Zircon U-Pb"), ("Ap", "(U-Th)/He", None), ("apatite", "U-Pb", "Apatite U-Pb"), ("apatite", None, None), ("Zrn", "ZHe", None),
    ("K-feldspar", "40Ar/39Ar", "K-feldspar Ar-Ar"), ("sphene", "U/Pb", "Titanite U-Pb"), ("biotite", "Rb-Sr", None), ("quartz", None, None)])
def test_a_mineral_and_a_method_say_the_system(mineral, method, system):
    assert closure.system_of(mineral, method) == system


def made(rate=25.0, start=60.0, sample="S1"):
    """Ages of a rock that was at 700 °C at `start` Ma and cooled at a constant rate."""
    minerals = {"hornblende": "Hornblende Ar-Ar", "muscovite": "Muscovite Ar-Ar", "biotite": "Biotite Ar-Ar", "K-feldspar": "K-feldspar Ar-Ar"}
    ages = [start - (700 - closure.closure(s, 100, rate)) / rate for s in minerals.values()]
    return pd.DataFrame({"Sample": sample, "Mineral": list(minerals), "Age": ages})


def test_the_rate_of_a_steady_cooling_is_found_again():
    path = closure.cooling(made())
    assert path["rate"].to_numpy() == pytest.approx([25.0] * 4, rel=0.01)
    assert path["celsius"].iloc[0] == pytest.approx(closure.closure("Hornblende Ar-Ar", 100, 25), abs=0.3)


def test_the_closure_temperature_of_the_table_comes_first():
    df = made()
    df["Tc (°C)"] = [550.0, np.nan, np.nan, np.nan]
    assert closure.cooling(df)["celsius"].iloc[0] == 550


def test_the_grain_size_of_the_table_is_used():
    df = made()
    small = closure.cooling(df.assign(**{"Grain radius (µm)": 50}))["celsius"]
    assert (small < closure.cooling(df)["celsius"]).all()
    wide = closure.cooling(df.assign(**{"Grain diameter (µm)": 200}))["celsius"]
    assert wide.to_numpy() == pytest.approx(closure.cooling(df)["celsius"].to_numpy())


def test_an_unknown_system_asks_for_its_temperature():
    with pytest.raises(ValueError, match="required"):
        closure.cooling(pd.DataFrame({"Sample": ["a", "b"], "Mineral": ["quartz", "garnet"], "Age": [10.0, 20]}))


def test_the_cooling_figure(tmp_path):
    pd.concat([made(), made(8, 90, "S2")]).rename(columns={"Age": "Age (Ma)"}).to_csv(tmp_path / "c.csv", index=False)
    data = geochem.load(tmp_path / "c.csv")
    fig = cooling_path(data.canonical_df(keep=closure.cooling_columns(data.df)))
    ax = fig.axes[0]
    assert ax.get_xlim()[0] > ax.get_xlim()[1] and "°C" in ax.get_ylabel()
    assert any("25" in t.get_text() and "°C/Ma" in t.get_text() for t in ax.texts)
    assert sum(len(c.get_offsets()) for c in ax.collections if type(c).__name__ == "PathCollection") >= 8
    plt.close("all")


# ── Ages across a crystal ─────────────────────────────────────────────────────

X = np.arange(10, 301, 15.0)
NOISE = np.random.default_rng(3).normal(0, 1, len(X))


def crystal(front: bool, spot=0):
    age = np.where(X < 100, 300.0, 400) if front else np.array([300 + 100 * erf(x / 100) for x in X])
    return pd.DataFrame({"Distance": X, "Age": age + 3 * NOISE, "Age 2σ": 6.0})


def test_diffusion_is_told_from_a_front():
    [slow] = closure.age_profiles(crystal(False)).values()
    assert slow.better == "diffusion" and slow.length == pytest.approx(50, rel=0.25)
    assert slow.rim == pytest.approx(300, abs=12) and slow.core == pytest.approx(400, abs=8)
    [sharp] = closure.age_profiles(crystal(True)).values()
    assert sharp.better == "front" and 85 <= sharp.edge <= 115


def test_two_equal_models_are_not_told_apart():
    few = pd.DataFrame({"Distance": [0.0, 50, 100, 150, 200, 250], "Age": [300.0, 330, 380, 395, 400, 401], "Age 2σ": 40.0})
    assert closure.age_profiles(few)[""].better is None


def test_the_rim_is_found_at_the_other_end_and_at_both():
    df = crystal(False)
    turned = df.assign(Distance=310 - df["Distance"])
    assert closure.age_profiles(turned)[""].end == "last"
    whole = pd.concat([df, df.assign(Distance=600 - df["Distance"])])
    assert closure.age_profiles(whole)[""].end == "both"


def test_the_length_gives_a_duration():
    # L² = D t, D at 500 °C from the hornblende
    d0, energy, *_ = closure.SYSTEMS["Hornblende Ar-Ar"]
    d = d0 * np.exp(-energy * 1e3 / 8.314462 / 773.15)
    assert closure.duration(50, "Hornblende Ar-Ar", 500) == pytest.approx((50e-6) ** 2 / d / (365.25 * 86400e6), rel=1e-6)


def test_the_profile_figure(tmp_path):
    df = pd.concat([crystal(False).assign(Sample="A"), crystal(True).assign(Sample="B")])
    fig = age_profile(df, system="Hornblende Ar-Ar", celsius=500)
    said = " ".join(t.get_text() for ax in fig.axes for t in (*ax.texts, ax.title))
    assert len(fig.axes) == 2 and "diffusion" in said and "front" in said and "Ma at 500 °C" in said
    plt.close("all")


def test_a_profile_needs_a_distance_and_ages():
    with pytest.raises(ValueError, match="required"):
        age_profile(pd.DataFrame({"Sample": ["a"] * 6, "Age": [1.0, 2, 3, 4, 5, 6]}))


def test_one_mineral_is_not_a_cooling_path():
    table = pd.DataFrame({"Sample": ["A", "A", "B"], "Mineral": ["zircon", "zircon", "zircon"], "Age": [20.0, 21.0, 22.0]})
    assert not closure.falls(closure.cooling(table))
    with pytest.raises(ValueError, match="required"):
        cooling_path(table)
    assert closure.falls(closure.cooling(table.assign(Mineral=["zircon", "biotite", "zircon"])))


def test_a_sample_heated_by_steps_has_the_age_of_its_plateau():
    from geochem import argon
    data = geochem.load("examples/published/butte_argon.csv")
    df = data.canonical_df(keep=[*argon.argon_columns(data.df), "Material"])
    found = closure.cooling(df)["age"].dropna()
    levels = [argon.plateau(own) for _, own in argon.steps(df).groupby("run", sort=False)]
    assert sorted(found) == pytest.approx(sorted(level.age for level in levels if level)) and len(found) == 6


def test_the_rocks_and_the_crystals_are_found_by_their_name():
    rocks = pd.DataFrame({"Rock": ["G1", "G1", "G2", "G2"], "Mineral": ["Hornblende", "Biotite"] * 2, "Method": "Ar-Ar", "Age": [41.0, 30.0, 60.0, 55.0]})
    assert set(closure.cooling(rocks)["path"]) == {"G1", "G2"}
    x = np.tile(np.arange(10.0, 200, 20), 2)
    ages = pd.DataFrame({"Crystal": np.repeat(["a", "b"], 10), "Distance": x, "Age": 100 + x / 10})
    assert list(closure.crystals(ages)) == ["a", "b"]


@pytest.mark.parametrize("header, closes", [("Tc (°C)", True), ("Tc", True), ("tc", True), ("Closure temperature (°C)", True), ("Température de fermeture", True), ("T_C_median", False), ("T C", False), ("TC", False),
                                            ("Tcryst", False)])
def test_a_temperature_is_not_always_the_one_of_closure(header, closes):
    table = pd.DataFrame({"Sample": ["A", "A"], "Age": [60.0, 40.0], header: [500.0, 300.0]})
    assert (header in closure.cooling_columns(table)) == closes


def test_two_samples_of_a_series_are_not_the_same_rock():
    ages = {"Mineral": ["Hornblende", "Biotite", "Hornblende", "Biotite"], "Method": "Ar-Ar", "Age": [60.0, 50.0, 90.0, 40.0]}
    path = lambda *names: list(closure.cooling(pd.DataFrame({"Sample": names, **ages}))["path"])                     # noqa: E731
    assert path("CH-01", "CH-02", "CH-03", "CH-04") == ["CH-01", "CH-02", "CH-03", "CH-04"]
    assert path("KL76 Hbl", "KL76 Bt", "KL-77-hornblende", "KL-77-Bt 2") == ["KL76", "KL76", "KL-77", "KL-77"]
    assert path("KL76", "KL76", "KL-77", "KL-77") == ["KL76", "KL76", "KL-77", "KL-77"]


def test_a_row_without_a_sample_name_does_not_stop_the_others():
    table = pd.DataFrame({"Sample": ["KL76 Hbl", "KL76 Bt", np.nan], "Mineral": ["Hornblende", "Biotite", "Biotite"], "Method": "Ar-Ar", "Age": [60.0, 50.0, 40.0]})
    paths = list(closure.cooling(table)["path"])
    assert paths[:2] == ["KL76", "KL76"] and pd.isna(paths[2])


def test_grains_from_several_sources_are_told_from_a_rock_that_cooled():
    minerals = ["Hornblende"] * 4 + ["Biotite"] * 4
    rock = pd.DataFrame({"Sample": "A", "Mineral": minerals, "Age": [60.0, 61, 59, 62, 50, 51, 49, 52]})
    detrital = rock.assign(Age=[8.0, 58, 1850, 120, 91, 300, 180, 95])
    assert not closure.scattered(closure.cooling(rock)) and closure.scattered(closure.cooling(detrital))
    assert not closure.scattered(closure.cooling(rock.iloc[[0, 4]]))                                                 # an age of each: nothing to compare
