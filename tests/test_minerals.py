"""Analyses of single minerals, by electron microprobe. Every analysis here is invented or an ideal formula."""
import numpy as np
import pandas as pd
import pytest

from geochem import minerals
from geochem.diagrams import feldspar, garnet, olivine, pyroxene, spinel_cr_mg, spinel_trivalent
from geochem.minerals import MASS, cations, ferric, mineral_of, mostly_minerals

COLUMNS = ["SiO2", "TiO2", "Al2O3", "Cr2O3", "FeO", "MnO", "MgO", "NiO", "CaO", "Na2O", "K2O"]
PROBE = pd.DataFrame([
    ("plg", 51.2, 0.05, 30.8, 0, 0.5, 0, 0.1, 0, 13.9, 3.6, 0.1), ("cpx", 51.5, 0.6, 3.1, 0.4, 6.8, 0.2, 16.1, 0.02, 20.8, 0.3, 0),
    ("ol", 39.8, 0, 0.03, 0.02, 13.8, 0.2, 45.6, 0.25, 0.25, 0, 0), ("chr", 0.05, 0.8, 22.5, 38.4, 24.8, 0.3, 12.4, 0.15, 0, 0, 0),
    ("opx", 54.8, 0.2, 1.8, 0.3, 11.2, 0.25, 29.6, 0.05, 1.7, 0.03, 0), ("ksp", 64.9, 0, 18.9, 0, 0.1, 0, 0, 0, 0.2, 1.8, 14.1),
    ("grt", 38.5, 0.05, 21.8, 0.05, 28.5, 0.8, 8.2, 0, 2.5, 0, 0)], columns=["Sample", *COLUMNS])


def ideal(**moles):
    """The analysis of a formula, in wt% of oxides: ideal(MgO=2, SiO2=1) is forsterite."""
    weights = {oxide: n * MASS[oxide] for oxide, n in moles.items()}
    return {**dict.fromkeys(COLUMNS, 0.0), **{o: 100 * w / sum(weights.values()) for o, w in weights.items()}}


FORMULAS = {
    "anorthite": ("Feldspar", ideal(CaO=1, Al2O3=1, SiO2=2)), "albite": ("Feldspar", ideal(Na2O=.5, Al2O3=.5, SiO2=3)),
    "diopside": ("Pyroxene", ideal(CaO=1, MgO=1, SiO2=2)), "enstatite": ("Pyroxene", ideal(MgO=2, SiO2=2)),
    "aegirine": ("Pyroxene", ideal(Na2O=.5, FeO=1, SiO2=2)), "andradite": ("Garnet", ideal(CaO=3, FeO=2, SiO2=3)),
    "forsterite": ("Olivine", ideal(MgO=2, SiO2=1)), "fayalite": ("Olivine", ideal(FeO=2, SiO2=1)),
    "chromite": ("Spinel", ideal(FeO=1, Cr2O3=1)), "magnetite": ("Spinel", ideal(FeO=3)),
    "pyrope": ("Garnet", ideal(MgO=3, Al2O3=1, SiO2=3)), "grossular": ("Garnet", ideal(CaO=3, Al2O3=1, SiO2=3)),
    "quartz": (None, ideal(SiO2=1)), "ilmenite": (None, ideal(FeO=1, TiO2=1)), "muscovite": (None, ideal(K2O=.5, Al2O3=1.5, SiO2=3)),
}


def points(fig, axes=0):
    drawn = [np.ma.filled(c.get_offsets(), np.nan) for c in fig.axes[axes].collections]
    return np.vstack([d[~np.isnan(d).any(axis=1)] for d in drawn])


@pytest.mark.parametrize("name", FORMULAS)
def test_each_formula_is_recognized(name):
    expected, analysis = FORMULAS[name]
    assert mineral_of(pd.DataFrame([analysis]))[0] == expected or (expected is None and pd.isna(mineral_of(pd.DataFrame([analysis]))[0]))


def test_an_olivine_rich_in_iron_and_silica_is_no_garnet():
    analysis = pd.DataFrame([dict(SiO2=36.6, Al2O3=0, FeO=40.1, MnO=.9, MgO=20.5, CaO=.4)])
    assert mineral_of(analysis)[0] != "Garnet"


def test_an_ideal_formula_gives_whole_numbers():
    found = cations(pd.DataFrame([FORMULAS["diopside"][1]]), 6).iloc[0]
    assert (found["Ca"], found["Mg"], found["Si"]) == pytest.approx((1, 1, 2))


def test_ferric_iron_of_magnetite():
    two = ferric(cations(pd.DataFrame([FORMULAS["magnetite"][1], FORMULAS["chromite"][1]]), 4), 4, 3)
    assert list(two["Fe3"]) == pytest.approx([2, 0], abs=1e-9) and list(two["Fe2"]) == pytest.approx([1, 1])


