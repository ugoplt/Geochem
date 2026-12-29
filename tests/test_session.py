"""The drift of a session, seen on its reference materials, and the values put back on one of them."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.collections import PathCollection

from geochem.diagrams import session_drift
from geochem.reference_materials import MATERIALS
from geochem.session import correction, drift_of, recalibrated, recoveries

ELEMENTS = ["Ti", "Fe", "Zn", "Rb", "Sr", "Zr"]


def run(bias, n=30, every=5, noise=0.0, key="AGV-2", also=None):
    """A session: a reference material every `every` analyses, rocks between. bias(element, rank) multiplies the truth."""
    rng, rows = np.random.default_rng(3), []
    rock = {"Ti": 4000, "Fe": 30000, "Zn": 60, "Rb": 110, "Sr": 300, "Zr": 170}
    for i in range(n):
        name = key if i % every == 0 else also if also and i % every == 1 else f"R{i}"
        truth = MATERIALS[name].values if name in MATERIALS else rock
        rows.append({"Sample": name, **{e: truth.get(e, np.nan) * bias(e, i) * (1 + noise * rng.standard_normal()) for e in ELEMENTS}})
    return pd.DataFrame(rows)


def test_the_recovery_is_the_measured_over_the_recommended():
    df = run(lambda e, i: 1.2 if e == "Zr" else 1)
    found = recoveries(df, "AGV-2")
    assert list(found.index) == [0, 5, 10, 15, 20, 25]
    assert found["Zr"].to_numpy() == pytest.approx(1.2) and found["Sr"].to_numpy() == pytest.approx(1)


def test_a_constant_bias_is_taken_out_of_every_row():
    df = run(lambda e, i: {"Zr": 1.2, "Sr": 0.8}.get(e, 1))
    done = recalibrated(df, "AGV-2")
    assert done.loc[done.Sample.str.startswith("R"), "Zr"].to_numpy() == pytest.approx(170)
    assert done.loc[done.Sample.str.startswith("R"), "Sr"].to_numpy() == pytest.approx(300)
    assert df["Zr"].iloc[1] == pytest.approx(204)                # the table given is left as it is


def test_a_drift_is_followed_along_the_session():
    df = run(lambda e, i: 1 + 0.01 * i if e == "Zn" else 1)
    flat, followed = recalibrated(df, "AGV-2"), recalibrated(df, "AGV-2", drift=True)
    rocks = df.Sample.str.startswith("R")
    assert followed.loc[rocks, "Zn"].to_numpy() == pytest.approx(60, rel=1e-6)
    assert flat.loc[rocks, "Zn"].iloc[-1] > 63


def test_what_the_material_does_not_say_is_left_alone():
    df = run(lambda e, i: 1.1).assign(Au=0.5, **{"87Sr/86Sr": 0.704})
    done = correction(df, "AGV-2")
    assert "Au" not in done.factors and "87Sr/86Sr" not in done.factors
    assert recalibrated(df, "AGV-2")["Au"].eq(0.5).all()


def test_an_element_that_scatters_is_not_corrected():
    """A factor drawn from noise would spread it over every sample."""
    df = run(lambda e, i: 1)
    where = df.index[df.Sample == "AGV-2"]
    df.loc[where, "Rb"] = 68.6 * np.array([0.2, 1.9, 0.6, 2.4, 0.3, 1.5])
    done = correction(df, "AGV-2")
    assert done.left == {"Rb": "scattered"} and "Rb" not in done.factors


def test_values_at_zero_or_missing_do_not_count():
    df = run(lambda e, i: 1.25)
    where = df.index[df.Sample == "AGV-2"]
    df.loc[where[0], "Zr"], df.loc[where[1], "Zr"] = 0, np.nan
    assert correction(df, "AGV-2").factors["Zr"].to_numpy() == pytest.approx(0.8)
    df.loc[where, "Zr"] = 0
    assert "Zr" not in correction(df, "AGV-2").factors


def test_one_analysis_is_enough_for_a_constant_but_not_for_a_drift():
    df = run(lambda e, i: 1.1, n=4)
    assert correction(df, "AGV-2").factors["Sr"].to_numpy() == pytest.approx(1 / 1.1)
    with pytest.raises(ValueError, match="required"):
        correction(df, "AGV-2", drift=True)


def test_a_material_out_of_the_table_is_refused():
    with pytest.raises(ValueError, match="required"):
        correction(run(lambda e, i: 1), "GSP-2")


def test_an_oxide_follows_its_element():
    """The oxides calculated from the elements of a portable XRF, and the iron under each of its names."""
    df = run(lambda e, i: 1.25)
    df = df.assign(TiO2=df["Ti"] / 5993.4, FeOT=df["Fe"] / 7773.1, Fe2O3T=df["Fe"] / 6994.3)
    done = recalibrated(df, "AGV-2")
    for oxide in ("TiO2", "FeOT", "Fe2O3T"):
        assert (df[oxide] / done[oxide]).to_numpy() == pytest.approx(1.25, rel=2e-3)


def test_a_drift_is_told_from_noise():
    rank = np.arange(0, 60, 6)
    noise = np.random.default_rng(1).normal(0, 0.01, 10)
    assert drift_of(rank, 1 + 0.002 * rank + noise) == pytest.approx(0.108, abs=0.03)
    assert drift_of(rank, 1 + noise) is None
    assert drift_of(rank[:3], [1, 1.1, 1.2]) is None                 # three points always make a line
    assert drift_of(rank, np.ones(10)) is None


def dots(ax):
    return [c for c in ax.collections if isinstance(c, PathCollection)]


def test_the_figure_has_a_panel_per_element_and_a_color_per_material():
    df = run(lambda e, i: 1 + 0.01 * i if e == "Zn" else 1, noise=0.005, also="BCR-2")
    fig = session_drift(df)
    assert [ax.get_title(loc="left") for ax in fig.axes] == ELEMENTS
    zinc = fig.axes[2]
    assert len(dots(zinc)) == 2 and all(len(d.get_offsets()) == len(df) for d in dots(zinc))      # a point is traced back to its row
    assert any("+2" in t.get_text() for t in zinc.texts) and not fig.axes[4].texts
    assert {t.get_text() for t in fig.legends[0].get_texts()} == {"AGV-2", "BCR-2"}
    plt.close(fig)


def test_the_elements_can_be_chosen():
    df = run(lambda e, i: 1)
    fig = session_drift(df, elements=["Zr", "Ti"])
    assert [ax.get_title(loc="left") for ax in fig.axes] == ["Ti", "Zr"]
    plt.close(fig)


def test_a_session_needs_a_material_analyzed_again():
    with pytest.raises(ValueError, match="required"):
        session_drift(run(lambda e, i: 1, n=5))
    with pytest.raises(ValueError, match="required"):
        session_drift(pd.DataFrame({"Sample": ["A", "B"], "Zr": [1, 2]}))
