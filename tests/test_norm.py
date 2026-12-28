"""The CIPW norm. Every analysis here is invented; the expected minerals of the pure compositions are arithmetic."""
import numpy as np
import pandas as pd
import pytest

from geochem import customize
from geochem.norm import MINERALS, cipw, ferric_split

RNG = np.random.default_rng(4)


def rocks(n=300):
    """Every kind of silica saturation, alumina saturation and alkalinity."""
    parts = {"SiO2": (38, 78), "TiO2": (0, 5), "Al2O3": (1, 25), "FeO": (.1, 14), "Fe2O3": (.1, 12), "MnO": (0, .5), "MgO": (.05, 25),
             "CaO": (0, 20), "Na2O": (0, 10), "K2O": (0, 8), "P2O5": (0, 1.5)}
    return pd.DataFrame({k: RNG.uniform(*v, n) for k, v in parts.items()})


def only(**oxides):
    names = ("SiO2", "TiO2", "Al2O3", "Fe2O3", "FeO", "MgO", "CaO", "Na2O", "K2O")
    return cipw(pd.DataFrame({k: [float(oxides.get(k, 0))] for k in names})).iloc[0]


def test_nothing_is_lost_and_nothing_is_negative():
    found = cipw(rocks())
    assert list(found) == list(MINERALS)
    assert found["Q"].isna().mean() < .1                  # bases that no silicate rock has
    found = found.dropna()
    assert (found >= 0).all().all()
    assert np.allclose(found.sum(axis=1), 100)


def test_the_rules_of_the_norm():
    """What cannot stand together: quartz and what lacks silica, corundum and diopside, corundum and acmite."""
    f = cipw(rocks(2000))
    has = f > 1e-9
    for other in ("Ol", "Ne", "Lc", "Kp", "Cs", "Pf"):
        assert not (has["Q"] & has[other]).any(), other
        assert has[other].any(), other
    assert not (has["Ne"] & has["Hy"]).any()
    assert not (has["C"] & (has["Di"] | has["Wo"] | has["Ac"])).any()
    assert not (has["An"] & (has["Ac"] | has["Ks"])).any()


@pytest.mark.parametrize("name, oxides", [
    ("Ab", dict(SiO2=68.74, Al2O3=19.44, Na2O=11.82)), ("Or", dict(SiO2=64.76, Al2O3=18.32, K2O=16.92)),
    ("An", dict(SiO2=43.19, Al2O3=36.65, CaO=20.16)), ("Ol", dict(SiO2=42.71, MgO=57.29)), ("Hy", dict(SiO2=59.85, MgO=40.15)),
    ("Di", dict(SiO2=55.49, MgO=18.61, CaO=25.90)), ("Ne", dict(SiO2=42.30, Al2O3=35.89, Na2O=21.82)),
    ("Lc", dict(SiO2=55.06, Al2O3=23.36, K2O=21.58)), ("Wo", dict(SiO2=51.72, CaO=48.28)), ("Hm", dict(Fe2O3=100)),
    ("C", dict(Al2O3=100)), ("Q", dict(SiO2=100)), ("Kp", dict(SiO2=37.99, Al2O3=32.23, K2O=29.78))])
def test_a_pure_mineral_is_itself(name, oxides):
    assert only(**oxides)[name] > 99.8


def test_iron_measured_twice_is_kept_and_a_total_is_split():
    both = pd.DataFrame({"SiO2": [50.], "Na2O": [2.5], "K2O": [.5], "FeO": [8.], "Fe2O3": [3.]})
    feo, fe2o3 = ferric_split(both)
    assert (feo[0], fe2o3[0]) == (8, 3)
    total = pd.DataFrame({"SiO2": [50.], "Na2O": [2.5], "K2O": [.5], "FeOT": [10.]})
    feo, fe2o3 = ferric_split(total)
    assert feo[0] / (feo[0] + fe2o3[0]) == pytest.approx(.93 - .0042 * 50 - .022 * 3)
    assert feo[0] + .8998 * fe2o3[0] == pytest.approx(10)
    feo, fe2o3 = ferric_split(total, plutonic=True)
    assert feo[0] / (feo[0] + fe2o3[0]) == pytest.approx(.88 - .0016 * 50 - .027 * 3)


def test_a_missing_major_gives_no_norm_and_a_missing_minor_counts_for_nothing():
    df = rocks(3)
    df.loc[0, "MgO"] = np.nan
    df.loc[1, "TiO2"] = np.nan
    found = cipw(df)
    assert found.loc[0].isna().all() and found.loc[1, "Il"] == 0 and found.loc[1].sum() == pytest.approx(100)
    with pytest.raises(ValueError, match="required"):
        cipw(df.drop(columns="CaO"))