def test_the_probe_table():
    assert list(mineral_of(PROBE)) == ["Feldspar", "Pyroxene", "Olivine", "Spinel", "Pyroxene", "Feldspar", "Garnet"]
    assert mostly_minerals(PROBE)


@pytest.mark.parametrize("rock", [
    dict(SiO2=50, TiO2=1.4, Al2O3=15.5, FeO=9.8, MnO=.17, MgO=7.8, CaO=11.6, Na2O=2.6, K2O=.1),      # a basalt
    dict(SiO2=72, TiO2=.2, Al2O3=14.5, FeO=1.5, MnO=.03, MgO=.4, CaO=1.5, Na2O=3.7, K2O=4.8),
    dict(SiO2=60, TiO2=.6, Al2O3=19, FeO=3.5, MnO=.1, MgO=.7, CaO=2, Na2O=6, K2O=6.5),
    dict(SiO2=46, TiO2=.4, Al2O3=4, FeO=11, MnO=.2, MgO=28, CaO=5, Na2O=.3, K2O=.05)])
def test_a_rock_is_no_mineral(rock):
    assert mineral_of(pd.DataFrame([rock])).isna().all() and not mostly_minerals(pd.DataFrame([rock]))


def test_the_published_rocks_are_no_minerals():
    from pathlib import Path
    from geochem import load
    for path in (Path(__file__).parents[1] / "examples" / "published").glob("*.csv"):
        assert path.name in ("matan_minerals.csv", "misti_volcano.csv", "kilauea_olivines.csv") or not mostly_minerals(load(path).canonical_df()), path.name


def test_corners_of_the_feldspars():
    fig = feldspar(pd.DataFrame([FORMULAS["anorthite"][1], FORMULAS["albite"][1], ideal(K2O=.5, Al2O3=.5, SiO2=3)]))
    assert points(fig) == pytest.approx(np.array([[.5, np.sqrt(3) / 2], [0, 0], [1, 0]]), abs=1e-9)


def test_corners_of_the_pyroxenes():
    fig = pyroxene(pd.DataFrame([FORMULAS["enstatite"][1], ideal(FeO=2, SiO2=2), FORMULAS["diopside"][1]]))
    assert points(fig) == pytest.approx(np.array([[0, 0], [1, 0], [.25, np.sqrt(3) / 4]]), abs=1e-9)
    assert {"Augite", "Pigeonite", "Diopside", "Hedenbergite", "Enstatite", "Ferrosilite"} <= {t.get_text() for t in fig.axes[0].texts}


def test_a_sodic_pyroxene_is_left_out():
    with pytest.raises(ValueError, match="No Ca-Mg-Fe pyroxene"):
        pyroxene(pd.DataFrame([ideal(Na2O=.5, Al2O3=.5, SiO2=2)]))


def test_spinels():
    table = pd.DataFrame([FORMULAS["chromite"][1], ideal(MgO=1, Al2O3=1), FORMULAS["magnetite"][1]])
    assert points(spinel_trivalent(table)) == pytest.approx(np.array([[.5, np.sqrt(3) / 2], [0, 0], [1, 0]]), abs=1e-9)
    assert points(spinel_cr_mg(table)) == pytest.approx(np.array([[0, 1], [1, 0]]), abs=1e-9)


def test_olivine_and_garnet():
    assert points(olivine(PROBE))[0] == pytest.approx([85.5, 0.25], abs=0.1)
    assert points(garnet(pd.DataFrame([FORMULAS["pyrope"][1], FORMULAS["grossular"][1]]))) == pytest.approx(np.array([[.5, np.sqrt(3) / 2], [1, 0]]), abs=1e-9)


@pytest.mark.parametrize("draw", [feldspar, garnet, olivine, pyroxene, spinel_cr_mg, spinel_trivalent])
def test_a_rock_table_is_refused(draw):
    with pytest.raises(ValueError, match="analyses of"):
        draw(pd.DataFrame([dict(SiO2=50, TiO2=1.4, Al2O3=15.5, FeO=9.8, MnO=.17, MgO=7.8, NiO=.01, Cr2O3=.02, CaO=11.6, Na2O=2.6, K2O=.1)]))


def test_cleaning_keeps_the_chromium_of_a_chromite():
    from geochem.quality import clean
    kept, report = clean(PROBE)
    assert kept["Cr2O3"][3] == 38.4 and not report.n_cells_nulled
    wrong, report = clean(PROBE.assign(Cr2O3=[0, 40, 0, 38.4, 0, 0, 0]))
    assert np.isnan(wrong["Cr2O3"][1]) and wrong["Cr2O3"][3] == 38.4


