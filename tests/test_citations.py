"""What to cite for each figure."""
import re

import pytest

from geochem.catalog import DIAGRAMS
from geochem.citations import CITED, NO_ARTICLE, REFERENCES, cited, written
from geochem.diagrams.standards import STANDARDS


def test_every_figure_says_what_to_cite_or_that_there_is_nothing():
    assert set(CITED) | NO_ARTICLE == set(DIAGRAMS) and not set(CITED) & NO_ARTICLE
    assert {key for keys in CITED.values() for key in keys} <= set(REFERENCES)


@pytest.mark.parametrize("key", REFERENCES)
def test_the_reference_is_complete(key):
    reference = REFERENCES[key]
    year = re.search(r"\((\d{4})\)", reference.short)[1]
    assert f"({year})" in reference.full and reference.full.endswith(".")
    assert reference.short.split()[0].rstrip(",") in reference.full
    assert not reference.doi or re.fullmatch(r"10\.\d{4,}/\S+", reference.doi)


def test_what_the_choices_add():
    assert [r.short for r in cited("TAS")] == ["Le Bas et al. (1986)", "Irvine & Baragar (1971)", "Rickwood (1989)"]
    assert "Rudnick & Gao (2003)" in [r.short for r in cited("Spider, autre normalisation", {"norm_spider": "UCC_Rudnick2003"})]
    assert [r.short for r in cited("Géoaccumulation (Igeo)", {"background": "UCC_McLennan2001"})] == ["Müller (1979)", "McLennan (2001)"]
    assert [r.short for r in cited("Géoaccumulation (Igeo)", {"background": "deepest"})] == ["Müller (1979)"]
    assert "Villa et al. (2015)" not in [r.short for r in cited("Sr-Nd", {"age": None})]
    assert "Villa et al. (2015)" in [r.short for r in cited("Sr-Nd", {"age": 300})]
    assert cited("Harker (oxydes vs SiO₂)") == []
    assert [r.doi for r in cited("Eau potable (UE, OMS)", {"guideline": "EU_2020"})] == ["https://eur-lex.europa.eu/eli/dir/2020/2184/oj"]
    assert [r.short for r in cited("Log stratigraphique", {"ages": "0-10 Albien"})] == ["Cohen et al. (2025)"]


@pytest.mark.parametrize("key", STANDARDS)
def test_every_composition_can_be_cited(key):
    [reference] = cited("Spider, autre normalisation", {"norm_spider": key})
    assert reference.short == STANDARDS[key].reference and (reference.doi or len(reference.full) > len(reference.short) + 5)


def test_a_list_for_the_end_of_an_article():
    lines = written([*cited("Piper"), *cited("Gibbs"), *cited("Piper")]).splitlines()
    assert [line.split()[0] for line in lines] == ["Gibbs", "Piper"]
    assert lines[1].endswith("https://doi.org/10.1029/TR025i006p00914")
