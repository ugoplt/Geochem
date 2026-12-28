"""Hafnium of zircons: εHf at the age of the grain, the lines of the mantle and of the crust."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.aliases import recognize
from geochem.diagrams import hf_age
from geochem.hafnium import crust, crustal_age, epsilon_hf, hafnium, mantle, mantle_age
from geochem.recognizer import ERROR

HF, LU = "176Hf/177Hf", "176Lu/177Hf"


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def words(fig):
    return "\n".join(t.get_text() for ax in fig.axes for t in ax.texts) + "\n".join(ax.get_title() + ax.get_xlabel() + ax.get_ylabel() for ax in fig.axes)


@pytest.mark.parametrize("header, name", [
    ("176Hf/177Hf", HF), ("176Hf_177Hf_ratio", HF), ("176Hf_177Hf", HF), ("176Hf/177Hf(t)", HF), ("176Hf_177Hf_T", HF), ("176Lu/177Hf", LU),
    ("176Lu_177Hf_ratio", LU), ("eHf", "eHf"), ("εHf(t)", "eHf"), ("epsilon Hf (t)", "eHf"), ("eHf_T", "eHf"), ("epsilon Hf", "eHf"), ("εHf(0)", "eHf"),
    ("176Hf_177Hf_2sigma", None), ("eHf_2sigma", None), ("178Hf_177Hf_ratio", None), ("T_DM_Hf", None), ("176Yb/177Hf", None)])
def test_headers(header, name):
    assert recognize(header) == name


def test_the_chondrites_are_zero_at_any_age():
    assert epsilon_hf(0.282785, 0) == 0
    for age in (100, 1000, 4000):
        ratio = 0.282785 - 0.0336 * np.expm1(1.867e-11 * age * 1e6)
        assert epsilon_hf(ratio, age) == pytest.approx(0, abs=1e-9)


def test_by_hand():
    """1000 Ma: exp(0.01867) - 1 = 0.0188454."""
    df = pd.DataFrame({HF: [0.28230], LU: [0.0010], "Best age": [1000.0], HF + ERROR: [0.00005]})
    start, chur = 0.28230 - 0.001 * 0.0188454, 0.282785 - 0.0336 * 0.0188454
    found = hafnium(df)
    assert found["value"][0] == pytest.approx((start / chur - 1) * 1e4, abs=1e-3) and found["age"][0] == 1000
    assert found["error"][0] == pytest.approx(0.5 * 0.00005 / chur * 1e4, rel=1e-6)                  # 1σ


def test_model_ages_meet_the_mantle():
    """At its model age, the source of the grain has the ratio of the depleted mantle."""
    ages = np.array([500., 2000.])
    values = mantle(ages) - np.array([8., 5.])
    extracted = crustal_age(values, ages)
    assert (extracted > ages).all()
    assert crust(ages, extracted) == pytest.approx(values, abs=1e-6) and crust(extracted, extracted) == pytest.approx(mantle(extracted), abs=1e-6)
    assert mantle_age(0.28325 - 0.0384 * np.expm1(1.867e-11 * 1.5e9) + 0.001 * np.expm1(1.867e-11 * 1.5e9), 0.001) == pytest.approx(1500)
    assert np.isnan(crustal_age(mantle(100.) + 3, 100.))                                              # above the mantle


def test_the_age_the_author_kept_goes_first():
    df = pd.DataFrame({HF: [0.2825] * 3, LU: [0.001] * 3, "Best age": [500., np.nan, np.nan], "206Pb/238U age": [480., 470., np.nan], "Age": [1., 1., 460.]})
    assert hafnium(df)["age"].tolist() == [500, 470, 460]


def test_what_is_already_initial_is_not_corrected_again():
    df = pd.DataFrame({HF: [0.28230], "Age": [1000.0]})
    assert hafnium(df, initial={HF})["value"][0] == pytest.approx(epsilon_hf(0.28230, 1000))
    given = pd.DataFrame({"eHf": [4.2], "Age": [1000.0]})
    assert hafnium(given, initial={"eHf"})["value"].tolist() == [4.2]
    with pytest.raises(ValueError, match="176Lu/177Hf"):
        hafnium(df)
    with pytest.raises(ValueError, match="176Lu/177Hf"):
        hafnium(given)                                          # εHf of today
    with pytest.raises(ValueError, match="age"):
        hafnium(pd.DataFrame({HF: [0.2823], LU: [0.001]}))


def test_a_zero_is_no_ratio():
    df = pd.DataFrame({HF: [0.0, 0.0], HF + " measured": [0.2823, np.nan], LU: [0.001, 0.001], "Age": [1000., 1000.]})
    found = hafnium(df, initial={HF})
    assert found["value"][0] == pytest.approx(4.57, abs=0.05) and np.isnan(found["value"][1])


def survey(tmp_path, more=""):
    """The headers of the survey: today's ratio, then the initial one."""
    path = tmp_path / "hf.csv"
    path.write_text("Sample,Preferred_Age,Preferred_Age_2sigma,176Hf_177Hf_ratio,176Hf_177Hf_2sigma,176Lu_177Hf_ratio,176Lu_177Hf_ratio_2sigma,eHf,eHf_2sigma,176Hf_177Hf_T,eHf_T\n"
                    "a,1000,20,0.28230,0.00005,0.0010,0.00002,-17.15,1.8,0.282281,4.57\n"
                    "b,1200,22,0.28220,0.00005,0.0020,0.00002,-20.7,1.8,0.282155,4.6\n")
    return geochem.load(path)


