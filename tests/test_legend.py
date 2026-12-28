"""The legend of a figure does not hide its points."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.customize import all_offsets, customize
from geochem.diagrams import pb_pb, tas


@pytest.fixture(autouse=True)
def _close():
    yield
    plt.close("all")


def rocks(groups, spread=True):
    n = groups * 6
    rng = np.random.default_rng(3)
    silica = rng.uniform(38, 79, n) if spread else rng.uniform(48, 52, n)
    return pd.DataFrame({"SiO2": silica, "Na2O": rng.uniform(0, 8 if spread else 3, n), "K2O": rng.uniform(0, 7 if spread else 1, n),
                         "Unit": [f"Unit number {i % groups:02d}" for i in range(n)]})


def legend_box(fig, ax=None):
    fig.canvas.draw()
    return (ax or fig.axes[0]).get_legend().get_window_extent()


def test_many_groups_stand_beside_the_figure():
    fig = tas(rocks(23), group_col="Unit")
    before = fig.axes[0].get_position().width
    customize(fig, legend_loc="best")
    ax, box = fig.axes[0], legend_box(fig)
    assert box.x0 >= ax.bbox.x1 and box.height <= ax.bbox.height * 1.02
    assert len({t.get_text() for t in ax.get_legend().get_texts()} & {f"Unit number {i:02d}" for i in range(23)}) == 23 and ax.get_position().width >= 0.95 * before
    assert fig.get_tightbbox().x1 * fig.dpi >= box.x1 - 1                      # kept in what is saved


def test_a_hundred_groups_take_several_columns():
    fig = tas(rocks(60), group_col="Unit")
    customize(fig, legend_loc="best")
    box = legend_box(fig)
    assert box.height <= fig.axes[0].bbox.height * 1.02 and box.x0 >= fig.axes[0].bbox.x1


def test_a_few_groups_with_room_stay_inside():
    fig = tas(rocks(3, spread=False), group_col="Unit")
    customize(fig, legend_loc="best")
    assert legend_box(fig).x1 <= fig.axes[0].bbox.x1


def test_no_room_inside():
    """Points everywhere: the best place would still cover some of them."""
    grid = np.array([(s, a) for s in np.linspace(37, 80, 24) for a in np.linspace(0, 15, 24)])
    df = pd.DataFrame({"SiO2": grid[:, 0], "Na2O": grid[:, 1] * .6, "K2O": grid[:, 1] * .4, "Unit": [f"Unit {i % 5}" for i in range(len(grid))]})
    fig = tas(df, group_col="Unit")
    customize(fig, legend_loc="best")
    ax, box = fig.axes[0], legend_box(fig)
    places = np.vstack([ax.transData.transform(all_offsets(c)) for c in ax.collections if len(c.get_offsets()) > 5])
    assert not any(box.contains(*p) for p in places) and box.x0 >= ax.bbox.x1


def test_the_place_that_is_asked_for():
    inside, beside = tas(rocks(23), group_col="Unit"), tas(rocks(3, spread=False), group_col="Unit")
    customize(inside, legend_loc="upper right")
    customize(beside, legend_loc="outside")
    assert legend_box(inside).x1 <= inside.axes[0].bbox.x1 and legend_box(beside).x0 >= beside.axes[0].bbox.x1


def test_two_panels_share_it_below():
    n = 40
    df = pd.DataFrame({"206Pb/204Pb": np.linspace(18, 19, n), "207Pb/204Pb": np.linspace(15.5, 15.7, n), "208Pb/204Pb": np.linspace(38, 39, n),
                       "Unit": [f"U{i % 20}" for i in range(n)]})
    fig = pb_pb(df, group_col="Unit")
    customize(fig, legend_loc="best")
    fig.canvas.draw()
    assert len(fig.legends) == 1 and not any(ax.get_legend() for ax in fig.axes)
    assert fig.legends[0].get_window_extent().y1 <= min(ax.bbox.y0 for ax in fig.axes)


def test_no_legend_at_all():
    fig = tas(rocks(23), group_col="Unit")
    customize(fig, legend_loc="best", show_legend=False)
    assert fig.axes[0].get_legend() is None and not fig.legends
