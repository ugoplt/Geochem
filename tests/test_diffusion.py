"""Diffusion of iron and magnesium in olivine. The profiles and their durations are those of the USGS Techniques and Methods 5-D5, table 1."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.special import erfc

import geochem
from geochem import diffusion
from geochem.diagrams import olivine_diffusion

KILAUEA = Path(__file__).parent.parent / "examples/published/kilauea_olivines.csv"
DAY = 86400


@pytest.fixture(scope="module")
def crystals():
    return geochem.load(KILAUEA).canonical_df()


@lru_cache
def _exact(days, celsius, edge, core, rim, length, angle):
    """Fick's second law step by step, the plain way, on an even grid."""
    x = np.linspace(0, 3 * length, 451)
    fo = np.where(x <= edge, rim, core).astype(float) if edge else np.where(x == 0, rim, core).astype(float)
    space, left = x[1], days * DAY
    step = 0.4 * space ** 2 / (1e12 * diffusion.coefficient(celsius, 1 - min(core, rim) / 100, 0, 100, angle))
    while left > 0:
        dt = min(step, left)
        d = 1e12 * diffusion.coefficient(celsius, 1 - (fo[1:] + fo[:-1]) / 200, 0, 100, angle)
        fo[1:-1] += dt * np.diff(d * np.diff(fo) / space) / space
        left -= dt
    return x, fo


def made(days, celsius=1200, edge=0.0, core=80.0, rim=86.0, noise=0.05, length=300, n=60, angle=0):
    """The analyses of a profile that lasted so many days."""
    x = np.linspace(0, length, n)
    return x, np.interp(x, *_exact(days, celsius, edge, core, rim, length, angle)) + np.random.default_rng(4).normal(0, noise, n)


def test_diffusion_coefficient():
    """Equation 27 of Dohmen & Chakraborty (2007) by hand: 1200 °C, Fo 90, fO2 = 1e-7 Pa, 1 bar."""
    delta = -7 - float(diffusion.log_fmq(1200))
    by_hand = -9.21 - 201000 / (np.log(10) * 8.314462 * 1473.15)
    assert np.log10(diffusion.coefficient(1200, 0.1, delta, 0.1)) == pytest.approx(by_hand, abs=1e-4)
    along = diffusion.coefficient(1200, 0.1)
    assert along / diffusion.coefficient(1200, 0.1, angle=90) == pytest.approx(6)
    assert diffusion.coefficient(1200, 0.2) / along == pytest.approx(10 ** 0.3)
    assert diffusion.coefficient(1200, 0.1, delta_fmq=1) / along == pytest.approx(10 ** (1 / 6))
    assert diffusion.log_fmq(1200) - 5 == pytest.approx(-8.30, abs=0.01)                   # Frost (1991), log bar


def test_a_reduced_magma_is_out_of_the_equation():
    with pytest.raises(ValueError, match="required"):
        diffusion.coefficient(800, 0.1, delta_fmq=-5)


@pytest.mark.parametrize("edge", [0, 0.1])
def test_the_model_is_the_exact_solution_when_d_is_constant(edge):
    x, t, u = diffusion.march(edge, 0.0)
    for i in np.flatnonzero((t > 1e-4) & (t < 0.02)):
        long = 2 * np.sqrt(t[i])
        exact = 1 - (erfc((edge - x) / long) - erfc((edge + x) / long)) / 2
        assert np.abs(u[i] - exact).max() < 0.012


def test_d_that_grows_toward_the_rim_brings_the_front_farther():
    x, t, even = diffusion.march(0, 0.0)
    _, _, faster = diffusion.march(0, 1.0)
    assert (faster[120][5:100] > even[120][5:100]).all()


