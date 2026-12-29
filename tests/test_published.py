"""One's rocks next to those already published (Gard et al., 2019)."""

import numpy as np
import pandas as pd
import pytest

import geochem
from geochem import published
from geochem.catalog import DIAGRAMS
from geochem.diagrams.major import tas

ROCKS = geochem.load("examples/published/grand_canyon.csv").canonical_df()


def test_the_rocks_are_rocks():
    rocks = published.rocks()
    assert len(rocks) > 25_000 and set(rocks["kind"]) == {"volcanic", "plutonic", "sedimentary"}
    totals = rocks[["SiO2", "TiO2", "Al2O3", "FeOT", "MgO", "CaO", "Na2O", "K2O", "P2O5"]].sum(axis=1)
    assert totals.max() < 103 and totals.median() > 96
    assert rocks[["Rb", "Sr", "Y", "Zr", "Nb", "Ba", "La", "Yb", "Th"]].notna().all().all() and (rocks.drop(columns=["kind", "name", "study", "sample"]).min() > -181).all()
    volcanic = published.rocks("volcanic")
    assert len(volcanic) > 10_000 and set(volcanic["kind"]) == {"volcanic"} and volcanic["latitude"].between(-90, 90).all()


def test_the_studies_can_be_found():
    studies = published.studies()
    assert len(studies) > 4000 and studies["doi"].str.startswith("10.").mean() > 0.7
    assert published.rocks()["study"].between(0, len(studies) - 1).all()


def test_a_rock_is_its_own_nearest():
    rocks = published.rocks("volcanic")
    one = rocks.iloc[7]
    found = published.nearest(one, "volcanic", 5)
    assert found.index[0] == rocks.index[7] and found["difference"].iloc[0] == pytest.approx(0, abs=1e-3)
    assert found["difference"].is_monotonic_increasing and len(found) == 5 and {"name", "latitude", "longitude", "title", "doi", "where", "compared"} <= set(found)


def test_the_difference_is_a_typical_factor():
    rocks = published.rocks("volcanic")
    twice = rocks.iloc[7].copy()
    numbers = [c for c in published.COLUMNS if c in twice.index]
    twice[numbers] = twice[numbers].astype(float) * 1.1
    near = published.nearest(twice, "volcanic", 30_000)
    assert near.loc[rocks.index[7], "difference"] == pytest.approx(0.1, abs=0.005)            # 10 % away


def test_a_rock_with_too_little_measured_has_no_nearest():
    with pytest.raises(ValueError, match="at least 8 elements"):
        published.nearest(pd.Series({"SiO2": 50.0, "MgO": 8.0}))


def test_a_value_out_of_the_ordinary_is_told():
    rocks = published.rocks("volcanic")
    middle = rocks[rocks["SiO2"].between(49, 51)][list(published.COLUMNS)].median()
    assert published.unusual(middle, "volcanic").empty
    odd = published.unusual(middle.copy().mul(pd.Series({"Nb": 1000}).reindex(middle.index).fillna(1)), "volcanic")
    assert list(odd.index) == ["Nb"] and odd.loc["Nb", "rank"] > 99.5 and odd.loc["Nb", "usual"] == pytest.approx(middle["Nb"], rel=0.3)
    assert odd.attrs["among"] > 500


def test_iron_is_compared_however_it_is_written():
    rocks = published.rocks("volcanic")
    one = rocks.iloc[7]
    other = one.drop("FeOT")
    other["Fe2O3T"] = one["FeOT"] / 0.8998
    assert published.nearest(other, "volcanic", 1)["difference"].iloc[0] == pytest.approx(0, abs=1e-3)


@pytest.mark.parametrize("name", ["TAS", "AFM", "Th/Yb vs Nb/Yb (Pearce)", "Sr/Y vs Y", "Harker (oxydes vs SiO₂)"])
def test_the_published_rocks_behind_the_points(name):
    draw = DIAGRAMS[name][0]
    fig = draw(ROCKS, group_col=None)
    before = [(ax.get_xlim(), ax.get_ylim()) for ax in fig.axes]
    assert published.behind(fig, lambda df: draw(df, group_col=None), "volcanic") > 1000
    assert [(ax.get_xlim(), ax.get_ylim()) for ax in fig.axes] == before
    fig.draw_without_rendering()
    shades = [c for ax in fig.axes for c in ax.collections if c.get_gid() == "published"]
    points = [c.get_zorder() for ax in fig.axes for c in ax.collections if hasattr(c, "get_offsets") and len(c.get_offsets()) == len(ROCKS)]
    assert shades and points and max(c.get_zorder() for c in shades) < min(points)


def test_most_rocks_are_inside_the_larger_outline():
    x, y = published._shares(np.random.default_rng(0).normal(0.5, 0.05, (20_000, 2)))[:2]
    grid, levels = published._shares(np.random.default_rng(0).normal(0.5, 0.05, (20_000, 2)))[2:]
    total = grid.sum()
    assert grid[grid >= levels[0]].sum() / total == pytest.approx(0.9, abs=0.02) and grid[grid >= levels[-1]].sum() / total == pytest.approx(0.5, abs=0.03)
    assert len(x) == grid.shape[1] and len(y) == grid.shape[0]


def test_nothing_behind_what_has_no_published_rock():
    draw = DIAGRAMS["Boîtes à moustaches"][0]
    fig = draw(ROCKS, group_col=None)
    assert published.behind(fig, lambda df: draw(df, group_col=None), "volcanic") == 0
    assert tas(ROCKS) is not None


def test_the_whole_table_is_reviewed():
    table = published.rocks("volcanic").iloc[:30][list(published.COLUMNS)].reset_index(drop=True)
    table.loc[4, "Zr"] *= 1000
    found = published.review(table, "volcanic")
    assert found.units == {}
    row = found.values[(found.values["row"] == 4) & (found.values["element"] == "Zr")].iloc[0]
    assert row["rank"] > 99.5 and row["value"] > 100 * row["usual"]
    assert len(found.values) < 25 and found.compared >= 28


def test_a_column_in_another_unit_is_told_once():
    table = published.rocks("volcanic").iloc[:30][list(published.COLUMNS)].reset_index(drop=True)
    table["Zr"] /= 1e4                                                 # in % and read as ppm
    table["Nb"] *= 1000                                                # in ppb
    found = published.review(table, "volcanic")
    assert found.units["Zr"] == pytest.approx(1e-4) and found.units["Nb"] == pytest.approx(1000)
    assert not set(found.values["element"]) & {"Zr", "Nb"}


def test_minerals_are_not_reviewed_as_rocks():
    zircon = pd.DataFrame({"Hf": [10000.0, 11000], "Y": [500.0, 600], "Nb": [2.0, 3], "SiO2": [32.0, 32.0]})
    assert published.review(zircon).compared == 0
