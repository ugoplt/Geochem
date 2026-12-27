"""Tectonic setting of granites (Pearce, Harris & Tindle 1984). Every sample here is invented."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.diagrams import granite_nb_y, granite_rb_ybta, granite_rb_ynb, granite_ta_yb
from geochem.diagrams.granite import BOUNDARIES

FIGURES = {"rb_ynb": granite_rb_ynb, "nb_y": granite_nb_y, "rb_ybta": granite_rb_ybta, "ta_yb": granite_ta_yb}
GRANITES = pd.DataFrame({"Sample": list("abcd"), "Kind": ["arc", "arc", "plate", "ridge"], "Rb": [60., 90, 250, 5], "Y": [15., 20, 90, 70],
                         "Nb": [6., 8, 60, 10], "Yb": [1.5, 2, 9, 8], "Ta": [0.5, 0.7, 5, 0.6]})


@pytest.fixture(autouse=True)
def closed():
    yield
    plt.close("all")


def dots(ax):
    return np.vstack([np.ma.filled(c.get_offsets(), np.nan) for c in ax.collections if c.get_gid() != "reference"])


@pytest.mark.parametrize("name, x, y", [("rb_ynb", ["Y", "Nb"], "Rb"), ("nb_y", ["Y"], "Nb"),
                                        ("rb_ybta", ["Yb", "Ta"], "Rb"), ("ta_yb", ["Yb"], "Ta")])
def test_each_sample_is_at_its_concentrations(name, x, y):
    ax = FIGURES[name](GRANITES).axes[0]
    assert dots(ax) == pytest.approx(np.column_stack([GRANITES[x].sum(axis=1), GRANITES[y]]))
    assert ax.get_xscale() == ax.get_yscale() == "log"
    assert ax.get_xlabel() == " + ".join(x) + " (ppm)" and ax.get_ylabel() == f"{y} (ppm)"


@pytest.mark.parametrize("name, corners", [
    ("rb_ynb", {(2, 80), (55, 300), (400, 2000), (51.5, 8), (50, 1), (2000, 400)}),
    ("nb_y", {(1, 2000), (50, 10), (40, 1), (1000, 100), (25, 25), (1000, 400)}),
    ("rb_ybta", {(0.5, 140), (6, 200), (50, 2000), (6, 8), (6, 1), (200, 400)}),
    ("ta_yb", {(0.55, 20), (3, 2), (0.1, 0.35), (5, 1), (5, 0.05), (100, 7), (100, 20)}),
])
def test_the_limits_are_those_printed_in_the_paper(name, corners):
    assert {point for line, _ in BOUNDARIES[name] for point in line} == corners
    ax = FIGURES[name](GRANITES).axes[0]
    drawn = [tuple(map(tuple, line.get_xydata())) for line in ax.lines]
    assert sorted(drawn) == sorted(tuple((float(x), float(y)) for x, y in line) for line, _ in BOUNDARIES[name])
    assert all(line.get_gid() == "reference" for line in ax.lines)


@pytest.mark.parametrize("name, fields", [("rb_ynb", 4), ("nb_y", 3), ("rb_ybta", 4), ("ta_yb", 4)])
def test_the_fields_are_named_inside_the_frame(name, fields):
    fig = FIGURES[name](GRANITES)
    ax = fig.axes[0]
    fig.canvas.draw()
    named = [t for t in ax.texts if "(" in t.get_text()]
    assert len(named) == fields
    inside = ax.get_window_extent()
    for t in named:
        box = t.get_window_extent()
        assert inside.x0 <= box.x0 and box.x1 <= inside.x1 and inside.y0 <= box.y0 and box.y1 <= inside.y1, t.get_text()


@pytest.mark.parametrize("name", FIGURES)
def test_no_name_of_a_field_is_crossed_by_a_limit(name):
    fig = FIGURES[name](GRANITES)
    ax = fig.axes[0]
    fig.canvas.draw()
    for t in ax.texts:
        box = t.get_window_extent()
        for line in ax.lines:
            (x0, y0), (x1, y1) = ax.transData.transform(line.get_xydata())
            along = np.linspace(0, 1, 400)
            x, y = x0 + along * (x1 - x0), y0 + along * (y1 - y0)
            assert not ((box.x0 < x) & (x < box.x1) & (box.y0 < y) & (y < box.y1)).any(), t.get_text()


def test_a_sample_out_of_the_published_frame_widens_it():
    ax = granite_ta_yb(GRANITES.assign(Ta=[0.01, 1, 1, 60])).axes[0]
    low, high = ax.get_ylim()
    assert low < 0.01 and high > 60


def test_zero_and_empty_cells_are_left_out():
    ax = granite_rb_ynb(GRANITES.assign(Nb=[0, np.nan, 60, 10])).axes[0]
    drawn = dots(ax)
    assert len(drawn[np.isfinite(drawn).all(axis=1)]) == 2


def test_a_missing_element_or_a_mineral_is_refused():
    with pytest.raises(ValueError, match="Ta"):
        granite_ta_yb(GRANITES.drop(columns="Ta"))
    with pytest.raises(ValueError, match="whole-rock"):
        granite_nb_y(GRANITES.assign(Hf=10000.))


def test_rocks_without_enough_silica_are_refused():
    with pytest.raises(ValueError, match="granites"):
        granite_nb_y(GRANITES.assign(SiO2=[48., 50, 52, 54]))
    granite_nb_y(GRANITES.assign(SiO2=[48., 50, 52, 70]))
    granite_nb_y(GRANITES.assign(SiO2=np.nan))


def test_a_table_without_any_value_to_draw_is_refused():
    with pytest.raises(ValueError, match="above zero"):
        granite_nb_y(GRANITES.assign(Nb=0.))


def test_the_groups_are_in_the_legend():
    ax = granite_rb_ynb(GRANITES, group_col="Kind").axes[0]
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["arc", "plate", "ridge"]