@pytest.mark.parametrize("name, celsius, angle, edge, published", [("Ol 8", 1360, 0, 76, 7), ("Ol 32", 1240, 90, 45, 276), ("Ol 13", 1300, 90, 0, 168)])
def test_published_durations(crystals, name, celsius, angle, edge, published):
    """With the start that the authors read in the calcium. They give ± 30 %."""
    rows = diffusion.profiles(crystals)[name]
    of = crystals.iloc[rows]
    found = diffusion.fit(of["Distance"], diffusion.forsterite(crystals).iloc[rows], celsius, 0.4, 85, angle, "step" if edge else "edge", edge=edge or None)
    assert found.seconds / DAY == pytest.approx(published, rel=0.2)
    assert found.misfit < 0.15 and 0.1 < found.error < 0.4


def test_a_known_duration_is_found():
    for days, edge in ((30, 0), (30, 60), (400, 0)):
        x, fo = made(days, edge=edge)
        found = diffusion.fit(x, fo, 1200, shape="step" if edge else "edge")
        assert found.seconds / DAY == pytest.approx(days, rel=0.12), (days, edge)
        assert found.core == pytest.approx(80, abs=0.15)
        if edge:
            assert found.edge == pytest.approx(edge, abs=8)


def test_the_start_is_chosen_or_both_are_told():
    x, fo = made(5, edge=80)
    inside = diffusion.fit(x, fo, 1200)
    assert inside.edge == pytest.approx(80, abs=6) and inside.other is None
    x, fo = made(60)
    either = diffusion.fit(x, fo, 1200)
    assert either.edge == 0 and (either.other is None or either.other < either.seconds)


def test_the_error_adds_the_profile_the_temperature_and_the_oxygen():
    x, fo = made(60)
    one = diffusion.fit(x, fo, 1200, shape="edge", sigma_celsius=10, sigma_fmq=0.3)
    assert set(one.parts) == {"profile", "temperature", "fugacity"}
    assert one.parts["fugacity"] == pytest.approx(0.3 * np.log(10) / 6)
    assert 0.12 < one.parts["temperature"] < 0.17                              # 20 % of D for 15 °C
    assert one.error == pytest.approx(np.sqrt(sum(p ** 2 for p in one.parts.values())))
    low, high = one.ends
    assert low < one.seconds < high and high / one.seconds == pytest.approx(one.seconds / low)
    noisy = diffusion.fit(*made(60, noise=0.3), 1200, shape="edge")
    assert noisy.parts["profile"] > 3 * one.parts["profile"]


def test_the_error_of_the_profile_is_that_of_repeated_profiles():
    x, exact = made(60, noise=0)
    times = [diffusion.fit(x, exact + np.random.default_rng(i).normal(0, 0.2, len(x)), 1200, shape="edge") for i in range(60)]
    assert np.std([np.log(f.seconds) for f in times]) == pytest.approx(np.median([f.parts["profile"] for f in times]), rel=0.35)


def test_either_way_around_and_from_rim_to_rim():
    x, fo = made(30, noise=0.02)
    straight = diffusion.fit(x, fo, 1200, shape="edge")
    turned = diffusion.fit(1000 - x, fo, 1200, shape="edge")
    assert turned.seconds == pytest.approx(straight.seconds, rel=0.01) and not turned.both
    whole = diffusion.fit(np.concatenate([x, 610 - x[::-1]]), np.concatenate([fo, fo[::-1]]), 1200, shape="edge")
    assert whole.both and whole.seconds == pytest.approx(straight.seconds, rel=0.05) and whole.x.max() <= 306
    forced = diffusion.fit(x, fo, 1200, shape="edge", end="first")
    assert forced.seconds == pytest.approx(straight.seconds)


def test_what_cannot_give_a_time():
    x = np.linspace(0, 200, 30)
    with pytest.raises(ValueError, match="zoning"):
        diffusion.fit(x, 85 + np.random.default_rng(0).normal(0, 0.1, 30), 1200)
    with pytest.raises(ValueError, match="6 analyses"):
        diffusion.fit(x[:4], [80, 81, 82, 83], 1200)


def test_a_profile_that_stops_before_the_core_is_told():
    x, fo = made(300, length=80)
    assert diffusion.fit(x, fo, 1200, shape="edge").short
    x, fo = made(5, length=300)
    assert not diffusion.fit(x, fo, 1200, shape="edge").short


