"""Ready-made caption and method paragraph of a figure, in English and in French."""
import re

import pytest

from geochem.captions import SHOWS, caption, method
from geochem.catalog import DIAGRAMS
from geochem.diagrams.standards import STANDARDS


def test_every_figure_says_what_it_shows_in_both_languages():
    assert set(SHOWS) == set(DIAGRAMS)
    for name, texts in SHOWS.items():
        assert len(texts) == 2 and all(t and (t[0].isupper() or t[0] in "εδΔ(") and not t.endswith(".") for t in texts), name


def test_a_caption_says_how_many_analyses_and_whose_fields():
    facts = {"analyses": 45, "groups": {"Dykes": 20, "Lavas": 25}, "references": ["Le Bas et al. (1986)", "Irvine & Baragar (1971)"]}
    assert caption("TAS", facts, "en") == ("Total alkalis versus silica (TAS) diagram, for 45 analyses: Dykes (n = 20), Lavas (n = 25). "
                                           "Fields, curves and constants: Le Bas et al. (1986), Irvine & Baragar (1971).")
    assert caption("TAS", facts, "fr") == ("Diagramme alcalins totaux selon silice (TAS), pour 45 analyses : Dykes (n = 20), Lavas (n = 25). "
                                           "Champs, courbes et constantes : Le Bas et al. (1986), Irvine & Baragar (1971).")


def test_many_groups_are_only_counted():
    facts = {"analyses": 30, "groups": {f"g{i}": 2 for i in range(15)}}
    assert "in 15 groups" in caption("TAS", facts, "en") and "dans 15 groupes" in caption("TAS", facts, "fr")


def test_one_analysis_is_singular_and_none_is_not_said():
    assert ", for 1 analysis." in caption("Cr vs Ni", {"analyses": 1}, "en") and ", pour 1 analyse." in caption("Cr vs Ni", {"analyses": 1}, "fr")
    assert caption("Cr vs Ni", {"analyses": None}, "en") == "Ni versus Cr."


def test_errors_and_means():
    facts = {"analyses": 12, "means": True, "errors": 2}
    said = caption("Cr vs Ni", facts, "en")
    assert "12 samples" in said and "mean of its analyses" in said and "Error bars: 2σ." in said
    said = caption("Cr vs Ni", facts, "fr")
    assert "12 échantillons" in said and "moyenne de ses analyses" in said and "Barres d'erreur : 2σ." in said


def test_the_normalization_is_named_with_its_article():
    for name, settings, wanted in (("Terres rares, chondrite (McDonough & Sun)", {}, "McDonough & Sun (1995)"),
                                   ("Spider, autre normalisation", {"norm_spider": "CI_Palme2014"}, "Palme & O'Neill (2014)")):
        for language in ("en", "fr"):
            assert wanted in method(name, {"settings": settings}, language)
    assert "normalized to" in method("Anomalie en Eu", {"settings": {}}, "en") and "normalisées" in method("Anomalie en Eu", {"settings": {}}, "fr")


def test_what_was_done_to_the_table_is_in_the_method():
    facts = {"rows": 60, "below": 7, "by_hand": 2, "materials": 5, "settings": {
        "impossible": True, "totals": True, "total_min": 97.0, "total_max": 102.0, "outliers": "mad", "threshold": 3.5, "per_group": True, "drop": False},
        "cleaned": {"rows": 0, "cells": 4}, "recalibrated": ("NIST 610", 12, True)}
    said = method("Cr vs Ni", facts, "en")
    for words in ("60 analyses", "7 values below the detection limit were replaced by half of it", "2 analyses were removed by hand", "5 analyses of reference materials",
                  "97–102 wt%", "3.5", "median absolute deviation", "4 values", "NIST 610", "12 analyses", "drift"):
        assert words in said, words
    said = method("Cr vs Ni", facts, "fr")
    for words in ("60 analyses", "7 valeurs sous la limite de détection ont été remplacées par la moitié", "2 analyses ont été retirées à la main", "5 analyses de matériaux de référence",
                  "97 à 102 %", "3,5", "écart absolu médian", "4 valeurs", "NIST 610", "dérive"):
        assert words in said, words