def test_a_table_with_both(tmp_path):
    data = survey(tmp_path)
    df = data.canonical_df()
    assert {HF, "eHf"} <= data.initial
    found = hafnium(df, data.initial)
    assert found["value"][0] == pytest.approx(4.57, abs=0.05) and found["error"][0] == pytest.approx(0.886, abs=0.01) and found["age_error"].tolist() == [10, 11]


def test_the_figure(tmp_path):
    data = survey(tmp_path)
    fig = hf_age(data.canonical_df(), group_col="Sample", initial=data.initial)
    ax = fig.axes[0]
    assert ax.get_ylabel() == "εHf(t)" and "Ma" in ax.get_xlabel() and "CHUR" in words(fig) and "Depleted mantle" in words(fig)
    points = np.concatenate([c.get_offsets() for c in ax.collections if len(c.get_offsets())])
    assert list(points[0]) == pytest.approx([1000, 4.57], abs=0.05)
    low, high = ax.get_ylim()
    assert low < 0 < high and high > mantle(1000.)
    assert ax.get_xlim()[0] < 1000 and ax.get_xlim()[1] > 1200


def test_the_lines_of_the_crust(tmp_path):
    data = survey(tmp_path)
    df = data.canonical_df()
    assert "Ga" in words(hf_age(df, initial=data.initial)) and "Ga" not in words(hf_age(df, initial=data.initial, crust_lines=False))


def test_bars(tmp_path):
    """The error stands beside today's ratio: it is that of the initial one too, and the age moves the chondrites."""
    data = survey(tmp_path)
    df, errors = data.canonical_df(), data.errors()
    assert errors[HF].tolist() == pytest.approx([.000025] * 2) and errors["Best age"].tolist() == [10, 11]
    draw = lambda table: hf_age(table, initial=data.initial)
    fig = draw(df)
    assert geochem.error_bars(fig, draw, df, errors, times=2)
    bars = [s for c in fig.axes[0].collections if hasattr(c, "get_segments") for s in c.get_segments()]
    assert any(np.ptp(s[:, 1]) == pytest.approx(3.66, abs=.01) for s in bars) and any(np.ptp(s[:, 0]) == pytest.approx(40, abs=1) for s in bars)


def test_nothing_to_draw():
    with pytest.raises(ValueError):
        hf_age(pd.DataFrame({HF: [np.nan], LU: [0.001], "Age": [100.]}))
    with pytest.raises(ValueError):
        hf_age(pd.DataFrame({"SiO2": [50.]}))


def test_values_beside_the_table(tmp_path):
    from geochem.calculated import calculated
    data = survey(tmp_path)
    found = calculated(data.canonical_df(), initial=data.initial)
    assert found["εHf(t)"][0] == pytest.approx(4.57, abs=0.05) and 1000 < found["Hf TDM (Ma)"][0] < found["Hf TDM2 (Ma)"][0] < 2500