def test_calculated_from_minerals():
    from geochem.calculated import calculated
    found = calculated(PROBE)
    assert list(found["Mineral (calculated)"]) == list(mineral_of(PROBE)) and "TAS" not in found
    assert found["An"][0] == pytest.approx(67.7, abs=.3) and np.isnan(found["An"][1])
    assert found["Fo"][2] == pytest.approx(85.5, abs=.1) and found["Wo"][1] + found["En"][1] + found["Fs"][1] == pytest.approx(100)
    assert found["Cr#"][3] == pytest.approx(53.4, abs=.1)


def test_the_legend_names_only_what_is_drawn_and_colors_stay():
    every, few = feldspar(PROBE, group_col="Sample").axes[0], pyroxene(PROBE, group_col="Sample").axes[0]
    assert [t.get_text() for t in few.get_legend().get_texts()] == ["cpx", "opx"]
    both = PROBE.assign(Sample=["a", "b"] * 3 + ["a"])
    colors = [{c.get_label(): tuple(c.get_facecolor()[0]) for c in draw(both, group_col="Sample").axes[0].collections} for draw in (feldspar, pyroxene, garnet)]
    assert all(colors[0].get(k, v) == v for found in colors for k, v in found.items())
    assert len(every.get_legend().get_texts()) == 2


def test_the_formulas_are_those_of_the_laboratory():
    """1612 analyses of the USGS, with the mineral and the end members given by their authors."""
    from pathlib import Path
    from geochem import load
    from geochem.minerals import feldspar_shares, forsterite
    given = load(Path(__file__).parents[1] / "examples" / "published" / "matan_minerals.csv").canonical_df(keep=["Mineral phase", "XAn", "XAb", "XOr"])
    found = mineral_of(given)
    same = found == given["Mineral phase"].replace("Plagioclase", "Feldspar")
    assert found.notna().mean() > 0.99 and same[found.notna()].all()
    for share, column in zip([*feldspar_shares(given), forsterite(given)], ("XAn", "XAb", "XOr", "Fo")):
        apart = (share - pd.to_numeric(given[column], errors="coerce")).abs()
        assert apart.count() > 390 and apart.max() < 1.5          # their Fo counts Mn too


# ── Amphiboles, micas, chlorite: minerals with water ────────────────────────────

def hydrated(total=97.5, **formula):
    """wt% of the oxides of this formula, the rest of the total being water."""
    masses = {"Si": ("SiO2", 60.084), "Ti": ("TiO2", 79.866), "Al": ("Al2O3", 50.981), "Fe": ("FeO", 71.844), "Mn": ("MnO", 70.937), "Mg": ("MgO", 40.304),
              "Ca": ("CaO", 56.077), "Na": ("Na2O", 30.990), "K": ("K2O", 47.098)}
    row = {oxide: formula.get(e, 0) * m for e, (oxide, m) in masses.items()}
    return {k: v * total / sum(row.values()) for k, v in row.items()}


AMPHIBOLES = {
    "Tremolite": dict(Si=8, Mg=5, Ca=2), "Actinolite": dict(Si=8, Mg=3.5, Fe=1.5, Ca=2), "Ferro-actinolite": dict(Si=8, Mg=1, Fe=4, Ca=2),
    "Magnesiohornblende": dict(Si=7, Al=2, Mg=3, Fe=1, Ca=2), "Ferrohornblende": dict(Si=7, Al=2, Mg=1, Fe=3, Ca=2),
    "Tschermakite": dict(Si=6, Al=4, Mg=2.5, Fe=.5, Ca=2), "Ferrotschermakite": dict(Si=6, Al=4, Mg=.5, Fe=2.5, Ca=2),
    "Edenite": dict(Si=7, Al=1, Mg=4, Fe=1, Ca=2, Na=1), "Ferro-edenite": dict(Si=7, Al=1, Mg=1, Fe=4, Ca=2, Na=1),
    "Pargasite": dict(Si=6, Al=3, Mg=3, Fe=1, Ca=2, Na=.8, K=.2), "Ferropargasite": dict(Si=6, Al=3, Mg=1, Fe=3, Ca=2, Na=.8, K=.2)}
OTHERS = {"grunerite": ("Amphibole", dict(Si=8, Mg=1, Fe=6)), "phlogopite": ("Biotite", dict(Si=6, Al=2, Mg=5, Fe=1, K=1.8, Na=.2)),
          "annite": ("Biotite", dict(Si=5.6, Al=2.8, Ti=.3, Mg=1.5, Fe=3.5, K=1.9)), "muscovite": ("Muscovite", dict(Si=6.1, Al=5.7, Fe=.1, Mg=.1, K=1.8, Na=.2)),
          "phengite": ("Muscovite", dict(Si=6.8, Al=4.4, Mg=.5, Fe=.3, K=1.9))}


