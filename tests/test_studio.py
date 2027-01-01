"""Le site (web/) : ce que la page demande à Python, sans le navigateur."""
import csv
import io
import json
import re
import subprocess
import sys
import zipfile
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import to_rgb
from PIL import Image

import geochem
from geochem.aliases import ALIASES
from geochem.catalog import DIAGRAMS, FAMILIES, FILL_LABELS, RENAMED, SHAPE_LABELS
from geochem.diagrams.normalization import CHONDRITE_MCDONOUGH1995
from geochem.diagrams.standards import REE_STANDARDS, SPIDER_STANDARDS, STANDARDS
from geochem.markers import FILLS, SHAPES
from geochem.recognizer import _recognize_table
from stress_test import _load, gen_datasets

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
import accueil                                                            # noqa: E402
from studio import CONCORDIAS, EXAMPLES, LOOKS, MINERALS, OPTIONS, RECOGNIZED, ROCK_PLACES, SIGNAL as studio_signal, HAFNIUM, SPECTRUM, Studio, clean_settings, rocks as rock_patterns, symbols            # noqa: E402
from studio import ACROSS, AL_MG, ARGON_ISOCHRON, ARGON_SPECTRUM, COOLING, HYDROGEN, OXYGEN, OXYGEN_MG            # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def rocks():
    data = geochem.load(ROOT / "examples" / "sample_data.csv")
    return Studio(data, data.canonical_df(keep=data.unknown))


@pytest.fixture(scope="module")
def zircons():
    return Studio.example("zircons")


def table(text, name="t.csv"):
    return Studio.read(name, text.encode())


def drawn(studio, name, **settings):
    """The customized figure, instead of its file."""
    kept = []
    with patch("studio.plt.close", kept.append):
        studio.draw(name, {**studio.settings, **settings}, "png", 50)
    return kept[0]


# ── Ouverture d'un tableau ────────────────────────────────────────────────────

def test_every_shape_and_fill_has_a_french_name():
    assert set(SHAPE_LABELS.values()) == set(SHAPES) and set(FILL_LABELS.values()) == set(FILLS)


def test_the_page_gets_plain_json(rocks, zircons):
    for studio in (rocks, zircons):
        assert json.loads(json.dumps(studio.describe())) == studio.describe()


def test_the_example_opens_on_a_figure_it_can_draw(rocks, zircons):
    assert rocks.describe()["first"] == "TAS" and rocks.settings["group"] == "Rock_type"
    assert "Oxybarométrie" in zircons.describe()["first"] and zircons.settings["group"] == "Période"


def _order(studio) -> list[str]:
    return list(dict.fromkeys(d["family"] for d in studio.describe()["diagrams"]))


def test_what_the_table_is_for_comes_first(rocks, zircons):
    assert _order(rocks) == FAMILIES and _order(rocks)[0] == "Classification des roches"
    assert _order(zircons)[0] == "Fertilité et gisements" and sorted(_order(zircons)) == sorted(FAMILIES)
    assert _order(Studio.example("caucasus"))[0] == "Datation"
    assert _order(Studio.example("yucatan"))[0] == "Environnement : eaux"


def test_soil_figures_are_not_for_mineral_grains(rocks, zircons):
    def soils(studio):
        return {d["why"] for d in studio.describe()["diagrams"] if d["family"] == "Environnement : sols et sédiments"}
    for studio in (zircons, *map(Studio.example, ("taurus", "anshan", "caucasus"))):
        assert soils(studio) == {"Réservé aux sols et aux sédiments"}
    assert None in soils(rocks) and None in soils(Studio.example("stockholm"))


def test_a_family_stays_in_one_piece(rocks):
    """What asks the same question is together, on the page and in the archive."""
    families = [d["family"] for d in rocks.describe()["diagrams"]]
    assert [f for i, f in enumerate(families) if i == 0 or families[i - 1] != f] == FAMILIES
    of = {name: family for name, (_, family, _) in DIAGRAMS.items()}
    assert of["Sr-Nd"] == of["Zr vs Nb"] == "Source du magma"
    assert of["Th/Yb vs Nb/Yb (Pearce)"] == of["Contexte des granites (Nb, Y)"] == "Contexte tectonique"
    assert of["Isochrone Rb-Sr"] == of["Concordia U-Pb (Wetherill)"] == "Datation"


def test_figures_renamed_keep_their_settings():
    assert set(RENAMED.values()) <= set(DIAGRAMS) and not set(RENAMED) & set(DIAGRAMS)


def test_the_reading_is_reported():
    d = table("Analyte Symbol,SiO2,Na2O,K2O,Truc\nDetection Limit,0.01,0.01,0.01,\n"
              "R1,55.1,3.2,<0.01,a\nR2,61.3,3.5,2.1,b\n").describe()
    assert d["rows"] == 2 and any("Detection Limit" in n for n in d["notes"])
    assert [c["name"] for c in d["columns"]] == ["Sample", "SiO2", "Na2O", "K2O", None]


@pytest.mark.parametrize("name, text", [("t.csv", "nom,lieu\nx,y\n"), ("t.xlsx", "pas un classeur")])
def test_an_unreadable_file_is_explained(name, text):
    with pytest.raises(ValueError, match="^(Aucune colonne|Impossible)"):
        table(text, name)


@pytest.mark.parametrize("name, rows, group, families", [
    ("grand_canyon", 31, "Group", {"Classification des roches", "Évolution du magma", "Terres rares et multi-éléments", "Source du magma"}),
    ("arizona", 526, "Rock_type", {"Classification des roches"}),
    ("oman", 66, "Rock_type", {"Classification des roches", "Terres rares et multi-éléments"}),
])
def test_published_examples(name, rows, group, families):
    studio = Studio.example(name)
    d = studio.describe()
    assert d["rows"] == rows and d["settings"]["group"] == group and d["first"] == "TAS"
    assert families <= {x["family"] for x in d["diagrams"] if not x["why"]}
    assert all(x["why"] is None for x in d["diagrams"] if x["family"] in families and x["name"] not in (*CONCORDIAS, SPECTRUM, HAFNIUM))
    assert studio.why_not("Sr/Y vs (La/Yb)N", studio.settings) is None
    assert studio.draw("TAS", {}, "png", 50).startswith(b"\x89PNG")


def test_a_sample_without_a_name_does_not_stop_the_page():
    """The page reads strict JSON: a single NaN and the table never opened."""
    studio = table("Sample,Pluton,SiO2,Na2O,K2O\nA,X,50,2,1\n,X,55,3,1\nC,,60,3,-2\n")
    d = studio.describe({"impossible": True})
    json.dumps(d, allow_nan=False)
    assert d["samples"] == ["A", "C"] and d["cleaning"]["cells"] == 1
    figure = drawn(studio, "TAS", names=True)
    assert "nan" not in {t.get_text() for ax in figure.axes for t in ax.texts}


@pytest.mark.parametrize("name", ["grand_canyon", "arizona", "oman", "zircons", "taurus"])
def test_examples_are_strict_json(name):
    json.dumps(Studio.example(name).describe(), allow_nan=False)


def test_initial_ratios_on_the_site():
    canyon = Studio.example("grand_canyon")
    assert canyon.describe()["initial"] == {"value": None, "column": "Il manque Age", "given": [], "report": None}
    d = canyon.describe({"age": 1750})
    assert d["settings"]["age"] == 1750
    assert d["initial"]["report"] == {"done": 25, "total": 25, "low": 6}
    assert "1750 Ma" in drawn(canyon, "Sr-Nd", age=1750).axes[0].get_title()
    assert canyon.describe({"age": -3})["settings"]["age"] is None
    json.dumps(d, allow_nan=False)


def test_initial_ratios_with_the_ages_of_the_table():
    dated = table("Sample,Age (Ma),87Sr/86Sr,143Nd/144Nd,Rb,Sr,Sm,Nd\nA,100,0.71,0.5125,50,300,5,20\nB,,0.72,0.5126,60,300,5,20\n")
    d = dated.describe({"age_column": True, "age": 300})
    assert d["initial"]["column"] is None and d["initial"]["report"] == {"done": 1, "total": 2, "low": 0}
    assert "300" not in drawn(dated, "Sr-Nd", age_column=True, age=300).axes[0].get_title()
    without = table("Sample,87Sr/86Sr,143Nd/144Nd,Sr\nA,0.71,0.5125,300\nB,0.72,0.5126,300\n")
    d = without.describe({"age": 300, "age_column": True})
    assert d["initial"]["value"] == "Il manque Rb, Sm, Nd"
    assert d["settings"]["age"] is None and d["settings"]["age_column"] is False
    assert without.why_not("Sr-Nd", without.usable({"age": 300})) is None      # the measured figure stays
    already = table("Sample,(87Sr/86Sr)i,εNd(t)\nA,0.704,2\nB,0.705,3\n").describe()
    assert already["initial"]["given"] == ["87Sr/86Sr", "eNd"]


def test_an_age_that_reaches_no_sample_is_explained():
    rocks = table("Sample,Age,87Sr/86Sr,143Nd/144Nd,Rb,Sr,Sm,Nd\nA,100,0.71,0.5125,,300,5,20\nB,,0.72,0.5126,60,300,5,20\n")
    settings = rocks.usable({"age_column": True})
    assert "initiaux" in rocks.why_not("Sr-Nd", settings)
    assert rocks.why_not("Sr-Nd", rocks.usable({})) is None


def test_isochrons_on_the_site():
    micas = Studio.example("arizona_micas")
    d = micas.describe()
    assert d["settings"]["group"] == "Sample" and d["settings"]["iso_by_group"] is True
    assert d["first"] == "Isochrone Rb-Sr" and d["errors_given"] == {"Isochrone Rb-Sr": True}
    assert "TLAZ87: 45.3" in drawn(micas, "Isochrone Rb-Sr").axes[0].texts[0].get_text()
    assert "Sm" in micas.why_not("Isochrone Sm-Nd", micas.usable({}))
    canyon = Studio.example("grand_canyon")
    assert canyon.describe()["errors_given"] == {"Isochrone Rb-Sr": False, "Isochrone Sm-Nd": False}
    wide = drawn(canyon, "Isochrone Rb-Sr", iso_x=20).axes[0].texts[0].get_text()
    assert wide != drawn(canyon, "Isochrone Rb-Sr", iso_x=1).axes[0].texts[0].get_text()


WETHERILL, TERA = CONCORDIAS


def said_on(fig):
    return "\n".join(t.get_text() for t in fig.axes[0].texts)


def every_word(fig):
    return "\n".join(t.get_text() for ax in fig.axes for t in ax.texts)


def test_concordias_on_the_site():
    zircons = Studio.example("anshan")
    d = zircons.describe()
    assert d["first"] == WETHERILL and d["errors_given"] == {WETHERILL: True, TERA: True} and d["upb_unsaid"] is False
    assert d["settings"]["group"] == "Sample" and d["settings"]["iso_by_group"] is True and d["settings"]["size"] == 12
    for name in (WETHERILL, TERA):
        said = said_on(drawn(zircons, name))
        assert "24AS01: 1557 ± 291 and 3815 ± 15 Ma" in said and "24AS06" in said
        assert "Ma" not in said_on(drawn(zircons, name, upb_fit=None))
        assert len(zircons.show(name, zircons.settings)[1]["points"]) == 49


UPB = "Sample,206Pb/238U{0},207Pb/206Pb{0}\n" + "".join(f"Z{i},{x},{e},{y},{f}\n" for i, (x, e, y, f) in enumerate(
    [(.0912, .0009, .0589, .0004), (.0915, .0009, .0592, .0004), (.0909, .0009, .0588, .0004)]))


def test_errors_of_ages_that_do_not_say_their_level():
    """« ± » alone: 1σ by default, and the page asks."""
    text = UPB.replace("206Pb/238U{0},207Pb/206Pb{0}", "206Pb/238U,±,207Pb/206Pb,±")
    dated = table(text)
    assert dated.describe()["upb_unsaid"] is True
    one, two = (said_on(drawn(dated, WETHERILL, errors_read=n)) for n in (1, 2))
    assert one != two and "Concordia age = 56" in one and "Concordia age = 56" in two
    for level, found in ((1, one), (2, two)):           # as if the header had said it
        written = table(text.replace(",±", f",{level}σ"))
        assert written.describe()["upb_unsaid"] is False
        assert said_on(drawn(written, WETHERILL)) == found


def test_assumed_errors_of_the_ages():
    dated = table("Sample,206Pb/238U,207Pb/206Pb\nA,0.0912,0.0589\nB,0.0915,0.0592\nC,0.0909,0.0588\n")
    assert dated.describe()["errors_given"] == {WETHERILL: False, TERA: False}
    assert said_on(drawn(dated, TERA, upb_68=10)) != said_on(drawn(dated, TERA))
    alone = table("Sample,206Pb/238U,SiO2\nA,0.0912,60\nB,0.0915,61\n")
    assert "deux rapports U-Pb" in alone.why_not(WETHERILL, alone.usable({}))


def test_why_there_is_no_isochron():
    initial = table("Sample,87Rb/86Sr,(87Sr/86Sr)i\nA,1,0.705\nB,2,0.705\nC,3,0.705\n")
    assert "mesuré" in initial.why_not("Isochrone Rb-Sr", initial.usable({}))
    few = table("Sample,Unit,87Rb/86Sr,87Sr/86Sr\nA,X,1,0.705\nB,X,2,0.706\nC,Y,3,0.707\n")
    assert few.why_not("Isochrone Rb-Sr", few.usable({"group": "Unit"})) is None
    assert "3 analyses" in few.why_not("Isochrone Rb-Sr", few.usable({"group": "Unit", "iso_by_group": True}))
    hidden = table("Sample,Unit,87Rb/86Sr,87Sr/86Sr\nA,X,1,0.705\nB,X,2,0.706\nC,,3,0.707\n")
    assert "3 analyses" in hidden.why_not("Isochrone Rb-Sr", hidden.usable({"group": "Unit"}))


def test_a_group_column_colors_the_points_at_once():
    assert table("Sample,Group,SiO2,MgO\nA,X,50,5\nB,Y,60,3\n").settings["group"] == "Group"
    assert table("Sample,Année,SiO2,MgO\nA,X,50,5\nB,Y,60,3\n").settings["group"] is None


def test_every_example_is_credited():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    credits = (ROOT / "examples" / "published" / "README.md").read_text(encoding="utf-8")
    dois = re.findall(r"https://doi.org/(10\.\S+)", credits)
    assert len(dois) == 14 and all(f"https://doi.org/{doi}" in page for doi in dois)
    assert set(accueil.SHOWN) == {
        "grand_canyon", "arizona", "oman", "arizona_micas", "anshan", "caucasus", "zircons", "stockholm", "yucatan", "taurus", "matan", "svalbard", "misti", "kilauea", "butte"}
    for name in ("grand_canyon", "arizona", "oman", "arizona_micas", "anshan", "caucasus", "zircons", "stockholm", "yucatan", "taurus", "matan", "svalbard", "misti", "kilauea", "butte"):
        assert name in (ROOT / "web" / "site.js").read_text(encoding="utf-8")


# ── Feuilles d'un classeur ────────────────────────────────────────────────────

@pytest.fixture
def workbook():
    out = io.BytesIO()
    with pd.ExcelWriter(out) as writer:
        for name, rows in {
            "Roches": {"Sample": ["A1", "A2"], "SiO2": [55.1, 61.3], "Na2O": [3.2, 3.5], "K2O": [1.1, 2.1]},
            "Olivine": {"Sample": ["o1", "o2", "o3"], "SiO2": [40.1, 40.3, 40.2], "MgO": [48, 47, 46]},
            "Plomb": {"Sample": ["z1"], "Pb": ["n.d."]},
        }.items():
            pd.DataFrame(rows).to_excel(writer, sheet_name=name, index=False)
    return Studio.read("t.xlsx", out.getvalue())


def test_the_sheet_can_be_changed(workbook):
    d = workbook.describe()
    assert d["sheet"] == "Roches" and d["sheets"] == ["Roches", "Olivine", "Plomb"] and d["first"] == "TAS"
    olivine = workbook.on_sheet("Olivine")
    assert olivine.describe()["rows"] == 3 and olivine.describe()["sheet"] == "Olivine"
    assert olivine.on_sheet("Roches").describe()["rows"] == 2


def test_a_sheet_without_any_diagram_is_refused(workbook):
    with pytest.raises(ValueError, match="Plomb.*aucun diagramme"):
        workbook.on_sheet("Plomb")


def test_several_files_are_one_table():
    header = "Sample,Zr ppm,La ppm,Sr ppm\n"
    runs = Studio.read_together([("run1.csv", (header + "A,100,10,5\nB,110,12,6\n").encode()), ("run2.csv", (header + "C,200,20,7\n").encode())])
    d = runs.describe()
    assert d["rows"] == 3 and d["sheets"] == [] and d["settings"]["group"] == "Fichier" and [g["name"] for g in d["groups"]] == ["run1", "run2"]
    assert [c["raw"] for c in d["columns"]] == ["Sample", "Zr ppm", "La ppm", "Sr ppm"]
    assert d["origins"] == ["run1.csv", "run1.csv", "run2.csv"] and d["origin"] == "Fichier" and d["lines"] == [2, 3, 2]
    changed, settings = runs.read_as({"Sr ppm": {"name": "Rb", "unit": "ppm"}}, d["settings"])
    assert changed.describe(settings)["origins"] == d["origins"] and "Rb" in changed.df


def test_files_without_names_are_told_apart():
    runs = Studio.read_together([(f"r{i}.csv", f"Zr ppm,La ppm\n{100 + i},10\n{120 + i},9\n".encode()) for i in range(2)])
    assert runs.describe()["names"] == ["r0.csv, ligne 2", "r0.csv, ligne 3", "r1.csv, ligne 2", "r1.csv, ligne 3"]


def test_a_single_file_keeps_its_sheets(workbook):
    alone = Studio.read_together([workbook.source])
    assert alone.describe()["sheets"] == ["Roches", "Olivine", "Plomb"] and alone.on_sheet("Olivine").describe()["rows"] == 3


def test_files_that_cannot_be_read_together():
    with pytest.raises(ValueError, match="x.csv"):
        Studio.read_together([("x.csv", b""), ("y.csv", b"hello\n")])


def test_the_sheets_together():
    out = io.BytesIO()
    with pd.ExcelWriter(out) as writer:
        for name, first in (("North", 0), ("South", 5)):
            pd.DataFrame({"Sample": [f"{name}{i}" for i in range(3)], "SiO2": [55 + first + i for i in range(3)], "Na2O": 3.0, "K2O": 2.0}).to_excel(
                writer, sheet_name=name, index=False)
    both = Studio.read("t.xlsx", out.getvalue())
    d = both.describe()
    assert d["sheet"] == "*" and d["together"] == ["North", "South"] and d["settings"]["group"] == "Feuille" and d["origin"] == "Feuille"
    north = both.on_sheet("North").describe()
    assert north["rows"] == 3 and north["origins"] == [] and north["together"] == ["North", "South"]
    assert both.on_sheet("North").on_sheet("*").describe()["rows"] == 6


def test_a_csv_has_no_sheet_to_choose(rocks):
    assert rocks.describe()["sheets"] == []


# ── Liste des diagrammes ──────────────────────────────────────────────────────

def test_the_list_says_what_is_missing(zircons):
    missing = {d["name"]: d["why"] for d in zircons.describe()["diagrams"] if d["why"]}
    assert missing["TAS"] == "Il manque SiO2, Na2O, K2O"
    assert missing["Sr/Y vs Y"] == "Il manque Sr"
    assert missing["Th/Yb vs Nb/Yb (Pearce)"] == "Réservé aux roches totales"
    assert missing["AFM"] == "Il manque Na2O, K2O, MgO, fer total"
    assert not [w for w in missing.values() if "required" in w.lower()]


@pytest.mark.parametrize("name, payload, options", gen_datasets(), ids=lambda v: v if isinstance(v, str) else "")
def test_the_list_agrees_with_the_drawing(name, payload, options):
    """The list is made without drawing: it must not promise a figure that fails, nor hide one."""
    df = _load(payload, options)
    studio = Studio(geochem.RecognizedDataset(df=df), df)
    for diagram in DIAGRAMS:
        try:
            with patch("matplotlib.figure.Figure.savefig"):       # the slow part, tested elsewhere
                studio.draw(diagram, studio.settings)
            possible = True
        except ValueError:
            possible = False
        assert (studio.why_not(diagram, studio.settings) is None) == possible, diagram


# ── Réglages ──────────────────────────────────────────────────────────────────

def test_group_settings_reach_the_figure(rocks):
    fig = drawn(rocks, "TAS", groups={"Basalt": {"color": "#123456", "alpha": 0.5}}, fill="ring")
    basalt = next(c for c in fig.axes[0].collections if c.get_label() == "Basalt")
    assert plt.matplotlib.colors.to_hex(basalt.get_facecolor()[0]) == "#123456"


def test_default_colors_are_announced(rocks):
    groups = {g["name"]: g for g in rocks.describe()["groups"]}
    assert list(groups) == sorted(groups)
    assert groups["Andesite"]["color"] == "#000000" and groups["Basalt"]["shape"] == "s"


def test_palette_changes_the_default_colors(rocks):
    groups = rocks.groups({**rocks.settings, "palette": "Tol bright"})
    assert groups[0]["color"] == "#4477AA"


def test_a_title_belongs_to_one_diagram(rocks):
    titles = {"titles": {"TAS": "Mon titre"}}
    assert drawn(rocks, "TAS", **titles).axes[0].get_title() == "Mon titre"
    assert drawn(rocks, "AFM", **titles).axes[0].get_title() != "Mon titre"


def test_names_on_the_points(rocks):
    texts = lambda **s: [t.get_text() for t in drawn(rocks, "TAS", **s).axes[0].texts]
    assert "GE-01" not in texts()
    assert {"GE-01", "GE-08"} <= set(texts(names=True))
    some = texts(names=True, named=["GE-03"])
    assert "GE-03" in some and "GE-01" not in some


def test_a_crowd_is_not_named_all_at_once(zircons):
    name = zircons.describe()["first"]
    few, all_ = (len(drawn(zircons, name, names=on).axes[0].texts) for on in (False, True))
    assert few == all_


