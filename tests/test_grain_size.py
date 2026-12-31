"""Distributions of grain sizes, as a laser or a column of sieves gives them. The values are invented."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

import geochem
from geochem.calculated import calculated
from geochem.diagrams import grain_curves, grain_cumulative, grain_sorting
from geochem.diagrams.auto import auto_plot_all
from geochem.grain_size import distribution, grain_statistics, percentile_columns, size_columns
from geochem.texture import grain_shares


@pytest.fixture(autouse=True)
def close():
    yield
    plt.close("all")


def bell(mean, sorting, edges):
    """% between the limits (µm) of a population that is normal in φ."""
    return 100 * np.abs(np.diff(norm.cdf(-np.log2(np.asarray(edges) / 1000), mean, sorting)))


EDGES = np.geomspace(0.3, 3500, 102)
CENTERS = np.sqrt(EDGES[1:] * EDGES[:-1])
SAMPLES = {"dune": (2.0, 0.3), "beach": (1.2, 0.6), "tidal flat": (5.5, 1.5)}


def laser(times=1.0):
    values = np.array([bell(*s, EDGES) for s in SAMPLES.values()]) * times
    return pd.DataFrame(values, columns=[f"{c:.5g}" for c in CENTERS]).assign(SampleID=list(SAMPLES))


@pytest.mark.parametrize("times", [1, 0.01])
def test_a_laser_gives_the_middle_of_its_classes(times):
    found = grain_statistics(laser(times))
    for i, (mean, sorting) in enumerate(SAMPLES.values()):
        row = found.iloc[i]
        assert row["D50 (µm)"] == pytest.approx(1000 * 2.0 ** -mean, rel=0.01)
        assert row["Mean size (φ)"] == pytest.approx(mean, abs=0.02) and row["Sorting (φ)"] == pytest.approx(sorting, abs=0.02)
        assert row["Skewness"] == pytest.approx(0, abs=0.02) and row["Kurtosis"] == pytest.approx(1, abs=0.03)
    assert list(found["Sorting"]) == ["Very well sorted", "Moderately well sorted", "Poorly sorted"]
    assert list(found["Size class"])[1:] == ["Medium sand", "Medium silt"]


PHI = np.arange(-2, 11.0)


@pytest.mark.parametrize("name", ["{p:.2f}phi_{mm:.6f}mm", "{p:g} phi", "phi {p:g}", "{mm:g} mm", "{um:g} µm", "Sieve {um:g} um (%)"])
def test_a_sieve_gives_the_lower_limit_of_what_it_keeps(name):
    sizes = 1000 * 2.0 ** -PHI
    values = [bell(3, 1, [1e6, *sizes])]
    df = pd.DataFrame(values, columns=[name.format(p=p, mm=s / 1000, um=s) for p, s in zip(PHI, sizes)])
    row = grain_statistics(df).iloc[0]
    assert row["Mean size (φ)"] == pytest.approx(3, abs=0.02) and row["Sorting (φ)"] == pytest.approx(1, abs=0.06)
    sand, silt, clay = (v[0] for v in grain_shares(df))
    assert sand == pytest.approx(100 * norm.cdf(1), abs=0.2) and clay < 0.01


def test_limits_written_on_both_sides():
    edges = [0.01, 3.9, 63, 125, 250, 500, 2000]
    df = pd.DataFrame([[*bell(2, 1, edges), 97.0]], columns=[*(f"Bin_{a}-{b}µm_%" for a, b in zip(edges, edges[1:])), "Bin_63-2000µm_%"])
    found = distribution(df)
    assert list(found.low) == edges[:-1] and list(found.high) == edges[1:]          # the sum of several classes is no class
    df.columns = ["<3.9 µm", "3.9-63 µm", "63-125 µm", "125-250 µm", "250-500 µm", ">500 µm", "all"]
    found = distribution(df)
    assert found.low[0] == 0 and np.isinf(found.high[-1]) and len(found.low) == 6


@pytest.mark.parametrize("retained", [False, True])
def test_cumulative_percentages(retained):
    sizes = 1000 * 2.0 ** -PHI
    finer = 100 * (1 - norm.cdf(PHI, 3, 1))
    df = pd.DataFrame([100 - finer if retained else finer] * 2, columns=[f"{s:g} µm" for s in sizes])
    assert grain_statistics(df)["D50 (µm)"][0] == pytest.approx(125, rel=0.02)


def test_masses_kept_by_the_sieves():
    df = pd.DataFrame([[2.0, 10, 30, 12, 6]], columns=[f"{s} µm, mass (g)" for s in (1000, 500, 250, 125, 63)])
    assert distribution(df).share.iloc[0].sum() == pytest.approx(100)
    with pytest.raises(ValueError):
        distribution(df.rename(columns=lambda c: c.split(",")[0]))


@pytest.mark.parametrize("columns", [["phi5", "phi16", "phi50", "phi84", "phi95"], ["SiO2", "Al2O3", "a", "b", "c"], list("12345"),
                                     ["10 µm", "20 µm"]])
def test_what_is_no_distribution(columns):
    df = pd.DataFrame([np.arange(1.0, len(columns) + 1)] * 3, columns=columns)
    for draw in (distribution, grain_curves, grain_cumulative, grain_sorting):
        with pytest.raises(ValueError):
            draw(df)


def test_a_row_without_values_or_open_at_an_end():
    df = pd.DataFrame([[60.0, 20, 10, 6, 4], [None] * 5, [2, 10, 30, 40, 18]], columns=["<63 µm", "63 µm", "125 µm", "250 µm", "500 µm"])
    found = grain_statistics(df)
    assert np.isnan(found["D50 (µm)"][0]) and found.iloc[1].isna().all() and 250 < found["D50 (µm)"][2] < 500


def test_curves():
    df = laser()
    ax = grain_curves(df, group_col="SampleID").axes[0]
    curve = next(line for line in ax.lines if line.get_label() == "dune")
    x, y = curve.get_xdata(), curve.get_ydata()
    assert x[np.nanargmax(y)] == pytest.approx(250, rel=0.05) and np.nanmax(y) == pytest.approx(100 / 0.3 / np.sqrt(2 * np.pi), rel=0.03)
    assert ax.get_xscale() == "log" and {t.get_text() for t in ax.texts} >= {"Clay", "Silt", "Sand", "Gravel"}
    ax = grain_cumulative(df).axes[0]
    assert "finer" in ax.get_ylabel().lower() and np.nanmax(next(line for line in ax.lines if line.get_label() == "All samples").get_ydata()) == pytest.approx(100, abs=0.5)
    ax = grain_sorting(df, group_col="SampleID").axes[0]
    assert "Sorting" in ax.get_ylabel() and len(ax.get_legend().get_texts()) == 3


def test_names_and_report(tmp_path):
    df = laser()
    found = calculated(df)
    assert found["Texture (Folk)"].tolist() == ["Sand", "Sand", "Sandy silt"] and "D90 (µm)" in found
    df.to_csv(tmp_path / "psa.csv", index=False)
    saved = auto_plot_all(geochem.load(tmp_path / "psa.csv"), tmp_path / "out", formats=("png",))
    assert {"grain_curves", "grain_cumulative", "grain_sorting", "folk_texture"} <= {p.name for p in saved}


@pytest.mark.parametrize("name", ["#{}", "No. {}", "Sieve #{}", "{} mesh"])
def test_american_sieves_and_their_pan(name):
    numbers = (10, 18, 35, 60, 120, 230)                             # 2, 1, 0.5, 0.25, 0.125 and 0.063 mm
    df = pd.DataFrame([[0.5, 2, 10, 20, 9, 3, 1]], columns=[*(name.format(n) for n in numbers), "pan"])
    found = distribution(df)                                         # grams: the pan says that all of it is there
    assert list(found.low) == [0, 63, 125, 250, 500, 1000, 2000] and list(found.high)[:3] == [63, 125, 250]
    assert found.share.iloc[0].sum() == pytest.approx(100) and found.share.iloc[0, 0] == pytest.approx(100 / 45.5)


def test_a_curve_apart_has_no_marker_at_each_size():
    from geochem.customize import PlotConfig, customize
    fig = grain_curves(laser())
    customize(fig, PlotConfig(point_styles={"": {0: {"color": "red"}}}))
    apart = next(line for line in fig.axes[0].lines if line.get_gid() == "point")
    assert apart.get_marker() in ("None", None, "") and apart.get_color() == "red"


# ── Where a size alone stands in its class ──────────────────────────────────────

GRID = 0.01 * 350000 ** (np.arange(101) / 100)                       # the classes of a Mastersizer 3000
PLACES = {"lower": (GRID, np.r_[GRID[1:], GRID[-1] ** 2 / GRID[-2]]), "upper": (np.r_[GRID[0] ** 2 / GRID[1], GRID[:-1]], GRID)}
PLACES["middle"] = tuple(np.sqrt(GRID * other) for other in (PLACES["upper"][0], PLACES["lower"][1]))


def sized(place, headers=None, unit=1.0):
    """A size alone above each class, with the percentiles of the software beside."""
    low, high = PLACES[place]
    rows = [np.diff(100 * (1 - norm.cdf(-np.log2(np.r_[low, high[-1]] / 1000), *s))) for s in SAMPLES.values()]
    df = pd.DataFrame(rows, columns=[f"{g * unit:.3g}" for g in GRID])
    for header, q in zip(headers or (), (10, 50, 90)):
        df[header] = [f"{unit * 1000 * 2.0 ** -(m + s * norm.ppf(1 - q / 100)):.4g}" for m, s in SAMPLES.values()]
    return df


@pytest.mark.parametrize("headers", [("Dx (10)", "Dx (50)", "Dx (90)"), ("d (0.1)", "d (0.5)", "d (0.9)"), ("D10 (µm)", "D50 (µm)", "D90 (µm)"), ("Dv10", "Dv50", "Dv90")])
@pytest.mark.parametrize("place", PLACES)
def test_the_percentiles_of_the_software_tell_where_its_sizes_stand(place, headers):
    found = grain_statistics(sized(place, headers))
    assert list(found["D50 (µm)"]) == pytest.approx([1000 * 2.0 ** -m for m, _ in SAMPLES.values()], rel=0.01)


def test_percentiles_in_mm_like_the_sizes():
    found = grain_statistics(sized("lower", ("Dx (10)", "Dx (50)", "Dx (90)"), unit=0.001))
    assert list(found["D50 (µm)"]) == pytest.approx([1000 * 2.0 ** -m for m, _ in SAMPLES.values()], rel=0.01)


def test_the_classes_of_a_mastersizer_are_known_without_its_percentiles():
    found = grain_statistics(sized("lower"))
    assert list(found["D50 (µm)"]) == pytest.approx([1000 * 2.0 ** -m for m, _ in SAMPLES.values()], rel=0.01)


def test_percentiles_of_something_else_change_nothing():
    df = laser()
    pd.testing.assert_frame_equal(grain_statistics(df.assign(**{"Dx (50)": [3, 900, 7]})), grain_statistics(df))


def test_the_percentiles_are_kept_for_the_figures(tmp_path):
    df = sized("upper", ("Dx (10)", "Dx (50)", "Dx (90)")).assign(SampleID=list(SAMPLES))
    df.to_csv(tmp_path / "psa.csv", index=False)
    data = geochem.load(tmp_path / "psa.csv")
    kept = data.canonical_df(keep=[*size_columns(data.df), *percentile_columns(data.df)])
    assert list(grain_statistics(kept)["D50 (µm)"]) == pytest.approx([1000 * 2.0 ** -m for m, _ in SAMPLES.values()], rel=0.01)
    assert percentile_columns(kept[["Dx (50)"]]) == []                                 # nothing to compare them to


def test_measurements_cut_short_do_not_tell_where_the_sizes_stand():
    df = sized("lower", ("Dx (10)", "Dx (50)", "Dx (90)")).iloc[[0, 1, 1, 1]].reset_index(drop=True)
    sizes = size_columns(df)
    df = df.drop(columns=sizes[88:])                                                   # no longer the classes of a Mastersizer
    cut = [c for c in sizes[:88] if float(c) > 700]
    df.loc[1:, cut] = 0.0                                                              # some 15 % of it is coarser, and left out
    df["Dx (10)"], df["Dx (50)"], df["Dx (90)"] = [191.5, 270, 270, 270], [250.0, 490, 490, 490], [326.3, 900, 900, 900]
    assert grain_statistics(df)["D50 (µm)"][0] == pytest.approx(250, rel=0.01)
