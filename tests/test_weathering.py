"""Alteration, sandstones, and the series of the basalts. Every sample here is invented."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.path import Path

from geochem.diagrams import (
    a_cn_k, alteration_box, fe_number, herron, jensen, miyashiro, pettijohn, ti_v,
)
from geochem.diagrams.sediments import HERRON, PETTIJOHN, cia
from geochem.diagrams.series import JENSEN

# formulas of pure minerals, as an analysis would give them (wt%)
MINERALS = pd.DataFrame({
    "Sample": ["albite", "anorthite", "K-feldspar", "muscovite", "kaolinite"],
    "SiO2": [68.74, 43.19, 64.76, 45.25, 46.55], "Al2O3": [19.44, 36.65, 18.32, 38.40, 39.50],
    "FeO": [0.] * 5, "MgO": [0.] * 5, "CaO": [0, 20.16, 0, 0, 0], "Na2O": [11.82, 0, 0, 0, 0], "K2O": [0, 0, 16.92, 11.82, 0]})
ROCKS = pd.DataFrame({
    "Sample": list("abcd"), "Kind": ["x", "x", "y", "y"], "SiO2": [50., 55, 70, 90], "TiO2": [1.5, 1, 0.5, 0.2], "Al2O3": [15., 16, 13, 4],
    "FeO": [10., 7, 4, 1], "MgO": [7., 4, 1, 0.3], "CaO": [11., 7, 2, 0.5], "Na2O": [2.5, 3, 3, 0.6], "K2O": [0.4, 1.5, 4, 1.2],
    "P2O5": [0.1, 0.2, 0.1, 0.05], "V": [300., 200, 50, 20]})
EVERY = (a_cn_k, alteration_box, fe_number, herron, jensen, miyashiro, pettijohn, ti_v)


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def dots(fig):
    return np.vstack([np.ma.filled(c.get_offsets(), np.nan) for c in fig.axes[0].collections if c.get_gid() != "reference"])


def test_index_of_alteration_of_the_minerals():
    assert list(cia(MINERALS)) == pytest.approx([50, 50, 50, 75, 100], abs=0.2)


def test_calcium_of_apatite_and_carbonates_is_left_out():
    rock = pd.DataFrame({"Al2O3": [10.196], "CaO": [5.608], "Na2O": [0.6198], "K2O": [0.942]})
    assert cia(rock)[0] == pytest.approx(100 * 0.1 / 0.22, rel=1e-3)
    assert cia(rock.assign(P2O5=1.4194))[0] == pytest.approx(100 * 0.1 / (0.12 + 0.1 - 0.1 / 3), rel=1e-3)
    assert cia(rock, carbonates=True)[0] == pytest.approx(100 * 0.1 / 0.13, rel=1e-3)      # CaO no more than Na2O


def test_a_cn_k_shows_the_index_as_its_height():
    height = dots(a_cn_k(MINERALS))[:, 1] / (np.sqrt(3) / 2)
    assert 100 * height == pytest.approx(list(cia(MINERALS)))
    x = dots(a_cn_k(MINERALS))[:, 0]
    assert x[0] == pytest.approx(0.25, abs=0.01) and x[2] == pytest.approx(0.75, abs=0.01)      # CN left, K right


def test_box_plot_of_the_hydrothermal_alteration():
    x, y = dots(alteration_box(ROCKS))[0]
    assert x == pytest.approx(100 * 7.4 / (7.4 + 13.5)) and y == pytest.approx(100 * 17 / (17 + 2.9))


@pytest.mark.parametrize("fields, draw, sample, name", [
    (HERRON, herron, {"SiO2": 95, "Al2O3": 1.5, "FeO": 0.5, "K2O": 0.4}, "Quartz arenite"),
    (HERRON, herron, {"SiO2": 62, "Al2O3": 17, "FeO": 6, "K2O": 3.5}, "Shale"),
    (HERRON, herron, {"SiO2": 75, "Al2O3": 12, "FeO": 1, "K2O": 5}, "Arkose"),
    (PETTIJOHN, pettijohn, {"SiO2": 66, "Al2O3": 14, "Na2O": 3.5, "K2O": 1.8}, "Greywacke"),
    (PETTIJOHN, pettijohn, {"SiO2": 96, "Al2O3": 1.1, "Na2O": 0.1, "K2O": 0.2}, "Quartz arenite"),
    (PETTIJOHN, pettijohn, {"SiO2": 76, "Al2O3": 11, "Na2O": 1.5, "K2O": 4}, "Arkose"),
])
def test_sandstones_fall_in_their_field(fields, draw, sample, name):
    [point] = dots(draw(pd.DataFrame([sample])))
    assert [field for field, corners in fields.items() if Path(corners).contains_point(point)] == [name]


def test_jensen_fields_cover_the_triangle_and_name_the_komatiites():
    assert all(sum(corner) == pytest.approx(100, abs=2.1) for corners in JENSEN.values() for corner in corners)
    komatiite = pd.DataFrame([{"SiO2": 45, "TiO2": 0.3, "Al2O3": 6, "FeO": 11, "MgO": 28}])
    [(x, y)] = dots(jensen(komatiite))
    share = y / (np.sqrt(3) / 2)
    assert x - share / 2 > 0.6                     # magnesium, at the right corner


def test_limits_of_the_series():
    line = next(l for l in miyashiro(ROCKS).axes[0].lines if l.get_gid() == "reference")
    x, y = np.array(line.get_data())
    assert x == pytest.approx(6.4 * y + 42.8, abs=0.35)
    x, y = np.array(next(l for l in fe_number(ROCKS).axes[0].lines if l.get_gid() == "reference").get_data())
    assert y == pytest.approx(0.46 + 0.005 * x)
    assert dots(fe_number(ROCKS))[0] == pytest.approx((50, 10 / 17))


def test_titanium_against_vanadium():
    fig = ti_v(ROCKS)
    assert dots(fig)[0] == pytest.approx((1.5 * 1e4 * 47.867 / 79.865 / 1000, 300), rel=1e-3)
    assert {"10", "20", "50", "100"} <= {t.get_text() for t in fig.axes[0].texts}
    with pytest.raises(ValueError, match="basalts"):
        ti_v(ROCKS[ROCKS["SiO2"] > 60])


@pytest.mark.parametrize("draw", EVERY)
def test_groups_keep_every_row(draw):
    grouped, alone = draw(ROCKS, "Kind"), draw(ROCKS)
    assert len(dots(grouped)) == len(dots(alone)) == len(ROCKS)
    assert [t.get_text() for t in grouped.axes[0].get_legend().get_texts()] == ["x", "y"]


@pytest.mark.parametrize("draw", EVERY)
def test_what_is_missing_is_told(draw):
    with pytest.raises(ValueError):
        draw(ROCKS[["Sample", "SiO2"]])
    with pytest.raises(ValueError):
        draw(ROCKS.assign(**{c: np.nan for c in ROCKS.columns if c not in ("Sample", "Kind")}))