def test_elements_and_axes_of_the_statistics(rocks):
    fig = drawn(rocks, "Boîtes à moustaches", elements=["Sr", "Y"])
    assert sum(ax.get_visible() and bool(ax.get_title()) for ax in fig.axes) == 2
    ax = drawn(rocks, "Densité de points (2D)", density_x="Zr", density_y="Nb").axes[0]
    assert "Zr" in ax.get_xlabel() and "Nb" in ax.get_ylabel()


def test_cleaning_changes_the_list():
    text = "Sample,SiO2,Na2O,K2O\nA,55,-3,2\nB,60,3,2\nC,61,3,2\n"
    studio = table(text)
    cleaning = {**studio.settings, "impossible": True}
    assert studio.describe(cleaning)["cleaning"]["cells"] == 1
    assert studio.describe()["cleaning"] is None


def test_odd_values_are_named_in_french():
    text = "Sample,SiO2,Na2O,K2O,MgO\nA,55,-3,2,1\nB,60,3,2,1\nC,61,3,2,1\n"
    studio = table(text)
    cleaning = {**studio.settings, "impossible": True, "totals": True}
    flags = studio.describe(cleaning)["cleaning"]["flags"]
    assert ["A", 2, "Na2O", "-3.0", "valeur impossible"] in flags
    assert ["B", 3, "Total", "66.0", "total des oxydes hors de 95 à 105 %"] in flags


def test_a_file_that_is_not_a_workbook_is_said_in_french():
    with pytest.raises(ValueError, match="n'est pas un vrai classeur Excel"):
        table("\0\x01pas un classeur", "t.xlsx")


def test_a_damaged_settings_file_keeps_what_is_valid(rocks):
    kept = clean_settings({"size": 90, "alpha": "beaucoup", "fill": "rayé", "palette": [], "inconnu": 1,
                           "groups": {"Basalt": {"color": "rouge", "shape": "s"}, "Dacite": 3},
                           "group": "absent", "titles": {"TAS": 4}, "elements": ["Sr", "Xx"]}, rocks.settings, rocks.df)
    assert kept == {**rocks.settings, "size": 90, "groups": {"Basalt": {"shape": "s"}}, "elements": ["Sr"]}
    assert clean_settings(["pas", "un", "dict"], rocks.settings, rocks.df) == rocks.settings


def test_the_figure_ignores_unusable_settings(rocks):
    assert rocks.draw("TAS", {"size": "x"}, "png", 30).startswith(b"\x89PNG")


# ── Fichiers ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("fmt, start", [("pdf", b"%PDF"), ("svg", b"<?xml"), ("eps", b"%!PS")])
def test_file_formats(rocks, fmt, start):
    assert rocks.draw("TAS", rocks.settings, fmt, 72).startswith(start)


def test_all_figures_in_one_zip(rocks):
    seen = []
    data = rocks.archive({**rocks.settings, "formats": ["png"], "dpi": 72}, lambda i, n: seen.append((i, n)))
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    assert len(names) == 53 + 5 == len(set(names))
    assert {"a_citer.txt", "resume_par_groupe.csv", "legendes_et_methode.txt", "captions_and_methods.txt"} <= set(names) and "valeurs_calculees.csv" in names and "Roches_magmatiques/TAS.png" in names
    assert all(n.isascii() for n in names) and seen[-1] == (53, 53)


def test_the_symbols_can_be_seen():
    assert symbols().startswith(b"\x89PNG")


def test_the_page_loads_scipy_for_the_figures_that_need_it():
    worker = (Path(accueil.__file__).parent / "worker.js").read_text(encoding="utf-8")
    named = {rule for rule in re.findall(r"/(\^[^/]+)/\.test\(name\)", worker)}
    needing = {name for name, (_, family, _) in DIAGRAMS.items() if family == "Datation"} | {"Dendrogramme", DURATION}
    assert len(named) == 1 and {n for n in DIAGRAMS if re.search(*named, n)} == needing


def test_scipy_is_only_needed_by_the_dendrogram_and_the_ages(rocks):
    """The page loads scipy (the heaviest package) for these diagrams alone."""
    with patch.dict(sys.modules, {"scipy": None, "scipy.cluster.hierarchy": None}):
        for name in DIAGRAMS:
            if rocks.why_not(name, rocks.settings) is None and name != "Dendrogramme" and DIAGRAMS[name][1] != "Datation":
                with patch("matplotlib.figure.Figure.savefig"):
                    rocks.draw(name, rocks.settings)


# ── Première page ─────────────────────────────────────────────────────────────

def test_the_first_page_shows_the_tables_as_they_are():
    """After a change in an example: python web/accueil.py"""
    assert (ROOT / "web/exemples.js").read_text(encoding="utf-8") == accueil.script()


@pytest.mark.parametrize("name", accueil.SHOWN)
def test_each_example_of_the_first_page(name):
    """Its figure can be drawn, and the columns in yellow are recognized."""
    example = Studio.example(name)
    assert example.why_not(accueil.SHOWN[name][1], example.settings) is None
    assert set(accueil.SHOWN[name][3]) <= {c["raw"] for c in example.describe()["columns"] if c["used"]}


# ── Mise en ligne ─────────────────────────────────────────────────────────────

@pytest.mark.skipif(sys.platform == "win32", reason="needs sh and tar")
def test_the_build_publishes_every_file_the_page_needs(tmp_path):
    command = json.loads((ROOT / "vercel.json").read_text())["buildCommand"]
    assert command == "sh web/build.sh public"            # Vercel refuses more than 256 characters
    subprocess.run(["sh", "web/build.sh", str(tmp_path)], cwd=ROOT, check=True)
    pages = "".join((tmp_path / f).read_text(encoding="utf-8")
                    for f in ("index.html", "site.css", "site.js", "exemples.js", "worker.js"))
    needed = set(re.findall(r"""["'(](?:\./)?([\w-]+\.(?:css|js|json|svg|png|woff2|tar\.gz))["')]""", pages)) - {"style_geochem.json"}     # the settings the visitor saves
    assert needed == {"site.css", "site.js", "exemples.js", "work.js", "worker.js", "logo.svg", "logo.png", "english.js", "english.json",
                      "archivo.woff2", "app.tar.gz"}
    assert needed | {"partage.png"} <= {f.name for f in tmp_path.iterdir()}      # the last one is asked by other sites
    assert {f.stem for f in (tmp_path / "vues").iterdir()} == set(accueil.SHOWN)


@pytest.mark.skipif(sys.platform == "win32", reason="needs sh and tar")
def test_the_published_python_runs_on_its_own(tmp_path):
    subprocess.run(["sh", "web/build.sh", str(tmp_path)], cwd=ROOT, check=True)
    subprocess.run(["tar", "xzf", "app.tar.gz"], cwd=tmp_path, check=True)
    code = ("import sys; sys.path.insert(0, 'web'); import studio;"
            "print([studio.Studio.example(e).describe()['first'] for e in ('grand_canyon', 'arizona', 'oman', 'zircons')], studio.ROOT)")
    run = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", code], cwd=tmp_path, capture_output=True,
                         text=True, encoding="utf-8")
    assert run.stdout.count("TAS") == 3 and str(tmp_path) in run.stdout, run.stderr


# ── What is under the mouse ─────────────────────────────────────────────────────

def pixels(png):
    return plt.imread(io.BytesIO(png))[..., :3]


@pytest.mark.parametrize("name", ["TAS", "AFM", "Pb-Pb", "Harker (oxydes vs SiO₂)", "Matrice de nuages",
                                  "Isochrone Rb-Sr"])
def test_each_sample_is_where_the_page_says(name):
    """The color of its group is under each announced place."""
    rocks = Studio.example("grand_canyon")
    settings = {**rocks.settings, "outline_width": 0, "legend_loc": "upper right"}
    png, places = rocks.show(name, settings, 110)
    picture, groups = pixels(png), {g["name"]: g["color"] for g in rocks.groups(settings)}
    height, width = picture.shape[:2]
    group_of = rocks.describe(settings)["group_of"]
    seen = [np.abs(picture[int(y * height), int(x * width)] - to_rgb(groups[group_of[row]])).max() < 0.02
            for x, y, row, *_ in places["points"]]
    assert len(seen) > 20 and np.mean(seen) > 0.75          # the others are under another point


def test_the_page_can_say_who_is_a_point(rocks):
    _, places = rocks.show("TAS", rocks.settings, 80)
    assert places["panels"] == [["SiO₂ (wt%)", "Na₂O + K₂O (wt%)"]]
    df = rocks.df
    assert rocks.describe()["names"] == list(df["Sample"].astype(str))
    for x, y, row, panel, vx, vy, *_ in places["points"]:
        assert vx == pytest.approx(df["SiO2"].iloc[row]) and 0 < x < 1 and 0 < y < 1 and panel == 0
    harker = rocks.show("Harker (oxydes vs SiO₂)", rocks.settings, 80)[1]["panels"]
    used = {p[3] for p in rocks.show("Harker (oxydes vs SiO₂)", rocks.settings, 80)[1]["points"]}
    assert {harker[i][0] for i in used} == {"SiO₂ (wt%)"}            # written under the last row only
    assert rocks.show("AFM", rocks.settings, 80)[1]["panels"] == [None]      # no axes to read there
    assert rocks.show("Violons", rocks.settings, 80)[1]["points"] == []


def test_the_curves_of_a_spider_can_be_pointed_at(rocks):
    places = rocks.show("Terres rares, chondrite (McDonough & Sun)", rocks.settings, 80)[1]
    elements = places["panels"][0][2]
    assert elements[0] == "La"
    row, x, value = next((p[2], p[4], p[5]) for p in places["points"] if p[2] == 3 and p[4] == 0)
    assert value == pytest.approx(rocks.df["La"].iloc[3] / CHONDRITE_MCDONOUGH1995["La"], rel=1e-3)


def test_the_normalization_can_be_chosen(rocks):
    ree, spider = "Terres rares, autre normalisation", "Spider, autre normalisation"
    for name, key, standard in [(ree, "norm_ree", "NASC_Gromet1984"), (spider, "norm_spider", "OIB_Sun1989")]:
        s = rocks.settings | {key: standard}
        assert rocks.why_not(name, s) is None
        places = rocks.show(name, s, 80)[1]
        row, value = next((p[2], p[5]) for p in places["points"] if p[4] == 0)
        first = places["panels"][0][2][0]
        assert value == pytest.approx(rocks.df[first].iloc[row] / STANDARDS[standard].values[first], rel=1e-3)
    assert rocks.why_not(ree, rocks.settings | {"norm_ree": "PAAS_McLennan1989"}) is None


def test_a_file_cannot_ask_for_an_unknown_normalization(rocks):
    s = clean_settings({"norm_ree": "MORB_Pearce1983", "norm_spider": "nothing"}, rocks.settings, rocks.df)
    assert (s["norm_ree"], s["norm_spider"]) == ("PAAS_McLennan1989", "CI_Palme2014")


def test_every_normalization_is_offered_with_its_source():
    for key, usable in [("norm_ree", REE_STANDARDS), ("norm_spider", SPIDER_STANDARDS)]:
        offered = OPTIONS["standards"][key]
        assert [k for _, sets in offered for k, *_ in sets] == usable
        assert all(len(s) == 3 and s[2] for _, sets in offered for s in sets)


def test_a_spider_says_when_the_chosen_set_misses_the_elements():
    given = table("Sample,La,Eu,Gd\nA,1,2,3\nB,2,3,4\n")
    name = "Spider, autre normalisation"
    assert given.why_not(name, given.settings) is None
    assert "éléments" in given.why_not(name, given.settings | {"norm_spider": "MORB_Pearce1983"})


FOUR = "Sample,SiO2,MgO\nA,-5,1\nB,50,5\nC,60,3\nD,55,4\n"


def shown_rows(studio, settings, name="Harker (oxydes vs SiO₂)"):
    return {p[2] for p in studio.show(name, settings, 80)[1]["points"]}


def test_the_places_give_the_rows_of_the_opened_table():
    dirty = table(FOUR)
    assert shown_rows(dirty, {}) == {0, 1, 2, 3}
    assert shown_rows(dirty, {"impossible": True, "drop": True}) == {1, 2, 3}
    assert shown_rows(dirty, {"impossible": True, "drop": True, "points": {"2": {"removed": True}}}) == {1, 3}


# ── One sample chosen on the figure ─────────────────────────────────────────────

def test_a_sample_is_found_back_in_its_file():
    studio = table("Essai 1\n\nSample,Unité,SiO2,MgO,Zr\nA,Dyke,50,5,<2\nMean,,55,4,3\nB,Sill,60,,7\n")
    about = studio.describe()
    assert about["names"] == ["A", "B"] and about["lines"] == [4, 6] and not about["across"]
    assert studio.sample(0) == [["Sample", "A", ""], ["Unité", "Dyke", ""], ["SiO2", "50", "wt%"],
                                ["MgO", "5", "wt%"], ["Zr", "<2", "ppm"]]
    assert ["MgO", "", "wt%"] not in studio.sample(1)                     # nothing to read there


