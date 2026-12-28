"""Weighted mean of ages. The ages are invented."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.customize import PlotConfig, customize
from geochem.diagrams import weighted_mean_age
from geochem.recognizer import recognize
from geochem.spectrum import weighted_mean


@pytest.fixture(autouse=True)
def close():
    yield
    plt.close("all")


def test_two_ages_by_hand():
    # weights 1 and 1/4: (100 + 104 / 4) / 1.25 = 100.8, error 1 / sqrt(1.25), chi-squared 0.64 + 2.56
    found = weighted_mean([100, 104], [1, 2])
    assert found.age == pytest.approx(100.8) and found.mswd == pytest.approx(3.2)
    assert not found.scattered and found.error == pytest.approx(1.96 / 1.25 ** 0.5, rel=1e-3) and found.n == 2 and found.kept.all()


def test_excess_scatter_widens_the_error():
    ages = np.array([90, 95, 100, 105, 110.0])
    found = weighted_mean(ages, np.ones(5))
    # MSWD = (100 + 25 + 0 + 25 + 100) / 4; Student at 97.5 % with 4 degrees of freedom: 2.776
    assert found.mswd == pytest.approx(62.5) and found.scattered
    assert found.error == pytest.approx(2.776 * 62.5 ** 0.5 / 5 ** 0.5, rel=1e-3) and found.kept.all()


def test_the_old_cores_are_left_out_or_not():
    rng = np.random.default_rng(4)
    ages = np.r_[rng.normal(250, 2, 20), 300, 1500, 420]
    errors = np.r_[np.full(20, 2.0), 3, 15, 4]
    found = weighted_mean(ages, errors)
    assert not found.kept[20:].any() and found.kept[:20].sum() >= 19 and abs(found.age - 250) < 1.5 and found.mswd < 2
    every = weighted_mean(ages, errors, reject=False)
    assert every.n == 23 and every.age > 253 and every.scattered          # the three pull it by 4.2 Ma


def test_nothing_to_leave_out():
    assert weighted_mean([100, 101, 99.5], [1, 1, 1]).kept.all()
    # two populations: neither is an outlier of the other
    assert weighted_mean([100, 101, 99, 200, 201, 199], [1] * 6).kept.all()


def test_ages_without_an_error_do_not_count():
    found = weighted_mean([100, 101, np.nan, 300], [1, 1, 1, np.nan])
    assert found.n == 2 and list(found.kept) == [True, True, False, False]
    assert weighted_mean([100, np.nan], [1, 1]) is None and weighted_mean([], []) is None


def grains(**more):
    rng = np.random.default_rng(1)
    ages = np.r_[rng.normal(250, 2, 12), 330, rng.normal(90, 1, 9)]
    return pd.DataFrame({"Sample": ["A"] * 13 + ["B"] * 9, "206Pb/238U age": ages, "206Pb/238U age 2σ": 2 * np.r_[np.full(13, 2.0), np.full(9, 1.0)], **more})


def test_error_column_name():
    from geochem.recognizer import ERROR
    assert "206Pb/238U age" + ERROR in grains()


def test_a_panel_for_each_group():
    fig = weighted_mean_age(grains(), group_col="Sample")
    assert len(fig.axes) == 2
    texts = [" ".join(t.get_text() for t in ax.texts) for ax in fig.axes]
    assert "A" in texts[0] and "n = 12 of 13" in texts[0] and "MSWD" in texts[0] and "n = 9" in texts[1] and " of " not in texts[1]
    assert [len(c.get_offsets()) for c in fig.axes[0].collections if (c.get_gid() or "").startswith("group:") and c.get_label() == "_samples"] == [13]
    low, high = fig.axes[0].get_ylim()
    assert low > 200 and high < 345


def test_all_together_and_not_rejecting():
    fig = weighted_mean_age(grains(), reject=False)
    assert len(fig.axes) == 1 and "excess scatter" in " ".join(t.get_text() for t in fig.axes[0].texts)


def test_order_of_the_points():
    def heights(order):
        ax = weighted_mean_age(grains(), order=order).axes[0]
        dots = next(c for c in ax.collections if c.get_gid() is None and hasattr(c, "get_offsets") and len(c.get_offsets()) == 22)
        return dots.get_offsets()
    by_age = heights("age")
    assert (np.diff(by_age[np.argsort(by_age[:, 0]), 1]) >= 0).all()
    assert list(heights("table")[:, 0]) == list(range(1, 23))


def test_bars_follow_the_color_of_their_group():
    fig = weighted_mean_age(grains(), group_col="Sample")
    customize(fig, PlotConfig(marker_size=30, group_styles={"B": {"color": "#ff0000"}}))
    assert [c.get_sizes()[0] for ax in fig.axes for c in ax.collections if c.get_label() == "_samples"] == [30, 30]
    bars = next(c for c in fig.axes[1].collections if hasattr(c, "_bars_of"))
    assert np.allclose(bars.get_color()[0][:3], (1, 0, 0))


@pytest.mark.parametrize("df", [pd.DataFrame({"SiO2": [50.0]}), pd.DataFrame({"206Pb/238U age": [100.0, 101]}), grains().iloc[:1]])
def test_refusals(df):
    with pytest.raises(ValueError):
        weighted_mean_age(df)


@pytest.mark.parametrize("header", ["Molybdenite_ReOs_Date", "Re-Os age (Ma)", "ReOs model age (Ma)", "40Ar/39Ar age (Ma)", "Ar-Ar age", "K-Ar age (Ma)",
                                    "U-Pb age (Ma)", "(U-Th)/He age (Ma)", "AFT age (Ma)"])
def test_dates_of_other_methods(header):
    assert recognize(header) == "Best age"


@pytest.mark.parametrize("header", ["Sm-Nd model age (Ma)", "U-Pb age error", "Re-Os age 2s", "Collection date", "Date", "K-Ar", "Date of U-Pb analysis"])
def test_not_a_date(header):
    assert recognize(header) != "Best age"


def test_rhenium_osmium_table(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("Sample,Molybdenite_ReOs_Date,Molybdenite_ReOs_Date_Unc\n" + "".join(f"BC_{i},{38 + i / 10},{0.5}\n" for i in range(6)), encoding="utf-8")
    text = [t.get_text() for t in weighted_mean_age(geochem.load(path).canonical_df()).axes[0].texts]
    assert any("38.2" in t or "38.3" in t for t in text)