def test_which_rows_are_a_crystal(crystals):
    assert {name: len(rows) for name, rows in diffusion.profiles(crystals).items()} == {"Ol 8": 54, "Ol 32": 62, "Ol 13": 40}
    alone = diffusion.profiles(crystals.drop(columns="Sample"))
    assert [len(rows) for rows in alone.values()] == [54, 62, 40]
    each = crystals.assign(Sample=[f"{name}-{i}" for name in ("A1", "B1", "C1") for i in range(1, {"A1": 54, "B1": 62, "C1": 40}[name] + 1)])
    assert list(diffusion.profiles(each)) == ["A1", "B1", "C1"]
    assert diffusion.profiles(crystals.drop(columns="Distance")) == {}


def test_fo_of_the_table_or_of_the_oxides(crystals):
    assert diffusion.forsterite(crystals).iloc[0] == pytest.approx(85.8, abs=0.05)                  # that of the authors
    assert diffusion.forsterite(pd.DataFrame({"Fo": [0.85, 0.9]})).tolist() == pytest.approx([85, 90])
    assert diffusion.forsterite(pd.DataFrame({"Fo": [85, 90]})).tolist() == [85, 90]


@pytest.mark.parametrize("seconds, text", [(7 * DAY, "7 days"), (0.5 * DAY, "12 hours"), (800 * DAY, "2.2 years"), (3e10, "950 years"), (1e12, "32,000 years")])
def test_said(seconds, text):
    assert diffusion.said(seconds) == text


def test_an_interval_is_said_once():
    assert diffusion.between(4.2 * DAY, 6.5 * DAY) == "4.2 to 6.5 days"
    assert diffusion.between(400 * DAY, 900 * DAY) == "400 days to 2.5 years"


def test_figure(crystals):
    fig = olivine_diffusion(crystals, celsius=1300, delta_fmq=0.4)
    drawn = [ax for ax in fig.axes if ax.get_title()]
    assert [ax.get_title(loc="center").split("\n")[0] for ax in drawn] == ["Ol 8", "Ol 32", "Ol 13"]
    assert all("days" in ax.get_title() or "years" in ax.get_title() or "hours" in ax.get_title() for ax in drawn)
    one = olivine_diffusion(crystals, celsius=1300, crystals={"Ol 13": {"celsius": 1300, "angle": 90}}, only=["Ol 13"])
    assert len([ax for ax in one.axes if ax.get_title()]) == 1


def test_figure_needs_a_zoned_olivine():
    with pytest.raises(ValueError, match="required"):
        olivine_diffusion(pd.DataFrame({"Fo": [85.0] * 20}))
    with pytest.raises(ValueError, match="required"):
        olivine_diffusion(pd.DataFrame({"Distance": np.arange(20.0), "Fo": [85.0] * 20}))


@pytest.mark.parametrize("header, factor", [("Distance (µm)", 1), ("Distance_um", 1), ("Distance (mm)", 1000), ("x (µm)", 1), ("Distance from rim (µm)", 1), ("Position (um)", 1),
                                            ("Distance", 1), ("Dist. (microns)", 1), ("Rim-core distance (µm)", 1), ("Distance au bord (µm)", 1), ("Traverse distance (µm)", 1)])
def test_distances_are_read(tmp_path, header, factor):
    path = tmp_path / "t.csv"
    path.write_text(f"Sample,{header},Fo (mol%),MgO (wt%),FeO (wt%),SiO2 (wt%)\n" + "".join(f"OL,{i},{85 - i / 10},45.2,13.1,39.5\n" for i in range(12)), encoding="utf-8")
    df = geochem.load(path).canonical_df()
    assert df["Distance"].tolist() == pytest.approx([i * factor for i in range(12)])
    assert df["Fo"].iloc[0] == 85


@pytest.mark.parametrize("header", ["Distance (km)", "Distance (m)", "Position", "x", "Distance to fault"])
def test_other_distances_are_left(header):
    from geochem.aliases import recognize
    assert recognize(header) is None