def test_against_pyrolite():
    """The norm of Verma et al. (2003) written by others, when it is installed."""
    normative = pytest.importorskip("pyrolite.mineral.normative")
    df = rocks(60).assign(MnO=0.0)
    df = df.div(df.sum(axis=1), axis=0) * 100
    traces = dict.fromkeys(("CO2", "SO3", "F", "Cl", "S", "Ni", "Co", "Sr", "Ba", "Rb", "Cs", "Li", "Zr", "Cr", "V"), 0.0)
    theirs, ours = normative.CIPW_norm(df.assign(**traces)), cipw(df)
    theirs.columns = theirs.columns.str.capitalize()
    for mine, name in MINERALS.items():
        assert np.nanmax(np.abs(theirs[name] - ours[mine])) < .6 and np.nanmedian(np.abs(theirs[name] - ours[mine])) < .01, name


# ── Where it is used ────────────────────────────────────────────────────────────

BASALTS = pd.DataFrame({
    "Sample": ["basanite", "olivine tholeiite", "quartz tholeiite"], "Suite": ["a", "b", "b"],
    "SiO2": [43., 48, 52], "TiO2": [2.5, 1.2, 1], "Al2O3": [13., 15, 14], "FeOT": [11., 10, 11], "MgO": [11., 9, 6],
    "CaO": [11., 11.5, 10], "Na2O": [4., 2.2, 2.2], "K2O": [1.5, .2, .4], "P2O5": [.6, .1, .1]})


def dots(fig):
    return np.concatenate([np.ma.filled(c.get_offsets(), np.nan) for c in fig.axes[0].collections if len(c.get_offsets())])


def test_basalts_fall_on_their_side_of_the_silica():
    from geochem.diagrams import norm_basalt
    places = dots(norm_basalt(BASALTS))
    up = [y / (np.sqrt(3) / 2) for _, y in places]
    # right of the side Di-Ol, then of the side Di-Hy
    assert [(x > .5 + .5 * u, x > 1.5 - .5 * u) for (x, _), u in zip(places, up)] == [(False, False), (True, False), (True, True)]


def test_one_bar_per_rock_and_one_per_group_when_there_are_many():
    from geochem.diagrams import norm_minerals
    fig = norm_minerals(BASALTS, group_col="Suite")
    assert [t.get_text() for t in fig.axes[0].get_yticklabels()] == list(BASALTS["Sample"])
    widths = pd.DataFrame([(b.get_y(), b.get_width()) for b in fig.axes[0].patches], columns=["at", "width"]).groupby("at")["width"].sum()
    customize(fig, legend_loc="best")
    assert fig.legends and not fig.axes[0].get_legend()            # not over the bars
    assert len(widths) == 3 and np.allclose(widths, 100, atol=.2)
    many = pd.concat([BASALTS] * 30, ignore_index=True)
    fig = norm_minerals(many, group_col="Suite")
    assert [t.get_text() for t in fig.axes[0].get_yticklabels()] == ["a (n = 30)", "b (n = 60)"]
    assert [t.get_text() for t in norm_minerals(many).axes[0].get_yticklabels()] == ["Mean (n = 90)"]


def test_a_mineral_has_no_norm():
    from geochem.diagrams import norm_basalt, norm_minerals
    olivines = pd.DataFrame({"SiO2": [40.] * 4, "Al2O3": [.1] * 4, "FeOT": [12.] * 4, "MgO": [47.] * 4, "CaO": [.2] * 4, "Na2O": [.01] * 4,
                             "K2O": [.01] * 4})
    for figure in (norm_basalt, norm_minerals):
        with pytest.raises(ValueError, match="whole-rock"):
            figure(olivines)


def test_only_granites_are_no_basalts():
    from geochem.diagrams import norm_basalt
    granite = BASALTS.assign(SiO2=72.)
    with pytest.raises(ValueError, match="basalts"):
        norm_basalt(granite)
    assert len(dots(norm_basalt(pd.concat([BASALTS, granite])))) == 6


def test_normative_minerals_can_be_typed_and_are_in_the_table():
    from geochem.calculated import calculated
    from geochem.formula import names_of, read
    found = read("100*An_norm/(An_norm + Ab_norm)", BASALTS)
    n = cipw(BASALTS)
    assert np.allclose(found.values, 100 * n["An"] / (n["An"] + n["Ab"])) and "An (norm)" in found.label
    assert read("Q_norm", BASALTS).unit == "wt%"
    assert {"Q_norm", "Ne_norm"} <= set(names_of(BASALTS)) and "Kp_norm" not in names_of(BASALTS)
    table = calculated(BASALTS)
    assert np.allclose(table["Ab (norm)"], n["Ab"]) and "Kp (norm)" not in table
    assert not np.allclose(calculated(BASALTS, plutonic=True)["Mt (norm)"], table["Mt (norm)"])