def test_minerals_with_water_are_recognized():
    table = pd.DataFrame([hydrated(**f) for f in AMPHIBOLES.values()] + [hydrated(95, **f) for _, f in OTHERS.values()]
                         + [hydrated(87, Si=5.6, Al=4.8, Mg=6, Fe=3.6)])
    assert minerals.mineral_of(table).tolist() == ["Amphibole"] * len(AMPHIBOLES) + [m for m, _ in OTHERS.values()] + ["Chlorite"]


def test_calcic_amphiboles_have_the_name_of_their_field():
    table = pd.DataFrame([hydrated(**f) for f in AMPHIBOLES.values()] + [hydrated(**OTHERS["grunerite"][1])])
    found = minerals.described(table)["Amphibole name"]
    names = [str(n).split(" / ")[0] for n in found]
    assert names[:-1] == list(AMPHIBOLES) and pd.isna(found.iloc[-1])


def test_a_pyroxene_stays_a_pyroxene():
    """Dry: its analysis comes to 100 %."""
    table = pd.DataFrame([hydrated(100, Si=2, Mg=1.4, Fe=.6), hydrated(99.6, Si=1.95, Al=.1, Mg=.95, Fe=.4, Ca=.6), hydrated(100, Si=2, Fe=1.8, Mg=.2)])
    assert minerals.mineral_of(table).tolist() == ["Pyroxene"] * 3


def test_a_basalt_is_no_hornblende():
    """They have nearly the same oxides."""
    rng = np.random.default_rng(1)
    usual = {"SiO2": (49, 2), "TiO2": (1.6, .6), "Al2O3": (15, 1.2), "FeO": (10.5, 1.2), "MnO": (.17, .02), "MgO": (8.5, 2), "CaO": (10.5, 1), "Na2O": (2.4, .5),
             "K2O": (.6, .4)}
    rocks = pd.DataFrame({k: rng.normal(m, s, 400).clip(.02) for k, (m, s) in usual.items()})
    for total in (97, 98.5, 100):
        assert not minerals.mostly_minerals(rocks.div(rocks.sum(axis=1), axis=0) * total)


def test_places_of_the_amphiboles_and_of_the_dark_micas():
    from geochem.diagrams import amphibole, dark_mica
    low, high = amphibole(pd.DataFrame([hydrated(**f) for f in AMPHIBOLES.values()])).axes

    def dots(ax):
        places = np.concatenate([np.ma.filled(c.get_offsets(), np.nan) for c in ax.collections])
        return places[np.isfinite(places).all(axis=1)]

    assert np.allclose(sorted(set(dots(low)[:, 0].round(2))), [6, 7, 8]) and len(dots(low)) == 7 and len(dots(high)) == 4
    ax = dark_mica(pd.DataFrame([hydrated(95, **f) for _, f in list(OTHERS.values())[1:]])).axes[0]
    places = dots(ax)
    assert np.allclose(places[:2], [(1 / 6, 1), (.7, 1.2)], atol=.03) and len(places) == 2
    with pytest.raises(ValueError, match="calcic"):
        amphibole(pd.DataFrame([hydrated(**OTHERS["grunerite"][1])]))


def test_one_legend_for_the_two_panels_of_the_amphiboles(recwarn):
    from geochem.diagrams import amphibole
    names = ["Actinolite", "Ferrohornblende", "Tremolite"]
    fig = amphibole(pd.DataFrame([dict(hydrated(**AMPHIBOLES[n]), Group=n) for n in names]), "Group")
    seen = [t.get_text() for box in [*fig.legends, *(ax.get_legend() for ax in fig.axes)] if box for t in box.get_texts()]
    assert sorted(seen) == sorted(names) and not recwarn.list


def test_a_probe_that_gives_the_elements():
    """Si, Al… in wt%, oxygen by difference: in ppm once read."""
    oxides = pd.DataFrame([hydrated(95, **OTHERS["muscovite"][1]), hydrated(**AMPHIBOLES["Actinolite"]), FORMULAS["anorthite"][1]]).fillna(0)
    per_oxide = {"SiO2": ("Si", 28.085), "Al2O3": ("Al", 2 * 26.982), "FeO": ("Fe", 55.845), "MgO": ("Mg", 24.305), "CaO": ("Ca", 40.078), "Na2O": ("Na", 2 * 22.990),
                 "K2O": ("K", 2 * 39.098)}
    elements = pd.DataFrame({e: oxides[o] * m / MASS[o] * 1e4 for o, (e, m) in per_oxide.items()})
    assert mineral_of(elements).tolist() == ["Muscovite", "Amphibole", "Feldspar"]
    assert mineral_of(elements.drop(columns="Si")).isna().all()
