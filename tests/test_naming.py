"""The names on screen and the themes they are arranged in."""
from collections import Counter

from geochem.catalog import DIAGRAMS
from geochem.naming import NAMES, THEMES


def test_every_figure_has_its_place():
    assert set(NAMES) == set(DIAGRAMS) and len(NAMES) == sum(len(f) for s in THEMES.values() for f in s.values())


def test_two_figures_never_have_the_same_name():
    assert not [n for n, times in Counter(x.name for x in NAMES.values()).items() if times > 1]


def test_the_names_are_short_and_the_themes_few():
    assert len(THEMES) <= 9 and all(1 <= len(sections) <= 7 for sections in THEMES.values())
    assert all(len(figures) <= 10 for sections in THEMES.values() for figures in sections.values())
    assert not [x.name for x in NAMES.values() if len(x.name) > 42] and not [x.usual for x in NAMES.values() if len(x.usual) > 46]


def test_no_name_is_only_axes():
    assert not [x.name for x in NAMES.values() if " vs " in x.name or x.name.isupper()]
