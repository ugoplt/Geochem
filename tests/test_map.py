"""The map of the samples. The places are invented."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import geochem
from geochem.customize import PlotConfig, customize
from geochem.diagrams import sample_map
from geochem.places import coordinates, degrees
from geochem.recognizer import recognize


@pytest.fixture(autouse=True)
def close():
    yield
    plt.close("all")


def table(lat=(44.1, 44.3, 44.2), lon=(3.0, 3.4, 3.2), **more):
    return pd.DataFrame({"Latitude": lat, "Longitude": lon, "Cu": [10.0, 5000, 120], "Unit": ["a", "b", "a"], **more})


@pytest.mark.parametrize("text, value", [
    ("44.5", 44.5), ("-73.25", -73.25), ("44,5", 44.5), ("48°44'56.4\"N", 48.749), ("48° 44.94' N", 48.749), ("73°36′W", -73.6), ("73.6 W", -73.6),
    ("48 44 56.4 S", -48.749), ("2°30'O", -2.5), ("N 44.5", 44.5), ("unknown", None), ("", None), (12.5, 12.5), ("44°75'", None)])
def test_degrees(text, value):
    found = degrees(pd.Series([text]))[0]
    assert np.isnan(found) if value is None else found == pytest.approx(value, abs=1e-6)


@pytest.mark.parametrize("name", ["Latitude (°N)", "Lat (DD)", "Latitude_N", "LAT_WGS84", "Latitude [deg]", "lat. (°)"])
def test_headers(name):
    assert recognize(name) == "Latitude"
    assert recognize(name.replace("Latitude", "Longitude").replace("LAT", "LONG").replace("Lat", "Long").replace("lat", "long")) == "Longitude"


def test_places_of_a_file(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text("Sample,Latitude,Longitude W,Cu ppm\na,48°30'N,73°15',10\nb,48°45'N,73°30',20\nc,-9999,-9999,5\n", encoding="utf-8")
    df = geochem.load(path).canonical_df()
    x, y, unit = coordinates(df)
    assert unit == "degrees" and list(y[:2]) == [48.5, 48.75] and list(x[:2]) == [-73.25, -73.5] and np.isnan(x[2]) and np.isnan(y[2])


def test_metres_of_a_grid():
    df = pd.DataFrame({"UTM_E": [500000.0, 501000], "UTM_N": [4800000.0, 4802000]})
    x, y, unit = coordinates(df)
    assert unit == "km" and list(x) == [500, 501] and list(y) == [4800, 4802]
    ax = sample_map(df).axes[0]
    assert "km" in ax.get_xlabel() and ax.get_aspect() == 1


@pytest.mark.parametrize("df", [pd.DataFrame({"SiO2": [50.0]}), table(lat=(44, 44, 44), lon=(3, 3, 3)), table(lat=(0, 0, 0), lon=(0, 0, 0)),
                                table(lat=(440, 441, 442))])
def test_without_two_places(df):
    with pytest.raises(ValueError):
        sample_map(df)


def test_a_degree_of_longitude_is_shorter_than_one_of_latitude():
    ax = sample_map(table(lat=(59.9, 60.1, 60.0)), group_col="Unit").axes[0]
    assert ax.get_aspect() == pytest.approx(2, abs=0.01)
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["a", "b"] and "Longitude" in ax.get_xlabel()
    ax.figure.canvas.draw()
    assert any(t.get_text().endswith("° N") for t in ax.get_yticklabels())
    assert any(t.get_text().endswith(" km") for t in ax.texts)


def test_colored_by_an_element():
    fig = sample_map(table(), color="Cu")
    dots = next(c for c in fig.axes[0].collections if c.get_gid() is None and len(c.get_offsets()) == 3)
    assert list(dots.get_array()) == [10, 5000, 120] and type(dots.norm).__name__ == "LogNorm" and "Cu" in fig.axes[1].get_ylabel()
    before = dots.get_cmap()(dots.norm(np.array([10.0, 5000])))
    customize(fig, PlotConfig(marker_shape="s", marker_fill="full", marker_color="red", marker_size=80, point_styles={"": {1: {"marker": "D"}}}))
    fig.canvas.draw()
    assert np.allclose(dots.get_facecolor()[0], before[0]) and dots.get_sizes()[0] == 80
    apart = next(c for c in fig.axes[0].collections if c.get_gid() == "point")
    assert np.allclose(apart.get_facecolor()[0], before[1])
    assert type(sample_map(table(), color="Cu", scale="linear").axes[0].collections[-1].norm).__name__ == "Normalize"
    fig.canvas.draw()                                                      # the bar takes its place while drawing
    heights = [ax.get_window_extent().height for ax in fig.axes]
    assert heights[1] == pytest.approx(heights[0], rel=0.01)
    with pytest.raises(ValueError):
        sample_map(table(), color="Zn")


def test_a_sample_without_a_value_is_a_small_dot_under_the_others():
    fig = sample_map(table(Cu=[10.0, np.nan, 120]), color="Cu")
    dots = next(c for c in fig.axes[0].collections if getattr(c, "_by_value", False))
    under = next(c for c in fig.axes[0].collections if c.get_gid() == "reference" and len(c.get_offsets()) == 1)
    assert len(dots.get_offsets()) == 3 and under.get_zorder() < dots.get_zorder()
    customize(fig, PlotConfig(marker_shape="o"))
    fig.canvas.draw()
    assert dots.get_facecolor()[1][3] == dots.get_edgecolor()[1][3] == 0 and dots.get_edgecolor()[0][3] == 1


def test_no_sample_is_under_the_bar():
    ax = sample_map(table()).axes[0]
    bar = next(line for line in ax.lines if line.get_linewidth() == 2.5)
    assert max(bar.get_ydata()) + 0.03 * np.ptp(ax.get_ylim()) < 44.1


def test_coasts_of_a_region_and_across_the_date_line():
    def coast(df):
        return [line for line in sample_map(df).axes[0].lines if line.get_label() == "_coast"]
    assert not coast(table())                                              # the lines are too rough for 40 km
    assert coast(table(lat=(43, 47, 45), lon=(-2, 5, 1)))
    wide = sample_map(table(lat=(52, 53, 54), lon=(179.5, -178.0, -175.0))).axes[0]
    assert np.ptp(wide.get_xlim()) < 20 and any(line.get_label() == "_coast" for line in wide.lines)
    wide.figure.canvas.draw()
    assert any("W" in t.get_text() for t in wide.get_xticklabels()) and any("E" in t.get_text() or "180" in t.get_text() for t in wide.get_xticklabels())