@pytest.mark.parametrize("name", [*EXAMPLES, "zircons"])
def test_the_lines_of_the_examples_lead_to_the_sample(name):
    studio = Studio.example(name)
    about = studio.describe()
    assert len(about["lines"]) == len(studio.df) and None not in about["lines"]
    for row in (0, len(studio.df) // 2, len(studio.df) - 1):
        assert about["names"][row] in [value for _, value, _ in studio.sample(row)]
    folder = ROOT / "examples"
    path = (folder / "usgs_yukon_tanana" / "geochronology_SHRIMP-RG_yukonTananaUpland_kreiner.csv"
            if name == "zircons" else folder / "published" / EXAMPLES[name])
    with open(path, encoding="latin-1" if name == "zircons" else "utf-8-sig", newline="") as f:
        written = list(csv.reader(f))
    assert all(who in map(str.strip, written[line - 1]) for who, line in zip(about["names"], about["lines"]))


def test_one_point_changes_alone(rocks):
    red = {**rocks.settings, "points": {"0": {"color": "#ff0000", "shape": "s", "size": 150}}}
    places = rocks.show("TAS", red, 110)
    x, y = next(p[:2] for p in places[1]["points"] if p[2] == 0)
    picture = pixels(places[0])
    assert picture[int(y * len(picture)), int(x * len(picture[0]))] == pytest.approx([1, 0, 0], abs=0.02)
    assert shown_rows(rocks, red, "TAS") == shown_rows(rocks, {}, "TAS")


def written(studio, settings):
    with studio._figure("TAS", settings) as (fig, *_):
        return {t.get_text() for t in fig.axes[0].texts} & set(studio.df["Sample"])


def test_the_name_of_one_point(rocks):
    names = list(rocks.df["Sample"])
    assert written(rocks, {"points": {"1": {"label": True}}}) == {names[1]}
    assert written(rocks, {"names": True, "points": {"1": {"label": False}}}) == {*names} - {names[1]}


def test_a_removed_point_leaves_every_calculation(rocks):
    s = rocks.usable({"points": {"0": {"removed": True}, "2": {"color": "#ff0000"}}})
    assert list(rocks.table(s)[0]["Sample"]) == list(rocks.df["Sample"][1:])
    assert shown_rows(rocks, s, "TAS") == set(range(1, len(rocks.df)))
    # the others keep their own style, although their place in the table has moved
    config = rocks._config("TAS", *rocks.table(s)[::2], s)
    group = str(rocks.df[s["group"]].iloc[2])
    place, = config.point_styles[group]
    assert rocks.df[rocks.df[s["group"]] == group].drop(index=0, errors="ignore")["Sample"].iloc[place] \
        == rocks.df["Sample"].iloc[2]


def test_the_archive_says_what_was_removed(rocks):
    content = rocks.archive({"formats": ["svg"], "points": {"0": {"removed": True}}})
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        assert z.read("analyses_retirees.txt").decode() == f"{rocks.df['Sample'].iloc[0]} (ligne 2)"


def test_only_usable_choices_are_kept_for_a_point(rocks):
    given = {"0": {"color": "red", "size": 9000, "shape": "s"}, "99": {"size": 50}, "-1": {"size": 50},
             "x": {"size": 50}, "1": "s", "2": {"removed": "yes", "label": False}}
    assert rocks.usable({"points": given})["points"] == {"0": {"shape": "s"}, "2": {"label": False}}


def test_everything_removed_is_a_reason_and_not_a_crash(rocks):
    s = {"points": {str(i): {"removed": True} for i in range(len(rocks.df))}}
    about = rocks.describe(s)
    assert about["first"] is None and all(d["why"] for d in about["diagrams"])


def test_the_figure_of_the_page_is_the_downloaded_one(rocks):
    shown = pixels(rocks.show("TAS", rocks.settings, 80)[0])
    saved = pixels(rocks.draw("TAS", rocks.settings, "png", 80))
    assert np.abs(np.subtract(shown.shape, saved.shape)).max() <= 2


def test_samples_without_names_are_called_by_their_line():
    studio = table("SiO2;Na2O;K2O\n50;2;1\n\n60;3;2\n70;4;3\n")
    assert studio.describe()["names"] == ["2", "4", "5"]
    s = {"names": True, "points": {"0": {"removed": True}}}
    with studio._figure("TAS", s) as (fig, *_):
        assert {"4", "5"} <= {t.get_text() for t in fig.axes[0].texts}


# ── Columns read otherwise ──────────────────────────────────────────────────────

SPANISH = "Muestra,Tipo,SiO2,Sodio,Potasio,Zr\nA,x,50,2,1,9\nB,x,60,3,2,8\nC,y,70,4,3,7\nD,y,,,,\n"


def column(studio, raw):
    return next(c for c in studio.describe()["columns"] if c["raw"] == raw)


def test_the_errors_beside_a_ratio_are_said_to_be_read():
    studio = table("Sample,87Rb/86Sr,2SE,87Sr/86Sr,±1σ,ρ,Note\nA,1,0.01,0.710,0.0001,0.1,x\nB,2,0.02,0.715,0.0001,0.2,y\n")
    said = {c["raw"]: (c.get("beside"), c["used"]) for c in studio.describe()["columns"]}
    assert said == {"Sample": (None, True), "87Rb/86Sr": (None, True), "2SE": ("Incertitude de 87Rb/86Sr", True),
                    "87Sr/86Sr": (None, True), "±1σ": ("Incertitude de 87Sr/86Sr", True),
                    "ρ": ("Corrélation des incertitudes", True), "Note": (None, False)}


@pytest.mark.parametrize("content", [b"", b"\n \n"])
def test_an_empty_file_is_said_to_be_empty(content):
    with pytest.raises(ValueError, match="^Ce fichier est vide"):
        Studio.read("a.csv", content)


def test_a_group_that_starts_with_an_underscore_is_in_the_legend():
    """matplotlib leaves the names that start with "_" out of the legend."""
    studio = table("Sample,Group,SiO2,Na2O,K2O\nA,_a,50,3,1\nB,b,60,4,2\nC,_a,55,4,2\n")
    settings = {**studio.settings, "group": "Group", "names": True}
    with studio._figure("TAS", settings) as (fig, *_):
        ax = fig.axes[0]
        assert {"a", "b"} <= {t.get_text() for t in ax.get_legend().get_texts()}
        assert {"A", "B", "C"} <= {t.get_text() for t in ax.texts}


@pytest.mark.parametrize("fmt", ["pdf", "eps"])
def test_the_letters_stay_letters_for_the_journals(rocks, fmt):
    """Many journals refuse the "Type 3" fonts matplotlib writes by default, and Illustrator cuts them."""
    figure = rocks.draw("TAS", rocks.settings, fmt)
    assert not re.search(rb"/(Subtype|FontType) ?/?(Type)?3\b", figure)
    assert (b"/FontFile2" if fmt == "pdf" else b"/FontType 42") in figure


def test_the_page_can_correct_a_column():
    studio = table(SPANISH)
    assert studio.why_not("TAS", studio.settings) == "Il manque Na2O, K2O"
    assert column(studio, "Sodio") == {"raw": "Sodio", "name": None, "unit": "", "used": False,
                                       "changed": False, "examples": ["2", "3", "4"]}
    fixed, settings = studio.read_as({"Sodio": {"name": "Na2O"}, "Potasio": {"name": "K2O", "unit": "ppm"}}, {})
    assert fixed.why_not("TAS", settings) is None
    assert column(fixed, "Potasio") == {"raw": "Potasio", "name": "K2O", "unit": "ppm", "used": True,
                                        "changed": True, "examples": ["1", "2", "3"]}
    # a second correction starts again from the automatic reading
    again, _ = fixed.read_as({"Sodio": {"name": "Na2O"}}, {})
    assert column(again, "Potasio")["name"] is None and column(again, "Sodio")["name"] == "Na2O"


def test_the_settings_and_the_points_survive_a_correction():
    studio = table("Sample,Zircono,SiO2,MgO,CaO\nA,9,,,\nB,8,50,5,9\nC,7,60,3,8\nD,6,70,2,7\n")
    assert studio.describe()["names"] == ["B", "C", "D"]
    mine = {"title_size": 20, "points": {"1": {"color": "#ff0000"}}}
    fixed, settings = studio.read_as({"Zircono": {"name": "Zr"}}, mine)
    assert fixed.describe()["names"] == ["A", "B", "C", "D"]
    assert settings["title_size"] == 20 and settings["points"] == {"2": {"color": "#ff0000"}}


def test_a_table_that_nobody_recognizes_can_be_opened():
    studio = table("Uno;Dos;Tres\n50;2;1\n60;3;2\n70;4;3\n")
    about = studio.describe()
    assert about["first"] == AXES and about["free"]["xy"] == ["Uno", "Dos"] and not any(c["name"] for c in about["columns"])
    fixed, _ = studio.read_as({"Uno": {"name": "SiO2"}, "Dos": {"name": "Na2O"}, "Tres": {"name": "K2O"}}, {})
    assert fixed.describe()["first"] and fixed.describe()["names"] == ["2", "3", "4"]


def test_columns_that_nobody_recognizes_can_be_drawn():
    studio = table("Uno;Dos;Tres\n50;2;1\n60;3;2\n70;4;3\n")
    assert studio.why_not(AXES, studio.settings) is None and studio.why_not("TAS", studio.settings)
    ax = drawn(studio, AXES, xy_y="Dos/Tres").axes[0]
    assert (ax.get_xlabel(), ax.get_ylabel()) == ("Uno", "Dos/Tres")


def test_a_reading_without_any_diagram_is_refused():
    studio = table("Sample;Âge (Ma)\n" + "".join(f"z{i};{100 + i}\n" for i in range(12)))
    [age] = [c["raw"] for c in studio.describe()["columns"] if c["name"] == "Age"]
    with pytest.raises(ValueError, match="aucun diagramme"):
        studio.read_as({age: {"name": None}}, {})


def test_every_example_can_be_corrected():
    for name in [*EXAMPLES, "zircons"]:
        studio = Studio.example(name)
        raw = next((c["raw"] for c in studio.describe()["columns"] if c["name"] not in (None, "Sample", "Age")), "Age_Ma")
        fixed, _ = studio.read_as({raw: {"name": None}}, studio.settings)
        assert column(fixed, raw)["name"] is None
        assert len(fixed.describe()["names"]) == len(studio.describe()["names"])
        assert fixed.settings["iso_by_group"] == studio.settings["iso_by_group"]


def test_the_archive_says_how_the_columns_were_read():
    fixed, _ = table(SPANISH).read_as({"Sodio": {"name": "Na2O"}, "Zr": {"name": None}}, {})
    with zipfile.ZipFile(io.BytesIO(fixed.archive({"formats": ["svg"]}))) as z:
        assert z.read("lecture_corrigee.txt").decode().splitlines() == [
            "« Sodio » : lue comme Na2O, en wt%", "« Zr » : pas lue"]


def test_the_page_offers_every_name_once():
    names = [code for _, choices in OPTIONS["names"] for _, code in choices]
    assert len(names) == len(set(names)) and set(names) == set(ALIASES)


def test_a_reloaded_page_finds_the_same_state():
    """What web/site.js does: open, correct the columns, then give back the settings."""
    text = "Sample,Zircono,SiO2,MgO,CaO\nA,9,,,\nB,8,50,5,9\nC,7,60,3,8\nD,6,70,2,7\n"
    studio, settings = table(text).read_as({"Zircono": {"name": "Zr"}}, {"title_size": 20})
    settings["points"] = {"2": {"color": "#ff0000"}}
    before = studio.describe(settings)
    changes = {c["raw"]: {"name": c["name"], "unit": c["unit"]} for c in before["columns"] if c["changed"]}
    again, _ = table(text).read_as(changes, {})
    assert again.describe(json.loads(json.dumps(before["settings"]))) == before


# ── Reference materials ──

MATERIALS_CSV = ("Sample,Rock_type,La,Ce,Nd,Sr,Yb\nNIST612_1,,39.6,42.2,39,86,43\nG1,Granite,30,60,25,300,2\n"
                 "NIST612_2,,36,38.4,35.5,78.4,39.2\nG2,Granite,33,66,27,310,2.2\nG3,Granite,35,70,30,320,2.1\n")
COMPARISON = "Matériaux de référence"


def test_the_reference_materials_of_a_table_are_told():
    lab = table(MATERIALS_CSV)
    told = lab.describe()["materials"]
    assert [(m["name"], m["count"]) for m in told] == [("NIST SRM 612", 2)]
    assert told[0]["sources"] == [["Jochum et al. (2011)", "10.1111/j.1751-908X.2011.00120.x"]]
    assert lab.why_not(COMPARISON, lab.settings) is None
    assert "matériau de référence" in table("Sample,La,Ce,Nd\nA,1,2,3\nB,2,3,4\n").why_not(COMPARISON, lab.settings)


def test_the_comparison_leads_back_to_the_rows():
    lab = table(MATERIALS_CSV)
    places = lab.show(COMPARISON, lab.settings | {"group": None}, 80)[1]
    assert {p[2] for p in places["points"]} == {0, 2}
    assert min(p[5] for p in places["points"]) == pytest.approx(1)


def test_the_materials_can_leave_the_other_figures():
    lab = table(MATERIALS_CSV)
    assert lab.settings["hide_materials"] is False                 # never without being asked
    s = lab.settings | {"hide_materials": True, "group": None}
    name = "Terres rares, chondrite (Boynton)"
    assert {p[2] for p in lab.show(name, s, 80)[1]["points"]} == {1, 3, 4}
    assert {p[2] for p in lab.show(COMPARISON, s, 80)[1]["points"]} == {0, 2}
    assert lab.describe(s)["materials"][0]["count"] == 2
    assert next(d for d in lab.describe(s)["diagrams"] if d["name"] == COMPARISON)["why"] is None


SESSION_CSV = "Sample,Rock_type,Ti (ppm),Zn (ppm),Sr (ppm),Zr (ppm),Au (ppm)\n" + "".join(
    f"AGV-2,,{6290 * 1.2:.5g},{86 * (1 + i / 50):.5g},{658 * 0.8:.5g},{230 * (3 if i % 10 else 0.4):.5g},\n" if i % 5 == 0 else
    f"R{i},{'Granite' if i % 2 else 'Basalt'},{4000 * 1.2:.5g},{60 * (1 + i / 50):.5g},{300 * 0.8:.5g},170,0.5\n" for i in range(26))
DRIFT = "Dérive de la séance"


def test_the_drift_of_a_session_leads_back_to_its_rows():
    lab = table(SESSION_CSV)
    assert lab.why_not(DRIFT, lab.settings) is None
    found = lab.show(DRIFT, lab.settings, 80)[1]                    # colored by lithology: the materials keep their colors
    assert {p[2] for p in found["points"]} == set(range(0, 26, 5)) and found["own_colors"]
    with lab._figure(DRIFT, lab.settings) as (fig, *_):
        assert [t.get_text() for t in fig.legends[0].get_texts()] == ["AGV-2"]
    assert lab.describe()["drift"] == ["Ti", "Zn", "Sr", "Zr"]           # gold has no recommended value
    assert "trois" in table(MATERIALS_CSV).why_not(DRIFT, lab.settings) and "référence" in table("Sample,La\nA,1\nB,2\n").why_not(DRIFT, lab.settings)


def test_the_table_is_put_back_on_a_material():
    lab = table(SESSION_CSV)
    assert lab.settings["recalibrate"] is None and lab.describe()["recalibration"] is None          # never without being asked
    s = lab.settings | {"recalibrate": "AGV-2"}
    df = lab.table(lab.usable(s))[0]
    assert df["Ti"].iloc[1] == pytest.approx(4000, rel=1e-3) and df["Sr"].iloc[1] == pytest.approx(300, rel=1e-3) and df["Au"].iloc[1] == 0.5
    told = lab.describe(s)["recalibration"]
    assert told["name"] == "AGV-2" and dict(told["factors"])["Sr"] == "× 1,25"
    assert told["scattered"] == ["Zr"] and told["unknown"] == ["Au"]
    assert lab.df["Ti"].iloc[1] == pytest.approx(4800)                # the opened table is left as it is


def test_the_table_follows_the_drift():
    lab = table(SESSION_CSV)
    s = lab.settings | {"recalibrate": "AGV-2", "recalibrate_drift": True}
    zinc = lab.table(lab.usable(s))[0]["Zn"]
    assert zinc[[1, 12, 24]].to_numpy() == pytest.approx(60, rel=2e-3)
    assert dict(lab.describe(s)["recalibration"]["factors"])["Zn"] == "× 1 à 0,667"


def test_the_correction_comes_before_the_filters_and_reaches_the_errors():
    lab = table(SESSION_CSV.replace("Au (ppm)", "Sr_1s (ppm)"))
    s = lab.settings | {"recalibrate": "AGV-2", "hide_materials": True, "impossible": True, "errors": 1}
    df, _, rows, errors, _ = lab._prepared(lab.usable(s))
    assert len(df) == 20 and df["Sr"].to_numpy() == pytest.approx(300, rel=1e-3)
    assert errors["Sr"].to_numpy() == pytest.approx(0.625, rel=1e-3)


def test_a_material_that_is_not_there_corrects_nothing():
    lab = table(SESSION_CSV)
    s = lab.settings | {"recalibrate": "GSP-2"}
    assert lab.usable(s)["recalibrate"] is None and lab.table(lab.usable(s))[0] is lab.df
    few = table(MATERIALS_CSV)
    assert few.usable(few.settings | {"recalibrate": "NIST612", "recalibrate_drift": True})["recalibrate_drift"] is False


def test_the_archive_says_how_the_table_was_corrected():
    lab = table(SESSION_CSV)
    import io, zipfile
    data = lab.archive(lab.settings | {"recalibrate": "AGV-2", "formats": ["png"], "dpi": 72})
    text = zipfile.ZipFile(io.BytesIO(data)).read("recalage.txt").decode()
    assert "AGV-2" in text and "Sr" in text and "1,25" in text and "Zr" in text


def test_the_names_can_come_from_another_column():
    lab = table(MATERIALS_CSV.replace("Rock_type", "Note").replace(",,", ",BHVO-2G,"))
    assert [m["name"] for m in lab.describe()["materials"]] == ["NIST SRM 612"]
    assert [m["name"] for m in lab.describe(lab.settings | {"names_col": "Note"})["materials"]] == ["BHVO-2G"]


def test_the_archive_has_the_accuracy_table():
    lab = table(MATERIALS_CSV)
    s = lab.settings | {"hide_materials": True, "formats": ["png"], "dpi": 72}
    with zipfile.ZipFile(io.BytesIO(lab.archive(s))) as z:
        written = pd.read_csv(z.open("materiaux_de_reference.csv"), sep=";", decimal=",", encoding="utf-8-sig")
        assert "NIST612_1" in z.read("analyses_retirees.txt").decode()
    la = written[written["Élément"] == "La"].iloc[0]
    assert la["Matériau"] == "NIST SRM 612" and la["Analyses"] == 2
    assert la["Écart (%)"] == pytest.approx(5)
    assert lab.accuracy(s)[1][:3] == ["NIST SRM 612", "Sr", "2"]


def test_large_values_of_the_accuracy_table_are_written_in_full():
    lab = table("Sample,Mn,Ni,Fe\nR632_1,12,5,32200\nR632_2,12,5,32200\n")
    assert ["R632", "Fe", "2", "32200", "0", "3220", "900"] in lab.accuracy(lab.settings)


def test_the_accuracy_table_gives_percentages_to_one_decimal():
    lab = table(MATERIALS_CSV)
    for *_, spread, _, difference in lab.accuracy(lab.settings)[1:]:
        assert all(len(v.partition(",")[2]) <= 1 for v in (spread, difference)), (spread, difference)


# ── Coupes et carottes ────────────────────────────────────────────────────────

PROFILE = "Profil en profondeur"


@pytest.fixture(scope="module")
def cores():
    return Studio.example("stockholm")


def test_the_example_of_cores_opens_on_one_of_them(cores):
    info = cores.describe()
    assert info["first"] == PROFILE and len(info["groups"]) == 9 and info["rows"] == 201
    fig = drawn(cores, PROFILE)
    assert {"Skurusundet (St. 7)", "Pb", "Depth (cm)"} <= {t.get_text().replace("\n", " ") for t in fig.texts}


def test_every_core_can_be_drawn_together_and_clicked(cores):
    _, places = cores.show(PROFILE, {**cores.settings, "core": ""})
    assert {p[2] for p in places["points"]} == set(range(201))
    _, places = cores.show(PROFILE, cores.settings)
    rows = {p[2] for p in places["points"]}
    assert len(rows) == 25 and {cores.describe()["group_of"][r] for r in rows} == {"Skurusundet (St. 7)"}


def test_one_point_of_a_profile_has_its_own_color(cores):
    row = cores.describe()["group_of"].index("Skurusundet (St. 7)")
    fig = drawn(cores, PROFILE, points={str(row): {"color": "#ff00ff"}})
    points = [c for ax in fig.axes for c in ax.collections if c.get_gid() == "point"]
    assert points and all(to_rgb(c.get_facecolor()[0][:3]) == (1, 0, 1) for c in points)


def test_a_core_unknown_or_without_groups_is_ignored(cores):
    for change in ({"core": "Atlantis"}, {"group": None}):
        assert cores.why_not(PROFILE, cores.usable({**cores.settings, **change})) is None
        assert drawn(cores, PROFILE, **change)


def test_what_a_profile_lacks_is_said(rocks):
    assert "Profondeur" in rocks.why_not(PROFILE, rocks.settings)
    flat = table("Depth,Pb\n1,2\n1,3\n1,4\n")
    assert "2 profondeurs" in flat.why_not(PROFILE, flat.settings)


def test_minerals_along_a_section():
    clays = table("Côte (m);Membre;Illite (%);Smectite (%)\n0,1;A;5,5;80\n0,5;A;7,5;85\n1;B;9;82\n2;B;4;90\n")
    info = clays.describe()
    assert info["columns_of_profile"] == ["Illite (%)", "Smectite (%)"] and info["first"] == PROFILE
    assert info["level_range"] == [0.1, 2] and info["level_unit"] == "m"
    fig = drawn(clays, PROFILE, columns=["Smectite (%)"], group="Membre", marks="0,5-1 : F")
    written = {t.get_text() for t in fig.texts}
    assert {"Smectite", "A", "B"} <= written and "Illite" not in written


@pytest.mark.parametrize("name", ["TAS", "Harker (oxydes vs SiO₂)", "AFM", "Spider, manteau primitif", "Matrice de corrélation"])
def test_the_titles_go_in_a_band_on_demand(rocks, name):
    bands = lambda fig: [a for a in fig.findobj(plt.Rectangle) if a.get_gid() == "band"]
    assert not bands(drawn(rocks, name))
    assert bands(drawn(rocks, name, look="band", band_color="#aabbcc"))


# ── Environnement ─────────────────────────────────────────────────────────────

POLLUTION = ["Facteur d'enrichissement", "Géoaccumulation (Igeo)", "Contamination (CF, PLI)"]
WATER = ["Piper", "Schoeller", "Gibbs", "Balance ionique"]


@pytest.fixture(scope="module")
def waters():
    return Studio.example("yucatan")


def test_the_waters_open_on_piper(waters):
    info = waters.describe()
    assert info["first"] == "Piper" and info["settings"]["group"] == "Zone" and info["rows"] == 359
    why = {d["name"]: d["why"] for d in info["diagrams"]}
    assert not any(why[name] for name in WATER) and all("sols" in why[name] for name in [*POLLUTION, "Seuils écologiques (TEC, PEC)"])
    for name in WATER:
        assert waters.draw(name, waters.settings)[:4] == b"\x89PNG"


METALS = "Cr (µg/L),Ni (µg/L),As (µg/L)"
ISOTOPES = "d18O (‰ VSMOW),dD"


@pytest.mark.parametrize("header, values, first", [
    (METALS, "1.5,3,12", "Eau potable (UE, OMS)"),                                                     # a mine water
    (METALS + ",Hf (µg/L),Ce (µg/L),U (µg/L),Ti (µg/L)", "1.5,3,12,.1,2,3,4", "Eau potable (UE, OMS)"),   # not a zircon
    (f"{METALS},{ISOTOPES}", "1.5,3,12,-7,-46", "Eaux (δ¹⁸O, δD)"),
    ("Ca (mg/L),Na (mg/L),HCO3 (mg/L),Cl (mg/L),Cr (µg/L),Ni (µg/L)", "40,20,120,30,1,3", "Gibbs"),
    ("Zr (µg/L),Nb (µg/L)", "1.5,3", "Boîtes à moustaches"),                                           # no limit for them
    ("Cr (ppm),Ni (ppm)", "150,30", "Cr vs Ni"),                                                       # rocks
    ("SiO2 (%),Na2O (%),K2O (%),Cr (ppm),Ni (ppm),Hg (ng/L)", "52,3,1,150,30,4", "TAS")])
def test_waters_open_on_a_figure_of_waters(header, values, first):
    seen = table(f"Sample,{header}\n" + "".join(f"w{i},{values}\n" for i in range(6))).describe()
    assert seen["first"] == first and seen["diagrams"][0]["family"] == next(d["family"] for d in seen["diagrams"] if d["name"] == first)


def test_isotopes_of_a_few_waters_do_not_hide_the_metals_of_all():
    rows = "".join(f"w{i},1.5,3,12,{'-7,-46' if i < 2 else ','}\n" for i in range(8))
    seen = table(f"Sample,{METALS},{ISOTOPES}\n{rows}").describe()
    assert seen["first"] == "Eau potable (UE, OMS)" and not next(d["why"] for d in seen["diagrams"] if d["name"] == "Eaux (δ¹⁸O, δD)")


def test_a_water_is_clicked_in_piper(waters):
    _, places = waters.show("Piper", waters.settings)
    assert {p[2] for p in places["points"]} == set(range(359)) and len(places["points"]) == 3 * 359


def test_the_pollution_of_cores(cores):
    for name in POLLUTION:
        for change in ({}, {"background": "deepest"}, {"metals": ["Pb", "Zn"]}, {"reference": "Fe"}, {"look": "simple"}):
            settings = cores.usable({**cores.settings, **change})
            assert cores.why_not(name, settings) is None
            _, places = cores.show(name, settings)
            assert {p[2] for p in places["points"]} == set(range(201))
    info = cores.describe()
    assert info["references"] == ["Al", "Fe"] and "Pb" in info["metals"] and info["levels"]
    assert not re.search(r"\bions\b", str(info["diagrams"])) and "HCO3" in cores.why_not("Piper", cores.settings)


@pytest.mark.parametrize("table, settings, expected", [
    ("Sample,Pb,Zn\nA,12,50\nB,30,80\n", {}, "taille des grains"),
    ("Sample,Pb,Al\nA,12,7.5\nB,30,8.1\n", {}, "unité"),
    ("Sample,Pb (ppm),Al (wt%)\nA,12,7.5\nB,30,8.1\n", {"background": "deepest"}, "profondeur"),
    ("Sample,SiO2,Al2O3\nA,52,15\nB,60,16\n", {}, "métal"),
    ("Sample,Pb (ppm),Al (wt%)\nA,12,7.5\nB,30,8.1\n", {"reference": "Fe"}, "Fe"),
    ("Sample,Pb (ppm),Al (wt%)\nA,0,7.5\nB,0,8.1\n", {}, "métal")])
def test_why_no_enrichment(table, settings, expected):
    studio = Studio.read("t.csv", table.encode())
    settings = studio.usable({**studio.settings, **settings})
    assert expected in studio.why_not(POLLUTION[0], settings)
    with pytest.raises(ValueError):
        studio.draw(POLLUTION[0], settings)


def test_piper_with_an_empty_ion():
    studio = Studio.read("t.csv", b"Sample,Ca (mg/L),Mg (mg/L),Na (mg/L),HCO3 (mg/L),SO4 (mg/L),Cl (mg/L)\nA,40,5,9,120,,8\nB,50,6,3,130,,4\n")
    assert "SO4" in studio.why_not("Piper", studio.settings) and studio.why_not("Gibbs", studio.settings) is None


SEUILS = "Seuils écologiques (TEC, PEC)"


def test_the_ecological_limits_of_cores(cores):
    for change in ({}, {"metals": ["Pb", "Zn"]}, {"look": "band"}):
        settings = cores.usable({**cores.settings, **change})
        assert cores.why_not(SEUILS, settings) is None
        _, places = cores.show(SEUILS, settings)
        assert {p[2] for p in places["points"]} == set(range(201))
    assert cores.describe()["limited"] == ["Ni", "Cu", "Zn", "As", "Cd", "Pb"]


@pytest.mark.parametrize("table, settings, expected", [
    ("Sample,Pb (µg/L),Zn (µg/L)\nA,12,50\nB,30,80\n", {}, "sols"),
    ("Sample,Tl (ppm),U (ppm)\nA,1,2\nB,3,4\n", {}, "As"),
    ("Sample,Pb (ppm),Tl (ppm)\nA,12,1\nB,30,2\n", {"metals": ["Tl"]}, "As")])
def test_why_no_ecological_limits(table, settings, expected):
    studio = Studio.read("t.csv", table.encode())
    settings = studio.usable({**studio.settings, **settings})
    assert expected in studio.why_not(SEUILS, settings)
    with pytest.raises(ValueError):
        studio.draw(SEUILS, settings)


POTABLE = "Eau potable (UE, OMS)"


def test_waters_against_the_drinking_limits(waters):
    for guideline in ("EU_2020", "WHO_2026"):
        settings = waters.usable({**waters.settings, "guideline": guideline})
        assert settings["guideline"] == guideline and waters.why_not(POTABLE, settings) is None
        _, places = waters.show(POTABLE, settings)
        assert {p[2] for p in places["points"]} <= set(range(359)) and len(places["points"]) > 300


def test_a_water_with_traces_only():
    studio = Studio.read("t.csv", "Sample,Pb (µg/L),As (µg/L)\nA,12,3\nB,4,18\n".encode())
    assert studio.why_not(POTABLE, studio.settings) is None and "sols" in studio.why_not(POLLUTION[2], studio.settings)
    assert studio.draw(POTABLE, studio.settings)[:4] == b"\x89PNG"


@pytest.mark.parametrize("table, expected", [
    ("Sample,Pb (ppm),As (ppm)\nA,12,3\nB,4,18\n", "eau"), ("Sample,Ca (mg/L),Mg (mg/L)\nA,12,3\nB,4,18\n", "NO3"),
    ("Sample,Pb (µg/L)\nA,0\nB,0\n", "NO3")])
def test_why_no_drinking_limits(table, expected):
    studio = Studio.read("t.csv", table.encode())
    assert expected in studio.why_not(POTABLE, studio.settings)
    with pytest.raises(ValueError):
        studio.draw(POTABLE, studio.settings)


# ── Apatites ──────────────────────────────────────────────────────────────────

TRACES_OF_DP3 = "Mg (ppm),Mn (ppm),Sr (ppm),Y (ppm),Ce (ppm),Eu (ppm),Yb (ppm),Pb (ppm),Th (ppm),U (ppm),Zr (ppm)"


def test_the_apatites_open_on_the_type_of_deposit():
    studio = Studio.example("taurus")
    about = studio.describe()
    assert about["first"] == "Type de gisement (apatite)" and studio.settings["group"] == "Description"
    why = {d["name"]: d["why"] for d in about["diagrams"]}
    assert why["Roche ou gisement (apatite)"] is None
    assert "Mg" in why["Porphyre ou skarn (apatite)"] and "F, Cl" in why["Halogènes F-Cl-OH (apatite)"]
    assert why["Sr/Y vs Y"] is None and "roches totales" in why["Sr/Y vs (La/Yb)N"]


def test_rocks_get_no_apatite_diagram(rocks):
    assert all(rocks.why_not(name, rocks.settings) for name in DIAGRAMS if "apatite" in name and not name.startswith("Saturation"))


@pytest.mark.parametrize("name, text", [
    ("traces", f"Sample,{TRACES_OF_DP3}\na,117,97,515,802,5100,18.6,48,0.7,290,13,0.9\nb,117,97,515,802,5100,18.6,48,,290,13,0.9\n"),
    ("jamais au complet", f"Sample,{TRACES_OF_DP3}\na,,97,515,802,5100,18.6,48,0.7,290,13,0.9\nb,117,97,515,802,5100,18.6,48,,290,13,0.9\n"),
    ("roche", f"Sample,{TRACES_OF_DP3}\na,117,97,515,20,51,1.6,2,7,2,1,200\n"),
    ("oxydes", "Sample,P2O5 (wt%),CaO (wt%),MgO (wt%),MnO (wt%),F (wt%),Cl (wt%)\na,41,54,0.1,0.1,2.1,0.5\nb,41,54,0.1,0.1,3.9,0.5\n"),
    ("mauvaise unité", "Sample,P2O5 (wt%),CaO (wt%),F (ppm),Cl (ppm)\na,41,54,2.1,0.5\n"),
    ("F et Cl séparés", "Sample,P2O5 (wt%),CaO (wt%),F (wt%),Cl (wt%)\na,41,54,2.1,\nb,41,54,,0.5\n"),
])
def test_the_list_agrees_with_the_figures_for_apatites(name, text):
    studio = table(text)
    for diagram in (d for d in DIAGRAMS if "apatite" in d):
        why = studio.why_not(diagram, studio.settings)
        try:
            studio.draw(diagram, {}, "png", 40)
        except ValueError:
            assert why, diagram
        else:
            assert why is None, diagram


def test_an_apatite_point_gives_its_scores():
    studio = Studio.example("taurus")
    _, places = studio.show("Type de gisement (apatite)", {}, 60)
    assert len(places["points"]) > 400


def test_apatites_of_the_microprobe_do_not_open_on_the_tas():
    studio = table("Sample,P2O5 (wt%),CaO (wt%),SiO2 (wt%),Na2O (wt%),K2O (wt%),F (wt%),Cl (wt%)\n"
                   "a,41,54,0.2,0.1,0.01,2.1,0.5\nb,41,54,0.3,0.1,0.02,2.9,0.5\n")
    assert studio.describe()["first"] == "Halogènes F-Cl-OH (apatite)"


# ── Log stratigraphique ───────────────────────────────────────────────────────

LOG = "Log stratigraphique"
SECTION = ("Sample,Unit,Profondeur (m),Hg (ppb),TOC (%),d13C bulk (‰),d13C n-C27 (‰)\n"
           + "".join(f"S{i},{'haut' if i < 6 else 'bas'},{10 + i / 2},{20 + i},{0.5 + i % 3},{-26 - i % 4},{-30 + i % 5}\n" for i in range(12)))


def test_the_log_takes_what_is_typed():
    studio = table(SECTION)
    typed = {"curves": "d13C bulk + d13C n-C27\nHg/TOC\nNb", "beds": "10 - 12 : sable\n12 - 16 : argile", "layers": "Étage\n10 - 16 : Yprésien",
             "marks": "11 - 12 : F\nHg/TOC | 13 : I"}
    figure = drawn(studio, LOG, **typed)
    words = {t.get_text() for t in figure.findobj(plt.Text)}
    assert {"Étage", "Yprésien", "Sand", "Clay", "F", "I", "Hg/TOC (ppb/wt%)", "Depth (m)"} <= words
    _, places = studio.show(LOG, typed, 60)
    assert places["ignored"] == ["Nb"] and len(places["points"]) == 36
    x, y, row, panel, value, level, column = places["points"][0]
    assert level == pytest.approx(10 + row / 2)


def test_the_log_needs_a_level(rocks):
    assert "Profondeur" in rocks.why_not(LOG, rocks.settings)
    assert table(SECTION).why_not(LOG, table(SECTION).settings) is None


def test_the_texts_of_the_log_stay_short():
    studio = table(SECTION)
    assert studio.describe({"curves": "x" * 9000, "beds": 3})["settings"]["curves"] == ""


def test_every_setting_of_the_log_changes_the_figure():
    studio = table(SECTION)
    typed = {"ages": "10 - 13 : Turonien\n13 - 16 : Cénomanien", "facies": "10 - 11 : prodelta, terriers\n11 - 16 : barre de méandre", "curves": "d13C bulk + d13C n-C27\nHg", "beds": "10 - 12 : sable, coquilles\n12 - 16 : argile", "layers": "Stage\n10 - 16 : One",
             "marks": "11 - 12 : F\nHg | 13 : I", "group": None}

    def picture(**more):
        return studio.draw(LOG, {**studio.settings, **typed, **more}, "png", 50)

    usual = picture()
    assert usual == picture()
    for change in ({"font_size": 14}, {"label_size": 7}, {"legend_size": 14}, {"tick_size": 14}, {"look": "band"}, {"names": True},
                   {"log_key": "coquilles : Unio shells"}, {"log_key_place": "right"}, {"log_window": "11 - 13"}, {"log_scale": "Level"},
                   {"log_step": 2}, {"log_height": 10}, {"log_curve_width": 6}, {"log_bed_width": 4}, {"log_layer_width": 2},
                   {"log_band": "#00FF00"}, {"log_accent": "#0000FF"}, {"log_line": 4}, {"facies": ""},
                   {"log_facies_text": "code"}, {"log_columns": ["period"]}, {"log_columns": ["facies", "beds"]}, {"log_columns": []}, {"log_facies_width": 3}, {"log_picto_size": 2}, {"log_language": "fr"}, {"ages": ""}):
        assert picture(**change) != usual, change


def test_the_page_knows_when_the_groups_color_the_log():
    studio = table(SECTION)
    assert studio.show(LOG, {"group": None}, 50)[1]["own_colors"] is True
    both = table(SECTION + SECTION.split("\n", 1)[1].replace("haut", "x").replace("bas", "x"))
    assert both.show(LOG, {"group": "Unit"}, 50)[1]["own_colors"] is False


def test_the_page_is_told_what_was_not_understood_in_the_facies():
    studio = table(SECTION)
    assert studio.show(LOG, {"facies": "10 - 12 : prodelta, blabla"}, 50)[1]["unread"] == ["blabla"]


def test_the_page_is_told_which_ages_are_not_in_the_chart():
    studio = table(SECTION)
    assert studio.show(LOG, {"ages": "10 - 12 : Cénomanein"}, 50)[1]["not_ages"] == ["Cénomanein"]


def test_the_columns_of_the_log_are_checked():
    studio = table(SECTION)
    assert studio.describe({})["settings"]["log_columns"] is None
    assert studio.describe({"log_columns": ["age", "beds"]})["settings"]["log_columns"] == ["age", "beds"]
    for wrong in (["stage"], "age", [1], {"age": 1}):
        assert studio.describe({"log_columns": wrong})["settings"]["log_columns"] is None


def test_a_click_on_the_log_finds_its_column_and_its_level():
    studio = table(SECTION)
    typed = {"beds": "10 - 12 : sable", "facies": "10 - 12 : prodelta, terriers", "ages": "10 - 14 : Cénomanien",
             "layers": "Formation\n10 - 12 : A\nUnité\n10 - 12 : B"}
    log = studio.show(LOG, typed, 60)[1]["log"]
    kinds = [kind for kind, *_ in log["zones"]]
    assert kinds == ["ages"] * 3 + ["layers:0", "layers:1", "facies", "facies", "scale", "beds", "pictos", "curves"]
    edges = [x for _, *ends in log["zones"] for x in ends]
    assert edges == sorted(edges) and 0 <= edges[0] and edges[-1] <= 1
    # a sample is at the level that its place gives
    places = studio.show(LOG, typed, 60)[1]
    (first, last), top, bottom = log["limits"], log["top"], log["bottom"]
    assert first < last and log["ends"][0] == 10
    for _, y, _, _, _, level, _ in places["points"]:
        assert first + (last - first) * (y - top) / (bottom - top) == pytest.approx(level, abs=0.01 * (last - first))
    assert studio.show("Profil en profondeur", studio.settings, 60)[1]["log"] is None


def test_the_log_tells_the_curves_it_chose():
    studio = table(SECTION)
    chosen = studio.show(LOG, {}, 60)[1]["log"]["curves"]
    assert chosen.split("\n")[0]
    drawn = studio.show(LOG, {}, 60)[0]
    assert studio.show(LOG, {"curves": chosen}, 60)[0] == drawn          # typed, they give the same figure
    assert studio.show(LOG, {"curves": "Hg : 50"}, 60)[1]["log"]["curves"] == "Hg : 50"


def test_the_patterns_of_the_rocks_are_drawn_for_the_list():
    count = len(OPTIONS["facies"]["rocks"])
    picture = Image.open(io.BytesIO(rock_patterns()))
    assert picture.height == count * picture.width * 24 // 40


def test_a_column_that_never_changes_does_not_name_the_points():
    lab = Studio.read("a.csv", b"Type,Zone,Zr ppm,Sr ppm,Rb ppm\nsoil,North,1,2,3\nsoil,South,4,5,6\n")
    assert lab.describe(lab.settings)["names"][:2] == ["North", "South"]


# ── All the points of a column at once ──────────────────────────────────────────

CORE = "Depth (m),Zone,Hg (ppm),TOC (ppm),Zn (ppm)\n" + "".join(f"{i},{'AB'[i // 4]},{10 + i},{5 + 2 * i},{90 - i}\n" for i in range(8))


def _dots(lab, name, settings):
    with lab._figure(name, lab.settings | settings) as (fig, *_):
        return {(c._column, c.get_gid()): (tuple(np.round(c.get_facecolor()[0], 2)), float(c.get_sizes()[0]), c.get_alpha(), len(c.get_paths()[0].vertices))
                for ax in fig.axes for c in ax.collections if hasattr(c, "_column")}


@pytest.mark.parametrize("name", ["Log stratigraphique", "Profil en profondeur"])
@pytest.mark.parametrize("group", [None, "Zone"])
def test_all_the_points_of_a_column_at_once(name, group):
    lab = table(CORE)
    before = _dots(lab, name, {"group": group})
    after = _dots(lab, name, {"group": group, "column_points": {"Hg": {"color": "#ff0000", "size": 100, "alpha": 0.5, "shape": "s"}}})
    assert before.keys() == after.keys() and {c for c, _ in after} >= {"Hg", "Zn"}
    for (column, gid), look in after.items():
        if column == "Hg":
            assert look[0][:3] == (1, 0, 0) and look[2] == 0.5 and look[3] == 5
            assert look[1] > 1.5 * before[column, gid][1]
        else:
            assert look == before[column, gid]


def test_a_point_keeps_its_own_look_in_its_column():
    lab = table(CORE)
    with lab._figure("Profil en profondeur", lab.settings | {"column_points": {"Hg": {"color": "#ff0000"}},
                                                             "points": {"2": {"color": "#00ff00"}}}) as (fig, *_):
        ax = next(a for a in fig.axes if a.get_label() == "Hg")
        alone = [c for c in ax.collections if c.get_gid() == "point"]
        assert len(alone) == 1 and tuple(alone[0].get_facecolor()[0][:3]) == (0, 1, 0)


def test_the_page_knows_the_column_of_each_point():
    lab = table(CORE)
    for name in ("Log stratigraphique", "Profil en profondeur"):
        _, places = lab.show(name, lab.settings | {"column_points": {"Hg": {"size": 80, "fill": "open"}}})
        looks = {c["name"]: c for c in places["columns"]}
        assert looks["Hg"]["size"] == 80 and looks["Hg"]["fill"] == "open" and looks["Zn"]["fill"] == "full"
        assert {places["columns"][p[6]]["name"] for p in places["points"]} == set(looks)
        point = next(p for p in places["points"] if places["columns"][p[6]]["name"] == "Hg" and p[2] == 3)
        assert point[4] == 13
    _, places = lab.show("Matrice de nuages", lab.settings)
    assert places["columns"] == [] and all(len(p) == 6 for p in places["points"])


def test_column_looks_that_mean_nothing_are_dropped():
    lab = table(CORE)
    given = {"Hg": {"color": "red", "size": 9999, "shape": "o"}, "Zn": {"alpha": 7}, "TOC": 3}
    assert lab.usable({"column_points": given})["column_points"] == {"Hg": {"shape": "o"}}


def test_the_columns_without_a_unit_are_told_to_the_page():
    lab = table("Sample,SiO2,Al2O3,Si,Al,Zr ppm,Fe,Li7\nA,50,15,6.1,1.9,3,2,4\nB,51,14,6.2,1.8,4,3,5\nC,52,14,6.3,1.7,4,3,5\n")
    bare = {c["raw"]: c["bare"] for c in lab.columns if "bare" in c}
    assert bare == {"Fe": "Fe", "Li7": "Li"}                  # not Si and Al: these are cations beside SiO2
    again, _ = lab.read_as({raw: {"name": name, "unit": "ppb"} for raw, name in bare.items()}, {})
    assert list(again.df["Fe"]) == [.002, .003, .003] and list(again.df["Li"]) == [.004, .005, .005]


def test_units_written_under_the_headers_are_not_asked_again():
    lab = table("Sample,Zr,Sr,Rb\n,ppm,ppm,ppb\nA,1,2,3\nB,4,5,6\n")
    assert not any("bare" in c for c in lab.columns)


# ── The area under a curve ──────────────────────────────────────────────────────

def _areas(lab, name, settings):
    from matplotlib.collections import PathCollection
    with lab._figure(name, lab.settings | settings) as (fig, *_):
        return [(tuple(np.round(c.get_facecolor()[0], 2))) for ax in fig.axes if ax.get_label().startswith(("curves", "Hg", "Zn", "TOC"))
                for c in ax.collections if not isinstance(c, PathCollection)]


def test_the_area_of_a_column_takes_a_color():
    lab, name = table(CORE), "Profil en profondeur"
    before, chosen = _areas(lab, name, {}), {"column_areas": {"Hg": {"color": "#ff0000", "alpha": 0.4}}}
    after = _areas(lab, name, chosen)
    assert len(before) == len(after) and (1, 0, 0, .4) in after and (1, 0, 0, .4) not in before
    assert sum(a != b for a, b in zip(before, after)) == 1


def test_the_log_fills_a_curve_when_asked():
    lab, name = table(CORE), "Log stratigraphique"
    assert _areas(lab, name, {}) == []
    assert _areas(lab, name, {"column_areas": {"Hg": {"color": "#ff0000", "alpha": 0.4}}}) == [(1, 0, 0, .4)]
    assert _areas(lab, name, {"column_areas": {"Hg": {"color": "#ff0000", "alpha": 0}}}) == []


@pytest.mark.parametrize("name", ["Profil en profondeur", "Log stratigraphique"])
def test_the_page_knows_the_areas(name):
    lab = table(CORE)
    columns = {c["name"]: c for c in lab.show(name, lab.settings | {"column_areas": {"Hg": {"color": "#ff0000", "alpha": 0.4}}})[1]["columns"]}
    assert columns["Hg"]["area"] == {"color": "#ff0000", "alpha": 0.4, "line": False} and "shape" in columns["Hg"]
    assert columns["Zn"]["area"]["alpha"] == (1 if name[0] == "P" else 0)
    bare = lab.show("Log stratigraphique", lab.settings | {"log_points": False})[1]["columns"]
    assert bare and all("shape" not in c and c["area"] for c in bare)


def test_several_cores_have_no_area():
    several = "Core,Depth (m),Hg (ppm),Zn (ppm)\n" + "".join(f"{c},{i},{10 + i},{90 - i}\n" for c in "AB" for i in range(6))
    lab = table(several)
    for name in ("Profil en profondeur", "Log stratigraphique"):
        chosen = {"group": "Core", "column_areas": {"Hg": {"color": "#ff0000", "alpha": 0.4}}}
        assert _areas(lab, name, chosen) == []
        assert all(c["area"] is None for c in lab.show(name, lab.settings | chosen)[1]["columns"])


def test_a_column_with_negative_values_has_a_colored_line():
    lab = table("Depth (m),d13C (permil),Hg (ppm)\n" + "".join(f"{i},{-20 - i},{i + 1}\n" for i in range(6)))
    chosen = {"columns": ["d13C (permil)"], "column_areas": {"d13C (permil)": {"color": "#ff0000"}}}
    with lab._figure("Profil en profondeur", lab.settings | chosen) as (fig, *_):
        line, = [li for ax in fig.axes for li in ax.lines if li.get_label() == "_curve"]
        assert line.get_color() == "#ff0000" and fig._areas["d13C (permil)"]["line"] is True


def test_areas_that_mean_nothing_are_dropped():
    lab = table(CORE)
    assert lab.usable({"column_areas": {"Hg": {"color": "red", "alpha": 0}, "Zn": {"alpha": 7}, "TOC": 3}})["column_areas"] == {"Hg": {"alpha": 0}}


# ── Uncertainties and repeated analyses ─────────────────────────────────────────

ERRORS = ("Sample,Unit,SiO2 (wt%),SiO2 Err,Na2O (wt%),Na2O Err,K2O (wt%),K2O Err,Zr (ppm),Zr 2s,Y (ppm)\n"
          "AB_1,x,50,1,3,0.3,1,0.4,100,8,20\nAB_2,x,52,1,3.2,0.3,1.2,0.4,110,8,22\nCD_1,y,60,1,4,0.3,2,0.4,200,8,30\n"
          "EF,y,70,1,5,0.3,3,0.4,300,8,40\nEF,y,72,1,5,0.3,3,0.4,310,8,44\n")


def bars_of(lab, name, **settings):
    with lab._figure(name, lab.settings | settings) as (fig, *_):
        return [(c.get_segments(), c.get_colors()) for ax in fig.axes for c in ax.collections if c.get_gid() == "error"]


def test_the_columns_of_errors_are_read():
    about = table(ERRORS).describe()
    beside = {c["raw"]: c.get("beside") for c in about["columns"] if c.get("beside")}
    assert beside == {"SiO2 Err": "Erreur de SiO2", "Na2O Err": "Erreur de Na2O", "K2O Err": "Erreur de K2O", "Zr 2s": "Erreur de Zr (2σ)"}
    assert about["errors"] == {"columns": 4, "unsaid": 3} and "SiO2 Err" not in about["group_options"]
    assert table(CORE).describe()["errors"] == {"columns": 0, "unsaid": 0}


def test_bars_only_when_asked():
    lab = table(ERRORS)
    assert bars_of(lab, "TAS") == []
    (x, _), (y, _) = bars_of(lab, "TAS", errors=1)
    assert [s[1][0] - s[0][0] for s in x] == pytest.approx([2] * 5) and y[0][1][1] - y[0][0][1] == pytest.approx(1)
    (x, _), _ = bars_of(lab, "TAS", errors=2)
    assert x[0][1][0] - x[0][0][0] == pytest.approx(4)
    (x, _), _ = bars_of(lab, "TAS", errors=2, errors_read=2)
    assert x[0][1][0] - x[0][0][0] == pytest.approx(2)


def test_the_page_gets_the_errors_of_the_points():
    lab = table(ERRORS)
    _, places = lab.show("TAS", lab.settings | {"errors": 2})
    assert len(places["errors"]) == len(places["points"]) and places["errors"][0] == pytest.approx([2, 1])
    assert lab.show("TAS", lab.settings)[1]["errors"] is None
    assert lab.show("Boîtes à moustaches", lab.settings | {"errors": 1})[1]["errors"] is None


@pytest.mark.parametrize("name", [n for n in DIAGRAMS])
def test_bars_never_break_a_figure(name, rocks):
    lab = rocks
    if lab.why_not(name, lab.settings) is None:
        with patch("studio.uncertainty.table", lambda data, unsaid: pd.DataFrame(
                {c: lab.df[c].abs() * .05 for c in lab.df.select_dtypes("number")}).set_axis(lab.rows)):
            assert lab.draw(name, lab.settings | {"errors": 1}, "png", 40)


def test_one_mean_for_each_name():
    lab = table(ERRORS)
    s = lab.usable(lab.settings | {"average": "name", "errors": 1})
    df, _, rows = lab.table(s)
    assert list(df["Sample"]) == ["AB_1", "AB_2", "CD_1", "EF"] and rows == [0, 1, 2, 3] and df["SiO2"].iloc[3] == 71
    about = lab.describe(s)
    assert about["average"] == {"samples": 4, "several": 1, "most": 2} and about["members"] == {"3": [3, 4]}
    (x, _), _ = bars_of(lab, "TAS", errors=1, average="name")
    assert x[3][1][0] - x[3][0][0] == pytest.approx(2 * 2 ** .5) and x[0][1][0] - x[0][0][0] == pytest.approx(2)


def test_one_mean_for_each_name_without_its_number():
    lab = table(ERRORS)
    s = lab.usable(lab.settings | {"average": "stem", "names": True})
    assert len(lab.table(s)[0]) == 3 and lab.describe(s)["names"][0] == "AB"
    assert lab.describe(lab.settings)["average"] is None and lab.describe(lab.settings)["members"] == {}


def test_a_sample_at_two_depths_is_two_samples():
    lab = table("Sample,Depth (m),Hg (ppm)\nA,1,5\nA,1,7\nA,2,9\n")
    assert lab.table(lab.usable({"average": "name"}))[0]["Hg"].tolist() == [6, 9]


def test_the_card_of_a_mean():
    lab = table(ERRORS)
    found = {name: (value, unit) for name, value, unit in lab.sample(3, {"average": "name"})}
    assert found["SiO2"] == ("71 ± 1.41", "wt%") and found["Zr"] == ("305 ± 7.07", "ppm") and found["Unit"] == ("y", "")
    assert ["SiO2 (wt%)", "50", "wt%"] in lab.sample(0, {"average": "name"})


def test_an_analysis_taken_out_leaves_the_mean():
    lab = table(ERRORS)
    s = lab.usable({"average": "name", "points": {"3": {"removed": True}}})
    df, _, rows = lab.table(s)
    assert df["SiO2"].tolist() == [50, 52, 60, 72] and rows == [0, 1, 2, 4]


def test_reference_materials_are_compared_one_by_one():
    lab = table("Sample,La (ppm),Ce (ppm),Nd (ppm),Sr (ppm)\nBHVO-2G,15,37,24,396\nBHVO-2G,15.4,38,25,390\nX,1,2,3,4\n")
    s = {"average": "name", "errors": 1}
    assert lab.accuracy(s)[1][2] == "2" and lab.draw("Matériaux de référence", s, "png", 40)


# ── Zones ─────────────────────────────────────────────────────────────────────

ZONE = {"shape": "box", "x": [50, 57], "y": [2, 6], "color": "#00FF00", "alpha": 0.4}


def test_zones_are_drawn_on_their_diagram_only(rocks):
    zones = {"TAS": [ZONE, {**ZONE, "shape": "oval", "name": "Zone A"}]}
    fig = drawn(rocks, "TAS", zones=zones)
    assert sum(p.get_gid() == "zone" for p in fig.axes[0].patches) == 2
    fig = drawn(rocks, "Harker (oxydes vs SiO₂)", zones=zones)
    assert not any(p.get_gid() == "zone" for ax in fig.axes for p in ax.patches)


def test_the_page_is_told_the_frames_of_a_figure(rocks):
    _, places = rocks.show("TAS", rocks.settings)
    frame, = places["frames"]
    left, top, right, bottom = frame["box"]
    assert 0 < left < right < 1 and 0 < top < bottom < 1
    # a point, put back from its values, falls where it is
    x, y, _, _, u, v = places["points"][0]
    (x0, x1), (y0, y1) = frame["x"], frame["y"]
    assert left + (right - left) * (u - x0) / (x1 - x0) == pytest.approx(x, abs=2e-3)
    assert bottom + (top - bottom) * (v - y0) / (y1 - y0) == pytest.approx(y, abs=2e-3)


def test_wrong_zones_are_left_out(rocks):
    given = {"TAS": [ZONE, {**ZONE, "color": "red"}, {**ZONE, "x": ["a", 2]}, {**ZONE, "shape": "star"}, "no", {**ZONE, "name": 3},
                     {**ZONE, "x": [50, float("inf")]}, {**ZONE, "extra": 1}], "Unknown": [ZONE], "AFM": "no"}
    assert rocks.usable({"zones": given})["zones"] == {"TAS": [ZONE, ZONE]}
    assert rocks.usable({"zones": 3})["zones"] == {}
    assert len(rocks.usable({"zones": {"TAS": [ZONE] * 500}})["zones"]["TAS"]) == 100


def test_the_page_knows_which_zones_are_not_drawn(rocks):
    _, places = rocks.show("TAS", {**rocks.settings, "zones": {"TAS": [ZONE, {**ZONE, "panel": "another"}]}})
    assert places["zones"] == [True, False]


_example = lru_cache(Studio.example)


@pytest.mark.parametrize("name", DIAGRAMS)
def test_every_figure_takes_a_zone(name):
    """The whole width at the middle of the first panel, on every example that allows the diagram."""
    for example in EXAMPLES:
        studio = _example(example)
        if studio.why_not(name, studio.settings) is None:
            _, places = studio.show(name, studio.settings, dpi=40)
            frame = places["frames"][0]
            y = sorted(frame["y"])
            zone = {"shape": "box", "y": [y[0] + 0.4 * (y[1] - y[0]), y[0] + 0.6 * (y[1] - y[0])], "panel": frame["name"], "color": "#FFE100", "alpha": 0.4}
            _, again = studio.show(name, {**studio.settings, "zones": {name: [zone]}}, dpi=40)
            assert again["zones"] == [True]
            assert again["frames"] == places["frames"] and again["points"] == places["points"]
            return
    pytest.skip("no example")


# ── The units of a profile ──────────────────────────────────────────────────────

IN_PPB = "Depth (m),Hg (ng/g),Zn (mg/kg),SiO2\n" + "".join(f"{i},{40 + i},{90 - i},{50 + i}\n" for i in range(6))


def _headers(lab, **chosen):
    with lab._figure(PROFILE, lab.settings | chosen) as (fig, *_):
        return {t.get_text() for t in fig.texts if "(" in t.get_text() and "Depth" not in t.get_text()}


def test_a_profile_is_in_the_units_of_the_file():
    lab = table(IN_PPB)
    assert _headers(lab) == {"Oxides (wt%)", "Elements (ng/g)", "Elements (mg/kg)"}
    assert _headers(lab, profile_unit="ppm") == {"Oxides (wt%)", "Elements (ppm)"}
    assert _headers(lab, profile_unit="ppm", column_units={"Hg": "ppb", "SiO2": "ppm"}) == {
        "Oxides (ppm)", "Elements (ppb)", "Elements (ppm)"}


def test_the_page_knows_the_unit_of_each_column():
    lab = table(IN_PPB)
    columns = {c["name"]: c.get("unit") for c in lab.show(PROFILE, lab.settings | {"column_units": {"Zn": "ppm"}})[1]["columns"]}
    assert columns == {"SiO2": "wt%", "Hg": "ng/g", "Zn": "ppm"}
    assert not any("unit" in c for c in lab.show("Log stratigraphique", lab.settings)[1]["columns"])
    assert "mg/kg" in lab.describe()["profile_units"] and "mg/L" not in lab.describe()["profile_units"]


def test_units_per_liter_are_for_waters():
    lab = table("Depth (m),Ca (mg/L),Zn (µg/L),HCO3 (mg/L)\n" + "".join(f"{i},{40 + i},{90 - i},{50 + i}\n" for i in range(6)))
    assert "µg/L" in lab.describe()["profile_units"] and _headers(lab) == {"Elements (mg/L)", "Elements (µg/L)"}
    rock = table(IN_PPB)
    assert _headers(rock, profile_unit="mg/L", column_units={"Hg": "µg/L"}) == _headers(rock)
    assert rock.usable({"profile_unit": "mg/L"})["profile_unit"] == "file" and lab.usable({"profile_unit": "mg/L"})["profile_unit"] == "mg/L"


def test_units_that_mean_nothing_are_dropped():
    lab = table(IN_PPB)
    s = lab.usable({"profile_unit": "cm", "column_units": {"Hg": "ppb", "Zn": 3, "SiO2": "meters"}})
    assert s["profile_unit"] == "file" and s["column_units"] == {"Hg": "ppb"}
    assert lab.usable({"column_units": 3})["column_units"] == {}


def test_error_bars_follow_the_unit():
    lab = table("Depth (m),Hg (ppm),Hg 1s\n" + "".join(f"{i},{0.04 + i / 100},0.01\n" for i in range(6)))
    def bars(unit):
        shown = lab.show(PROFILE, lab.settings | {"errors": 2, "profile_unit": unit})[1]
        return [round(e[0], 6) for e in shown["errors"]]
    assert bars("ppm") == [.02] * 6 and bars("ppb") == [20] * 6


# ── The names of the diagrams ───────────────────────────────────────────────────

def test_a_diagram_is_named_after_what_it_tells():
    """"Zircon" or "Apatite" alone says what was analysed, not what the figure is for."""
    for said in (*DIAGRAMS, *(title for title, *_ in accueil.SHOWN.values())):
        assert not said.lower().startswith(("zircon", "apatite")), said
    assert "Oxybarométrie et température (zircon)" in DIAGRAMS and accueil.SHOWN["zircons"][0] == "Oxybarométrie sur zircon"


def test_what_was_kept_under_a_former_name_is_found_again():
    lab, zone = Studio.example("taurus"), {"shape": "box", "x": [-2, 0], "y": [0, 2]}
    s = lab.usable({"titles": {"Apatite : type de gisement": "Taurus"}, "zones": {"Apatite : type de gisement": [zone]}})
    assert s["titles"] == {"Type de gisement (apatite)": "Taurus"} and s["zones"] == {"Type de gisement (apatite)": [zone]}
    both = {"Apatite : type de gisement": "Avant", "Type de gisement (apatite)": "Après"}
    assert lab.usable({"titles": both})["titles"] == {"Type de gisement (apatite)": "Après"}


def test_every_former_name_leads_to_a_diagram():
    assert set(OPTIONS["renamed"].values()) <= set(DIAGRAMS) and not set(OPTIONS["renamed"]) & set(DIAGRAMS)


def test_each_mineral_or_granite_diagram_says_what_it_is_for():
    page = (ROOT / "web/site.js").read_text(encoding="utf-8")
    notes = page[page.index("const FIGURE_NOTES"):]
    notes = notes[:notes.index("\n};")]
    notes = notes.replace("[ZR_SATURATION]:", '"Saturation en zircon (Zr, M)":')
    assert all(f'"{name}":' in notes for name in DIAGRAMS if "zircon" in name or "apatite" in name or "granite" in name)


# ── Granites ────────────────────────────────────────────────────────────────────

GRANITES = [name for name, (_, family, _) in DIAGRAMS.items() if name.startswith("Contexte des granites")]


def test_the_granites_of_arizona_have_their_tectonic_setting():
    lab = Studio.example("arizona")
    assert len(GRANITES) == 4
    drawn = [name for name in GRANITES if lab.why_not(name, lab.settings) is None]
    assert "Contexte des granites (Rb, Y + Nb)" in drawn
    for name in drawn:
        svg, places = lab.show(name, lab.settings, 60)
        assert svg and places["points"]


@pytest.mark.parametrize("row, why", [
    ("70,60,15,6,1.5,0.5", [None] * 4),
    ("56,60,15,6,1.5,0.5", [None] * 4),
    ("49,60,15,6,1.5,0.5", ["Réservé aux granites : SiO₂ trop bas"] * 4),
    (",60,15,6,1.5,0.5", [None] * 4),
    ("70,60,15,6,,", [None, None, "Il manque Yb, Ta", "Il manque Yb, Ta"]),
    ("70,60,15,0,1.5,0.5", ["Aucune analyse avec Rb, Y et Nb au-dessus de zéro", "Aucune analyse avec Y et Nb au-dessus de zéro", None, None]),
])
def test_the_setting_of_a_granite_needs_a_granite_and_its_elements(row, why):
    lab = table(f"Sample,SiO2 (wt%),Rb (ppm),Y (ppm),Nb (ppm),Yb (ppm),Ta (ppm)\na,{row}\nb,{row}\n")
    assert [lab.why_not(name, lab.settings) for name in GRANITES] == why


def test_a_table_with_a_few_granites_among_basalts_is_accepted():
    lab = table("Sample,SiO2 (wt%),Rb (ppm),Y (ppm),Nb (ppm)\na,49,5,20,3\nb,50,6,21,3\nc,72,150,30,12\n")
    assert lab.why_not("Contexte des granites (Rb, Y + Nb)", lab.settings) is None


@pytest.mark.parametrize("example", ["taurus", "zircons", "yucatan"])
def test_minerals_and_waters_have_no_granite_diagram(example):
    lab = Studio.example(example)
    assert all(lab.why_not(name, lab.settings) for name in GRANITES)


# ── Age spectra ─────────────────────────────────────────────────────────────────

def test_the_spectra_open_on_detrital_grains():
    grains = Studio.example("caucasus")
    d = grains.describe()
    assert d["first"] == SPECTRUM and d["settings"]["group"] == "Sample" and d["spec"]["errors"] and d["spec"]["several"]
    assert 1000 < d["spec"]["kept"] < d["spec"]["dated"] == 1195
    _, places = grains.show(SPECTRUM, d["settings"])
    assert len(places["points"]) == d["spec"]["kept"] and len({p[2] for p in places["points"]}) == d["spec"]["kept"]
    assert {p[3] for p in places["points"]} == set(range(5))
    row, age = next((p[2], p[4]) for p in places["points"])
    said = dict((k, v) for k, v, _ in grains.sample(row, d["settings"]))
    assert f"{age:.1f}" in (said["206Pb/238U age (Ma)"], said["207Pb/206Pb age (Ma)"])


def test_the_maximum_age_of_the_deposit():
    grains = Studio.example("caucasus")
    assert grains.settings["spec_youngest"] == "yc2s"
    said = {}
    for method in ("yc2s", "yc1s", "ysg", "mla", None):
        said[method] = re.findall(r"MDA = ([\d.]+) ± ([\d.]+) Ma", every_word(drawn(grains, SPECTRUM, spec_youngest=method)))
    assert [len(found) for found in said.values()] == [5, 5, 5, 5, 0]
    assert all(float(one[0]) <= float(more[0]) for one, more in zip(said["ysg"], said["yc2s"]))
    bare = table("Sample,Age\nA,300\nB,310\nC,500\n")
    assert "MDA" not in every_word(drawn(bare, SPECTRUM)) and bare.describe()["spec"]["errors"] is False


def test_removing_a_grain_and_changing_a_group():
    grains = Studio.example("caucasus")
    kept = grains.describe()["spec"]["kept"]
    point = grains.show(SPECTRUM, grains.settings)[1]["points"][0][2]
    fewer = {**grains.settings, "points": {str(point): {"removed": True}}, "groups": {"SV1": {"color": "#ff0000"}}}
    assert len(grains.show(SPECTRUM, fewer)[1]["points"]) == kept - 1
    svg = grains.draw(SPECTRUM, fewer, "svg").decode()
    assert "#ff0000" in svg


def test_a_simple_list_of_ages():
    ages = table("Sample,Age (Ma),± (Ma)\n" + "".join(f"{'AB'[i % 2]},{300 + 7 * i},{3 + i / 10}\n" for i in range(40)))
    d = ages.describe()
    assert d["first"] == SPECTRUM and d["settings"]["group"] == "Sample" and d["spec"]["unsaid"] and not d["spec"]["several"]
    assert ages.why_not(SPECTRUM, ages.usable({"spec_curve": "pdp"})) is None
    one, two = (ages.draw(SPECTRUM, {**ages.settings, "spec_curve": "pdp", "errors_read": n}, "svg") for n in (1, 2))
    assert one != two
    bare = table("Sample,Age\nA,300\nB,310\nC,500\n")
    assert "erreur" in bare.why_not(SPECTRUM, bare.usable({"spec_curve": "pdp"}))


def test_no_spectrum_of_the_ages_of_rocks():
    rocks = table("Sample,SiO2,MgO,Age (Ma)\nA,50,8,300\nB,55,5,310\nC,60,3,320\n")
    assert "U-Pb" in rocks.why_not(SPECTRUM, rocks.usable({}))
    all_out = table("Sample,206Pb/238U age,207Pb/206Pb age\nA,1200,1900\nB,1300,2000\n")
    assert "discordants" in all_out.why_not(SPECTRUM, all_out.usable({}))
    assert all_out.why_not(SPECTRUM, all_out.usable({"spec_discordance": None})) is None


# ── Valeurs calculées ────────────────────────────────────────────────────────

def test_the_calculated_values_as_a_file(rocks):
    head, *lines = rocks.calculated(rocks.settings)
    assert head[:3] == ["Ligne", "Nom", "Rock_type"] and {"TAS", "Mg#", "(La/Yb)N"} <= set(head)
    assert len(lines) == len(rocks.df) and all(len(line) == len(head) for line in lines)
    assert "," in lines[0][head.index("Mg#")] and "." not in lines[0][head.index("Mg#")]
    without = rocks.calculated({**rocks.settings, "points": {"0": {"removed": True}}})
    assert len(without) == len(lines)


def test_the_table_and_the_triangle_give_the_same_index(rocks):
    for on in (False, True):
        s = {**rocks.settings, "group": None, "cia_carbonates": on}
        head, *lines = rocks.calculated(s)
        written = [float(line[head.index("CIA")].replace(",", ".")) for line in lines]
        height = np.ma.filled(drawn(rocks, "Altération météorique (A-CN-K, CIA)", **s).axes[0].collections[-1].get_offsets(), np.nan)[:, 1]
        assert written == pytest.approx(list(100 * height / (np.sqrt(3) / 2)), rel=1e-3)


def test_a_cell_cannot_become_a_formula_of_the_spreadsheet():
    studio = table("Sample,SiO2,Na2O,K2O\n=1+1,50,2,1\n@b;c,60,3,2\n")
    text = studio.calculated_file(studio.settings)
    assert text.startswith("\ufeffLigne;Nom;TAS") and "\n2;'=1+1;Basalt" in text and "'@b;c\"" in text


def test_the_calculated_values_of_one_sample(rocks):
    found = {name: value for name, value, _ in rocks.sample_calculated(0, rocks.settings)}
    assert found["TAS"] == rocks.calculated(rocks.settings)[1][rocks.calculated(rocks.settings)[0].index("TAS")] and float(found["Mg#"]) > 0
    zircons = Studio.example("zircons")
    assert {"T Ti-in-zircon", "ΔFMQ"} <= {name for name, *_ in zircons.sample_calculated(3, zircons.settings)}


# ── Minéraux ─────────────────────────────────────────────────────────────────

PROBE = """Point,Mineral,SiO2,TiO2,Al2O3,Cr2O3,FeO,MnO,MgO,NiO,CaO,Na2O,K2O
p1,cpx,51.5,0.6,3.1,0.4,6.8,0.2,16.1,0.02,20.8,0.3,0
p2,opx,54.8,0.2,1.8,0.3,11.2,0.25,29.6,0.05,1.7,0.03,0
p3,plg,51.2,0.05,30.8,0,0.5,0,0.1,0,13.9,3.6,0.1
p4,chr,0.05,0.8,22.5,38.4,24.8,0.3,12.4,0.15,0,0,0
"""


def test_a_table_of_minerals_opens_on_the_most_frequent_one():
    probe = table(PROBE)
    seen = probe.describe()
    assert seen["first"] == "Nom des pyroxènes (En-Fs-Wo)" and seen["diagrams"][0]["family"] == "Minéraux (microsonde)"
    why = {d["name"]: d["why"] for d in seen["diagrams"]}
    assert why["Nom des feldspaths (An-Ab-Or)"] is None and why["Olivines (NiO, forstérite)"] == "Réservé aux analyses d’olivines (oxydes en %)"
    assert len(drawn(probe, "Nom des pyroxènes (En-Fs-Wo)", group="Mineral").axes[0].collections) >= 2


def test_minerals_are_colored_by_their_own_column():
    assert table(PROBE).settings["group"] == "Mineral"
    assert table(PROBE.replace("Mineral", "Phase analysée")).settings["group"] == "Phase analysée"
    assert table("Sample,Mineral,SiO2,Na2O,K2O\na,x,50,2,1\nb,x,60,3,2\nc,y,60,3,2\n").settings["group"] is None


def test_minerals_without_a_column_that_names_them_are_recognized():
    bare = "\n".join(",".join(line.split(",")[:1] + line.split(",")[2:]) for line in PROBE.splitlines()) + "\n"
    probe = table(bare)
    assert probe.settings["group"] == RECOGNIZED and RECOGNIZED in probe.describe()["group_options"]
    assert [g["name"] for g in probe.describe()["groups"]] == ["Feldspar", "Pyroxene", "Spinel"]
    assert RECOGNIZED not in probe.describe()["names_cols"] and [c["raw"] for c in probe.columns][:2] == ["Point", "SiO2"]
    head = probe.calculated(probe.settings)[0]
    assert head[2] == "Mineral (calculated)" and RECOGNIZED not in head       # once is enough
    assert RECOGNIZED not in table(PROBE).df.columns                          # the file already says it


ROCK_FIGURES = ("TAS", "K₂O vs SiO₂", "AFM", "Indice de Shand", "MALI (Frost 2001)", "Ferreux ou magnésien (Frost)",
                "Altération hydrothermale (AI, CCPI)", "Grès (Pettijohn)", "Basaltes normatifs (Ne-Ol-Di-Hy-Q)", "Minéraux normatifs (CIPW)")


@pytest.mark.parametrize("name", ROCK_FIGURES)
def test_minerals_are_not_classified_as_rocks(name, rocks):
    probe = table(PROBE)
    assert probe.why_not(name, probe.settings) == "Réservé aux roches totales"
    with pytest.raises(ValueError):
        probe.draw(name, probe.settings)
    assert rocks.why_not(name, rocks.settings) is None


def test_a_rock_is_not_shown_as_a_mineral(rocks):
    assert all(rocks.why_not(n, rocks.settings) for n in MINERALS)


# ── Altération, grès, séries ─────────────────────────────────────────────────

def test_plutonic_rocks_change_the_norm(rocks):
    wide = [[b.get_width() for b in drawn(rocks, "Minéraux normatifs (CIPW)", norm_plutonic=on).axes[0].patches] for on in (False, True)]
    assert wide[0] != wide[1]
    s = {**rocks.settings, "group": None}
    tables = [rocks.calculated({**s, "norm_plutonic": on}) for on in (False, True)]
    at = tables[0][0].index("Mt (norm)")
    assert tables[0][1][at] != tables[1][1][at]


def test_carbonates_of_a_sediment_reach_the_triangle(rocks):
    name = "Altération météorique (A-CN-K, CIA)"
    plain, corrected = (np.ma.filled(drawn(rocks, name, group=None, cia_carbonates=on).axes[0].collections[-1].get_offsets(), np.nan)[:, 1]
                        for on in (False, True))
    assert (corrected >= plain - 1e-12).all() and (corrected > plain).any()


def test_why_a_rock_figure_is_missing():
    name = "Contexte des basaltes (Ti, V)"
    granites = table("Sample,SiO2,TiO2,V\na,72,0.2,10\nb,74,0.1,8\n")
    assert granites.why_not(name, granites.settings) == "Réservé aux basaltes : SiO₂ trop haut"
    assert granites.why_not("Ferreux ou magnésien (Frost)", granites.settings) == "Il manque MgO, fer total"
    zircons = Studio.example("zircons")
    assert all(zircons.why_not(n, zircons.settings) for n in ROCK_PLACES)


# ── Deux axes et triangle au choix ───────────────────────────────────────────

AXES, TRIANGLE = "Deux axes au choix", "Triangle au choix"


def test_free_axes_reach_the_figure(rocks):
    fig = drawn(rocks, AXES, xy_x="SiO2", xy_y="(La/Yb)N", xy_log_y=True, xy_fit="all")
    ax = fig.axes[0]
    assert ax.get_xlabel() == "SiO$_2$ (wt%)" and ax.get_ylabel() == "(La/Yb)$_N$" and ax.get_yscale() == "log"
    assert len(ax.lines) == 1
    corners = {t.get_text() for t in drawn(rocks, TRIANGLE, tri_top="FeOT", tri_left="Na2O+K2O", tri_right="MgO").axes[0].texts}
    assert {"FeO$_T$", "Na$_2$O + K$_2$O", "MgO"} <= corners


def test_the_chosen_axes_are_told(rocks):
    free = rocks.describe()["free"]
    assert free["xy"][0] == "SiO2" and len(free["corners"]) == 3
    assert {"SiO2", "Mg#", "Eu/Eu*", "FeOT"} <= set(free["names"])


@pytest.mark.parametrize("text, said", [
    ("La/Zz", "« Zz » n’est pas dans le tableau"), ("207Pb/206Pb", "207Pb/206Pb n’est pas dans le tableau"), ("La/", "s’arrête trop tôt"),
    ("(La", "parenthèse"), ("La Yb", "Il manque un signe avant « Yb »"), ("SiO2+La", "wt% et ppm ne s’additionnent pas"),
    ("SiO2N", "SiO2 n’a pas de valeur dans la chondrite"), ("3", "Il faut au moins une colonne"), ("", "Écris"),
])
def test_a_formula_that_cannot_be_read_is_explained_in_french(rocks, text, said):
    answer = rocks.formula(text)
    assert not answer["count"] and said in answer["why"]


def test_a_formula_says_how_many_samples_have_it(rocks):
    assert rocks.formula("La/Yb") == {"count": len(rocks.df), "label": "La/Yb", "why": None}
    assert rocks.formula("SiO₂")["label"] == "SiO₂ (wt%)"


def test_a_formula_of_another_table_is_left_out(rocks, zircons):
    kept = zircons.usable({"xy_x": "SiO2", "xy_y": "Th/U", "tri_top": "Zz"})
    assert kept["xy_x"] is None and kept["xy_y"] == "Th/U" and kept["tri_top"] is None


def test_corners_in_two_units_are_explained_in_french(rocks):
    with pytest.raises(ValueError, match="même unité : ici ppm et wt%"):
        rocks.draw(TRIANGLE, {**rocks.settings, "tri_top": "La"})
    table_of_two = table("Sample,SiO2,MgO,La,Yb\na,50,1,,\nb,60,2,,\nc,,,3,1\nd,,,4,2\n")
    with pytest.raises(ValueError, match="Aucune analyse n’a toutes ces valeurs"):
        table_of_two.draw(AXES, {**table_of_two.settings, "xy_x": "SiO2", "xy_y": "La"})


def test_the_density_takes_a_ratio_too(rocks):
    ax = drawn(rocks, "Densité de points (2D)", density_x="SiO2", density_y="La/Yb").axes[0]
    assert ax.get_ylabel() == "La/Yb" and rocks.why_not("Densité de points (2D)", {**rocks.settings, "density_y": "La/Yb"}) is None


def test_points_of_the_free_figures_can_be_picked(rocks):
    places = rocks.show(AXES, {**rocks.settings, "xy_x": "SiO2", "xy_y": "Na2O+K2O", "xy_fit": "all"})[1]
    assert len(places["points"]) == len(rocks.df) and places["panels"][0] == ["SiO₂ (wt%)", "Na₂O + K₂O (wt%)"]
    assert len(rocks.show(TRIANGLE, rocks.settings)[1]["points"]) == len(rocks.df)


def test_a_point_apart_does_not_break_the_lines():
    canyon = Studio.example("grand_canyon")
    ax = drawn(canyon, AXES, xy_fit="group", points={"0": {"color": "#ff0000"}, "3": {"size": 90}}, groups={"Group 1": {"color": "#123456"}}).axes[0]
    lines = {line.get_gid(): line.get_color() for line in ax.lines if (line.get_gid() or "").startswith("group:")}
    assert len(lines) > 2 and lines["group:Group 1"] == "#123456"


def test_an_axis_without_any_point_says_so():
    studio = table("Sample,SiO2,MgO\na,50,1\nb,60,2\nc,70,3\n")
    assert studio.formula("log(SiO2-90)") == {"count": 0, "label": "log(SiO₂ − 90)", "why": "Aucune analyse n’a cette valeur"}


def test_the_page_hides_the_settings_of_points_where_there_are_none(rocks):
    """The lists of web/site.js follow what is drawn."""
    page = (Path(__file__).parent.parent / "web" / "site.js").read_text(encoding="utf-8")
    listed = {key: re.findall(r'"([^"]+)"', re.search(rf"const {key} = \[(.*?)\];", page)[1]) for key in ("WITHOUT_POINTS", "WITHOUT_GROUPS", "OWN_COLORS")}
    usable = [n for n in DIAGRAMS if rocks.why_not(n, rocks.settings) is None]
    none = {n for n in usable if not rocks.show(n, rocks.settings, 40)[1]["points"]}
    assert none - set(listed["WITHOUT_POINTS"]) == {"Violons"}              # each analysis is drawn over its violin
    assert set(listed["WITHOUT_POINTS"]) <= none
    for name in listed["WITHOUT_POINTS"]:
        plain = rocks.draw(name, rocks.settings, "png")
        assert rocks.draw(name, {**rocks.settings, "size": 150, "alpha": 0.2, "fill": "open", "outline_width": 4}, "png") == plain, name
    session = table(SESSION_CSV)                                            # a reference material measured again and again
    for name in listed["WITHOUT_GROUPS"]:
        of = rocks if name in usable else session
        assert of.draw(name, {**of.settings, "group": None}, "png") == of.draw(name, of.settings, "png"), name
    for name in listed["OWN_COLORS"]:
        assert rocks.draw(name, {**rocks.settings, "palette": "Tol bright"}, "png") == rocks.draw(name, rocks.settings, "png"), name


def test_hafnium_of_zircons():
    head = "Sample,Preferred_Age,176Hf_177Hf_ratio,176Hf_177Hf_2sigma,176Lu_177Hf_ratio\n"
    rows = "".join(f"{'AB'[i % 2]},{500 + 40 * i},{0.2823 - i * 1e-5:.6f},0.00005,0.001\n" for i in range(8))
    grains = table(head + rows)
    name = "Manteau ou croûte recyclée (εHf, âge)"
    assert grains.why_not(name, grains.usable({})) is None
    assert "1 Ga" in {t.get_text() for t in drawn(grains, name).axes[0].texts} and "1 Ga" not in {t.get_text() for t in drawn(grains, name, hf_crust=False).axes[0].texts}
    assert {"εHf(t)", "Hf TDM2 (Ma)"} <= set(grains.calculated(grains.usable({}))[0])
    without = table(head.replace("176Lu_177Hf_ratio", "Note") + rows)
    assert "176Lu/177Hf" in without.why_not(name, without.usable({}))
    today = table("Sample,Age (Ma),eHf\nA,500,-3\nB,600,-4\nC,700,-5\n")
    assert "d'aujourd'hui" in today.why_not(name, today.usable({}))
    given = table("Sample,Age (Ma),eHf(t)\nA,500,-3\nB,600,-4\nC,700,-5\n")
    assert given.why_not(name, given.usable({})) is None


def test_first_figure_of_monazites_and_of_dated_hafnium():
    phosphates = "Spot,La ppm,Ce ppm,Nd ppm,Sm ppm,Gd ppm,Yb ppm,Lu ppm,SiO2,CaO,MgO,Al2O3\n" + "\n".join(f"m{i},130000,21700{i},110000,18000,30000,500,60,1.{i},0.3,0.1,0.1" for i in range(5))
    assert Studio.read("m.csv", phosphates.encode()).describe()["first"].startswith("Terres rares")
    zircons = "Grain,Best age (Ma),176Hf/177Hf,176Lu/177Hf\n" + "\n".join(f"z{i},{500 + 10 * i},0.2824{i % 10},0.001" for i in range(80))
    assert Studio.read("z.csv", zircons.encode()).describe()["first"] == "Manteau ou croûte recyclée (εHf, âge)"


def test_a_table_without_rows_says_so():
    with pytest.raises(ValueError, match="pas de lignes"):
        Studio.read("vide.csv", b"Sample,SiO2,MgO\n")


def test_a_wide_table_opens_with_few_calculations(monkeypatch):
    from geochem import uncertainty
    calls = []
    find = uncertainty.find
    monkeypatch.setattr(uncertainty, "find", lambda *a, **k: calls.append(1) or find(*a, **k))
    wide = "Sample," + ",".join(f"Essai {i}" for i in range(150)) + ",SiO2\n" + "\n".join(f"a{i}," + ",".join(["x1"] * 150) + ",50" for i in range(4))
    Studio.read("w.csv", wide.encode()).describe()
    assert len(calls) < 10


def test_figures_of_the_sulfides_and_of_the_white_micas():
    sulfides = "Point,Fe wt%,Cu wt%,S wt%,Zn wt%\n" + "\n".join(["a,46.5,0,53.4,0", "b,46.4,0.1,53.5,0", "c,30.4,34.6,35,0", "d,4,0,33,63"])
    seen = Studio.read("s.csv", sulfides.encode())
    assert seen.describe()["first"] == "Sulfures (Cu-Fe-S)" and set(seen.df["Minéral reconnu"]) == {"Pyrite", "Chalcopyrite", "Sphalerite"}
    assert seen.why_not("Facteur d'enrichissement", seen.settings) and seen.why_not("Micas blancs (phengite, paragonite)", seen.settings)
    micas = "Point,SiO2,TiO2,Al2O3,FeO,MgO,Na2O,K2O\n" + "\n".join(f"m{i},{47 + i / 10},0.5,34,2,1.2,0.6,9.9" for i in range(4))
    seen = Studio.read("m.csv", micas.encode())
    assert seen.describe()["first"] == "Micas blancs (phengite, paragonite)" and "cuivre" in seen.why_not("Sulfures (Cu-Fe-S)", seen.settings)


def test_isochrons_of_garnets_and_of_shales():
    x = [0.012, 0.6, 1.4, 2.9]
    garnets = Studio.read("g.csv", ("Sample,176Lu/177Hf,176Hf/177Hf\n" + "\n".join(f"g{i},{a},{0.28245 + a * 0.00806:.6f}" for i, a in enumerate(x))).encode())
    d = garnets.describe()
    assert d["first"] == "Isochrone Lu-Hf" and d["errors_given"] == {"Isochrone Lu-Hf": False}
    assert garnets.why_not("Isochrone Re-Os", garnets.usable({})) == "Il manque 187Re/188Os"
    shales = Studio.read("s.csv", ("Sample,187Re/188Os,187Os/188Os\n" + "\n".join(f"g{i},{100 * a + 90},{0.62 + a * 0.3:.4f}" for i, a in enumerate(x))).encode())
    assert shales.describe()["first"] == "Isochrone Re-Os"
    text = [drawn(shales, "Isochrone Re-Os", iso_os=e).axes[0].texts[0].get_text() for e in (0.5, 5)]
    assert text[0] != text[1]


def test_no_isochron_of_zircons():
    grains = Studio.read("z.csv", b"Sample,Age (Ma),176Lu/177Hf,176Hf/177Hf\na,500,0.0005,0.2820\nb,510,0.001,0.2824\nc,520,0.002,0.2828\n")
    assert "zircon" in grains.why_not("Isochrone Lu-Hf", grains.usable({}))


def test_texture_of_sediments_and_of_soils():
    grains = Studio.read("g.csv", b"Sample,Site,Sable (%),Limon (%),Argile (%)\na,x,60,30,10\nb,x,20,50,30\nc,y,5,90,5\n")
    d = grains.describe()
    assert d["first"] == "Texture des s\u00e9diments (Folk)" and "Texture des sols (USDA)" in [f["name"] for f in d["diagrams"] if not f["why"]]
    assert "Sediment" in drawn(grains, d["first"]).axes[0].get_title()
    head, *rows = grains.calculated(grains.settings)
    assert any("Folk" in str(h) for h in head)
    assert [c.get("beside") for c in d["columns"]] == [None, None, "Sable", "Silt", "Argile"]
    other = Studio.read("g.csv", b"Sample,Sand,Silt,Clay,Zr ppm\na,1,2,3,100\nb,2,3,4,120\n")
    assert "100 %" in other.why_not("Texture des sols (USDA)", other.usable({}))
    assert "argile" in (rocks := Studio.example("grand_canyon")).why_not("Texture des sols (USDA)", rocks.usable({}))


def test_grain_sizes_of_a_laser():
    sizes = [1.5 ** i for i in range(-2, 18)]
    line = lambda name, middle: ",".join([name, *(f"{100 * 0.3891 / 2 ** 0.5 * np.exp(-((i - middle) / 2) ** 2 / 2) * 0.725:.4f}" for i in range(20))])
    laser = Studio.read("psa.csv", "\n".join([",".join(["SampleID", *(f"{s:.5g}" for s in sizes)]), line("a", 8), line("a", 8.2), line("b", 12)]).encode())
    d = laser.describe()
    assert d["first"] == "Courbes granulom\u00e9triques" and laser.settings["group"] == "Sample"
    assert {c.get("beside") for c in d["columns"][1:]} == {"Taille de grains"}
    open_to = [f["name"] for f in d["diagrams"] if not f["why"]]
    assert {"Granulom\u00e9trie cumul\u00e9e", "Taille et tri des grains (Folk et Ward)", "Texture des s\u00e9diments (Folk)"} <= set(open_to)
    assert any("D50" in str(h) for h in laser.calculated(laser.settings)[0])
    for name in open_to:
        drawn(laser, name)
    places = laser.show(d["first"], laser.settings, 80)[1]
    assert places["panels"][0][2] == [] and {p[2] for p in places["points"]} == {0, 1, 2}      # curves, along sizes and not elements
    rocks = Studio.example("grand_canyon")
    assert "taille de grains" in rocks.why_not(d["first"], rocks.usable({}))


PLACES = "Sample,Site,Latitude,Longitude,Cu ppm\na,n,44.1,3.0,10\nb,s,44.3,3.4,5000\nc,n,44.2,3.2,\nd,s,,,30\n"


def test_the_map_is_colored_by_group_or_by_an_element():
    name = "Carte des \u00e9chantillons"
    places = table(PLACES)
    s = {**places.settings, "group": "Site"}
    assert places.why_not(name, places.usable(s)) is None
    seen = places.show(name, s, 80)[1]
    assert sorted(p[2] for p in seen["points"]) == [0, 1, 2] and seen["panels"][0] == ["Longitude", "Latitude"]
    by_copper = {**s, "map_color": "Cu", "map_scale": "log"}                     # as settings kept from before
    assert sorted(p[2] for p in places.show(name, by_copper, 80)[1]["points"]) == [0, 1, 2]
    assert places.usable(by_copper)["color_value"] == "Cu" and places.usable({**s, "color_value": "Zn"})["color_value"] is None
    only = places.usable({**by_copper, "points": {"0": {"removed": True}, "1": {"removed": True}}})
    assert "deux endroits" in places.why_not(name, only)
    rocks = Studio.example("caucasus")
    assert "latitude" in rocks.why_not(name, rocks.usable({}))


def test_a_table_of_places_opens_on_the_map():
    d = table("Sample,Lat,Long\na,44.1,3.0\nb,44.3,3.4\nc,44.2,3.2\n").describe()
    assert d["first"] == "Carte des \u00e9chantillons"


RE_OS = "Sample,Molybdenite_ReOs_Date,Molybdenite_ReOs_Date_Unc,Re ppm\n" + "".join(
    f"{site}_{i},{age + i / 10},0.5,{100 + i}\n" for site, age in (("BC", 38), ("HE", 28)) for i in range(1, 6)) + "HE_6,90,0.5,3\n"


def test_dates_of_molybdenites_open_on_their_weighted_mean():
    name, stems = "\u00c2ge moyen pond\u00e9r\u00e9", "Nom sans son num\u00e9ro"
    dates = table(RE_OS)
    d = dates.describe()
    assert d["first"] == name and dates.settings["group"] == stems and stems in d["group_options"] and stems not in d["names_cols"]
    assert [g["name"] for g in d["groups"]] == ["BC", "HE"]
    assert "U-Pb" in dates.why_not("Spectre d'\u00e2ges U-Pb (zircons d\u00e9tritiques)", dates.usable({}))
    panels, points = (dates.show(name, dates.settings, 80)[1][k] for k in ("panels", "points"))
    assert len(panels) == 2 and sorted(p[2] for p in points if p[2] != 10) == list(range(10))
    alone = dates.show(name, {**dates.settings, "group": None}, 80)[1]
    assert len(alone["panels"]) == 1 and {p[2] for p in alone["points"]} == set(range(10))
    for other in ({"mean_reject": False}, {"mean_order": "table"}, {"group": None}, {"errors_read": 2}):
        assert dates.draw(name, {**dates.settings, **other}, "png", 60)


def test_names_without_their_number_are_offered_when_they_gather():
    def groups(names):
        return table("Sample,SiO2 wt%\n" + "".join(f"{n},{50 + i}\n" for i, n in enumerate(names))).describe()["group_options"]
    stems = "Nom sans son num\u00e9ro"
    assert stems in groups([f"{s}-{i}" for s in "XYZ" for i in range(4)])
    assert stems not in groups([f"AB-{i}" for i in range(9)])                       # a single sample
    assert stems not in groups([f"S{i}" for i in range(9)])                         # numbers of samples
    assert stems not in groups(["basalt", "andesite", "rhyolite"])


def test_too_many_samples_leave_those_without_a_date_together():
    rows = "".join(f"shale {i}_{k},,,{k + 1}\n" for i in range(40) for k in range(3))
    dates = table(RE_OS + rows)
    found = {g["name"] for g in dates.describe()["groups"]}
    assert found == {"BC", "HE", "Autres"}


def test_rocks_without_errors_have_no_weighted_mean():
    rocks = table("Sample,Age (Ma),SiO2 wt%\na,10,50\nb,12,60\n")
    assert "erreur" in rocks.why_not("\u00c2ge moyen pond\u00e9r\u00e9", rocks.usable({}))


@pytest.mark.parametrize("name", ["yucatan", "caucasus", "stockholm", "anshan"])
def test_the_list_of_figures_does_not_depend_on_their_looks(name):
    """describe() only works it out again when something else changes."""
    opened, fresh = Studio.example(name), Studio.example(name)
    opened.describe()
    usual = opened.settings
    other = {"palette": "Tableau 10", "color": "#ff0000", "size": 80, "alpha": 0.3, "title_size": 20, "font_size": 14, "grid": True, "look": "band",
             "legend_loc": "none", "names": True, "outline_width": 2, "log_height": 25, "log_line": 2, "dpi": 150, "error_width": 2, "shape": "s", "fill": "ring"}
    assert set(other) <= LOOKS <= set(usual)
    changed = {**usual, **other, "points": {"0": {"color": "#00ff00"}}}
    seen, expected = opened.describe(changed), fresh._describe(json.dumps(fresh.usable(changed)))
    assert opened._described.cache_info().misses == 1
    assert {k: v for k, v in seen.items() if k not in ("groups", "settings")} == expected
    assert seen["settings"]["size"] == 80 and all(g["size"] == 80 for g in seen["groups"])
    opened.describe({**changed, "points": {"0": {"removed": True}}})
    assert opened._described.cache_info().misses == 2


def test_a_point_on_the_very_edge_of_the_frame_answers_to_a_click():
    """A cumulative curve ends at 100 %, which is the top of its frame."""
    sizes = [2, 20, 63, 200, 630, 2000]
    text = "Sample," + ",".join(f"{s} um" for s in sizes) + "\n" + "\n".join(f"S{i}," + ",".join(map(str, row)) for i, row in enumerate(
        [[10, 20, 30, 25, 15, 0], [5, 15, 40, 40, 0, 0], [20, 30, 30, 10, 10, 0]]))
    opened = Studio.read("sizes.csv", text.encode())
    for look in ("simple", "band"):
        for dpi in (99, 108, 111):
            places = opened.show("Granulométrie cumulée", {**opened.settings, "look": look}, dpi)[1]
            ends = [p for p in places["points"] if p[5] == 100]
            assert {p[2] for p in ends} == {0, 1, 2}, (look, dpi)


def test_a_figure_is_laid_out_once_and_drawn_once():
    """Both are most of the wait after a click; more of them would not change the picture."""
    opened = Studio.example("oman")
    count = {"layout": 0, "draw": 0}

    def counted(name, usual):
        def call(*args, **kwargs):
            count[name] += 1
            return usual(*args, **kwargs)
        return call
    layout, draw = plt.Figure.tight_layout, FigureCanvasAgg.draw
    with patch.object(plt.Figure, "tight_layout", counted("layout", layout)), patch.object(FigureCanvasAgg, "draw", counted("draw", draw)):
        opened.show("TAS", opened.settings)
        assert count == {"layout": 1, "draw": 1}
    assert plt.Figure.tight_layout is layout


@pytest.mark.parametrize("name", ["TAS", "Boîtes à moustaches"])
def test_the_picture_of_the_page_is_the_one_of_the_file(name):
    """Whether it is cut out of the drawn figure or goes out of it."""
    opened = Studio.example("oman")
    shown = np.asarray(Image.open(io.BytesIO(opened.show(name, opened.settings, 100)[0])).convert("RGB"), int)
    saved = np.asarray(Image.open(io.BytesIO(opened.draw(name, opened.settings, "png", 100))).convert("RGB"), int)
    assert np.abs(np.array(shown.shape) - saved.shape).max() <= 2
    high, wide = np.minimum(shown.shape, saved.shape)[:2] - 2
    assert min(np.abs(shown[a:a + high, b:b + wide] - saved[c:c + high, d:d + wide]).mean()
               for a in range(2) for b in range(2) for c in range(2) for d in range(2)) < 3


def _signal(seed=0, sweeps=140, start=60):
    """A raw laser file, with invented counts."""
    draw = np.random.default_rng(seed)
    isotopes = {"Al27 -> 27": 1e7, "Ca43 -> 62": 3e4, "Rb85 -> 85": 2e6, "Lu175 -> 175": 1, "Sr88": 0}
    rows = [[0.5 * (i + 1), *(int(draw.poisson(level if i >= start else 20)) if level else int(i == 70) for level in isotopes.values())] for i in range(sweeps)]
    return ("run\nIntensity Vs Time,CPS\nTime [Sec]," + ",".join(isotopes) + "\n" + "\n".join(",".join(map(str, r)) for r in rows)).encode()


def test_the_raw_signal_of_a_laser_opens_on_its_figure():
    opened = Studio.read("GRT-1.csv", _signal())
    seen = opened.describe()
    assert seen["first"] == studio_signal and "signal brut" in seen["notes"][0]
    assert seen["isotopes"] == [f"{c} (cps)" for c in ("Al27 -> 27", "Ca43 -> 62", "Rb85 -> 85", "Lu175 -> 175", "Sr88")]
    assert opened.usable({**opened.settings, "columns": ["Sr88 (cps)"]})["columns"] == ["Sr88 (cps)"]
    assert not [d["name"] for d in seen["diagrams"] if d["why"] is None and d["family"].startswith(("Roches", "Isotopes"))]
    chosen = {**opened.settings, "columns": ["Rb85 -> 85 (cps)"], "signal_parts": False}
    assert opened.show(studio_signal, opened.settings)[0] != opened.show(studio_signal, chosen)[0]
    assert Studio.example("oman").why_not(studio_signal, Studio.example("oman").settings).startswith("Il faut le signal brut")


def test_several_signals_are_shown_side_by_side():
    opened = Studio.read_together([(f"GRT-{i}.csv", _signal(i)) for i in range(4)])
    assert opened.describe()["first"] == studio_signal
    assert len(opened.show(studio_signal, {**opened.settings, "group": None})[1]["frames"]) == 4


def test_each_isotope_keeps_its_color_and_the_legend_hides_nothing():
    opened = Studio.read("GRT-1.csv", _signal())
    with opened._figure(studio_signal, opened.settings) as (fig, *_):
        lines = fig.axes[0].lines
        assert len({line.get_color() for line in lines}) == len(lines) == 5
        fig.canvas.draw()
        assert fig.axes[0].get_legend().get_window_extent().x0 >= fig.axes[0].bbox.x1
    assert opened.show(studio_signal, opened.settings)[0] != opened.show(studio_signal, {**opened.settings, "palette": "Tol bright"})[0]


@pytest.mark.parametrize("group", [None, "own"])
def test_any_figure_is_colored_by_a_value(group):
    rocks = Studio.example("oman")
    group = group and rocks.settings["group"]
    plain = {**rocks.settings, "group": group}
    colored = {**plain, "color_value": "SiO2", "color_scale": "linear", "color_map": "magma"}
    for name in ("TAS", "Terres rares, chondrite (McDonough & Sun)", "AFM", "Matrice de nuages"):
        before, after = rocks.show(name, plain, 80), rocks.show(name, colored, 80)
        assert after[1]["by_value"] is True and before[1]["by_value"] is False, name
        assert before[0] != after[0] != rocks.show(name, {**colored, "color_map": "Blues"}, 80)[0]
        # who is who does not change, only the width of the picture
        assert [p[2:6] for p in after[1]["points"]] == [p[2:6] for p in before[1]["points"]]
        assert len(after[1]["frames"]) == len(before[1]["frames"])


def test_every_figure_can_be_asked_for_a_value():
    rocks = Studio.example("oman")
    s = {**rocks.settings, "color_value": "La/Yb"}
    for d in rocks.describe(s)["diagrams"]:
        if d["why"] is None:
            assert rocks.draw(d["name"], s, dpi=40)[:4] == b"\x89PNG", d["name"]


def test_a_table_of_elements_with_its_errors_in_the_cells():
    elements = {"Si": 25e4, "Ti": 5e3, "Al": 8e4, "Fe": 4e4, "Mg": 2e4, "Ca": 3e4, "Na": 2e4, "K": 2e4, "Zr": 150}
    rocks = table("Sample," + ",".join(f"{e} (ppm)" for e in elements) + "\n"
                  + "\n".join(f"P{i}," + ",".join(f"{v * (1 + i / 40):.0f} ± {v * .03:.0f}" for v in elements.values()) for i in range(6)))
    s = {**rocks.settings, "errors": 1}
    seen = rocks.show("TAS", s, 80)[1]
    assert len(seen["points"]) == 6 and seen["errors"][0][0] == pytest.approx(0.03 * 25 / 0.46743, rel=0.01)


# ── Several figures on one page ─────────────────────────────────────────────────

def test_a_plate_of_the_chosen_figures(rocks):
    s = {**rocks.settings, "plate_figures": ["TAS", "AFM", "K₂O vs SiO₂"], "plate_width": 140, "plate_letters": "(a)"}
    data, said = rocks.plate(s, "pdf")
    assert data.startswith(b"%PDF") and said["width"] == 140 and said["figures"] == ["TAS", "AFM", "K₂O vs SiO₂"] and not said["missing"]
    assert rocks.plate(s, "png", 60)[0].startswith(b"\x89PNG")


def test_a_plate_tells_what_the_data_do_not_allow(rocks):
    s = {**rocks.settings, "plate_figures": ["TAS", "Pb-Pb"]}
    data, said = rocks.plate(s, "png", 60)
    assert said["figures"] == ["TAS"] and said["missing"] == ["Pb-Pb"]
    with pytest.raises(ValueError, match="figure"):
        rocks.plate({**s, "plate_figures": ["Pb-Pb"]}, "png", 60)


def test_the_texts_of_a_plate_can_be_larger(rocks):
    small, large = (rocks.plate({**rocks.settings, "plate_figures": ["TAS", "AFM"], "plate_text": size}, "png", 60)[1] for size in (1, 1.6))
    assert large["most_text"] > 1.3 * small["most_text"]                          # the legend goes below, not beside: the width is for the figure


def test_the_settings_of_a_plate_are_checked(rocks):
    s = rocks.usable({**rocks.settings, "plate_figures": ["AFM", "nothing", "TAS", "AFM", 3], "plate_columns": 9, "plate_width": 1, "plate_letters": "z", "plate_text": 40})
    assert s["plate_figures"] == ["AFM", "TAS"] and (s["plate_columns"], s["plate_width"], s["plate_letters"], s["plate_text"]) == (2, 190, "a", 1.3)


def test_a_plate_without_the_titles(rocks):
    s = {**rocks.settings, "plate_figures": ["TAS", "Harker (oxydes vs SiO₂)"], "titles": {"TAS": "Mine"}}
    with_titles, without = (rocks.plate({**s, "plate_titles": how}, "svg")[0].decode() for how in (True, False))
    assert "<!-- Mine -->" in with_titles and "<!-- Mine -->" not in without
    assert "Harker Variation Diagrams" in with_titles and "Harker Variation Diagrams" not in without
    assert without.count("<!-- MgO (wt%)") + without.count("MgO") > 0          # what each small figure is stays


def test_the_plate_is_in_the_archive(rocks):
    import zipfile
    files = zipfile.ZipFile(io.BytesIO(rocks.archive({**rocks.settings, "plate_figures": ["TAS", "AFM"], "formats": ["svg", "eps"]}))).namelist()
    assert "planche.svg" in files and "planche.eps" not in files


# ── The curve of a model on two axes ────────────────────────────────────────────

MIXED = """Sample,Type,Rb (ppm),Sr (ppm),SiO2 (%),87Sr/86Sr
B1,Basalt,10,500,50,0.703
B2,Basalt,14,520,51,0.7032
M1,Mixed,90,320,60,0.707
G1,Granite,200,100,70,0.73
"""


def model_of(**changes):
    mixed = table(MIXED)
    s = {**mixed.settings, "group": "Type", "xy_x": "Rb", "xy_y": "Sr", "xy_model": "mix", **changes}
    return mixed, s, mixed.describe(s)["free"]["model"]


def curve(mixed, s):
    with mixed._figure("Deux axes au choix", s) as (fig, *_):
        lines = [line for line in fig.axes[0].lines if len(line.get_xdata()) > 50]
        return lines[0].get_xydata().tolist() if lines else None


def test_the_poles_of_a_mixture():
    mixed, s, model = model_of()
    families = dict((family, [key for _, key in poles]) for family, poles in model["poles"])
    assert families["Moyenne d’un groupe"] == ["group:Basalt", "group:Granite", "group:Mixed"]
    assert families["Un échantillon"] == ["sample:B1", "sample:B2", "sample:M1", "sample:G1"]
    assert "standard:UCC_Rudnick2003" in families["Une composition publiée"]
    assert (model["from"], model["to"], model["why"]) == ("sample:B1", "sample:G1", None)          # the ends of the X axis to begin with
    places = curve(mixed, s)
    assert places[0] == [10, 500] and places[-1] == [200, 100]


def test_a_mixture_from_the_mean_of_a_group_to_the_crust():
    mixed, s, model = model_of(xy_from="group:Basalt", xy_to="standard:UCC_Rudnick2003")
    places = curve(mixed, s)
    assert model["why"] is None and places[0] == [12, 510] and places[-1] == [84, 320]


def test_a_model_that_cannot_be_drawn_is_explained_and_the_points_stay():
    mixed, s, model = model_of(xy_y="87Sr/86Sr", xy_to="standard:UCC_Rudnick2003")
    assert "87Sr/86Sr" in model["why"] and curve(mixed, s) is None
    assert len(mixed.show("Deux axes au choix", s, 60)[1]["points"]) == 4


def test_the_coefficients_that_a_model_asks_for():
    mixed, s, model = model_of(xy_model="crystals")
    assert model["elements"] == ["Rb", "Sr"] and "Rb" in model["why"] and curve(mixed, s) is None
    mixed, s, model = model_of(xy_model="crystals", xy_d={"Rb": 0.1, "Sr": 2}, xy_until=0.5)
    assert model["why"] is None
    assert curve(mixed, s)[-1] == pytest.approx([10 * 0.5 ** -0.9, 250])
    s = mixed.usable({**s, "xy_d": {"Rb": -1, "Sr": 2, "x": "no"}, "xy_until": 7, "xy_model": "boom", "xy_from": 3})
    assert s["xy_d"] == {"Sr": 2} and s["xy_until"] == 0.5 and s["xy_model"] is None and s["xy_from"] is None


def test_assimilation_with_crystallization_takes_a_wall_rock_and_a_rate():
    mixed, s, model = model_of(xy_model="afc", xy_y="87Sr/86Sr", xy_x="Sr", xy_r=0.4)
    assert model["elements"] == ["Sr"] and (model["from"], model["to"]) == ("sample:B1", "sample:G1") and "coefficient" in model["why"]
    mixed, s, model = model_of(xy_model="afc", xy_y="87Sr/86Sr", xy_x="Sr", xy_from="group:Basalt", xy_to="group:Granite", xy_d={"Sr": 1.8}, xy_r=0.4)
    assert model["why"] is None and curve(mixed, s)[-1][1] > 0.704
    cited = [short for short, *_ in mixed.show("Deux axes au choix", s, 60)[1]["cited"]]
    assert "DePaolo (1981)" in cited
    assert mixed.usable({**s, "xy_r": 1})["xy_r"] == 0.3


def test_a_pole_that_is_no_longer_there_gives_the_first_choice():
    assert model_of(xy_from="sample:gone")[2]["from"] == "sample:B1"


def test_no_model_no_work():
    assert model_of(xy_model=None)[2] is None


# ── Résumé par groupe ────────────────────────────────────────────────────────

def test_the_summary_of_the_groups():
    lab = table("Sample,Rock_type,SiO2 (wt%),Sr (ppm),MgO (wt%)\nA,Granite,70,300,1\nB,Basalt,50,200,8\nC,Granite,72,310,1.5\n")
    head, *rows = lab.summary(lab.settings)
    assert head == ["Groupe", "Valeur", "Unité", "Analyses", "Moyenne", "Écart-type", "Médiane", "Minimum", "Maximum"]
    assert ["Granite", "Sr", "ppm", "2", "305", "7,07", "305", "300", "310"] in rows
    assert ["Basalt", "SiO2", "%", "1", "50", "", "50", "50", "50"] in rows
    ratios = table("Sample,87Sr/86Sr,143Nd/144Nd\nA,0.704512,0.512638\nB,0.704534,0.512642\n")
    assert [r[4] for r in ratios.summary(ratios.settings | {"group": None}) if r[1] == "87Sr/86Sr"] == ["0,704523"]
    whole = lab.summary(lab.settings | {"group": None})
    assert {r[0] for r in whole[1:]} == {"Toutes les analyses"}
    assert lab.summary_file(lab.settings).startswith("\ufeffGroupe;Valeur;Unité")


def test_the_archive_has_the_summary():
    import io, zipfile
    lab = table("Sample,Rock_type,SiO2,Sr\nA,Granite,70,300\nB,Basalt,50,200\n")
    assert "resume_par_groupe.csv" in zipfile.ZipFile(io.BytesIO(lab.archive(lab.settings | {"formats": ["png"], "dpi": 72}))).namelist()


def test_the_figure_comes_with_what_to_cite(rocks):
    cited = rocks.show("TAS", rocks.settings)[1]["cited"]
    assert [short for short, *_ in cited] == ["Le Bas et al. (1986)", "Irvine & Baragar (1971)", "Rickwood (1989)"]
    assert all(full.endswith(".") for _, full, _ in cited) and cited[0][2] == "10.1093/petrology/27.3.745"
    assert rocks.show("Harker (oxydes vs SiO₂)", rocks.settings)[1]["cited"] == []


def test_the_archive_lists_what_to_cite(rocks):
    data = rocks.archive(rocks.settings | {"formats": ["png"], "dpi": 72})
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        text = z.read("a_citer.txt").decode()
    assert "TAS : Le Bas et al. (1986), Irvine & Baragar (1971), Rickwood (1989)" in text
    assert text.count("Rickwood P.C. (1989)") == 1 and "10.5281/zenodo.25570552" in text and "Harker" not in text


# ── From the raw signal of a laser to a table of concentrations ──

def _laser_files():
    from tests.test_reduction import NIST, ROCK, _run
    def one(name, content, minute, seed):
        head = f"D:\\Data\\run.b\\{name}.d\nIntensity Vs Time,CPS\nAcquired      : 01/02/2024 10:{minute:02d}:00 using Batch run.b\n"
        return f"{name}.csv", (head + _run(content, seed=seed).to_csv(index=False, float_format="%.2f")).encode()
    return [one("NIST612-1", NIST, 0, 1), one("NIST612-2", NIST, 3, 2), one("aa-1", ROCK, 6, 3), one("aa-2", ROCK, 9, 4), one("bb-1", ROCK, 12, 5)]


def test_the_signal_of_a_session_becomes_a_table_of_concentrations():
    signal = Studio.read_together(_laser_files())
    d = signal.describe()
    assert d["laser"] == {"signal": True, "reduced": None} and signal.settings["group"] == "Analyse"
    can = signal.laser()
    assert [r["name"] for r in can["runs"]][:3] == ["NIST612-1", "NIST612-2", "aa-1"] and can["runs"][0]["material"] == "NIST612"
    assert can["internal"]["NIST612"][0] == ["Si29", "SiO2"] and can["first"]["glass"] == "NIST612"
    how = {"glass": "NIST612", "internal": "Si29", "content": 50}
    table = signal.reduced(how)
    d = table.describe()
    assert d["laser"] == {"signal": False, "reduced": how} and d["rows"] == 5
    assert d["first"] and d["errors"]["columns"] >= 3 and "NIST SRM 612" in d["notes"][0]
    assert [m["key"] for m in d["materials"]] == ["NIST612"]
    assert float(table.df.loc[2, "Sr"]) == pytest.approx(350, rel=0.03)
    drawn(table, "Boîtes à moustaches")
    assert [r[0] for r in table.show("Boîtes à moustaches", table.settings, 60)[1]["cited"]] == ["Longerich et al. (1996)"]
    assert table.signal is signal and table.reduced({**how, "content": 25}).signal is signal
    lines = table.laser()["file"].lstrip("\ufeff").splitlines()
    assert lines[0].startswith("Sample;Si (ppm);Ca (ppm);Ca 1σ (ppm)") and lines[3].startswith("aa-1;") and "," in lines[3] and "." not in lines[3]
    # read otherwise, it still knows where it comes from
    again, _ = table.read_as({"Sr (ppm)": {"name": None, "unit": None}}, table.settings)
    assert again.signal is signal and again.describe()["laser"]["reduced"] == how


@pytest.mark.parametrize("wrong", [
    {}, {"glass": "x"}, {"glass": 3, "content": "a"}, {"content": -1}, {"content": 1e9}, {"internal": ["Si29"]}, {"windows": {"aa-1": [5]}},
    {"windows": 3, "contents": 4, "skip": "x", "keep": -3, "drift": "?", "glass_runs": "aa"}, {"glass": "NIST612", "internal": "Si29", "windows": {"aa-1": [60, 20]}, "content": 50}])
def test_wrong_choices_for_the_laser_are_refused_or_ignored(wrong):
    signal = Studio.read_together(_laser_files())
    try:
        assert len(signal.reduced(wrong).df)
    except ValueError as e:
        assert str(e)


def test_other_tables_have_no_laser_signal():
    studio = Studio.example("oman")
    assert studio.describe()["laser"] is None
    with pytest.raises(ValueError):
        studio.reduced({"glass": "NIST612", "internal": "Si29", "content": 50})


WATERS, CARBONATES, SULFUR, MERCURY = "Eaux (δ¹⁸O, δD)", "Carbonates (δ¹³C, δ¹⁸O)", "Soufre (δ³⁴S)", "Mercure (Δ¹⁹⁹Hg, δ²⁰²Hg)"


def test_stable_isotopes_are_proposed_where_they_are_measured():
    rain = table("Sample,Site,d18O (‰ VSMOW),dD\n" + "\n".join(f"p{i},{'nord' if i % 2 else 'sud'},{-6 - i},{-38 - 8 * i}" for i in range(6)))
    said = {d["name"]: d["why"] for d in rain.describe()["diagrams"]}
    assert said[WATERS] is None and rain.describe()["first"] == WATERS
    assert said[CARBONATES] == "Il manque δ¹³C" and said[SULFUR] == "Il manque δ³⁴S" and said[MERCURY] == "Il manque δ²⁰²Hg et Δ¹⁹⁹Hg"
    assert not any("Samples" in t.get_text() for t in drawn(rain, WATERS).axes[0].texts)
    assert any("Samples: δD = 8.00" in t.get_text() for t in drawn(rain, WATERS, water_line=True).axes[0].texts)
    two = table("Sample,d18O,dD\na,-6,-38\nb,-7,-46\n")
    assert two.why_not(WATERS, two.usable({"water_line": True})) is None and drawn(two, WATERS, water_line=True)


def test_the_scale_of_carbonates_is_a_setting():
    veins = table("Sample,d13C,d18O\n" + "\n".join(f"v{i},{-5 + i / 2},{8 + i}" for i in range(6)))
    assert veins.why_not(CARBONATES, veins.settings) is None
    fig = drawn(veins, CARBONATES)
    assert "VPDB" in fig.axes[0].get_xlabel()
    assert "VSMOW" in drawn(veins, CARBONATES, carbonate_scale="VSMOW").axes[0].get_xlabel()
    assert drawn(veins, CARBONATES, carbonate_given="VPDB").axes[0].get_xlim()[1] > 10 > fig.axes[0].get_xlim()[1]
    assert veins.describe()["oxygen_scale"] == "VSMOW"


def test_sulfur_and_mercury_figures():
    ores = table("Sample,Type,d34S\n" + "\n".join(f"s{i},{'ABC'[i % 3]},{i - 4}" for i in range(9)))
    assert "MORB" in {t.get_text() for t in drawn(ores, SULFUR).axes[0].texts} and "MORB" not in {t.get_text() for t in drawn(ores, SULFUR, sulfur_sources=False).axes[0].texts}
    soils = table("Sample,Hg (ppb),d202Hg,D199Hg,D201Hg\n" + "\n".join(f"h{i},{20 + i},{-i / 5},{i / 20 - 0.2},{i / 21 - 0.2}" for i in range(8)))
    assert soils.why_not(MERCURY, soils.settings) is None and len(drawn(soils, MERCURY).axes) == 2


def test_each_point_of_an_isotope_figure_is_found_back():
    ores = table("Sample,Type,d34S\n" + "\n".join(f"s{i},{'ABC'[i % 3]},{i - 4 if i != 4 else ''}" for i in range(9)))
    _, places = ores.show(SULFUR, ores.settings)
    assert sorted(p[2] for p in places["points"]) == [0, 1, 2, 3, 5, 6, 7, 8]


def test_temperatures_and_pressures_of_minerals():
    garnet, biotite = [37.4, 0, 21.2, 34, 4.2, 1.5, 0.02, 0], [35.2, 2.4, 19, 19, 10, 0.05, 0.25, 9.2]
    hornblende, augite = [44.1, 1.4, 9.6, 19.2, 10, 10.4, 1.6, 1], [52.7, 0.5, 2.2, 6.7, 18.2, 18.2, 0.35, 0]
    table = pd.DataFrame([["S1", "R1", *garnet], ["S1", "R1", *biotite], ["S2", "R1", *garnet], ["S2", "R1", *biotite], ["S3", "R2", *hornblende], ["S3", "R2", *augite]],
                         columns=["Thin section", "Region", "SiO2", "TiO2", "Al2O3", "FeOT", "MgO", "CaO", "Na2O", "K2O"])
    minerals = Studio.read("m.csv", table.to_csv(index=False).encode())
    pair, cpx = "Température (grenat et biotite)", "Température (clinopyroxène)"
    for name in (pair, cpx, "Pression et température (amphibole)"):
        assert minerals.why_not(name, minerals.settings) is None
    assert minerals.why_not("Saturation en zircon (Zr, M)", minerals.settings)
    told = minerals.describe()
    assert told["pt_sample"] == "Thin section" and told["pt_samples"] == ["Thin section", "Region"]
    assert "8 kbar" in drawn(minerals, pair, pt_pressure=8).axes[0].get_title()
    points = lambda fig: np.ma.filled(fig.axes[0].collections[-1].get_offsets(), np.nan)
    assert len({round(x, 6) for x in points(drawn(minerals, pair, group=None))[:, 0] if x == x}) == 1
    assert "8 kbar" in drawn(minerals, cpx, pt_pressure=8).axes[0].get_ylabel()
    assert any("8 kbar" in name for name in minerals.calculated({**minerals.settings, "pt_pressure": 8})[0])


CRYSTAL_LIQUID = ("Pression et température (clinopyroxène et liquide)", "Pression et température (deux pyroxènes)", "Température (olivine et liquide)",
                  "Température (plagioclase et liquide)", "Équilibre du cristal et du liquide (Rhodes)", "Eau du magma (plagioclase et liquide)")


@pytest.fixture(scope="module")
def misti():
    return Studio.example("misti")


def test_crystals_and_their_liquids(misti):
    told = misti.describe()
    assert told["first"] == CRYSTAL_LIQUID[0]
    for name in CRYSTAL_LIQUID:
        assert misti.why_not(name, misti.settings) is None
        assert told["pairs"][name]["columns"][0] == "Sample" and told["pairs"][name]["crystals"] >= 20
    x = lambda fig: np.ma.filled(next(c for c in fig.axes[0].collections if type(c).__name__ == "PathCollection").get_offsets(), np.nan)[:, 0]
    dry, wet = (np.nanmedian(x(drawn(misti, CRYSTAL_LIQUID[0], group=None, pt_water=h))) for h in (0, 5))
    assert wet < dry - 30
    assert "Neave" in drawn(misti, CRYSTAL_LIQUID[0], pt_barometer="neave2017").axes[0].get_ylabel()
    own, every = (np.isfinite(x(drawn(misti, CRYSTAL_LIQUID[0], group=None, pt_liquids=c))).sum() for c in (None, "*"))
    assert own < every == 754
    strict = np.isfinite(x(drawn(misti, CRYSTAL_LIQUID[0], group=None, pt_strict=True))).sum()
    assert 0 < strict < own
    assert "clinopyroxene" in drawn(misti, CRYSTAL_LIQUID[4], pt_mineral="Clinopyroxene").axes[0].get_ylabel()
    assert "Fe$^{2+}$" in drawn(misti, CRYSTAL_LIQUID[4], pt_ferric=20).axes[0].get_xlabel()
    head = misti.calculated({**misti.settings, "pt_pressure": 3, "pt_water": 4})[0]
    assert {"P clinopyroxene-liquid (kbar)", "T olivine-liquid, 3 kbar (°C)", "T two pyroxenes (°C)"} <= set(head)
    assert "of its sample" in misti.caption(CRYSTAL_LIQUID[0], misti.settings)["method"]
    assert "of the table" in misti.caption(CRYSTAL_LIQUID[0], {**misti.settings, "pt_liquids": "*"})["method"]


def test_what_a_table_of_crystals_lacks(rocks):
    minerals = Studio.example("matan")
    assert "verre" in minerals.why_not(CRYSTAL_LIQUID[0], minerals.settings)
    assert "olivine" in rocks.why_not(CRYSTAL_LIQUID[2], rocks.settings)


def test_glasses_and_crystals_in_two_files():
    table = pd.read_csv(Path(__file__).parents[1] / "examples" / "published" / "misti_volcano.csv")
    parts = [table[table["Analysis"] == a].drop(columns="Analysis").dropna(axis=1, how="all").to_csv(index=False).encode() for a in ("Clinopyroxene", "Glass", "Whole rock")]
    both = Studio.read_together([(f"{n}.csv", part) for n, part in zip(("cpx", "glass", "rocks"), parts)])
    assert both.why_not(CRYSTAL_LIQUID[0], both.settings) is None
    assert both.describe()["pairs"][CRYSTAL_LIQUID[0]]["liquids"] == 332


def test_the_saturation_of_a_granite(rocks):
    name = "Saturation en zircon (Zr, M)"
    assert rocks.why_not(name, rocks.settings) is None and rocks.why_not("Saturation en apatite (P₂O₅, SiO₂)", rocks.settings) is None
    assert "Watson" in drawn(rocks, name, zr_method="watson1983").axes[0].get_title()
    assert "grenat" in rocks.why_not("Température (grenat et biotite)", rocks.settings)


def test_molybdenites_open_on_their_isochron():
    text = "Sample,187Re (ppm),187Os (ppb)\n" + "\n".join(f"m{i},{re},{re * 1.0005:.3f}" for i, re in enumerate((30, 85, 140, 260)))
    ores = Studio.read("m.csv", text.encode())
    name = "Isochrone Re-Os (molybdénite)"
    assert ores.why_not(name, ores.settings) is None and ores.describe()["first"] == name
    assert "Age = 60" in drawn(ores, name).axes[0].texts[0].get_text()


def test_a_rock_without_osmium_has_no_molybdenite_isochron(rocks):
    assert "¹⁸⁷Os" in rocks.why_not("Isochrone Re-Os (molybdénite)", rocks.settings)


def test_a_caption_counts_what_is_drawn(rocks):
    settings = {**rocks.settings, "points": {"0": {"removed": True}}}
    found = rocks.caption("TAS", settings, "en")
    drawn_there = {p[2] for p in rocks.show("TAS", settings)[1]["points"]}
    assert f"for {len(drawn_there)} analyses" in found["caption"] and 0 not in drawn_there
    assert "1 analysis was removed by hand" in found["method"]
    assert "Le Bas" in found["references"] and "zenodo.25570552" in found["references"]
    assert "analyses" in rocks.caption("TAS", settings, "fr")["caption"]


def test_the_zip_has_the_captions_of_its_figures(rocks):
    import zipfile
    from io import BytesIO
    small = Studio.read("s.csv", b"Sample,Cr,Ni\na,10,20\nb,30,44\nc,50,60\n")
    with zipfile.ZipFile(BytesIO(small.archive({**small.settings, "formats": ["svg"]}))) as z:
        french, english = z.read("legendes_et_methode.txt").decode(), z.read("captions_and_methods.txt").decode()
    assert "Ni selon Cr, pour 3 analyses." in french and "Ni versus Cr, for 3 analyses." in english


# ── Organic matter ────────────────────────────────────────────────────────────

def test_black_shales_open_on_their_petroleum_potential():
    shales = Studio.example("svalbard")
    page = shales.describe()
    possible = [d["name"] for d in page["diagrams"] if d["why"] is None]
    assert page["first"] == "Potentiel pétrolier (S2, COT)" and page["diagrams"][0]["family"] == "Matière organique"
    assert len([d for d in page["diagrams"] if d["family"] == "Matière organique" and d["why"] is None]) == 4 and "Carbonates (δ¹³C, δ¹⁸O)" in possible
    why = {d["name"]: d["why"] for d in page["diagrams"]}
    assert why["Soufre et carbone organique (S, COT)"] == "Il manque le soufre (en %)"
    assert not [c["raw"] for c in page["columns"] if not c["used"] and "15N" not in c["raw"]]
    assert [name for name in shales.calculated(shales.settings)[0] if "HI" in name or "C/N" in name] == ["C/N (atomic)"]          # HI is in the table


def test_a_single_column_of_values_asks_for_another_table():
    rows = "Sample,TIC (mg/L)\nP1,20\nP2,22\nP3,23\nP4,24\nP5,25\n".encode()
    with pytest.raises(ValueError, match="« TIC .mg/L. », sans figure pour elle seule"):
        Studio.read("ic.csv", rows)
    both = Studio.read_together([("ic.csv", rows), ("icp.csv", b"Sample,Sr (ppm),Ca (ppm)\nP1,1,2\nP2,2,3\nP3,3,4\nP4,4,5\nP5,5,6\n")])
    assert {"TIC (mg/L)", "Sr (ppm)"} <= set(both.dataset.df.columns)


def test_what_organic_matter_needs():
    page = Studio.read("a.csv", b"Sample,TOC (%),S (%)\na,1.2,0.4\nb,2.2,0.6\n").describe()
    why = {d["name"]: d["why"] for d in page["diagrams"]}
    assert why["Soufre et carbone organique (S, COT)"] is None and why["Potentiel pétrolier (S2, COT)"] == "Il manque S2 (mg/g)"
    assert why["Source de la matière organique (C/N, δ¹³C)"] == "Il manque C/N (ou TOC et l’azote total, en %)"


def test_the_page_knows_where_each_figure_stands():
    figures = OPTIONS["figures"]
    assert set(figures) == set(DIAGRAMS)
    assert figures["TAS"] == ["Roches magmatiques", "Nom de la roche", "Nom des roches volcaniques", "TAS : Na₂O + K₂O, SiO₂"]


MELTING = "Fusion du manteau (Lee, Plank et Forsyth)"
HAWAII = """Sample,Type,SiO2,TiO2,Al2O3,FeOT,MnO,MgO,CaO,Na2O,K2O,P2O5,Zr
K1,Shield,48.57,2.12,12.44,11.22,0.17,12.82,10.09,1.92,0.39,0.2,130
K2,Shield,48.47,1.89,15.55,11.28,0.18,8.9,8.8,3.44,1.12,0.39,160
K3,Late,52,2.3,14.5,10.5,0.17,5.5,9,3,0.9,0.4,180
"""


def test_the_melting_of_the_mantle():
    lavas = table(HAWAII)
    s = {**lavas.settings, "group": "Type"}
    assert lavas.why_not(MELTING, s) is None
    points = lambda **c: np.vstack([np.ma.filled(k.get_offsets(), np.nan) for k in drawn(lavas, MELTING, **c).axes[0].collections if type(k).__name__ == "PathCollection"])
    usual = points(group="Type")
    assert np.isfinite(usual).all(axis=1).sum() == 2
    assert np.nanmean(points(mantle_fo=92)[:, 0]) > np.nanmean(usual[:, 0]) + 20 > np.nanmean(points(mantle_water=3)[:, 0]) + 40
    assert "Plank" in drawn(lavas, MELTING, mantle_method="plank2016").axes[0].get_ylabel()
    assert "Dry solidus" in said_on(drawn(lavas, MELTING)) and "Dry solidus" not in said_on(drawn(lavas, MELTING, mantle_solidus=False))
    assert "5" in lavas.why_not(MELTING, {**s, "mantle_mgo": 15}) and "MgO" in lavas.why_not(MELTING, {**s, "mantle_mgo": 15})
    assert lavas.usable({**s, "mantle_fo": 20, "mantle_kd": 7, "mantle_mgo": -1})["mantle_fo"] == 90 and lavas.usable({**s, "mantle_kd": 0.3})["mantle_kd"] == 0.3
    head, rows, *_ = lavas.calculated(s)
    assert "T mantle melting (°C)" in head
    assert "Hirschmann" in lavas.caption(MELTING, s)["method"]


def test_the_source_of_a_melt_is_the_mantle_to_begin_with():
    mixed, s, model = model_of(xy_model="melt")
    assert model["from"].startswith("standard:PM_")


# ── From the solutions of an ICP-MS to the rock ──

SOLUTIONS = ("Sample Name,Type,Total Dil.,La139 (ppb),La139 RSD,Ce140 (ppb),Yb172 (ppb),Sr88 (ppb),Zr90 (ppb)\nCal Blk,CalBlk,1,0,,0,0,0,0\n"
             "Procedural blank 1,Sample,1,0.010,10,0.02,0.001,0.10,0.01\nProcedural blank 2,Sample,1,0.012,10,0.02,0.001,0.12,0.02\nProcedural blank 3,Sample,1,0.014,10,0.03,0.002,0.14,0.03\n"
             "BCR-2,Sample,1,50,1,106,6.8,680,374\nGR-1,Sample,1,60,2,120,4,400,300\nGR-2,Sample,1,80,1,150,5,300,200\n").encode()


def test_the_solutions_of_an_icp_ms_become_rocks():
    solution = Studio.read("run.csv", SOLUTIONS)
    told = solution.describe()["solution"]
    assert told["offered"] and told["done"] is None and told["before"] == {}
    can = solution.solution()
    assert can["first"]["blanks"][0] == "Procedural blank 1" and can["file"] is None
    how = {**can["first"], "mass": 0.1, "volume": 50}
    rock = solution.diluted(how)
    d = rock.describe()
    assert d["solution"]["done"] == how and d["rows"] == 3 and d["first"]
    assert float(rock.df.loc[1, "La"]) == pytest.approx(29.994) and [m["key"] for m in d["materials"]] == ["BCR-2"] and rock.lines == solution.lines
    drawn(rock, d["first"])
    text = rock.caption(d["first"], rock.settings, "fr")["method"]
    assert "0,1 g" in text and "50 mL" in text and "3 blancs" in text and "3σ" in text
    assert "0.1 g" in rock.caption(d["first"], rock.settings, "en")["method"]
    assert rock.solution()["file"].splitlines()[2].startswith("GR-1;")
    # another answer starts from the solutions again, and one can go back to them
    assert rock.diluted({**how, "mass": 0.2}).df.loc[1, "La"] == pytest.approx(14.997)
    assert rock.diluted(None).describe()["solution"]["done"] is None
    again, _ = rock.read_as({"Sr88 (ppm)": {"name": None, "unit": None}}, rock.settings)
    assert again.describe()["solution"]["done"] == how


def test_the_columns_corrected_before_the_calculation_are_remembered():
    raw = Studio.read("run.csv", SOLUTIONS.replace(b"Zr90 (ppb)", b"Zirkon (ppb)"))
    read, _ = raw.read_as({"Zirkon (ppb)": {"name": "Zr", "unit": "ppb"}}, raw.settings)
    rock = read.diluted({"mass": 0.1, "volume": 50})
    assert "Zr" in rock.df and rock.describe()["solution"]["before"] == {"Zirkon (ppb)": {"name": "Zr", "unit": "ppb"}}


def test_a_table_of_rocks_has_no_solution_to_offer():
    assert Studio.example("oman").describe()["solution"] is None or not Studio.example("oman").describe()["solution"]["offered"]
    with pytest.raises(ValueError):
        Studio.read("run.csv", SOLUTIONS).diluted({"mass": 0.1})


def test_the_solutions_are_in_the_archive():
    rock = Studio.read("run.csv", SOLUTIONS).diluted({"mass": 0.1, "volume": 50})
    names = zipfile.ZipFile(io.BytesIO(rock.archive(rock.settings))).namelist()
    assert "teneurs_roches.csv" in names


DURATION = "Durée de diffusion (olivine)"


@pytest.fixture(scope="module")
def kilauea():
    return Studio.example("kilauea")


def test_zoned_olivines_open_on_their_durations(kilauea):
    told, s = kilauea.describe(), kilauea.settings
    assert told["first"] == DURATION and told["zoned"] == ["Ol 8", "Ol 32", "Ol 13"] and "durations" in told["analyses"]
    axes = drawn(kilauea, DURATION).axes
    assert [ax.get_title().split("\n")[0] for ax in axes[:3]] == told["zoned"] and "1360 °C" in said_on(drawn(kilauea, DURATION))
    points = kilauea.show(DURATION, s)[1]["points"]
    assert len(points) > 140 and len({p[2] for p in points}) == len(points) and {p[3] for p in points} == {0, 1, 2}


def test_the_conditions_of_the_diffusion_can_be_set(kilauea):
    s = kilauea.settings
    days = lambda **c: [float(row[6].replace(",", ".")) for row in kilauea.durations({**s, **c})["rows"]]
    usual, even = days(), days(diff_crystals=[])
    assert usual == pytest.approx([5.9, 242, 145], rel=0.1)                 # as published, with the oxygen of this buffer
    assert days(diff_crystals=[], diff_t=1100)[0] > 3 * even[0] and days(diff_crystals=[], diff_angle=90)[0] == pytest.approx(6 * even[0], rel=0.02)
    kept = kilauea.usable({**s, "diff_t": 20, "diff_shape": "round", "diff_crystals": [["Ol 8", 5000, 0, None]]})
    assert (kept["diff_t"], kept["diff_shape"], kept["diff_crystals"]) == (1200, "best", s["diff_crystals"])
    table = kilauea.durations({**s, "diff_crystals": [], "diff_t": 1300})
    assert table["head"][:2] == ["Cristal", "Analyses"] and any("autre départ" in row[-1] for row in table["rows"]) and "Ol 32" in table["file"]
    assert "hors" in kilauea.durations({**s, "diff_crystals": [], "diff_t": 1300})["rows"][0][-1]


def test_why_no_duration():
    away = np.arange(0, 100, 10.0)
    flat = pd.DataFrame({"Sample": "A", "Distance (µm)": away, "SiO2": 39.5, "MgO": 44.0 + np.tile([0, 0.1], 5), "FeO": 15.0})
    def opened(table):
        data = _recognize_table(table)
        return Studio(data, data.canonical_df(keep=data.unknown))

    of = lambda table: (lambda st: st.why_not(DURATION, st.settings))(opened(table))
    assert "zoné" in of(flat) and "distance" in of(flat.drop(columns="Distance (µm)")) and "6 analyses" in of(flat.head(4))
    zoned = opened(flat.assign(MgO=44 + 3 * np.exp(-away / 30)))
    assert zoned.why_not(DURATION, zoned.settings) is None and "réduit" in zoned.why_not(DURATION, {**zoned.settings, "diff_fmq": -6, "diff_t": 1000})


def test_how_the_durations_were_made(kilauea):
    said = kilauea.caption(DURATION, kilauea.settings)
    assert "Dohmen & Chakraborty (2007)" in said["method"] and "FMQ+0.4" in said["method"] and "Costa" in said["references"]
    assert "sauf pour les cristaux" in kilauea.caption(DURATION, kilauea.settings, "fr")["method"]


def test_the_water_of_a_magma(misti):
    name = CRYSTAL_LIQUID[5]
    assert "24a" in drawn(misti, name).axes[0].get_title() and "950 °C" in drawn(misti, name, pt_t=950, pt_pressure=2).axes[0].get_title()
    head = misti.calculated({**misti.settings, "pt_t": 950})[0]
    assert "H2O plagioclase-liquid, 950 °C (wt%)" in head
    assert misti.why_not(name, {**misti.settings, "pt_t": 1600}) and "Waters" in str(misti.caption(name, misti.settings))


# ── Isotopes: step heating, cooling, ages across a crystal, meteorites ────────

def of(text, name="table.csv"):
    return Studio.read_together([(name, text.encode())])


COOLED = ("Rock,Mineral,Method,Age (Ma),2SE\nG1,Zircon,U-Pb,52.1,0.4\nG1,Hornblende,Ar-Ar,41.2,0.5\nG1,Biotite,Ar-Ar,30.1,0.3\nG2,Hornblende,Ar-Ar,60.2,0.6\nG2,Biotite,Ar-Ar,55.0,0.5\n")
ACROSS_TWO = "Crystal,Distance (µm),Age (Ma),2s\n" + "".join(f"{c},{d},{(100 + d / 2 if c == 'Ms1' else 120 if d < 100 else 300)},6\n" for c in ("Ms1", "Ms2") for d in range(10, 210, 20))
CHONDRULES = "Chondrule,Mineral,27Al/24Mg,2SE,δ26Mg* (‰),2SE\n" + "".join(f"C{k},{m},{v},{v / 50},{v * 7e-5 * k:.4f},{e}\n" for k in (1, 2) for m, v, e in (("Olivine", 0.02, 0.02), ("Pyroxene", 0.2, 0.02), ("Glass", 3, 0.05), ("Plagioclase", 45, 0.3)))


def test_steps_open_on_their_spectrum():
    butte = Studio.example("butte")
    told, s = butte.describe(), butte.settings
    assert told["first"] == ARGON_SPECTRUM and len(told["steps"]) == 8 and butte.why_not(ARGON_ISOCHRON, s) is None
    assert "au moins deux minéraux" in butte.why_not(COOLING, s)                       # one mineral with a plateau in each rock
    drawn_one = drawn(butte, ARGON_SPECTRUM, ar_runs=told["steps"][:1])
    assert len([ax for ax in drawn_one.axes if ax.get_visible() and ax.collections]) == 1
    plt.close("all")
    assert len(butte.show(ARGON_SPECTRUM, s)[1]["points"]) > 90


@pytest.mark.parametrize("text, name", [(COOLED, COOLING), (ACROSS_TWO, ACROSS), (CHONDRULES, AL_MG)])
def test_isotopes_open_on_their_figure(text, name):
    studio = of(text)
    assert studio.describe()["first"] == name and studio.why_not(name, studio.settings) is None
    points = studio.show(name, studio.settings)[1]["points"]
    assert len({p[2] for p in points}) == len(studio.df)


def test_what_goes_together_is_found():
    assert of(CHONDRULES).settings["group"] == "Chondrule" and of(CHONDRULES).settings["iso_by_group"]
    assert of(ACROSS_TWO).describe()["aged"] == ["Ms1", "Ms2"]
    assert "Refroidissement" in str(of(COOLED).describe()["columns"])


def test_the_settings_of_the_isotopes():
    cooled, across, basalts = of(COOLED), of(ACROSS_TWO), Studio.example("grand_canyon")
    fixed = drawn(cooled, COOLING, cool_rate=10, cool_radius=500)
    free = drawn(cooled, COOLING)
    assert fixed.axes[0].get_ylim() != free.axes[0].get_ylim()
    said = " ".join(t.get_text() for t in drawn(across, ACROSS, ap_system="Muscovite Ar-Ar", ap_t=400, ap_crystals=["Ms1"]).axes[0].texts)
    assert "Ma" in said and "400" in said
    plt.close("all")
    for name in (ARGON_SPECTRUM, ARGON_ISOCHRON, AL_MG, COOLING, ACROSS, OXYGEN, OXYGEN_MG, HYDROGEN):
        assert basalts.why_not(name, basalts.settings).startswith("Il ")
    kept = across.usable({**across.settings, "ap_system": "Gold K-Ar", "cool_radius": -1, "ar_least": 2.5, "ap_t": 400})
    assert kept["ap_system"] is None and kept["cool_radius"] == 100 and kept["ar_least"] == 5 and kept["ap_t"] == 400


def test_a_few_oxygen_isotopes_do_not_hide_the_rocks():
    rocks = "Sample,SiO2,TiO2,Al2O3,FeOT,MgO,CaO,Na2O,K2O,δ18O (‰),δ17O (‰)\n"
    studio = of(rocks + "".join(f"R{i},{48 + i},1,15,9,7,10,3,1,{'5.5,2.9' if i < 2 else ','}\n" for i in range(8)))
    assert studio.describe()["first"] == "TAS" and studio.why_not(OXYGEN, studio.settings) is None


@pytest.mark.parametrize("ages, first", [([60, 61, 59, 62, 50, 51, 49, 52], True), ([8, 58, 1850, 120, 91, 300, 180, 95], False)])
def test_the_grains_of_a_sediment_do_not_open_on_a_cooling_path(ages, first):
    studio = of("Sample,Mineral,Age (Ma)\n" + "".join(f"A,{'Hornblende' if i < 4 else 'Biotite'},{age}\n" for i, age in enumerate(ages)))
    assert (studio.describe()["first"] == COOLING) == first and studio.why_not(COOLING, studio.settings) is None
