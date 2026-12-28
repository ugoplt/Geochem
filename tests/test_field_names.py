"""The names of the fields of a diagram make room for the points."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.customize import customize
from geochem.diagrams import granite_rb_ynb, k2o_sio2, tas
from geochem.diagrams.major import TAS_FIELDS, TAS_LABELS


def rocks(silica, alkalis):
    return pd.DataFrame({"SiO2": silica, "Na2O": alkalis, "K2O": np.zeros(len(silica))})


def covered(fig, name):
    """The points under a name, as they are on the page."""
    ax = fig.axes[0]
    text = next(t for t in ax.texts if t.get_text() == name)
    box = text.get_window_extent(fig.canvas.get_renderer())
    where = np.vstack([ax.transData.transform(c.get_offsets()) for c in ax.collections if c.get_gid() != "reference"])
    return int(np.all((where > box.min) & (where < box.max), axis=1).sum()), ax.transData.inverted().transform(box.get_points().mean(axis=0))


def inside(point, corners):
    return plt.matplotlib.path.Path(corners).contains_point(point)


def test_a_name_leaves_the_points_and_stays_in_its_field():
    x, y, name = TAS_LABELS["Basalt"]
    df = rocks(x + np.array([-.6, 0, .6]), np.array([y, y, y]))
    assert covered(tas(df), name)[0] == 3
    under, center = covered(customize(tas(df)), name)
    assert under == 0 and inside(center, TAS_FIELDS["Basalt"])


def test_a_name_that_hides_nothing_does_not_move():
    df = rocks([75.], [3.])
    before, after = (covered(f, "Dacite")[1] for f in (tas(df), customize(tas(df), figsize=(9, 7))))
    assert np.allclose(before, after, atol=.05)


def test_a_crowded_field_keeps_its_name():
    """Points everywhere in the field: the name takes the least crowded place, never another field."""
    grid = np.array([(a, b) for a in np.linspace(45.2, 51.8, 30) for b in np.linspace(.1, 4.9, 30)])
    _, center = covered(customize(tas(rocks(*grid.T))), TAS_LABELS["Basalt"][2])
    assert inside(center, TAS_FIELDS["Basalt"])


def test_a_name_with_no_free_place_is_written_over_the_points():
    grid = np.array([(a, b) for a in np.linspace(45.2, 51.8, 30) for b in np.linspace(.1, 4.9, 30)])
    fig = customize(tas(rocks(*grid.T)))
    look = {t.get_text(): (t.get_zorder(), bool(t.get_path_effects())) for t in fig.axes[0].texts}
    points = max(c.get_zorder() for c in fig.axes[0].collections)
    assert look["Basalt"][0] > points and look["Basalt"][1] and not look["Dacite"][1]


def test_a_band_is_a_border():
    """The series of K2O against SiO2 are parted by bands, and a name crosses none."""
    df = pd.DataFrame({"SiO2": [71., 72, 73, 72], "K2O": [2.25, 2.25, 2.25, 6]})
    under, (x, y) = covered(customize(k2o_sio2(df)), "Medium-K\n(calc-alkaline)")
    assert not under and 1.6 < y < 3.2


def test_a_name_does_not_go_round_the_end_of_a_border():
    """The bands stop at 70 or 75 % SiO2; the series go on."""
    a, b = np.meshgrid(np.linspace(46, 75, 60), np.linspace(1.2, 4.9, 25))
    fig = customize(k2o_sio2(pd.DataFrame({"SiO2": a.ravel(), "K2O": b.ravel()})))
    height = {t.get_text().split("\n")[0]: covered(fig, t.get_text())[1][1] for t in fig.axes[0].texts if t.get_style() == "italic"}
    assert height["Low-K (tholeiitic)"] < 1.6 < height["Medium-K"] < 3.4 < height["High-K"] < 5.6


def test_lines_are_borders_too():
    """Fields between lines, on logarithmic axes."""
    fig = granite_rb_ynb(pd.DataFrame({"Rb": [50., 300], "Y": [200., 20], "Nb": [300., 10]}))
    names = [t for t in fig.axes[0].texts if t.get_style() == "italic"]
    x, y = names[0].get_position()
    df = pd.DataFrame({"Rb": [y] * 3, "Y": [x / 2, x / 2.05, x / 1.95], "Nb": [x / 2, x / 2.05, x / 1.95]})
    name = names[0].get_text()
    assert covered(granite_rb_ynb(df), name)[0] and not covered(customize(granite_rb_ynb(df)), name)[0]