def test_nothing_done_is_nothing_said():
    said = method("Cr vs Ni", {"rows": 12, "settings": {}}, "en")
    assert "removed" not in said and "detection" not in said and "geochem-autoplotter" in said and "12 analyses" in said


@pytest.mark.parametrize("name", DIAGRAMS)
def test_both_languages_hold_for_every_figure(name):
    from geochem.citations import cited
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent / "web"))
    import pandas as pd
    import studio
    settings = studio.default_settings(pd.DataFrame({"SiO2": [50.0, 60.0]}))
    facts = {"rows": 10, "analyses": 10, "settings": settings, "references": [r.short for r in cited(name, settings)]}
    english, french = (caption(name, facts, lang) + " " + method(name, facts, lang) for lang in ("en", "fr"))
    assert not re.search(r"\b(les|des|sont|selon|avec)\b", english), english
    assert not re.search(r"\b(the|were|with|from)\b", french), french
    assert not re.search(r"None|\{|\}|  |\.\.|\bnan\b", english + french), (english, french)
    assert "—" not in english + french


def test_the_choices_of_a_figure_are_said():
    def both(name, **settings):
        return method(name, {"settings": settings}, "en"), method(name, {"settings": settings}, "fr")
    en, fr = both("Isochrone Rb-Sr", iso_x=1.0, iso_y=0.003)
    assert "1%" in en and "0.003%" in en and "2σ" in en and "0,003 %" in fr
    en, fr = both("Spectre d'âges U-Pb (zircons détritiques)", spec_curve="kde", spec_bandwidth=None, spec_cutoff=1000, spec_discordance=10, spec_youngest="yc2s")
    assert "kernel density" in en and "1000 Ma" in en and "10%" in en and "youngest cluster" in en and "noyau" in fr
    en, fr = both("ACP (biplot)", clr=True)
    assert "log-ratio" in en and "log-ratio" in fr
    en, fr = both("Température (clinopyroxène)", pt_pressure=5)
    assert "5 kbar" in en and "5 kbar" in fr
    en, fr = both("Sr-Nd", age=300)
    assert "300 Ma" in en and "300 Ma" in fr
    en, fr = both("Facteur d'enrichissement", background="UCC_Rudnick2003", reference="Al")
    assert "upper crust" in en.lower() and "Al" in en and "Rudnick & Gao (2003)" in fr


def test_the_laser_is_in_the_method():
    facts = {"settings": {}, "laser": {"glass": "NIST 612", "internal": "Si29", "content": 32.8, "drift": "line"}}
    said = method("Cr vs Ni", facts, "en")
    assert "NIST 612" in said and "²⁹Si" in said and "32.8" in said and "blank" in said
    facts["laser"] = {"glass": "NIST 612", "internal": "100"}
    assert "100 wt%" in method("Cr vs Ni", facts, "en") and "100 %" in method("Cr vs Ni", facts, "fr")


def test_names_of_compositions_are_english_in_english():
    for key, composition in STANDARDS.items():
        said = method("Spider, autre normalisation", {"settings": {"norm_spider": key}}, "en")
        assert composition.name in said


def test_free_axes_are_named():
    assert caption("Deux axes au choix", {"analyses": 3, "axes": ["Rb/Sr", "Eu/Eu*"]}, "en") == "Eu/Eu* versus Rb/Sr, for 3 analyses."
    assert caption("Densité de points (2D)", {"analyses": 3, "axes": ["Rb/Sr", "Eu/Eu*"]}, "fr") == "Densité des analyses : Eu/Eu* selon Rb/Sr, pour 3 analyses."
