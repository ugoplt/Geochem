"""The page in English: web/english.json, and the two readers of it, english.js for the page and english.py for the files."""

import csv
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "web"))

import studio  # noqa: E402
from english import WORDS, in_english  # noqa: E402

from geochem.catalog import DIAGRAMS  # noqa: E402
from geochem.naming import NAMES  # noqa: E402

SAME = re.compile(r"^[^a-zà-ÿ]*$|^\S{1,6}$|^(?:\w+[/]\w+|TAS|AFM|MALI \(Frost 2001\)|Spider, N-MORB|Carbonates \(δ¹³C, δ¹⁸O\)|Contamination \(CF, PLI\))$")
NODE = pytest.mark.skipif(not shutil.which("node"), reason="Node is not here")


def test_the_same_blanks_in_both_languages():
    for french, english in WORDS.items():
        assert len(re.findall(r"\{n?\}", french)) == len(re.findall(r"\{n?\}", english)), french


def test_no_french_left_in_the_translations():
    for french, english in WORDS.items():
        assert not re.search(r"[«»]| [:;?!](?: |$)|\b(?:les|des|une|avec|dans)\b", english.replace("GRT-1 ; 38.2 GRT-2 ; 37.9", "")), (french, english)


@pytest.mark.parametrize("name", DIAGRAMS)
def test_every_figure_has_a_name_in_english(name):
    for text in (name, DIAGRAMS[name][1]):
        assert in_english(text) != text or text in {"Piper", "Schoeller", "Gibbs", "Sr-Nd", "Pb-Pb"} or SAME.match(text), text


def test_what_the_page_offers_has_a_name_in_english():
    offers = studio.OPTIONS
    said = {x[0] for key in ("palettes", "shapes", "fills", "plate_widths") for x in offers[key]} | set(offers["outlines"])
    said |= {r for r in offers["facies"]["rocks"]} | {p["french"] for k in offers["facies"]["pictos"] for p in k["pictos"]}
    said |= {f["french"] for e in offers["facies"]["environments"] + offers["facies"]["codes"] for f in [e, *e["facies"]]}
    said |= {u["french"] for f in offers["ages"] for u in [f, *f["units"]]}
    accented = [text for text in said if re.search(r"[àâçéèêëîïôûùœ]|\b(?:de|du|à|et)\b", text) and in_english(text) == text]
    assert not accented


PIECES = {"s à leur", " à son", "sont des moyennes", "est une moyenne"}         # of sentences translated whole


def _page_texts():
    """The texts between quotes in the scripts of the page that are clearly French."""
    for file in ("site.js", "worker.js"):
        source = re.sub(r"(?m)^\s*//.*$|(?s:/\*\*.*?\*/)", "", (ROOT / "web" / file).read_text("utf-8"))
        for text in re.findall(r'"((?:[^"\\\n]|\\.)*)"', source):
            if re.search(r"[éèêàçù]|\b(?:les|des|une|avec|dans|sur|pour)\b", text) and " " in text.strip() and text not in PIECES and not re.search(r"[<>{}=$]|\\", text):
                yield text


def test_every_text_of_the_page_is_translated():
    assert len(list(_page_texts())) > 200
    assert not [text for text in _page_texts() if in_english(text) == text]


@pytest.mark.parametrize("french, english", [
    ("Légende et méthode", "Caption and methods"),
    ("Télécharger en PDF", "Download as PDF"),
    ("Il faut au moins 3 analyses avec les deux valeurs", "It takes at least 3 analyses with both values"),
    ("Couleur de Granite", "Color of Granite"),
    ("BHVO-2", "BHVO-2"),
    ("12,5", "12.5"),
    ("Une colonne est mal lue ? Choisis ce qu’elle contient, et son unité. Ton fichier ne change pas. Lignes 3 à 4.",
     "Is a column misread? Choose what it holds, and its unit. Your file does not change. Lignes 3 à 4."),
    ("Gale et al. (2013)", "Gale et al. (2013)"),
    ("il faut δ¹³C et δ¹⁸O", "il faut δ¹³C and δ¹⁸O"),
])
def test_one_text(french, english):
    assert in_english(french) == english


