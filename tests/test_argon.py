"""Ar-Ar step heating. The plateau and isochron ages of the ridge basalts are those the USGS published with these analyses."""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem import argon
from geochem.diagrams import argon_isochron, argon_spectrum

HERE = Path(__file__).parent
RIDGE, BUTTE = HERE / "data/ridge_argon.csv", HERE.parent / "examples/published/butte_argon.csv"
# Run: plateau age and its error (2σ), Ma
PLATEAUS = {"2718-02": (0.557, 0.016), "2719-01": (0.584, 0.016), "2736-01": (0.572, 0.011), "2743-01": (2.261, 0.023), "2745-01": (1.842, 0.040),
            "2731-02": (3.876, 0.038), "2721-02": (0.2239, 0.0079), "2726-02": (0.459, 0.018)}
# Run: isochron age through all its steps, and trapped 40Ar/36Ar
ISOCHRONS = {"2718-02": (0.42, 545), "2719-02": (0.075, 1250), "2721-02": (0.28, 311), "2726-02": (0.447, 375), "2731-02": (3.81, 322), "2733-01": (0.1746, 345.4),
             "2743-01": (2.263, 297.8), "2745-01": (1.823, 301.0)}


def table(path):
    data = geochem.load(path)
    return data.canonical_df(keep=argon.argon_columns(data.df))


@pytest.fixture(scope="module")
def ridge():
    return table(RIDGE)


@pytest.fixture(scope="module")
def butte():
    return table(BUTTE)


def test_the_export_is_read_as_it_is(butte):
    steps = argon.steps(butte)
    assert steps["run"].nunique() == 8 and steps["run"].iloc[0] == "849-02"
    assert steps[["age", "error", "gas", "x", "y", "r", "j"]].notna().all(axis=None)
    assert steps["gas"].iloc[0] == pytest.approx(0.00222, rel=1e-3) and steps["error"].iloc[2] == pytest.approx(0.584913)


@pytest.mark.parametrize("run", PLATEAUS)
def test_the_plateau_ages_are_the_published_ones(ridge, run):
    steps = argon.steps(ridge)
    found = argon.plateau(steps[steps["run"] == run], least=3)
    age, error = PLATEAUS[run]
    assert found.age == pytest.approx(age, abs=0.25 * error + 5e-4) and found.share > 0.5


def test_no_plateau_where_the_authors_saw_none(ridge):
    steps = argon.steps(ridge)
    assert argon.plateau(steps[steps["run"] == "2719-02"]) is None


@pytest.mark.parametrize("run", ISOCHRONS)
def test_the_inverse_isochrons_are_the_published_ones(ridge, run):
    steps = argon.steps(ridge)
    found = argon.isochron(steps[steps["run"] == run])
    age, trapped = ISOCHRONS[run]
    assert found.age == pytest.approx(age, rel=0.01) and found.trapped == pytest.approx(trapped, rel=0.002)


def test_the_integrated_age_weighs_the_steps_by_their_gas():
    steps = pd.DataFrame({"age": [10.0, 20.0], "error": [0.1, 0.1], "gas": [3.0, 1.0]})
    age, error = argon.integrated(steps)
    assert age == pytest.approx(12.5, abs=0.02) and error == pytest.approx(0.0791, abs=0.001)


def test_a_step_with_most_of_the_gas_is_not_a_plateau():
    steps = pd.DataFrame({"age": [10.0, 20.0, 20.1, 30, 40], "error": 0.1, "gas": [1.0, 1, 20, 1, 1]})
    assert argon.plateau(steps, least=3) is None


def test_five_steps_and_half_of_the_gas_are_asked_by_default():
    ages = [5.0, 20.0, 20.1, 19.9, 20.0, 30]
    steps = pd.DataFrame({"age": ages, "error": 0.1, "gas": 1.0})
    assert argon.plateau(steps) is None and argon.plateau(steps, least=4).n == 4


@pytest.mark.parametrize("names", [
    ["Run ID", "Age (Ma)", "± 1σ", "39Ar (fA)", "36Ar/40Ar", "39Ar/40Ar"],
    ["Run_ID", "Age_Ma", "Age_Er_Ma", "Ar39_fA", "Isoch_Ar36_Over_Ar40", "Isoch_Ar39_Over_Ar40"],
    ["Run ID", "Age (Ma)", "Age 1s (Ma)", "39Ar(k)", "36(a)/40(a+r)", "39(k)/40(a+r)"],
])
def test_the_headers_of_other_laboratories(names):
    df = pd.DataFrame({n: np.linspace(1, 2, 6) * 10 ** -i for i, n in enumerate(names)})
    df[names[0]] = [f"10-01{x}" for x in "ABCDEF"]
    steps = argon.steps(df)
    assert steps["run"].eq("10-01").all() and steps[["age", "error", "gas", "x", "y"]].notna().all(axis=None)


def test_errors_at_two_sigma_are_halved():
    df = pd.DataFrame({"Run ID": ["1-1A", "1-1B", "1-1C"], "Age (Ma)": [10.0, 11, 12], "± 2σ": [0.2, 0.2, 0.2], "39Ar (V)": [1, 2, 3.0]})
    assert argon.steps(df)["error"].tolist() == pytest.approx([0.1] * 3)


def test_total_fusions_are_not_steps():
    df = pd.DataFrame({"Run ID": [f"1-{i:02d}A" for i in range(9)], "Age (Ma)": 28.2, "Age_Er": 0.1, "Ar39": 1.0})
    with pytest.raises(ValueError, match="required"):
        argon.steps(df)


def test_a_rock_analysis_has_no_steps():
    with pytest.raises(ValueError, match="required"):
        argon.steps(pd.DataFrame({"Sample": ["a", "b"], "SiO2": [50.0, 51], "Age": [10.0, 11]}))


def test_the_spectrum_has_a_panel_per_run_and_says_its_plateau(butte):
    fig = argon_spectrum(butte)
    assert len(fig.axes) == 8
    said = " ".join(t.get_text() for t in fig.axes[2].texts)
    assert "Ma" in said and "%" in said
    dots = [c for c in fig.axes[0].collections if type(c).__name__ == "PathCollection"][0]
    assert len(dots.get_offsets()) == len(butte)
    plt.close("all")


def test_only_the_asked_runs_are_drawn(butte):
    assert len(argon_spectrum(butte, only=["849-02"]).axes) == 1
    with pytest.raises(ValueError, match="required"):
        argon_spectrum(butte, only=["nothing"])
    plt.close("all")


def test_the_inverse_isochron_goes_from_the_age_to_the_air(ridge):
    fig = argon_isochron(ridge, only=["2745-01"], least=3)
    ax = fig.axes[0]
    said = " ".join(text.get_text() for text in ax.texts)
    assert "Ma" in said and "$^{40}$Ar/$^{36}$Ar" in said and "Air, 298.56" in said
    assert ax.get_xlim()[0] == 0 and ax.get_ylim()[0] == 0
    plt.close("all")


def test_a_first_step_with_excess_argon_does_not_crush_the_others(butte):
    low, high = argon_spectrum(butte, only=["607-03"]).axes[0].get_ylim()
    assert low > 60 and high < 100
    plt.close("all")


@pytest.mark.parametrize("free", [1, 2, 3, 4, 9, 30])
def test_the_probability_of_a_misfit(free):
    from scipy.stats import chi2
    for chi in (0, 0.01, 1, free, 3 * free, 200):
        assert argon.by_chance(chi, free) == pytest.approx(chi2.sf(chi, free), rel=1e-9, abs=1e-300)