def _node(code):
    done = subprocess.run(["node", "--input-type=module", "-e", code], cwd=ROOT / "web", capture_output=True, text=True, timeout=60, check=False)
    assert not done.returncode, done.stderr
    return json.loads(done.stdout)


@NODE
def test_the_page_and_the_files_say_the_same():
    texts = ["Légende et méthode", "Télécharger en PDF", "Couleur de Granite", "BHVO-2", "12,5", " Forme ", ": une ligne à 50", ": constantes de Villa et al. (2015, 2020), minimum du", "100 %", "Il manque : La, Ce", "3 analyses, 12 colonnes reconnues sur 14",
             "Il faut au moins 3 terres rares", "Forme. Une colonne est mal lue ? Choisis ce qu’elle contient, et son unité. Ton fichier ne change pas.", "δ¹³C et δ¹⁸O", "Croûte supérieure, Rudnick & Gao (2003)"]
    read = _node(f"""import {{ readFileSync }} from "node:fs"; import {{ translator }} from "./english.js";
        const tr = translator(JSON.parse(readFileSync("english.json"))); console.log(JSON.stringify({json.dumps(texts)}.map(tr)))""")
    assert read == [in_english(t) for t in texts]
    assert read[9:11] == ["Missing: La, Ce", "3 analyses, 12 recognized columns out of 14"]


@pytest.fixture(scope="module")
def table():
    rows = "\n".join(f"A{i};{48 + 3 * i};{0.5 + i / 10};{15.5};{12 + i};{'Lave' if i % 2 else 'Dyke'}" for i in range(6))
    return studio.Studio.read("roches.csv", f"Sample;SiO2;K2O;Al2O3;Zr (ppm);Type\n{rows}".encode())


def test_a_table_to_download_in_english(table, monkeypatch):
    settings = table.describe()["settings"] | {"group": "Type"}
    french = table.summary_file(settings)
    monkeypatch.setattr(studio, "LANGUAGE", "en")
    head, *rows = list(csv.reader(io.StringIO(table.summary_file(settings).removeprefix("\ufeff"))))
    assert head == ["Group", "Value", "Unit", "Analyses", "Mean", "Standard deviation", "Median", "Minimum", "Maximum"]
    assert {r[0] for r in rows} == {"Lave", "Dyke"}                     # the words of the file stay
    assert any(r[1] == "K2O" and "." in r[4] for r in rows)
    assert french.startswith("\ufeffGroupe;Valeur;Unité") and "," in french


def test_an_archive_in_english(table, monkeypatch):
    monkeypatch.setattr(studio, "LANGUAGE", "en")
    settings = table.describe()["settings"] | {"formats": ["png"], "dpi": 72}
    with zipfile.ZipFile(io.BytesIO(table.archive(settings))) as z:
        names = z.namelist()
        cited = z.read("to_cite.txt").decode()
        told = z.read("captions_and_methods.txt").decode()
    assert "summary_by_group.csv" in names
    assert any(n.startswith("Igneous_rocks/") for n in names), names
    assert not [n for n in names if re.search(r"Classification_des|resume|a_citer", n)]
    assert "Harker (oxides versus SiO₂)" in told and "Harker (oxydes" not in cited


# the same words in both languages
ALIKE = {"Muscovite, phengite, paragonite", "Isochrones", "Composition", "Isotopes stables", "Latitude, longitude", "Olivines", "Violons",
         "Concordia (Wetherill)", "Concordia (Tera-Wasserburg)", "Spider, N-MORB"}


@pytest.mark.parametrize("name", NAMES)
def test_the_simple_names_have_their_english(name):
    for text in NAMES[name]:
        assert in_english(text) != text or text in ALIKE or not re.search(r"[A-Za-zà-ÿ]{5}", text) or text in {"Schoeller"}, text


def test_two_figures_never_have_the_same_english_name():
    said = [in_english(x.name) for x in NAMES.values()]
    assert len(set(said)) == len(said)
