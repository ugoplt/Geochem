"""
Python side of the site: one table, its diagrams and its figures.

web/worker.js runs it in the browser (Pyodide) and only passes JSON and bytes.
"""
import csv
import io
import json
import re
import sys
import tempfile
import zipfile
from contextlib import ExitStack, contextmanager
from functools import lru_cache, wraps
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PathCollection
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from matplotlib.transforms import Bbox
from PIL import Image

import geochem
from analyses import KINDS as PUBLISHED_KINDS, Analyses
from english import in_english
from geochem import published, uncertainty
from geochem.aliases import ALIASES
from geochem.catalog import (
    CROWDED, DIAGRAMS, EXPORT_FORMATS, FILL_LABELS, MAX_GROUPS, MAX_NAMES, OUTLINES, PALETTE_LABELS,
    RENAMED, SHAPE_LABELS, file_name, group_columns, name_choices,
)
from geochem.captions import caption, details, method
from geochem.citations import PUBLISHED, TOOL, cited, of_laser, written
from geochem.customize import PlotConfig, all_offsets, customize
from geochem.diagrams.apatite import deposit_pairs, discriminant, elements_of, halogen_sites, percent_as_ppm, with_metals
from geochem.diagrams.fertility import _is_zircon, is_apatite
from geochem.diagrams.fertility import is_mineral as _is_mineral
from geochem.diagrams.major import HARKER_Y_COLS, total_feo
from geochem.diagrams.normalization import (
    NMORB_SUN1989, PRIMITIVE_MANTLE_SUN1989, REE_ORDER, SPIDER_ORDER_PM,
)
from geochem.diagrams.diffusion import why_not as no_duration
from geochem.diagrams.profile import BAND, MAX_COLUMNS, profile_columns
from geochem.diagrams.ages import chart
from geochem.diagrams.facies import library
from geochem.diagrams.lithology import ROCKS, draw_bed
from geochem.diagrams.strat import COLUMNS as LOG_COLUMNS
from geochem.diagrams.strat import ACCENT as LOG_ACCENT, BAND as LOG_BAND
from geochem.diagrams.drift import followed
from geochem.diagrams.reference import comparable_materials
from geochem.diagrams.standards import REE_STANDARDS, SPIDER_STANDARDS, STANDARDS
from geochem.diagrams.stats import (
    _auto_xy, _chemistry_cols, _numeric_cols, _pick_elements, group_colors,
)
from geochem.diagrams.zircon import delta_fmq, ti_in_zircon
from geochem.hafnium import hafnium, has_hafnium
from geochem.initial import BABI, EARTH_AGE, ND, SR, initial_ratios, missing_for_age
from geochem.concordia import concordia_data, usable_points as upb_points
from geochem.by_value import SCALES, ValueColors
from geochem.laser import RUN, channels, isotope
from geochem.grain_size import distribution, has_grain_sizes, size_columns
from geochem.texture import grain_columns, grain_shares
from geochem.plate import FORMATS as PLATE_FORMATS, LETTERS, WIDTHS, draw_plate
from geochem.naming import NAMES
from geochem.places import coordinates
from geochem.isochron import SYSTEMS, isochron_data, usable_points
from geochem.markers import symbol_chart
from geochem.recognizer import (
    COMPANIONS, DATED, ERROR, LEVELS, PB6U8, PB7PB6, PB7U5, TITLES, U8PB6, UPB_RATIOS,
    _canonical_unit, _coerce_numeric, out_of_limits,
)
from geochem.reference_materials import MATERIALS, accuracy_table, materials_of
from geochem.session import correction
from geochem.from_elements import SHARES
from geochem.style import palette_colors
from geochem.summary import summary
from geochem.highlight import PLACES as ZONE_PLACES, SHAPES as ZONE_SHAPES, frames, highlight
from geochem.uncertainty import average, error_bars, stem
from geochem import reduction, solution
from geochem.together import FILE, SHEET
from geochem.spectrum import YOUNGEST, grain_ages, has_ages
from geochem.units import UNITS
from geochem.diagrams.environment import (
    BACKGROUNDS, DEEPEST, METALS, REFERENCES, indices, metals_of, not_a_soil, references_of,
)
from geochem.diagrams.free import default_axes, default_corners
from geochem.diagrams.granite import MIN_SIO2
from geochem.diagrams.sediments import alteration_indices, herron_places, pettijohn_places, weathering_places
from geochem.diagrams.normative import norm_basalt_places, rock_norm
from geochem.diagrams.series import MAX_SIO2, fe_number_places, jensen_places, miyashiro_places, ti_v_places
from geochem.calculated import calculated
from geochem.thermometers import ZIRCON, amphibole_conditions, apatite_temperature, clinopyroxene_temperature, sample_column, sample_columns, zircon_temperature
from geochem.organic import needed as measured_together, organic, organic_columns
from geochem import argon, closure, meteorites
from geochem.diagrams.argon import why_not as no_argon
from geochem.diagrams.closure import why_not as no_ages_across
from geochem.stable import carbonate_places, mercury_places, oxygen_scale, stable, stable_columns, sulfur_values, water_places
from geochem.models import KINDS as MODELS, Model, composition_of, needed_elements
from geochem.formula import FormulaError, names_of, read
from geochem.norm import NEEDED as NORM_NEEDS
from geochem.minerals import amphibole_places, dark_mica_places, feldspar_shares, garnet_shares, olivine_places, pyroxene_shares, spinel_places, sulfide_shares, white_mica_places
from geochem import diffusion, equilibrium, mantle, minerals
from geochem.diagrams.thresholds import GUIDELINES, SEDIMENT, limited_metals, over_limit
from geochem.diagrams.water import MAJOR, charge_balance, is_water

SHAPES, FILLS = list(SHAPE_LABELS.values()), list(FILL_LABELS.values())
FONTS = ["sans-serif", "serif", "Carlito"]          # the only ones a browser has for matplotlib
LEGEND_PLACES = ["best", "outside", "upper right", "upper left", "lower right", "lower left"]
COLOR = re.compile("#[0-9a-fA-F]{6}")
BODY = re.compile(r"chondrule|chondre|cai\b|inclusion|meteorite|m[ée]t[ée]orite|chondrite", re.I)

# Published tables, credited in examples/published/README.md
EXAMPLES = {"grand_canyon": "grand_canyon.csv", "arizona": "arizona_granites.csv",
            "oman": "oman_ophiolite.csv", "stockholm": "stockholm_sediments.csv",
            "yucatan": "yucatan_groundwater.csv", "taurus": "taurus_apatite.csv",
            "arizona_micas": "arizona_micas.csv", "anshan": "anshan_zircons.csv", "caucasus": "caucasus_detrital.csv",
            "matan": "matan_minerals.csv", "svalbard": "svalbard_shales.csv", "misti": "misti_volcano.csv",
            "kilauea": "kilauea_olivines.csv", "butte": "butte_argon.csv"}

# Opened first when the data allow it
PROFILE, LOG = "Profil en profondeur", "Log stratigraphique"
MAP = "Carte des échantillons"
SIGNAL = "Signal du laser (temps)"
WEIGHTED = "Âge moyen pondéré"
STEMS = "Nom sans son numéro"
GRAINS = ("Courbes granulométriques", "Granulométrie cumulée", "Taille et tri des grains (Folk et Ward)")
CONCORDIAS = ("Concordia U-Pb (Wetherill)", "Concordia U-Pb (Tera-Wasserburg)")
HAFNIUM = "Manteau ou croûte recyclée (εHf, âge)"
SPECTRUM = "Spectre d'âges U-Pb (zircons détritiques)"
MANY = 50                  # grains in a group: their distribution says more than their concordia
FITS = ("auto", "discordia", "concordia", None)
FIRST = [CONCORDIAS[0], "Potentiel pétrolier (S2, COT)", "Type de gisement (apatite)", "Halogènes F-Cl-OH (apatite)", "TAS", "Oxybarométrie et température (zircon)", "Piper", PROFILE, SPECTRUM]
BOXES = "Boîtes à moustaches"
INDICES = {"Facteur d'enrichissement": "EF", "Géoaccumulation (Igeo)": "Igeo", "Contamination (CF, PLI)": "CF"}
SEDIMENTS = "Seuils écologiques (TEC, PEC)"
DRINKING = "Eau potable (UE, OMS)"
APATITES = {"Roche ou gisement (apatite)": ("DP1-1", "DP1-2"), "Type de gisement (apatite)": ("DP2-1-1", "DP2-1-2"),
            "Porphyre ou skarn (apatite)": ("DP3-1", "DP3-2", "DP3-3")}
HALOGENS = "Halogènes F-Cl-OH (apatite)"
FERTILITY, REDOX = "Fertilité du magma (zircon, Lu et al. 2016)", "Oxybarométrie et température (zircon)"

WATERS, CARBONATES, SULFUR, MERCURY = "Eaux (δ¹⁸O, δD)", "Carbonates (δ¹³C, δ¹⁸O)", "Soufre (δ³⁴S)", "Mercure (Δ¹⁹⁹Hg, δ²⁰²Hg)"
# {figure: (what gives its points, {what it needs: columns that hold it})}
STABLE = {WATERS: (water_places, {"δ¹⁸O": ["18O"], "δD": ["2H"]}), CARBONATES: (carbonate_places, {"δ¹³C": ["13C"], "δ¹⁸O": ["18O"]}),
          SULFUR: (sulfur_values, {"δ³⁴S": ["34S"]}), MERCURY: (mercury_places, {"δ²⁰²Hg": ["202Hg"], "Δ¹⁹⁹Hg": ["Δ199Hg", "199Hg"]})}

# {figure: what it needs of organic(), as the page says it}
SOURCE_ROCK = "Potentiel pétrolier (S2, COT)"
ORGANIC = {SOURCE_ROCK: ("TOC", "S2"), "Type et maturité de la matière organique (HI, Tmax)": ("HI", "Tmax"), "Type de matière organique (HI, OI)": ("HI", "OI"),
           "Source de la matière organique (C/N, δ¹³C)": ("C/N",), "Soufre et carbone organique (S, COT)": ("TOC", "TS")}
ORGANIC_NAMES = {"TOC": "le carbone organique (TOC, en %)", "S2": "S2 (mg/g)", "HI": "HI (ou S2 et TOC)", "OI": "OI (ou S3 et TOC)",
                 "Tmax": "Tmax", "C/N": "C/N (ou TOC et l’azote total, en %)", "TS": "le soufre (en %)"}

ZR_SATURATION, P_SATURATION, AMPHIBOLE_PT, CPX_T, GARNET_BIOTITE = "Saturation en zircon (Zr, M)", "Saturation en apatite (P₂O₅, SiO₂)", "Pression et température (amphibole)", "Température (clinopyroxène)", "Température (grenat et biotite)"
ARGON_SPECTRUM, ARGON_ISOCHRON, AL_MG = "Ar-Ar, spectre par paliers", "Ar-Ar, isochrone inverse", "Al-Mg, isochrone (chondres, CAI)"
COOLING, ACROSS = "Refroidissement (âges, fermeture)", "Profil d'âge dans un cristal"
OXYGEN, OXYGEN_MG, HYDROGEN = "Oxygène triple (δ¹⁷O, δ¹⁸O)", "Oxygène triple (Δ¹⁷O, Mg#)", "Hydrogène et eau (δD, H₂O)"
# They draw the errors that the table gives, or have none to add
OWN_ERRORS = (ARGON_SPECTRUM, ARGON_ISOCHRON, AL_MG, ACROSS, OXYGEN, OXYGEN_MG, HYDROGEN)
MELTING = "Fusion du manteau (Lee, Plank et Forsyth)"
DURATION = "Durée de diffusion (olivine)"
# {figure: the minerals it takes, as the page says them, and what is beside them}
CPX_LIQUID, TWO_PYROXENES, OLIVINE_LIQUID = "Pression et température (clinopyroxène et liquide)", "Pression et température (deux pyroxènes)", "Température (olivine et liquide)"
PLAGIOCLASE_LIQUID, RHODES = "Température (plagioclase et liquide)", "Équilibre du cristal et du liquide (Rhodes)"
WET = "Eau du magma (plagioclase et liquide)"
CRYSTALS = {CPX_LIQUID: (equilibrium.clinopyroxenes, equilibrium.is_liquid, "clinopyroxène"), TWO_PYROXENES: (equilibrium.clinopyroxenes, equilibrium.orthopyroxenes, "clinopyroxène"),
            OLIVINE_LIQUID: (equilibrium.olivines, equilibrium.is_liquid, "olivine"), PLAGIOCLASE_LIQUID: (equilibrium.plagioclases, equilibrium.is_liquid, "plagioclase"),
            WET: (equilibrium.plagioclases, equilibrium.is_liquid, "plagioclase"),
            RHODES: (None, equilibrium.is_liquid, "olivine ou de clinopyroxène")}

AXES, TRIANGLE = "Deux axes au choix", "Triangle au choix"

GRANITES = {"Contexte des granites (Rb, Y + Nb)": ["Rb", "Y", "Nb"], "Contexte des granites (Nb, Y)": ["Y", "Nb"],
            "Contexte des granites (Rb, Yb + Ta)": ["Rb", "Yb", "Ta"], "Contexte des granites (Ta, Yb)": ["Yb", "Ta"]}

NEEDS = {
    "TAS": ["SiO2", "Na2O", "K2O"],
    "K₂O vs SiO₂": ["SiO2", "K2O"],
    "Indice de Shand": ["Al2O3", "CaO", "Na2O", "K2O"],
    "MALI (Frost 2001)": ["SiO2", "Na2O", "K2O", "CaO"],
    "(La/Yb)N vs YbN": ["La", "Yb"],
    "Anomalie en Eu": ["Eu", "Sm", "Gd"],
    "Nb/Y vs Zr/Y": ["Nb", "Y", "Zr"],
    "Zr/TiO₂ vs Nb/Y": ["Zr", "TiO2", "Nb", "Y"],
    "Th/Yb vs Nb/Yb (Pearce)": ["Th", "Nb", "Yb"],
    "La/Yb vs Nb/Yb": ["La", "Nb", "Yb"],
    "Cr vs Ni": ["Cr", "Ni"],
    "Zr vs Nb": ["Zr", "Nb"],
    "Pb-Pb": ["206Pb/204Pb", "207Pb/204Pb"],
    "Sr/Y vs Y": ["Sr", "Y"],
    "(La/Yb)N vs Y": ["La", "Yb", "Y"],
    "Sr/Y vs (La/Yb)N": ["Sr", "Y", "La", "Yb"],
    FERTILITY: ["Hf", "Y", "Ce", "Nd", "Sm", "Eu", "Gd", "Dy", "Yb"],
    REDOX: ["Hf", "Ce", "U", "Ti"],
    "Piper": MAJOR, "Schoeller": MAJOR, "Balance ionique": MAJOR, "Gibbs": ["Ca", "Na", "HCO3", "Cl"],
}
# Read on whole rocks: a mineral would mislead
IRON = "fer total"
NORMATIVE = ("Basaltes normatifs (Ne-Ol-Di-Hy-Q)", "Minéraux normatifs (CIPW)")
# {figure: (what gives its points, what it needs)}
ROCK_PLACES = {
    "Tholéiitique ou calco-alcalin (Miyashiro)": (miyashiro_places, ("SiO2", "MgO", IRON)),
    "Ferreux ou magnésien (Frost)": (fe_number_places, ("SiO2", "MgO", IRON)),
    "Volcanites, cations (Jensen)": (jensen_places, ("Al2O3", "MgO", "TiO2", IRON)),
    **{name: (places, (*NORM_NEEDS, IRON)) for name, places in zip(NORMATIVE, (norm_basalt_places, rock_norm))},
    "Contexte des basaltes (Ti, V)": (ti_v_places, ("Ti", "V")),
    "Altération hydrothermale (AI, CCPI)": (alteration_indices, ("MgO", "K2O", "Na2O", "CaO", IRON)),
    "Altération météorique (A-CN-K, CIA)": (weathering_places, ("Al2O3", "CaO", "Na2O", "K2O")),
    "Grès et argilites (Herron)": (herron_places, ("SiO2", "Al2O3", "K2O", IRON)),
    "Grès (Pettijohn)": (pettijohn_places, ("SiO2", "Al2O3", "Na2O", "K2O")),
}
def _once(answer):
    """answer(df), kept for the last tables: every figure of the list asks, and an open table never changes."""
    last = []

    @wraps(answer)
    def kept(df):
        for known, found in last:
            if known is df:
                return found
        last.append((df, answer(df)))
        del last[:-3]
        return last[-1][1]
    return kept


group_columns, names_of, profile_columns, default_axes, default_corners = map(
    _once, (group_columns, names_of, profile_columns, default_axes, default_corners))
is_mineral, mostly_minerals, mineral_of, with_metals, not_a_soil = map(
    _once, (_is_mineral, minerals.mostly_minerals, minerals.mineral_of, with_metals, not_a_soil))

def _system(name) -> str:
    """'Isochrone Re-Os (molybdénite)' → 'Re-Os (molybdenite)'"""
    return name.removeprefix("Isochrone ").replace("é", "e")


# {figure: (mineral, what gives its points, message)}
SULFIDES = "Sulfures (Cu-Fe-S)"
MINERALS = {
    "Nom des feldspaths (An-Ab-Or)": ("Feldspar", feldspar_shares, "de feldspaths"),
    "Nom des pyroxènes (En-Fs-Wo)": ("Pyroxene", pyroxene_shares, "de pyroxènes"),
    "Olivines (NiO, forstérite)": ("Olivine", olivine_places, "d’olivines"),
    "Nom des spinelles (Cr-Al-Fe³⁺)": ("Spinel", None, "de spinelles"),
    "Spinelles (Cr#, Mg#)": ("Spinel", spinel_places, "de spinelles"),
    "Grenats (pyrope, almandin, grossulaire)": ("Garnet", garnet_shares, "de grenats"),
    "Nom des amphiboles calciques (Si, Mg#)": ("Amphibole", amphibole_places, "d’amphiboles"),
    "Micas noirs (phlogopite, annite)": ("Biotite", dark_mica_places, "de micas noirs"),
    "Micas blancs (phengite, paragonite)": ("Muscovite", white_mica_places, "de micas blancs"),
    SULFIDES: (("Pyrite", "Pyrrhotite", "Chalcopyrite", "Bornite", "Cubanite", "Chalcocite", "Covellite"), sulfide_shares, "de sulfures"),
}
WHOLE_ROCK = ("Nb/Y vs Zr/Y", "Zr/TiO₂ vs Nb/Y", "Th/Yb vs Nb/Yb (Pearce)", "La/Yb vs Nb/Yb", "Cr vs Ni", "Zr vs Nb",
              "Sr/Y vs Y", "(La/Yb)N vs Y", "Sr/Y vs (La/Yb)N")


# ── Settings ────────────────────────────────────────────────────────────────────

def _within(low, high):
    return lambda v: type(v) in (int, float) and low <= v <= high


def _one_of(*values):
    return lambda v: isinstance(v, (str, int, type(None))) and not isinstance(v, bool) and v in values


def _flag(v):
    return isinstance(v, bool)


def _text(v):
    return isinstance(v, str)


def _of_crystals(v):
    """[[crystal, °C, degrees from its c axis, µm from its rim to where its rim began], ...], None for what is that of all"""
    ways = (_within(500, 1600), _within(0, 90), _within(0, 1e5))
    return isinstance(v, list) and len(v) <= 500 and all(isinstance(own, list) and len(own) == 4 and _text(own[0]) and len(own[0]) <= 200 and all(value is None or way(value) for way, value in zip(ways, own[1:])) for own in v)


def _several_minerals(df) -> bool:
    """Ages of several minerals of the same rock: what a cooling path is made of."""
    try:
        found = closure.cooling(df)
        return closure.falls(found) and not closure.scattered(found)
    except ValueError:
        return False


def _of_names(v):
    return isinstance(v, list) and len(v) <= 100 and all(_text(one) and len(one) <= 200 for one in v)


REE_OTHER, SPIDER_OTHER = "Terres rares, autre normalisation", "Spider, autre normalisation"
COMPARISON, DRIFT = "Matériaux de référence", "Dérive de la séance"

GROUP_RULES = {
    "color": lambda v: isinstance(v, str) and bool(COLOR.fullmatch(v)),
    "shape": _one_of(*SHAPES), "fill": _one_of(*FILLS),
    "size": _within(5, 200), "alpha": _within(0.1, 1),
}
AREA_RULES = {"color": GROUP_RULES["color"], "alpha": _within(0, 1)}
# One sample, by its row in the opened table: name written or not, out of every figure
POINT_RULES = {**GROUP_RULES, "label": _flag, "removed": _flag}


_number = lambda v: type(v) in (int, float) and abs(v) < 1e300          # neither text, nor infinite                 # noqa: E731
_couple = lambda usable: lambda v: isinstance(v, list) and len(v) == 2 and all(map(usable, v))                       # noqa: E731
# A zone set off on a diagram: the arguments of geochem.highlight()
ZONE_RULES = {
    "shape": _one_of(*ZONE_SHAPES), "color": GROUP_RULES["color"], "alpha": _within(0.05, 1),
    "x": _couple(_number), "y": _couple(_number), "points": lambda v: isinstance(v, list) and 3 <= len(v) <= 500 and all(map(_couple(_number), v)),
    "name": lambda v: _text(v) and len(v) <= 200, "place": _one_of(*ZONE_PLACES), "edge": _flag,
    "panel": lambda v: _text(v) and len(v) <= 300, "columns": _couple(lambda v: _text(v) and len(v) <= 300),
}

# Centimeters
# What a profile can show its concentrations in, in the order of the list
PROFILE_UNITS = ("ppm", "mg/kg", "µg/g", "ppb", "µg/kg", "ng/g", "ppt", "wt%", "g/kg", "mg/L", "µg/L", "ng/L")
LOG_SIZES = {"log_height": (5, 60), "log_curve_width": (1.5, 12), "log_bed_width": (1, 8), "log_layer_width": (0.5, 5),
             "log_facies_width": (0.5, 6)}


def _readable(text, df) -> bool:
    try:
        return _text(text) and read(text, df).values.notna().any()
    except ValueError:
        return False


# Why a formula cannot be read: {FormulaError.kind: sentence}
WHY_NOT = {
    "empty": "Écris un élément ou un rapport, par exemple La/Yb",
    "long": "La formule est trop longue",
    "unknown": "« {} » n’est pas dans le tableau",
    "missing": "{} n’est pas dans le tableau",
    "end": "La formule s’arrête trop tôt",
    "bracket": "Il manque une parenthèse",
    "sign": "Il manque un signe avant « {} »",
    "units": "{} ne s’additionnent pas",
    "chondrite": "{} n’a pas de valeur dans la chondrite : N ne vaut que pour les terres rares",
    "constant": "Il faut au moins une colonne du tableau",
    "corners": "les trois sommets doivent être dans la même unité : ici {}",
    "together": "Aucune analyse n’a toutes ces valeurs",
    "unmixed": "Aucun modèle ne calcule {}",
    "pole": "La composition choisie ne donne pas {}",
    "coefficient": "Donne le coefficient de partage de {}",
}


def _in_french(e: FormulaError) -> str:
    return WHY_NOT[e.kind].format(e.what.replace(", ", " et ") if e.kind in ("units", "corners") else e.what)


def _rules(df) -> dict:
    """{setting: test its value has to pass with this table}"""
    numeric = _numeric_cols(df)
    return {
        "group": _one_of(None, *group_columns(df)),
        "palette": _one_of(*PALETTE_LABELS), "shape": _one_of("varied", *SHAPES),
        "fill": _one_of("varied", *FILLS), "color": GROUP_RULES["color"],
        "size": _within(5, 200), "alpha": _within(0.1, 1),
        "outline": _one_of(*OUTLINES), "outline_width": _within(0, 4),
        "names": _flag, "names_col": _one_of(None, *name_columns(df)),
        "named": lambda v: isinstance(v, list) and all(map(_text, v)), "names_size": _within(4, 14),
        "title_size": _within(8, 24), "title_bold": _flag, "font": _one_of(*FONTS),
        "font_size": _within(6, 18), "label_size": _within(6, 20), "tick_size": _within(6, 18),
        "grid": _flag, "legend_loc": _one_of(*LEGEND_PLACES), "legend_size": _within(6, 16),
        "clr": _flag, "age": lambda v: v is None or _within(0, EARTH_AGE)(v), "age_column": _flag,
        "iso_by_group": _flag, "iso_x": _within(0.01, 20), "iso_y": _within(0.0001, 1), "iso_re": _within(0.01, 20), "iso_os": _within(0.01, 20),
        "upb_fit": _one_of(*FITS), "upb_68": _within(0.01, 50), "upb_76": _within(0.01, 50),
        "spec_by_group": _flag, "spec_curve": _one_of("kde", "pdp", None), "spec_peaks": _flag, "spec_youngest": _one_of(*YOUNGEST, None),
        "spec_cutoff": _within(1, EARTH_AGE), "spec_discordance": lambda v: v is None or _within(0.1, 100)(v),
        **dict.fromkeys(("spec_bandwidth", "spec_bins"), lambda v: v is None or _within(0.01, 1000)(v)),
        "norm_ree": _one_of(*REE_STANDARDS), "norm_spider": _one_of(*SPIDER_STANDARDS),
        **dict.fromkeys(("xy_x", "xy_y", "tri_top", "tri_left", "tri_right", "density_x", "density_y", "color_value"), lambda v: v is None or _readable(v, df)),
        "mean_reject": _flag, "signal_parts": _flag, "mean_order": _one_of("age", "table"),
        "cia_carbonates": _flag, "norm_plutonic": _flag, "hf_crust": _flag, "water_line": _flag, "sulfur_sources": _flag, "pt_pressure": _within(0, 100), "zr_method": _one_of(*ZIRCON),
        "ar_least": lambda v: _within(3, 30)(v) and v == int(v), "ar_every": _flag, "ar_runs": _of_names, "al_x": _within(0.01, 50), "al_y": _within(0.001, 20),
        "cool_radius": _within(1, 5000), "cool_method": _one_of(None, "Ar-Ar", "U-Pb"), "cool_rate": lambda v: v is None or _within(0.01, 10000)(v), "cool_by": lambda v: v is None or v in df,
        "ap_spot": _within(0, 500), "ap_system": _one_of(None, *closure.SYSTEMS), "ap_t": lambda v: v is None or _within(100, 1300)(v), "ap_by": lambda v: v is None or v in df, "ap_crystals": _of_names,
        "pt_t": lambda v: v is None or _within(700, 1300)(v), "pt_water": _within(0, 15), "pt_barometer": _one_of(*equilibrium.BAROMETERS), "pt_strict": _flag, "pt_ferric": _within(0, 90), "pt_mineral": _one_of(None, *equilibrium.EXCHANGE),
        "mantle_method": _one_of(*mantle.METHODS), "mantle_fo": _within(80, 96), "mantle_kd": lambda v: v is None or _within(0.2, 0.5)(v), "mantle_water": _within(0, 15),
        "mantle_ferric": _within(0, 90), "mantle_mgo": _within(0, 30), "mantle_solidus": _flag,
        "diff_t": _within(500, 1600), "diff_fmq": _within(-6, 8), "diff_p": _within(0, 5000), "diff_angle": _within(0, 90), "diff_shape": _one_of(*diffusion.SHAPES),
        "diff_sigma_t": _within(0, 200), "diff_sigma_fmq": _within(0, 5), "diff_by": lambda v: v is None or v in df, "diff_crystals": _of_crystals,
        "pt_liquids": lambda v: v in (None, equilibrium.EVERY) or v in df,
        "pt_sample": lambda v: v is None or v in df, "carbonate_scale": _one_of("VPDB", "VSMOW"), "carbonate_given": _one_of(None, "VPDB", "VSMOW"), "xy_log_x": _flag, "xy_log_y": _flag, "xy_fit": _one_of(None, "all", "group"), "xy_model": _one_of(None, *MODELS), "xy_until": _within(0.01, 0.95), "xy_r": _within(0, 0.95),
        **dict.fromkeys(("xy_from", "xy_to"), lambda v: v is None or _text(v) and len(v) <= 300), "color_scale": _one_of(None, "linear", "log"), "color_map": _one_of(*SCALES), "published": _one_of(None, *PUBLISHED_KINDS),
        "look": _one_of("simple", "band"), "band_color": GROUP_RULES["color"],
        "core": _text, "marks": lambda v: _text(v) and len(v) <= 2000, "column_colors": _one_of(*PALETTE_LABELS),
        "profile_unit": _one_of("file", *PROFILE_UNITS),
        **dict.fromkeys(("curves", "layers", "beds", "facies", "ages"), lambda v: _text(v) and len(v) <= 6000),
        "log_facies_text": _one_of("auto", "code", "name"), "log_picto_size": _within(0.5, 3),
        "log_language": _one_of("en", "fr"),
        "log_columns": lambda v: v is None or isinstance(v, list) and all(isinstance(c, str) and c in LOG_COLUMNS for c in v),
        "log_points": _flag, "log_colors": _one_of(None, *PALETTE_LABELS),
        "log_key": lambda v: _text(v) and len(v) <= 2000, "log_key_place": _one_of("bottom", "right", "none"),
        **dict.fromkeys(("log_window", "log_scale"), lambda v: _text(v) and len(v) <= 100),
        "log_step": lambda v: v is None or _within(0.0001, 100000)(v),
        **{key: _within(*limits) for key, limits in LOG_SIZES.items()}, "log_line": _within(0.2, 5),
        "log_band": GROUP_RULES["color"], "log_accent": GROUP_RULES["color"],
        "background": _one_of(*BACKGROUNDS, DEEPEST), "reference": _one_of(None, *REFERENCES), "guideline": _one_of(*GUIDELINES),
        "dpi": _within(72, 600), "plate_columns": _one_of(1, 2, 3, 4), "plate_width": _within(50, 400), "plate_letters": _one_of(None, *LETTERS), "plate_text": _within(1, 2), "plate_titles": _flag,
        "impossible": _flag, "totals": _flag, "total_min": _within(80, 120),
        "total_max": _within(80, 120), "outliers": _one_of(None, "mad", "iqr"),
        "errors": _one_of(None, 1, 2), "errors_read": _one_of(1, 2), "error_width": _within(0.2, 4),
        "average": _one_of(None, "name", "stem"),
        "threshold": _within(1.5, 6), "per_group": _flag, "drop": _flag, "hide_materials": _flag,
        "recalibrate": _one_of(None, *MATERIALS), "recalibrate_drift": _flag,
    }


def _comes_back(df) -> bool:
    """A few sample names, each on many dated grains."""
    dated = set(UPB_RATIOS + DATED) & set(df.columns)
    return bool(dated) and "Sample" in df and df["Sample"].nunique() > 1 and bool(df["Sample"].value_counts().median() >= 10)


# The column added to a table of minerals that does not say which is which
RECOGNIZED = "Minéral reconnu"


def _mineral_columns(df) -> list:
    return [c for c in group_columns(df) if re.search(r"miner|minér|phase", str(c), re.I)]


def default_settings(df, group=None) -> dict:
    crowded = len(df) > CROWDED
    dated = len(set(UPB_RATIOS + DATED[:-1]) & set(df.columns)) > 1          # the ellipses are what is read, not the points
    if group is None and mostly_minerals(df):
        group = next(iter(_mineral_columns(df)), None)
    return {
        "group": group, "palette": "Okabe-Ito", "shape": "varied", "fill": "full",
        "color": "#0072B2", "size": 12 if dated else 25 if crowded else 50, "alpha": 0.75 if crowded else 1.0,
        "outline": "Noir", "outline_width": 0.2 if dated and crowded else 0.8, "groups": {}, "column_points": {}, "column_areas": {}, "column_units": {}, "points": {}, "zones": {},
        "names": False, "names_col": None, "named": [], "names_size": 7,
        "titles": {}, "title_size": 12, "title_bold": True, "font": "sans-serif",
        "font_size": 10, "label_size": 11, "tick_size": 9, "grid": False,
        "legend_loc": "best", "legend_size": 9,
        "elements": [], "clr": False, "age": None, "age_column": False,
        "norm_ree": "PAAS_McLennan1989", "norm_spider": "CI_Palme2014",
        "iso_by_group": False, "iso_x": 1.0, "iso_y": 0.003, "iso_re": 1.0, "iso_os": 1.0,
        "upb_fit": "auto", "upb_68": 2.0, "upb_76": 1.0,
        "spec_by_group": True, "spec_curve": "kde", "spec_peaks": True, "spec_youngest": "yc2s", "spec_cutoff": 1000, "spec_discordance": 10,
        "xy_x": None, "xy_y": None, "xy_log_x": False, "xy_log_y": False, "xy_fit": None, "xy_model": None, "xy_from": None, "xy_to": None, "xy_d": {}, "xy_until": 0.5, "xy_r": 0.3, "color_value": None, "color_scale": None, "color_map": "viridis", "published": None,
        "mean_reject": True, "signal_parts": True, "mean_order": "age", "cia_carbonates": False, "norm_plutonic": False, "hf_crust": True, "water_line": False, "sulfur_sources": True, "pt_pressure": 5, "zr_method": "boehnke2013", "mantle_method": "lee2009", "mantle_fo": 90, "mantle_kd": None, "mantle_water": 0, "mantle_ferric": 15,
        "mantle_mgo": mantle.LEAST, "mantle_solidus": True, "diff_t": 1200, "diff_fmq": 0, "diff_p": 100, "diff_angle": 0, "diff_shape": "best",
        "diff_sigma_t": 10, "diff_sigma_fmq": 0.3, "diff_by": None, "diff_crystals": [], "ar_least": argon.LEAST, "ar_every": False, "ar_runs": [], "al_x": 2.0, "al_y": 0.5,
        "cool_radius": closure.RADIUS, "cool_method": None, "cool_rate": None, "cool_by": None, "ap_spot": 0, "ap_system": None, "ap_t": None, "ap_by": None, "ap_crystals": [], "pt_t": None, "pt_water": 0, "pt_barometer": "putirka2008", "pt_strict": False, "pt_ferric": 0, "pt_mineral": None, "pt_liquids": None, "pt_sample": None, "carbonate_scale": "VPDB", "carbonate_given": None, "tri_top": None, "tri_left": None, "tri_right": None,
        "spec_bandwidth": None, "spec_bins": None, "density_x": None, "density_y": None,
        "look": "simple", "band_color": BAND, "columns": [], "core": "", "marks": "", "column_colors": "Log", "profile_unit": "file",
        "curves": "", "layers": "", "beds": "", "facies": "", "ages": "", "log_columns": None, "log_facies_text": "auto", 
        "log_facies_width": 1.4, "log_picto_size": 1, "log_language": "en", "log_points": True, "log_colors": None,
        "log_key": "", "log_key_place": "bottom", "log_window": "", "log_scale": "", "log_step": None,
        "log_height": 16, "log_curve_width": 4.2, "log_bed_width": 2, "log_layer_width": 1.1, "log_line": 1.4,
        "log_band": LOG_BAND, "log_accent": LOG_ACCENT,
        "background": "UCC_Rudnick2003", "reference": None, "metals": [], "guideline": "EU_2020",
        "formats": ["pdf", "png"], "dpi": 300, "plate_figures": [], "plate_columns": 2, "plate_width": 190, "plate_letters": "a", "plate_text": 1.3, "plate_titles": True,
        "impossible": False, "totals": False, "total_min": 95, "total_max": 105,
        "errors": None, "errors_read": 1, "error_width": 0.8, "average": None,
        "outliers": None, "threshold": 3.5, "per_group": False, "drop": False, "hide_materials": False, "recalibrate": None, "recalibrate_drift": False,
    }


# The families of the figures of rocks, that published ones may be drawn behind
COMPARED = {"Classification des roches", "Graphique au choix", "Évolution du magma", "Source du magma", "Contexte tectonique", "Températures et pressions", "Fertilité et gisements",
            "Altération et roches sédimentaires"}


# What only changes the look of a figure: neither which ones are possible, nor what the page says of the table
LOOKS = {"published", "color_value", "color_scale", "color_map", "palette", "shape", "fill", "color", "size", "alpha", "outline", "outline_width", "groups", "column_points", "column_areas", "zones",
         "names", "named", "names_size", "titles", "title_size", "title_bold", "font", "font_size", "label_size", "tick_size", "grid",
         "legend_loc", "legend_size", "look", "band_color", "column_colors", "error_width", "formats", "dpi",
         "plate_figures", "plate_columns", "plate_width", "plate_letters", "plate_text", "plate_titles",
         "log_facies_text", "log_facies_width", "log_picto_size", "log_language", "log_points", "log_colors", "log_key", "log_key_place",
         "log_height", "log_curve_width", "log_bed_width", "log_layer_width", "log_line", "log_band", "log_accent"}


def clean_settings(given, defaults: dict, df) -> dict:
    """The usable part of `given` (a page or a file sent it), over the defaults."""
    given = dict(given) if isinstance(given, dict) else {}
    for old, new in (("map_color", "color_value"), ("map_scale", "color_scale")):       # when only the map had them
        if given.get(new) is None and old in given:
            given[new] = given[old]
    for key in ("titles", "zones"):
        if isinstance(by_name := given.get(key), dict):
            given[key] = {RENAMED[k]: v for k, v in by_name.items() if k in RENAMED} | {k: v for k, v in by_name.items() if k not in RENAMED}
    kept = dict(defaults)
    kept |= {k: given[k] for k, usable in _rules(df).items() if k in given and usable(given[k])}
    for key, known in (("elements", _chemistry_cols(df)), ("columns", [*profile_columns(df), *channels(df)]), ("metals", METALS), ("formats", EXPORT_FORMATS)):
        if isinstance(given.get(key), list):
            kept[key] = [v for v in known if v in given[key]]
    if isinstance(chosen := given.get("plate_figures"), list):       # in the order they were chosen
        kept["plate_figures"] = list(dict.fromkeys(name for name in (RENAMED.get(n, n) for n in chosen if isinstance(n, str)) if name in DIAGRAMS))
    if isinstance(titles := given.get("titles"), dict):
        kept["titles"] = {k: v for k, v in titles.items() if k in DIAGRAMS and _text(v) and v}
    if isinstance(groups := given.get("groups"), dict):
        kept["groups"] = _styles(groups, GROUP_RULES)
    for key, rules in (("column_points", GROUP_RULES), ("column_areas", AREA_RULES)):
        if isinstance(columns := given.get(key), dict):
            kept[key] = _styles({c: s for c, s in columns.items() if len(str(c)) <= 200}, rules)
    if isinstance(shares := given.get("xy_d"), dict):
        kept["xy_d"] = {e: d for e, d in shares.items() if len(str(e)) <= 3 and _within(0, 10000)(d)}
    if isinstance(units := given.get("column_units"), dict):
        kept["column_units"] = {c: u for c, u in units.items() if len(str(c)) <= 200 and u in PROFILE_UNITS}
    if isinstance(zones := given.get("zones"), dict):
        kept["zones"] = {k: found for k, v in zones.items() if k in DIAGRAMS and isinstance(v, list) and (found := _zones(v))}
    if isinstance(points := given.get("points"), dict):
        rows = set(map(str, range(len(df))))
        kept["points"] = _styles({r: s for r, s in points.items() if r in rows}, POINT_RULES)
    return kept


def _zones(given: list) -> list[dict]:
    """The zones that can be drawn; one with a wrong value is left out, not drawn elsewhere."""
    found = [{k: v for k, v in zone.items() if k in ZONE_RULES} for zone in given[:100] if isinstance(zone, dict)]
    return [zone for zone in found if all(ZONE_RULES[k](v) for k, v in zone.items())]


def _styles(given: dict, rules: dict) -> dict:
    styles = {str(g): {k: s[k] for k, usable in rules.items() if k in s and usable(s[k])}
              for g, s in given.items() if isinstance(s, dict)}
    return {g: s for g, s in styles.items() if s}


# What decides which rows are drawn
FILTER = ("recalibrate", "recalibrate_drift", "points", "hide_materials", "impossible", "totals", "total_min", "total_max", "outliers", "threshold", "per_group", "drop",
          "group", "names_col", "average", "errors_read")


OTHERS = "Autres"
MAX_POLES = 500                      # samples in a list


def _stems(df) -> pd.Series | None:
    """
    'BC_1', 'BC_2' → 'BC': the sample of each spot, when two samples at least have three spots. None
    otherwise. With too many samples to color, those without a date are together.
    """
    if "Sample" not in df or pd.api.types.is_numeric_dtype(df["Sample"]):
        return None
    names = df["Sample"].dropna().astype(str)
    found = names.map(stem)
    dates = [c for c in DATED if c in df]
    if found.nunique() > MAX_GROUPS and dates:
        found = found.where(df.loc[found.index, dates].notna().any(axis=1), OTHERS)
    several = found[names != found].drop(found.index[found == OTHERS], errors="ignore").value_counts()
    if (several >= 3).sum() < 2 or not found.nunique() <= min(0.5 * names.nunique(), MAX_GROUPS):
        return None
    return found.reindex(df.index)


def name_columns(df) -> list:
    # the sheet or the file of a sample is not its name
    text = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c]) and c not in (SHEET, FILE, RECOGNIZED, STEMS)]
    # a column that says the same thing on every line, "Type" or "Method", names nothing
    return sorted(text, key=lambda c: (c != "Sample", df[c].nunique() < 2))


SUB = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")
SUP = str.maketrans("0123456789+-*", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻*")


@contextmanager
def _laid_out_later():
    """Figures drawn without their own tight_layout(): customize() lays them out, once their texts have their final size."""
    usual = Figure.tight_layout
    Figure.tight_layout = lambda fig, **_: None
    try:
        yield
    finally:
        Figure.tight_layout = usual


def _without_title(fig):
    """The titles of small multiples stay: they say what each one is."""
    if fig._suptitle is not None:
        fig._suptitle.set_text("")
    titled = [ax for ax in fig.axes if any(ax.get_title(where) for where in ("left", "center", "right"))]
    for where in ("left", "center", "right") if len(titled) == 1 else ():
        titled[0].set_title("", loc=where)


def _with_comma(value, digits=3) -> str:
    """A number, with the comma of French; nothing for no value."""
    return "" if pd.isna(value) else np.format_float_positional(float(f"{value:.{digits}g}") + 0.0, trim="-").replace(".", ",")


LANGUAGE = "fr"                 # of the files to download: "en" when the page is in English


def _said(text: str) -> str:
    return in_english(text) if LANGUAGE == "en" else text


def _spreadsheet(lines, own=None) -> str:
    """For a spreadsheet in the language of the page. own: {position: is its header too} of the columns whose words come from the opened file."""
    own = own or {}
    out = io.StringIO()
    if LANGUAGE == "en":
        lines = [[cell if n in own and (i or own[n]) else in_english(cell) for n, cell in enumerate(line)] for i, line in enumerate(lines)]
    # a name that begins like a formula stays a name
    csv.writer(out, delimiter="," if LANGUAGE == "en" else ";", lineterminator="\n").writerows(
        [("'" + cell if cell[:1] in "=+@" and cell else cell) for cell in line] for line in lines)
    return "\ufeff" + out.getvalue()


def _cut_out(fig, box) -> Image.Image:
    """The part of a drawn figure in a box of whole pixels. Its margin may go out of the figure."""
    pixels = np.asarray(fig.canvas.buffer_rgba())
    left, bottom, right, top = np.rint(np.array(box.extents) * fig.dpi).astype(int)
    high, wide = pixels.shape[:2]
    out = np.empty((top - bottom, right - left, 4), np.uint8)
    out[:] = np.rint(255 * np.array(to_rgba(fig.get_facecolor())))
    x0, x1, y0, y1 = max(left, 0), min(right, wide), max(high - top, 0), min(high - bottom, high)
    out[y0 - (high - top):y1 - (high - top), x0 - left:x1 - left] = pixels[y0:y1, x0:x1]
    return Image.fromarray(out)


def plain_label(text: str) -> str:
    """'SiO$_2$ (wt%)' → 'SiO₂ (wt%)'"""
    def script(found):
        inside = found[2] if found[2] is not None else found[3]
        return inside.translate(SUB if found[1] == "_" else SUP)

    return re.sub(r"[$\\{}]", "", re.sub(r"([_^])(?:\{([^}]*)\}|(\w))", script, text)
                  if "$" in text else text).replace("\n", " ").strip()


def _written(value) -> str:
    """A cell as the file shows it."""
    return f"{value:.12g}" if isinstance(value, (float, np.floating)) else str(value).strip()


# ── One open table ──────────────────────────────────────────────────────────────

class Studio(Analyses):
    def __init__(self, dataset, df=None, group=None, build=None):
        """
        build : dataset → canonical_df(reset=False), whose index says where each row is in
                the dataset; read_as() uses it again. df : its result, when already there.
        """
        def usual_build(data):
            errors = data.uncertainties
            return data.canonical_df(keep=[c for c in data.unknown if c not in errors], reset=False)

        self.build = build or usual_build
        df = self.build(dataset) if df is None else df
        if mostly_minerals(df) and not _mineral_columns(df):
            df = df.assign(**{RECOGNIZED: mineral_of(df)})
        stems = _stems(df)
        if stems is not None:
            df = df.assign(**{STEMS: stems})
        self.automatic, self.changes, self.group = dataset, {}, group
        self.dataset, self.df, self.rows = dataset, df.reset_index(drop=True), list(df.index)
        df = self.df
        self.lines = [dataset.lines[i] if i < len(dataset.lines) else None for i in self.rows]
        self.main = None                                  # the family of figures that it opens on
        self.origins = [dataset.origins[i] for i in self.rows] if dataset.origins else []     # sheet or file of each row
        self.initial = dataset.initial           # isotope columns already at the age of the rocks
        self.signal = self.reduction = None      # of a laser: the studio of its counts, and how the concentrations come from them
        self.liquid = self.dilution = None       # of an ICP-MS: the studio of its solutions, and how the rocks come from them
        self.source = None                       # (name, bytes) of a file, to read another sheet
        self.columns = self._columns()
        found = group_columns(df)
        # dated grains carry the name of their sample
        usual = (group, "Rock_type", "Group", TITLES, *["Sample"] * (_comes_back(df) or has_grain_sizes(df)),
                 *[STEMS] * (has_ages(df) and any(name + ERROR in df for name in DATED)), SHEET,
                 *[RUN] * (RUN in df and (FILE not in df or df[RUN].nunique() == df[FILE].nunique())), FILE)
        # the minerals of a chondrule, or the pieces of a meteorite, go together
        bodies = next((c for c in found if BODY.match(str(c))), None) if meteorites.meteorite_columns(df) else None
        self.settings = default_settings(df, bodies or next((g for g in usual if g in found), None))
        self.settings["iso_by_group"] = bodies is not None
        self._cleaned = lru_cache(maxsize=4)(self._clean)
        self._corrections = lru_cache(maxsize=4)(self._correction)
        self._averaged = lru_cache(maxsize=4)(self._average)
        self._described = lru_cache(maxsize=8)(self._describe)
        self._sigmas = lru_cache(maxsize=2)(lambda unsaid: uncertainty.table(self.dataset, unsaid).reindex(self.rows).reset_index(drop=True))

    @classmethod
    def example(cls, name):
        if name == "zircons":
            from examples import zircon_alaska
            return cls(zircon_alaska.load_grains(), group="Période",
                       build=lambda grains: zircon_alaska.load_zircons(grains, reset=False))
        rocks = geochem.load(ROOT / "examples" / "published" / EXAMPLES[name])
        if name == "kilauea":                        # the conditions and the first steps that the authors give
            studio = cls(rocks, group="Sample")
            studio.settings |= {"diff_fmq": 0.4, "diff_p": 85, "diff_crystals": [["Ol 8", 1360, 0, 76], ["Ol 32", 1240, 90, 45], ["Ol 13", 1300, 90, None]]}
            return studio
        if name == "misti":                          # by deposit rather than by mineral
            return cls(rocks, group="Unit")
        if name == "arizona_micas":                  # five rocks, each with its own age
            studio = cls(rocks, group="Sample", build=lambda data: data.canonical_df(keep=["Mineral"], reset=False))
            studio.settings["iso_by_group"] = True
            return studio
        if name == "anshan":                         # two rocks, each with its discordia
            studio = cls(rocks, group="Sample")
            studio.settings["iso_by_group"] = True
            return studio
        if name == "caucasus":                       # five sandstones
            return cls(rocks, group="Sample")
        if name == "stockholm":                      # nine cores
            studio = cls(rocks, group="Site")
            studio.settings |= {"core": "Skurusundet (St. 7)", "columns": ["Pb", "Cd", "Cu", "Zn", "Sb", "Mo"],
                                "look": "band", "font": "Carlito", "palette": "Log"}
            return studio
        return cls(rocks, group={"yucatan": "Zone", "taurus": "Description"}.get(name))

    @classmethod
    def read(cls, name: str, data: bytes, sheet: str | None = None):
        if not data.strip():
            raise ValueError("Ce fichier est vide.")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ("table" + (Path(name).suffix.lower() or ".csv"))
            path.write_bytes(data)
            try:
                dataset = geochem.load(path, sheet)
            except zipfile.BadZipFile as e:
                raise ValueError("Impossible de lire ce fichier : ce n'est pas un vrai classeur Excel. "
                                 "Ouvre-le dans ton tableur et enregistre-le en .xlsx ou en .csv.") from e
            except Exception as e:
                raise ValueError(f"Impossible de lire ce fichier : {e}") from e
        studio = cls._opened(dataset)
        studio.source = name, data
        return studio

    @classmethod
    def read_together(cls, files: list[tuple[str, bytes]]):
        """Several files, [(name, bytes)], as one table."""
        if len(files) == 1:
            return cls.read(*files[0])
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / f"{i}{Path(name).suffix.lower() or '.csv'}" for i, (name, _) in enumerate(files)]
            for path, (_, data) in zip(paths, files):
                path.write_bytes(data)
            try:
                dataset = geochem.load_together(paths, [name for name, _ in files])
            except Exception as e:
                raise ValueError(f"Impossible de lire ces fichiers : {e}") from e
        return cls._opened(dataset)

    @classmethod
    def _opened(cls, dataset):
        if dataset.df.empty:
            raise ValueError("Ce tableau n'a pas de lignes de valeurs sous ses en-têtes.")
        if all(c.group in ("metadata", "unknown") for c in dataset.columns) and not any(c.canonical in DATED for c in dataset.columns) and not stable_columns(dataset.df) and not organic_columns(dataset.df) \
                and not argon.argon_columns(dataset.df) and not meteorites.meteorite_columns(dataset.df) \
                and sum(bool(_coerce_numeric(dataset.df[c.raw_name]).notna().any()) for c in dataset.columns) < 2:
            if dataset.df.shape[1] == 2 and (alone := [c.raw_name for c in dataset.columns if c.canonical is None
                                                       and _coerce_numeric(dataset.df[c.raw_name]).notna().any()]):
                raise ValueError(f"Il n'y a qu'une colonne de valeurs, « {alone[0]} », sans figure pour elle seule. "
                                 "Ouvre ce fichier avec un autre tableau des mêmes échantillons : leurs colonnes seront réunies.")
            raise ValueError("Aucune colonne reconnue : il faut une ligne d'en-têtes avec le nom "
                             "des oxydes ou des éléments (SiO2, La, Sr…).")
        return cls(dataset)

    def on_sheet(self, sheet: str):
        """The same workbook, open on another sheet."""
        studio = Studio.read(*self.source, sheet)
        if studio.describe()["first"] is None:
            raise ValueError(f"Feuille « {sheet} » : aucun diagramme n'est possible")
        return studio

    def laser(self) -> dict:
        """What the page asks to calculate the concentrations of a session."""
        signal = self.signal or self
        df = signal.dataset.df
        runs, first = reduction.runs_of(df), reduction.default_settings(df)
        glasses = [key for key in MATERIALS if len(reduction.internal_choices(df, key))]
        seen = {run.material for run in runs}
        glasses.sort(key=lambda key: key not in seen)                    # those of the session first
        measured = {isotope(c)[0] for c in channels(df)}
        return {"runs": [{"name": run.name, "material": run.material} for run in runs], "dated": runs[0].started is not None,
                "glasses": [[MATERIALS[key].name, key] for key in glasses],
                "internal": {key: [list(item) for item in reduction.internal_choices(df, key).items()] for key in glasses},
                "whole": bool({"Si", "Ca"} & measured), "contents": reduction.CONTENTS,
                "file": self.laser_file() if self.reduction else None,
                "first": self.reduction or {"glass": first.glass, "internal": first.internal}}

    def solution(self) -> dict:
        """What the page asks to go from the solutions to the rocks."""
        can = solution.choices((self.liquid or self).dataset)
        return {**can, "first": self.dilution or can["first"], "file": self.laser_file() if self.dilution else None}

    def _solution(self) -> dict | None:
        """What the page is told of it: whether to offer it, how it was done, the columns corrected before."""
        if self.liquid is None and (self.signal is not None or not solution.measured(self.dataset)):
            return None
        liquid = self.liquid or self
        return {"offered": self.liquid is not None or solution.choices(self.dataset)["offered"], "done": self.dilution,
                "before": {raw: {"name": name, "unit": unit} for raw, (name, unit) in liquid.changes.items()} if self.liquid else {}}

    def diluted(self, how: dict | None) -> "Studio":
        """The rocks, from the solutions that were measured; None: the solutions again."""
        liquid = self.liquid or self
        if how is None:
            return liquid
        found = solution.dilute(liquid.dataset, solution.settings_from(how))
        studio = Studio._opened(solution.opened(liquid.dataset, found))
        studio.liquid, studio.dilution, studio.source = liquid, how, liquid.source
        return studio

    def laser_file(self) -> str:
        """The concentrations calculated from the signal, or from the solutions, as a spreadsheet opens them."""
        table = self.automatic.df
        return _spreadsheet([["" if pd.isna(v) else str(v).replace(".", ",") if c != "Sample" else v for c, v in zip(table, row)] for row in [table.columns, *table.itertuples(index=False)]],
                            {i: False for i, c in enumerate(table) if c == "Sample"})

    def reduced(self, how: dict) -> "Studio":
        """The concentrations of a session, calculated from the raw signal."""
        signal = self.signal or self
        found = reduction.reduced(signal.dataset.df, reduction.settings_from(how, signal.dataset.df))
        studio = Studio._opened(reduction.from_table(found.table, found.notes))
        studio.signal, studio.reduction, studio.source = signal, how, signal.source
        return studio

    def read_as(self, changes: dict, settings: dict) -> tuple["Studio", dict]:
        """
        The table with these columns read otherwise than automatically, {header: {"name", "unit"}},
        and the settings of the page for it: the rows of the chosen points may have moved.
        """
        def reading(dataset):
            return {c.raw_name: (c.canonical, c.unit) for c in dataset.columns}

        before = reading(self.automatic)
        wanted = {raw: (c.get("name"), c.get("unit")) for raw, c in changes.items()}
        after = reading(self.automatic.read_as(wanted))
        real = {raw: after[raw] for raw in wanted if after[raw] != before[raw]}
        try:
            studio = Studio(self.automatic.read_as({raw: wanted[raw] for raw in real}), None, self.group, self.build)
        except KeyError as e:
            raise ValueError(f"Cet exemple a besoin de sa colonne {e}") from e
        studio.automatic, studio.changes, studio.source = self.automatic, real, self.source
        studio.signal, studio.reduction = self.signal, self.reduction
        studio.liquid, studio.dilution = self.liquid, self.dilution
        studio.columns = studio._columns()
        studio.settings["iso_by_group"] = self.settings["iso_by_group"]
        place = {row: i for i, row in enumerate(studio.rows)}
        points = {str(place[self.rows[int(r)]]): own for r, own in self.usable(settings)["points"].items()
                  if self.rows[int(r)] in place}
        settings = studio.usable({**settings, "points": points})
        if studio.describe(settings)["first"] is None:
            raise ValueError("Avec cette lecture, aucun diagramme n'est possible")
        return studio, settings

    def _columns(self) -> list[dict]:
        used, beside = self.dataset.used, {
            header: f"Incertitude de {ratio}" if kind == ERROR else "Corrélation des incertitudes"
            for header, (ratio, kind) in self.dataset.companions.items()}
        for header, (element, how) in self.dataset.uncertainties.items():
            said = [f"{how.level}σ"] * bool(how.level) + ["en % de la valeur"] * how.relative
            for one in filter(None, (header, how.beside)):
                beside.setdefault(one, f"Erreur de {element}" + (f" ({', '.join(said)})" if said else ""))
        for header, kind in grain_columns(self.dataset.df).items():
            beside.setdefault(header, {"gravel": "Graviers", "sand": "Sable", "silt": "Silt", "clay": "Argile"}[kind])
        if has_grain_sizes(self.dataset.df):
            for header in size_columns(self.dataset.df):
                beside.setdefault(header, "Taille de grains")
        for family, headers in (("Isotopes stables", stable_columns(self.dataset.df)), ("Matière organique", organic_columns(self.dataset.df)), ("Chauffage par paliers", argon.argon_columns(self.dataset.df)),
                                ("Isotopes stables", meteorites.meteorite_columns(self.dataset.df)), ("Refroidissement", closure.cooling_columns(self.dataset.df))):
            for header in headers:
                beside.setdefault(header, family)
        bare, fills = self.dataset.without_unit, self.dataset.fillers
        return [{"raw": str(c.raw_name), "name": c.canonical, "unit": c.unit or "", "used": c.raw_name in used or c.raw_name in beside,
                 **({"beside": beside[c.raw_name]} if c.raw_name in beside else {}),
                 **({"bare": bare[c.raw_name]} if c.raw_name in bare else {}),
                 **({"fills": str(fills[c.raw_name])} if c.raw_name in fills else {}),
                 "changed": c.raw_name in self.changes,
                 "examples": [_written(v) for v in self.dataset.df[c.raw_name].dropna().head(3)]}
                for c in self.dataset.columns if c.raw_name != self.dataset.origin_column]

    @staticmethod
    def _mineral_figures(df) -> list[str]:
        """The figures of the minerals of this table, those of the most frequent one first."""
        if not mostly_minerals(df):
            return []
        often = list(mineral_of(df).value_counts().index)
        places = {n: [often.index(m) for m in (minerals if isinstance(minerals, tuple) else (minerals,)) if m in often] for n, (minerals, *_) in MINERALS.items()}
        return sorted((n for n, found in places.items() if found), key=lambda n: min(places[n]))

    @staticmethod
    def _water_figures(df, possible) -> list[str]:
        """What analyses of water open on: a figure of rocks (Cr, Ni) can be drawn with them, and says nothing."""
        if not is_water(df) or "TAS" in possible:            # rocks, with one column per liter
            return []
        both = pd.concat(water_places(df), axis=1).notna().all(axis=1).mean() if WATERS in possible else 0
        isotopes = [WATERS, DRINKING] if both > 0.5 else [DRINKING, WATERS]          # not for the few waters that have them
        return ["Piper", PROFILE, "Gibbs", *isotopes, BOXES]

    def describe(self, settings=None) -> dict:
        """What the page shows around the figure, as plain JSON."""
        settings = self.usable(settings)
        asked = {k: v for k, v in settings.items() if k not in LOOKS}
        asked["points"] = {r: {"removed": True} for r, own in settings["points"].items() if own.get("removed")}
        return {**self._described(json.dumps(asked, sort_keys=True)), "groups": self.groups(settings), "settings": settings}

    @minerals.unchanged()
    def _describe(self, given: str) -> dict:
        settings = self.usable(json.loads(given))
        df, report, _ = self.table(settings)
        given = self.dataset.uncertainties
        members = {str(who[0]): who for who in self._prepared(settings)[4] if len(who) > 1}
        names = self._names(settings)
        group = self.df[settings["group"]] if settings["group"] else pd.Series("", index=self.df.index)
        diagrams = [{"name": name, "family": family, "why": self.why_not(name, settings)}
                    for name, (_, family, _) in DIAGRAMS.items()]
        possible = [d["name"] for d in diagrams if d["why"] is None]
        first = next((n for n in [SIGNAL, DURATION, ARGON_SPECTRUM, AL_MG, ACROSS, *[OXYGEN] * bool(OXYGEN in possible and meteorites.oxygen(df)["x"].notna().mean() > 0.5), *[COOLING] * _several_minerals(df), HAFNIUM, *[WEIGHTED] * bool(df.attrs.get("other_dates")), *[SPECTRUM] * self._many_grains(df, settings), *[CPX_LIQUID, OLIVINE_LIQUID] * bool(mostly_minerals(df)), *self._mineral_figures(df), *self._water_figures(df, possible), *FIRST, *[HYDROGEN] * (HYDROGEN in possible and WATERS not in possible), *["Terres rares, chondrite (McDonough & Sun)", "Boîtes à moustaches"] * bool(is_mineral(df)), *(p for p in possible if p not in (AXES, TRIANGLE)), AXES] if n in possible), None)
        # what the table is for on top, and there it stays while the settings change
        self.main = self.main or first and DIAGRAMS[first][1]
        diagrams.sort(key=lambda d: d["family"] != self.main)
        return {
            "rows": len(self.df),
            "columns": self.columns,
            "notes": list(self.dataset.notes),
            "sheet": self.dataset.sheet,
            "sheets": self.dataset.sheets,
            "together": self.dataset.together,
            "origins": self.origins, "origin": SHEET if self.dataset.sheets else FILE,
            "diagrams": diagrams, "analyses": self._analyses(df),
            "first": first,
            "group_options": [str(c) for c in group_columns(self.df)],
            "elements": [c for c in _chemistry_cols(df) if df[c].notna().any()],
            "numeric": _numeric_cols(df),
            "free": {"names": names_of(df), "xy": list(default_axes(df) or ()), "density": list(_auto_xy(df, None, None)), "corners": list(default_corners(df) or ()),
                     "model": self._model(settings)[1]},
            "solution": self._solution(),
            "laser": {"signal": self.signal is None, "reduced": self.reduction} if self.signal or channels(self.dataset.df) else None,
            "columns_of_profile": profile_columns(df), "isotopes": channels(df), "level_range": self._level_range(), "level_unit": self.dataset.level_unit or "",
            "profile_units": self._profile_units,
            "oxygen_scale": oxygen_scale(oxygen) if (oxygen := stable(df, "18O")) else None,
            "pairs": self._pairs(df, settings),
            "zoned": list(diffusion.profiles(df, settings["diff_by"])) if "Distance" in df else [],
            "steps": self._runs(df), "aged": list(closure.crystals(df, settings["ap_by"])), "systems": list(closure.SYSTEMS),
            "cooling": [k for k in closure._where(df)] if COOLING in possible else [],
            "pt_sample": sample_column(df), "pt_samples": [str(c) for c in sample_columns(df)],
            "metals": metals_of(df, settings["background"]), "references": references_of(df),
            "limited": limited_metals(df),
            "levels": any(c in df.columns and df[c].notna().any() for c in LEVELS),
            "names_cols": name_columns(self.df),
            "samples": [n for n in names.unique() if n],
            # one per row of the opened table
            "names": list(names), "lines": self.lines, "across": self.dataset.across,
            "group_of": list(group.astype(str).where(group.notna(), "")),
            "max_names": MAX_NAMES,
            "cleaning": report,
            "errors": {"columns": len(given), "unsaid": sum(how.level is None for _, how in given.values())},
            "average": {"samples": len(df), "several": len(members), "most": max(map(len, members.values()), default=1)}
            if settings["average"] else None,
            "members": members,                  # {row of a mean: the rows it is made of}
            "materials": [{"key": key, "name": MATERIALS[key].name, "count": int(count),
                           "sources": [list(s) for s in MATERIALS[key].sources.items()]}
                          for key, count in self._materials(settings).value_counts().items()],
            "recalibration": self._recalibration(settings),
            "drift": self._followed(settings),
            "initial": self._initial(df, settings),
            "errors_given": {name: bool(usable_points(self._points(name, df, settings))["given"].all())
                             for name in possible if name.startswith("Isochrone")}
            | {name: bool(upb_points(concordia_data(self._upb(df, settings)))["given"].all()) for name in possible if name in CONCORDIAS},
            "upb_unsaid": any(how.level is None and ratio in UPB_RATIOS for ratio, how in given.values()),
            "spec": self._spectrum_info(df, settings) if {SPECTRUM, WEIGHTED} & set(possible) else None,
        }

    def sample(self, row: int, settings=None) -> list[list[str]]:
        """What the file says of one sample: [header, value as written, unit]; the means of one analyzed several times."""
        df, _, _, errors, members = self._prepared(self.usable(settings))
        place = next((i for i, who in enumerate(members) if who[0] == row and len(who) > 1), None)
        if place is not None:
            def mean(name, value):
                error = errors[name].iloc[place] if name in errors else np.nan
                return f"{value:.5g}" + (f" ± {error:.3g}" if error > 0 else "")

            def unit(name):
                return u if name in ALIASES and (u := _canonical_unit(name)) and u != "ratio" else ""

            return [[str(name), value, ""] if isinstance(value, str) else [str(name), mean(name, value), unit(name)]
                    for name, value in df.iloc[place].items() if pd.notna(value) and name not in COMPANIONS and name != self._names_column(self.usable(settings))]
        cells = self.dataset.df.iloc[self.rows[row]]
        units = {c.raw_name: c.unit for c in self.dataset.columns}

        return [[str(name), _written(value), "" if units.get(name) == "ratio" else units.get(name) or ""]
                for name, value in cells.items() if pd.notna(value) and _written(value)]

    def formula(self, text: str, settings=None) -> dict:
        """What a typed axis gives: how many samples have it and its name, or why it cannot be read."""
        df = self.table(self.usable(settings))[0]
        try:
            found = read(text, df)
        except FormulaError as e:
            return {"count": 0, "label": "", "why": _in_french(e)}
        count = int(found.values.notna().sum())
        return {"count": count, "label": plain_label(found.label), "why": None if count else "Aucune analyse n’a cette valeur"}

    @staticmethod
    def _mantle(s) -> dict:
        return {"method": s["mantle_method"], "forsterite": s["mantle_fo"], "exchange": s["mantle_kd"], "ferric": s["mantle_ferric"], "water": s["mantle_water"], "least": s["mantle_mgo"]}

    @staticmethod
    def _liquid(s) -> dict:
        return {"water": s["pt_water"], "barometer": s["pt_barometer"], "sample": s["pt_liquids"], "strict": s["pt_strict"], "ferric": s["pt_ferric"]}

    def _calculated(self, settings):
        """(settings, table, row in the opened table of each of its rows, what is calculated from it)"""
        s = self.usable(settings)
        df, _, rows, *_ = self._prepared(s)
        return s, df, rows, calculated(df, s["cia_carbonates"], s["norm_plutonic"], self.initial, s["pt_pressure"], s["pt_sample"], s["zr_method"], {**self._liquid(s), "celsius": s["pt_t"]}, self._mantle(s))

    def calculated(self, settings) -> list[list[str]]:
        """Header, then one line per analysis kept: where it is, its name, its group, what is calculated from it."""
        s, df, rows, found = self._calculated(settings)
        # the mineral recognized is among what is calculated
        names, group = self._names(s), s["group"] if s["group"] not in (self._names_column(s), RECOGNIZED, STEMS) else None

        def written(value):
            return value if isinstance(value, str) else _with_comma(value, 4)

        return [["Colonne" if self.dataset.across else "Ligne", "Nom", *([group] if group else []), *found.columns],
                *([str(self.lines[row] or ""), str(names[row]), *([written(df[group].iloc[i]) if pd.notna(df[group].iloc[i]) else ""] if group else []),
                   *map(written, found.iloc[i])] for i, row in enumerate(rows))]

    def calculated_file(self, settings) -> str:
        """The same, for a spreadsheet."""
        lines = self.calculated(settings)
        s = self.usable(settings)
        return _spreadsheet(lines, {1: False} | ({2: True} if s["group"] and lines[0][2:3] == [s["group"]] else {}))

    def summary(self, settings) -> list[list[str]]:
        """Header, then one line per group and per value, measured or calculated."""
        s, df, _, more = self._calculated(settings)
        units = {"wt%": "%", None: "", "ratio": ""}

        def unit(name):
            if name in more.columns:
                return "°C" if name.endswith("(°C)") else ""
            return units.get(found := _canonical_unit(name) if name in ALIASES else None, found)

        return [["Groupe", "Valeur", "Unité", "Analyses", "Moyenne", "Écart-type", "Médiane", "Minimum", "Maximum"],
                *([group or "Toutes les analyses", column.removesuffix(" (°C)"), unit(column), str(n),
                   *(_with_comma(x, 3 if x is sd else 7 if column in ALIASES and _canonical_unit(column) == "ratio" else 4) for x in (mean, sd, *others))]
                  for group, column, n, mean, sd, *others in summary(df, s["group"], more).itertuples(index=False))]

    def summary_file(self, settings) -> str:
        return _spreadsheet(self.summary(settings), {0: False} if self.usable(settings)["group"] else None)

    def sample_calculated(self, row: int, settings=None) -> list[list[str]]:
        """[name, value, unit] of what is calculated from one sample."""
        _, _, rows, found = self._calculated(settings)
        if row not in list(rows):
            return []
        values = found.iloc[list(rows).index(row)].dropna()
        return [[name.removesuffix(" (°C)"), value if isinstance(value, str) else f"{value:.4g}", "°C" if name.endswith("(°C)") else ""]
                for name, value in values.items()]

    def _names_column(self, s) -> str | None:
        return s["names_col"] or next(iter(name_columns(self.df)), None)

    def _materials(self, s) -> pd.Series:
        """The reference material each row of the opened table is an analysis of, or None."""
        return materials_of(self.df, self._names_column(s))

    def accuracy(self, settings) -> list[list[str]]:
        """Header, then one line per reference material and element, as the file to download has them."""
        s = self._seen_by(COMPARISON, self.usable(settings))
        found = accuracy_table(self.table(s)[0], self._names_column(s))

        def written(value, form=".4g"):
            return "" if pd.isna(value) else np.format_float_positional(
                float(f"{value:{form}}") + 0.0, trim="-").replace(".", ",")

        numbers = [[MATERIALS[key].name, element, str(n), written(mean), written(rsd, ".1f"),
                    written(expected), written(difference, ".1f")]
                   for key, element, n, mean, rsd, expected, difference in found.itertuples(index=False)]
        return [["Matériau", "Élément", "Analyses", "Moyenne", "Dispersion (%, 1σ)", "Valeur recommandée",
                 "Écart (%)"], *numbers]

    @staticmethod
    def _seen_by(name, s, df=pd.DataFrame()) -> dict:
        """The settings for this diagram: the comparison keeps the reference materials."""
        if name == SIGNAL:                       # a panel per file
            return {**s, "group": FILE if FILE in df.columns else None, "average": None, "errors": None}
        if name == DURATION:                     # a panel per crystal, and each analysis at its place
            return {**s, "average": None, "group": None, "color_value": None}
        if name in (ARGON_SPECTRUM, ARGON_ISOCHRON, ACROSS):         # a panel per run or per crystal
            return {**s, "average": None, "group": None, "color_value": None}
        if name == DRIFT:                        # its colors are the materials
            return {**s, "hide_materials": False, "average": None, "errors": None, "group": None, "color_value": None}
        return {**s, "hide_materials": False, "average": None, "errors": None} if name == COMPARISON else s

    def usable(self, settings) -> dict:
        s = clean_settings(settings, self.settings, self.df)
        if missing_for_age(self.df, 0, self.initial):
            s["age"] = None
        if missing_for_age(self.df, "Age", self.initial):
            s["age_column"] = False
        if s["recalibrate"]:                      # a page that comes back over another table
            there = int((self._materials(s) == s["recalibrate"]).sum())
            if not there:
                s["recalibrate"] = None
            if there < 3:
                s["recalibrate_drift"] = False
        if s["profile_unit"] not in self._profile_units:
            s["profile_unit"] = "file"
        return s

    # ── Initial isotope ratios ──

    def _age(self, s):
        """What sr_nd takes: the column of the ages, an age in Ma, or None for the ratios as given."""
        return "Age" if s["age_column"] else s["age"]

    def _initial(self, df, s) -> dict:
        """Why each way to give the age is closed, the ratios already initial, and what was corrected."""
        def why(age):
            gone = missing_for_age(self.df, age, self.initial)
            return "Il manque " + ", ".join(gone) if gone else None

        report = None
        if (age := self._age(s)) is not None:
            drawn = df[SR].notna() & df[[c for c in (ND, "eNd") if c in df]].notna().any(axis=1)
            found = initial_ratios(df, age, self.initial)
            done = found[[SR, "eNd"]].notna().all(axis=1)
            report = {"done": int(done.sum()), "total": int(drawn.sum()),
                      "low": int((found[SR][done] < BABI).sum())}
        return {"value": why(0), "column": why("Age"), "given": sorted(self.initial), "report": report}

    # ── Isochrons ──

    def _points(self, name, df, s):
        return isochron_data(df, _system(name), self.initial, *self._assumed(name, s))

    @staticmethod
    def _assumed(name, s):
        """The errors of both ratios, in %, where the table gives none."""
        return (s["iso_re"], s["iso_os"]) if "Re-Os" in name else (s["iso_x"], s["iso_y"])

    def _why_no_hafnium(self, df):
        if not has_hafnium(df):
            return "Il manque 176Hf/177Hf et 176Lu/177Hf, ou εHf(t)"
        try:
            found = hafnium(df, self.initial)
        except ValueError as e:
            return "Il manque l'âge de chaque grain" if "age" in str(e) else "Il manque 176Lu/177Hf, ou une colonne « εHf(t) » : l'εHf d'aujourd'hui ne suffit pas"
        return None if found["value"].notna().any() else "Aucun grain n'a à la fois son âge et ses rapports d'hafnium"

    def _why_no_isochron(self, name, df, s):
        parent, daughter, _, elements, _ = SYSTEMS[_system(name)]
        try:
            points = self._points(name, df, s)
        except ValueError as e:
            if "zircon" in str(e):
                return "Trop peu de Lu pour une isochrone : un zircon se date par U-Pb"
            if "molybd" in name:
                return "Il faut ¹⁸⁷Re (ou Re) et ¹⁸⁷Os, avec leurs unités"
            if parent not in df and not (elements and set(elements) <= set(df)):
                return f"Il manque {parent}" + (f", ou {' et '.join(elements)}" if elements else "")
            return (f"Il faut le {daughter} mesuré, pas l'initial" if daughter in df
                    else f"Il manque {daughter}")
        if s["group"]:
            points = points[df[s["group"]].notna()]
        by = s["group"] if s["iso_by_group"] else None
        sets = [p for _, p in points.groupby(df[by])] if by else [points]
        if any(usable_points(p) is not None for p in sets):
            return None
        return f"Il faut au moins 3 analyses aux {parent} différents" + (" dans un groupe" if by else "")

    # ── U-Pb ──

    def _upb(self, df, s):
        """The table with its U-Pb errors at 2σ. canonical_df() took those of a header that does not say for 1σ."""
        if s["errors_read"] == 1:
            return df
        unsaid = [name + ERROR for name, how in self.dataset.uncertainties.values()
                  if name in (*UPB_RATIOS, *DATED) and how.level is None and name + ERROR in df]
        return df.assign(**{name: df[name] / 2 for name in unsaid})

    def _why_no_concordia(self, df, s):
        try:
            points = concordia_data(self._upb(df, s), s["upb_68"], s["upb_76"])
        except ValueError:
            return f"Il faut deux rapports U-Pb : {PB6U8} (ou {U8PB6}) avec {PB7U5} ou {PB7PB6}"
        if s["group"]:
            points = points[df[s["group"]].notna()]
        return None if len(upb_points(points)) else "Aucune analyse n'a deux rapports U-Pb"

    # ── Age spectra ──

    def _why_no_spectrum(self, df, s):
        if df.attrs.get("other_dates"):
            return "Réservé aux âges U-Pb"
        if not has_ages(df) or {"Age"} == {*DATED, *UPB_RATIOS} & set(df) and "SiO2" in df:     # the age of a rock
            return f"Il manque les âges U-Pb des grains, ou {PB6U8} ou {PB7PB6}"
        grains = grain_ages(df, s["spec_cutoff"], s["spec_discordance"])
        if s["group"]:
            grains = grains[df[s["group"]].notna()]
        if grains["age"].isna().all():
            return "Aucun grain n'a d'âge"
        if not grains["kept"].any():
            return f"Tous les grains sont discordants de plus de {s['spec_discordance']:g} %"
        if s["spec_curve"] == "pdp" and grains.loc[grains["kept"], "error"].isna().all():
            return "La densité de probabilité a besoin de l'erreur de chaque âge"
        return None

    def _why_no_mean(self, df, s):
        if not has_ages(df):
            return "Il manque des âges avec leurs erreurs"
        grains = grain_ages(df, s["spec_cutoff"], s["spec_discordance"])
        if grains["age"].isna().all():
            return "Aucune analyse n'a d'âge"
        if grains["error"].isna().all():
            return "Il manque l'erreur de chaque âge"
        grains = grains[grains["kept"] & grains["error"].notna()]
        if s["group"]:
            most = df.loc[grains.index, s["group"]].value_counts()
            return None if len(most) and most.iloc[0] >= 2 else "Aucun groupe n'a deux âges avec leurs erreurs"
        return None if len(grains) >= 2 else "Il faut au moins deux âges avec leurs erreurs"

    def _many_grains(self, df, s) -> bool:
        if df.attrs.get("other_dates"):
            return False
        if not set(UPB_RATIOS + DATED[:-1]) & set(df):
            return False
        return bool((df.groupby(s["group"]).size() if s["group"] else pd.Series([len(df)])).median() >= MANY)

    def _spectrum_info(self, df, s) -> dict:
        """What the settings of the spectra say of this table."""
        grains = grain_ages(df, s["spec_cutoff"], s["spec_discordance"])
        return {"dated": int(grains["age"].notna().sum()), "kept": int(grains["kept"].sum()), "errors": bool(grains["error"].notna().any()),
                "several": bool(grains["discordance"].notna().any()),
                "unsaid": any(how.level is None and name in (*UPB_RATIOS, *DATED) for name, how in self.dataset.uncertainties.values())}

    # ── Table after the quality filter ──

    def table(self, settings) -> tuple[pd.DataFrame, dict | None, list[int]]:
        """The table to draw, what the filter did, and the row of the opened table of each analysis (the first, for a mean)."""
        return self._prepared(settings)[:3]

    def _prepared(self, s) -> tuple:
        """table(), then the errors at 1σ of its rows, and the rows of the opened table that each one is made of."""
        df, report, rows = self._filtered(s)
        if not s["average"]:
            errors = self._errors_of(s) if s["errors"] else pd.DataFrame(index=self.df.index)
            return df, report, rows, errors.iloc[rows].reset_index(drop=True), [[r] for r in rows]
        return self._averaged(json.dumps({k: s[k] for k in FILTER}, sort_keys=True))

    def _average(self, given: str) -> tuple:
        s = json.loads(given)
        df, report, rows = self._filtered(s)
        by = [self._names(s).iloc[rows].reset_index(drop=True)]
        by += [df[c].astype(str) for c in (*LEVELS, s["group"]) if c in df.columns]
        keys = [key if key[0] else None for key in zip(*by)]           # one sample: same name, same level, same group
        df, errors, members = average(df, keys, self._errors_of(s).iloc[rows])
        for name in COMPANIONS & set(df.columns):                      # the isochrons take the scatter as the error at 2σ
            if name.endswith(ERROR) and (ratio := name.removesuffix(ERROR)) in errors:
                df[name] = (2 * errors[ratio]).where([len(who) > 1 for who in members], df[name])
        members = [[rows[i] for i in who] for who in members]
        return df, report, [who[0] for who in members], errors, members

    # ── The table put back on a reference material ──

    def _correction(self, key, drift, names) -> tuple:
        done = correction(self.df, key, names, drift)
        return self.df.assign(**{c: self.df[c].astype(float) * done.factors[c] for c in done.factors}), done

    def _corrected(self, s) -> tuple:
        """The opened table, or what a material makes of it, and how."""
        if not s["recalibrate"]:
            return self.df, None
        return self._corrections(s["recalibrate"], s["recalibrate_drift"], self._names_column(s))

    def _errors_of(self, s) -> pd.DataFrame:
        """The errors at 1σ of the opened table: in the unit of the values, they follow their correction."""
        errors, (_, done) = self._sigmas(s["errors_read"]), self._corrected(s)
        return errors if done is None else errors.assign(**{c: errors[c] * done.factors[c] for c in done.factors if c in errors})

    def _recalibration(self, s) -> dict | None:
        _, done = self._corrected(s)
        if done is None:
            return None

        def written(column):
            first, last = (np.format_float_positional(float(f"{done.factors[column].iloc[i]:.3g}"), trim="-").replace(".", ",") for i in (0, -1))
            return f"× {first}" + (f" à {last}" if last != first else "")

        known, factors = MATERIALS[s["recalibrate"]].values, [c for c in done.factors if c not in SHARES or SHARES[c][0] not in done.factors]
        return {"name": MATERIALS[s["recalibrate"]].name, "analyses": done.analyses, "factors": [[c, written(c)] for c in factors],
                "scattered": list(done.left),
                "unknown": [c for c in _chemistry_cols(self.df) if _canonical_unit(c) in ("ppm", "wt%") and c not in known and c not in done.factors and self.df[c].notna().any()]}

    def _followed(self, s) -> list[str]:
        """The elements whose drift can be drawn."""
        there = set().union(*(set(seen.columns[seen.notna().sum() >= 3]) for seen in followed(self.df, self._names_column(s)).values()))
        return [c for c in self.df if c in there]

    def _filtered(self, s) -> tuple[pd.DataFrame, dict | None, list[int]]:
        removed = tuple(self._removed(s))
        if not (s["impossible"] or s["totals"] or s["outliers"] or removed):
            return self._corrected(s)[0], None, list(self.df.index)
        return self._cleaned((s["recalibrate"], s["recalibrate_drift"], s["names_col"]), removed, s["impossible"], s["totals"], s["total_min"], s["total_max"],
                             s["outliers"], s["threshold"],
                             s["group"] if s["per_group"] else None, s["drop"])

    def _removed(self, s) -> list[int]:
        """The rows out of the figures: the analyses taken out one by one, the reference materials."""
        removed = {int(r) for r, own in s["points"].items() if own.get("removed")}
        if s["hide_materials"]:
            found = self._materials(s)
            removed |= set(found.index[found.notna()])
        return sorted(removed)

    def _clean(self, correction, removed, impossible, totals, low, high, outliers, threshold, by, drop):
        rows = [i for i in self.df.index if i not in set(removed)]
        df = self._corrected(dict(zip(("recalibrate", "recalibrate_drift", "names_col"), correction)))[0].iloc[rows].reset_index(drop=True)
        if not (impossible or totals or outliers):
            return df, None, rows
        df, report = geochem.quality.clean(
            df, remove_impossible=impossible, check_totals=totals, total_range=(low, high),
            outlier_method=outliers, outlier_threshold=threshold, outlier_by=by,
            action="drop" if drop else "nan")
        names = self._names(self.settings)
        reasons = {"impossible value": "valeur impossible", "MAD outlier": "très écartée (MAD)",
                   "IQR outlier": "très écartée (IQR)"}
        flags = [[names[rows[f["row"]]], self._where(rows[f["row"]]) if self.origins else self.lines[rows[f["row"]]], "Total" if f["column"] == "Σmajors" else str(f["column"]), str(f["value"]),
                  reasons.get(f["reason"], f"total des oxydes hors de {low} à {high} %")]
                 for f in report.flags]
        return df, {"rows": int(report.n_rows_dropped), "cells": int(report.n_cells_nulled),
                    "flags": flags}, [rows[i] for i in report.kept]

    # ── What the data allow ──

    def why_not(self, name, settings) -> str | None:
        """Why this diagram cannot be drawn, in French, or None. Must agree with draw()."""
        settings = self._seen_by(name, settings, self.df)
        df = self.table(settings)[0]
        if df.empty:
            return "Toutes les analyses sont retirées"
        if name == DRIFT:
            names = self._names_column(settings)
            if materials_of(df, names).isna().all():
                return "Aucun matériau de référence reconnu dans les noms (NIST 612, BHVO-2, Durango…)"
            return None if followed(df, names) else "Il faut trois analyses du même matériau de référence"
        if name == COMPARISON:
            names = self._names_column(settings)
            if materials_of(df, names).isna().all():
                return "Aucun matériau de référence reconnu dans les noms (NIST 612, BHVO-2G, Durango…)"
            return None if comparable_materials(df, names) else "Il faut au moins 3 éléments à valeur recommandée"

        def missing(*cols):
            cols = [c for c in cols if c not in df.columns]
            return "Il manque " + ", ".join(cols) if cols else None

        if name in (AXES, TRIANGLE):
            return self._why_no_axes(name, df, settings)
        if name in (PROFILE, LOG):
            return self._why_no_profile(df, settings)
        if name in INDICES:
            return self._why_no_index(name, df, settings)
        if name == SEDIMENTS:
            if not_a_soil(df):
                return "Réservé aux sols et aux sédiments"
            return None if set(limited_metals(df)) & set(settings["metals"] or SEDIMENT) else \
                f"Il faut au moins un de ces métaux : {', '.join(SEDIMENT)}"
        if name == DRINKING:
            if not is_water(df):
                return "Réservé aux analyses d'eau : en mg/L ou µg/L, ou avec HCO3"
            return "Il faut au moins un paramètre qui a une limite (NO3, F, As, Pb…)" if over_limit(df, settings["guideline"]).columns.empty else None
        family = DIAGRAMS[name][1]
        if name == "Harker (oxydes vs SiO₂)":
            others = any(c in df.columns for c in HARKER_Y_COLS) or total_feo(df) is not None
            return missing("SiO2") or (None if others else "Il manque un oxyde en plus de SiO2")
        if name == "AFM":
            gone = [c for c in ("Na2O", "K2O", "MgO") if c not in df.columns]
            gone += ["fer total"] if total_feo(df) is None else []
            return "Il manque " + ", ".join(gone) if gone else "Réservé aux roches totales" if is_mineral(df) else None
        if name.startswith("Terres rares"):
            norm = STANDARDS[settings["norm_ree"]].values if name == REE_OTHER else REE_ORDER
            enough = sum(c in df.columns and c in norm for c in REE_ORDER) >= 3
            return None if enough else "Il faut au moins 3 terres rares"
        if name.startswith("Spider"):
            norm = NMORB_SUN1989 if "MORB" in name else PRIMITIVE_MANTLE_SUN1989
            if name == SPIDER_OTHER:
                norm = STANDARDS[settings["norm_spider"]].values
            found = sum(c in df.columns and c in norm for c in SPIDER_ORDER_PM)
            return None if found >= 3 else "Il faut au moins 3 éléments traces" + (
                " présents dans la normalisation" if name == SPIDER_OTHER else "")
        if name == "Sr-Nd":
            gone = [] if "87Sr/86Sr" in df.columns else ["87Sr/86Sr"]
            gone += [] if {"143Nd/144Nd", "eNd"} & set(df.columns) else ["143Nd/144Nd ou εNd"]
            if gone:
                return "Il manque " + ", ".join(gone)
            if self._age(settings) is not None and not self._initial(df, settings)["report"]["done"]:
                return "Aucune analyse n'a l'âge et les teneurs qu'il faut aux rapports initiaux"
            return None
        if name == MAP:
            try:
                coordinates(df)
            except ValueError as e:
                return "Il manque la latitude et la longitude" if "required" in str(e) and "two" not in str(e) else "Il faut au moins deux endroits différents"
            return None
        if name == SIGNAL:
            return None if channels(df) else "Il faut le signal brut du laser : un temps, et des isotopes en coups par seconde"
        if name in GRAINS:
            try:
                spread = distribution(df)
            except ValueError as e:
                return "Il faut une colonne par taille de grains (63 µm, 4 phi…), 5 au moins" if "required" in str(e) else \
                    "Les tailles de grains ne font 100 % dans aucune analyse"
            return "Il manque les grains les plus fins ou les plus gros" if name == GRAINS[2] \
                and np.isnan(spread.percentiles(5, 95)).any(axis=1).all() else None
        if name.startswith("Texture"):
            try:
                grain_shares(df)
            except ValueError as e:
                if DIAGRAMS[name][1] == "Environnement : sols et sédiments" and not_a_soil(df):
                    return "Réservé aux sols et aux sédiments"
                return "Il faut les colonnes sable, silt et argile" if "required" in str(e) else "Sable, silt et argile ne font 100 % dans aucune analyse"
            return None
        if name.startswith("Isochrone"):
            return self._why_no_isochron(name, df, settings)
        if name in CONCORDIAS:
            return self._why_no_concordia(df, settings)
        if name == HAFNIUM:
            return self._why_no_hafnium(df)
        if name in (ARGON_SPECTRUM, ARGON_ISOCHRON):
            return self._why_no_argon(name, df, settings)
        if name in (AL_MG, OXYGEN, OXYGEN_MG, HYDROGEN):
            return self._why_no_meteorite(name, df, settings)
        if name == COOLING:
            return self._why_no_cooling(df, settings)
        if name == ACROSS:
            return no_ages_across(self._upb(df, settings), settings["ap_by"]) and f"Il faut la distance de chaque analyse le long du cristal (µm), et au moins {closure.LEAST} âges avec leurs erreurs par cristal"
        if name in STABLE:
            places, needed = STABLE[name]
            if gone := [said for said, ways in needed.items() if not any(stable(df, way) for way in ways)]:
                return "Il manque " + " et ".join(gone)
            try:
                places(df)
            except ValueError as e:
                return "Réservé aux carbonates : ici le carbone est organique" if "required" in str(e) else "Aucune analyse n'a toutes ces valeurs"
            return None
        if name in ORGANIC:
            shales = organic(df)
            if gone := [n for n in ORGANIC[name] if n not in shales]:
                return "Il manque " + ", ".join(ORGANIC_NAMES[n] for n in gone)
            try:
                measured_together(df, *ORGANIC[name], *["d13C"] * ("C/N" in ORGANIC[name] and "d13C" in shales))
            except ValueError:
                return "Aucune analyse n'a toutes ces valeurs"
            return None
        if name in CRYSTALS:
            return self._why_no_crystal(name, df, settings)
        if name == MELTING:
            return self._why_no_mantle(df, settings)
        if name == DURATION:
            return self._why_no_duration(df, settings)
        if name in (ZR_SATURATION, P_SATURATION, AMPHIBOLE_PT, CPX_T, GARNET_BIOTITE):
            return self._why_no_temperature(name, df, settings)
        if name == SPECTRUM:
            return self._why_no_spectrum(df, settings)
        if name == WEIGHTED:
            return self._why_no_mean(df, settings)
        if name in (FERTILITY, REDOX):
            if gone := missing(*NEEDS[name]):
                return gone
            if not _is_zircon(df):
                return "Réservé aux zircons"
            if name == REDOX and not (delta_fmq(df).notna()
                                            & ti_in_zircon(df["Ti"], 1.0, 0.7).notna()).any():
                return "Il faut des grains avec Ce, U et Ti au-dessus de zéro"
            return None
        if name in ROCK_PLACES:
            return self._why_no_rock(*ROCK_PLACES[name], df)
        if name in MINERALS:
            return self._why_no_mineral(*MINERALS[name], df)
        if name in GRANITES:
            return missing(*GRANITES[name]) or self._why_no_granite(GRANITES[name], df)
        if name in APATITES or name == HALOGENS:
            return self._why_no_apatite(name, with_metals(df))
        if name in WHOLE_ROCK:
            mineral = is_mineral(df) if name not in ("Sr/Y vs Y", "(La/Yb)N vs Y") else _is_zircon(df)
            return missing(*NEEDS[name]) or ("Réservé aux roches totales" if mineral else None)
        if family == "Environnement : eaux":
            gone = [c for c in NEEDS[name] if c not in df.columns or df[c].isna().all()]
            if gone:
                return "Il manque " + ", ".join(gone) + ", dissous dans l'eau"
            if name == "Gibbs":
                return None
            return None if charge_balance(df).notna().any() else "Il faut une eau où tous les ions majeurs sont mesurés"
        if family == "Statistiques":
            return self._why_no_statistics(name, df, settings)
        return missing(*NEEDS[name]) or ("Réservé aux roches totales" if family == "Classification des roches" and is_mineral(df) else None)

    @staticmethod
    def _crystals_and_liquids(name, df, settings) -> tuple:
        """Which rows are the crystals of this figure and which ones are what they are set against."""
        crystals, beside, _ = CRYSTALS[name]
        if name == RHODES:
            tests = {"Olivine": equilibrium.olivines, "Clinopyroxene": equilibrium.clinopyroxenes}
            crystals = tests[settings["pt_mineral"] or next((m for m, test in tests.items() if test(df).any()), "Olivine")]
        return crystals(df), beside(df)

    def _pairs(self, df, settings) -> dict:
        """{figure: how many crystals and liquids, and the columns that may say which go together}."""
        found = {}
        for name in CRYSTALS:
            crystals, beside = self._crystals_and_liquids(name, df, settings)
            if crystals.any() and beside.any():
                found[name] = {"crystals": int(crystals.sum()), "liquids": int(beside.sum()), "columns": [str(c) for c in equilibrium.shared_columns(df, crystals, beside)]}
        return found

    def _why_no_mantle(self, df, settings):
        if gone := [c for c in mantle.NEEDED if c not in df]:
            return "Il manque " + ", ".join(gone)
        try:
            found = mantle.conditions(df, **self._mantle(settings))
        except ValueError:
            return "Il manque le fer (FeO, Fe2O3 ou FeOT)"
        return None if found["T"].notna().any() else f"Il faut des basaltes avec au moins {_with_comma(settings['mantle_mgo'])} % de MgO, moins magnésiens que la fusion du manteau"

    @staticmethod
    def _diffusion(s) -> dict:
        """What olivine_diffusion() and its fits() take."""
        return {"celsius": s["diff_t"], "delta_fmq": s["diff_fmq"], "mpa": s["diff_p"], "angle": s["diff_angle"], "shape": s["diff_shape"],
                "sigma_celsius": s["diff_sigma_t"], "sigma_fmq": s["diff_sigma_fmq"],
                "crystals": {name: {"celsius": celsius, "angle": angle, "edge": edge, "shape": "step" if edge else None} for name, celsius, angle, edge in s["diff_crystals"]}}

    @staticmethod
    def _runs(df) -> list[str]:
        try:
            return [str(run) for run in argon.steps(df)["run"].dropna().unique()]
        except ValueError:
            return []

    @staticmethod
    def _chosen(asked, there) -> list | None:
        """Those asked for that this table has, None for all."""
        return [name for name in asked if name in there] or None

    @staticmethod
    def _why_no_argon(name, df, settings):
        why = no_argon(df, None, name == ARGON_ISOCHRON)
        if why is None:
            return None
        if "36Ar/40Ar" in why:
            return "Il manque ³⁶Ar/⁴⁰Ar, ³⁹Ar/⁴⁰Ar et leurs erreurs"
        if "at least" in why:
            return f"Il faut au moins {argon.FEWEST} paliers par échantillon"
        if "names the steps" in why:
            return "Il faut une colonne qui nomme les paliers"
        said = {"ages": "l’âge", "their errors": "son erreur", "39Ar": "la quantité de ³⁹Ar"}
        return "Il manque, pour chaque palier, " + ", ".join(french for english, french in said.items() if english in why)

    @staticmethod
    def _why_no_meteorite(name, df, settings):
        missing = {"27Al/24Mg": "²⁷Al/²⁴Mg", "δ26Mg*": "δ²⁶Mg* (ou δ²⁵Mg et δ²⁶Mg)", "δ17O": "δ¹⁷O", "δ18O": "δ¹⁸O", "Mg#": "Mg# (ou MgO et FeO)", "δD": "δD", "H2O": "la teneur en eau (H₂O)"}
        try:
            data = {AL_MG: lambda: meteorites.al_mg(df, settings["al_x"], settings["al_y"]), OXYGEN: lambda: meteorites.oxygen(df), OXYGEN_MG: lambda: meteorites.excess_places(df),
                    HYDROGEN: lambda: meteorites.hydrogen_places(df)}[name]()
        except ValueError as e:
            gone = [french for english, french in missing.items() if "required" in str(e) and re.search(rf"{re.escape(english)}(?![*\w])", str(e))]
            return "Il manque " + " et ".join(gone) if gone else "Aucune analyse n'a toutes ces valeurs"
        if name != AL_MG:
            return None
        if settings["group"]:
            data = data[df[settings["group"]].notna()]
        sets = [own for _, own in data.groupby(df[settings["group"]])] if settings["group"] and settings["iso_by_group"] else [data]
        return None if any(meteorites.datable(own) is not None for own in sets) else "Il faut au moins 3 analyses avec des ²⁷Al/²⁴Mg différents"

    def _why_no_cooling(self, df, settings):
        try:
            found = closure.cooling(df, settings["cool_by"], settings["cool_radius"], settings["cool_method"], settings["cool_rate"])
        except ValueError as e:
            return "Il manque des âges" if str(e) == "Ages required" else "Il faut une colonne avec le minéral daté, ou avec sa température de fermeture (Tc)"
        return None if closure.falls(found) else "Il faut, pour une même roche, au moins deux minéraux de températures de fermeture différentes"

    def _why_no_duration(self, df, settings):
        if "Distance" not in df:
            return "Il faut la distance de chaque analyse le long du cristal (µm), ou les coordonnées X et Y de la microsonde"
        if not diffusion.forsterite(df).notna().any():
            return "Il faut des analyses d’olivine (oxydes en %, ou Fo)"
        if not diffusion.profiles(df, settings["diff_by"]):
            return f"Il faut au moins {diffusion.LEAST} analyses par cristal"
        why = no_duration(df, settings["diff_by"], **self._diffusion(settings))
        return why and ("Le magma est trop réduit pour cette équation : augmente ΔFMQ ou la température" if "fugacity" in why else "Aucun cristal n’est assez zoné pour donner une durée")

    def _why_no_crystal(self, name, df, settings):
        crystals, beside = self._crystals_and_liquids(name, df, settings)
        if not crystals.any() or not beside.any():
            if name == TWO_PYROXENES:
                return "Il faut des analyses de clinopyroxène et d’orthopyroxène (oxydes en %)"
            of = CRYSTALS[name][2]
            return f"Il faut des analyses {'d’' if of[0] == 'o' else 'de '}{of}, et celles d’un verre ou d’une roche (oxydes en %)"
        column = equilibrium.pairing(df, crystals, beside, settings["pt_liquids"])
        if name == RHODES:
            column = column or equilibrium.pairing(df, crystals, beside)
            return None if column or beside.sum() == 1 else "Il faut une colonne qui dit quel cristal et quel liquide vont ensemble"
        liquid = {**self._liquid(settings), "sample": column}
        values = {CPX_LIQUID: lambda: equilibrium.clinopyroxene_liquid(df, **liquid), TWO_PYROXENES: lambda: equilibrium.two_pyroxenes(df, column),
                  OLIVINE_LIQUID: lambda: equilibrium.olivine_liquid(df, settings["pt_pressure"], settings["pt_water"], column, settings["pt_ferric"]),
                  PLAGIOCLASE_LIQUID: lambda: equilibrium.plagioclase_liquid(df, settings["pt_pressure"], settings["pt_water"], column),
                  WET: lambda: equilibrium.plagioclase_water(df, settings["pt_t"], settings["pt_pressure"], column)}[name]()
        return None if values["T"].notna().any() else "Aucun cristal n’est en équilibre avec un liquide de ce tableau, avec ces réglages"

    @staticmethod
    def _why_no_temperature(name, df, settings):
        if name in (ZR_SATURATION, P_SATURATION):
            if _is_zircon(df) or is_apatite(df) or is_mineral(df):
                return "Réservé aux roches totales"
            if gone := [c for c in (["Zr", "SiO2", "Al2O3", "CaO", "Na2O", "K2O"] if name == ZR_SATURATION else ["SiO2", "P2O5"]) if c not in df or df[c].isna().all()]:
                return "Il manque " + ", ".join(gone)
            found = zircon_temperature(df, settings["zr_method"]) if name == ZR_SATURATION else apatite_temperature(df)
            return None if found.notna().any() else "Aucune roche n'est dans le domaine des expériences"
        if name == GARNET_BIOTITE:
            seen = set(mineral_of(df)) if mostly_minerals(df) else set()
            if not {"Garnet", "Biotite"} <= seen:
                return "Il faut des analyses de grenat et de biotite (oxydes en %)"
            return None if sample_column(df, settings["pt_sample"]) else "Il faut une colonne qui dit quel grenat et quelle biotite vont ensemble"
        if name == AMPHIBOLE_PT:
            return None if amphibole_conditions(df)[0].notna().any() else "Réservé aux analyses d’amphiboles calciques (oxydes en %)"
        return None if clinopyroxene_temperature(df).notna().any() else "Réservé aux analyses de clinopyroxènes (oxydes en %)"

    @staticmethod
    def _why_no_mineral(mineral, places, whose, df):
        if places is sulfide_shares:
            try:
                places(df)
                return None
            except ValueError:
                return "Réservé aux analyses de sulfures de cuivre et de fer"
        if not mostly_minerals(df) or not (mineral_of(df) == mineral).any():
            return f"Réservé aux analyses {whose} (oxydes en %)"
        if places is olivine_places and not {"NiO", "Ni"} & set(df):
            return "Il manque NiO"
        try:
            found = places(df) if places else None
        except ValueError:
            found = [pd.Series(dtype=float)]
        if places and found[0].isna().all():
            return {"Pyroxene": "Pas de pyroxène Ca-Mg-Fe", "Olivine": "Aucune olivine avec du nickel", "Spinel": "Aucun spinelle avec Cr ou Al",
                    "Amphibole": "Aucune amphibole calcique"}.get(mineral, f"Aucune analyse {whose}")
        return None

    @staticmethod
    def _why_no_rock(places, needed, df):
        def there(name):
            return total_feo(df) is not None if name == IRON else name in df.columns or name == "Ti" and "TiO2" in df.columns

        if gone := [name for name in needed if not there(name)]:
            return "Il manque " + ", ".join(gone)
        if _is_zircon(df) or is_apatite(df) or places is not weathering_places and is_mineral(df):
            return "Réservé aux roches totales"
        if places in (ti_v_places, norm_basalt_places) and "SiO2" in df.columns and df["SiO2"].min() > MAX_SIO2:
            return "Réservé aux basaltes : SiO₂ trop haut"
        try:
            places(df)
        except ValueError:
            return f"Aucune analyse avec {', '.join(needed[:-1])} et {needed[-1]} au-dessus de zéro"
        return None

    @staticmethod
    def _why_no_granite(needed, df):
        if is_mineral(df):
            return "Réservé aux roches totales"
        if "SiO2" in df.columns and df["SiO2"].max() < MIN_SIO2:
            return "Réservé aux granites : SiO₂ trop bas"
        if not (df[needed] > 0).all(axis=1).any():
            return f"Aucune analyse avec {', '.join(needed[:-1])} et {needed[-1]} au-dessus de zéro"
        return None

    @staticmethod
    def _why_no_apatite(name, df):
        needed = ["F", "Cl"] if name == HALOGENS else elements_of(*APATITES[name])
        if gone := [c for c in needed if c not in df.columns]:
            return "Il manque " + ", ".join(gone)
        if not is_apatite(df):
            return "Réservé aux apatites (P2O5 vers 42 %, ou Zr bien plus bas que Y)"
        if name == HALOGENS:
            if halogen_sites(df)["OH"].isna().all():
                return "Il faut F et Cl dans la même analyse"
            return "F et Cl semblent en % mais sont lus en ppm : change leur unité dans les colonnes" if percent_as_ppm(df) else None
        pairs = {"Roche ou gisement (apatite)": [("DP1-1", "DP1-2")], "Type de gisement (apatite)": deposit_pairs(df)}.get(
            name, [("DP3-1", "DP3-2"), ("DP3-1", "DP3-3")])
        drawn = any((discriminant(df, x).notna() & discriminant(df, y).notna()).any() for x, y in pairs)
        return None if drawn else "Il faut une analyse où tous ces éléments sont au-dessus de zéro : " + ", ".join(needed)

    @property
    def _profile_units(self) -> list[str]:
        """What a concentration can be shown in: per liter only in a water."""
        return [u for u in PROFILE_UNITS if self.dataset.water or not u.endswith("/L")]

    def _units(self, s) -> dict[str, str]:
        """The unit of each column of a profile: its own, else the one of all the elements, else the one of the file."""
        given, possible = self.dataset.shown_units, self._profile_units
        every = {c: s["profile_unit"] for c in self.df if _canonical_unit(c) == "ppm"} if s["profile_unit"] in possible else {}
        return given | every | {c: u for c, u in s["column_units"].items() if u in possible}

    def _core(self, s) -> str | None:
        """The one core to draw, when the points are colored by core."""
        return s["core"] if s["group"] and s["core"] in set(self.df[s["group"]].dropna().astype(str)) else None

    def _level_range(self) -> list[float] | None:
        """From the first to the last depth, else height, of the table."""
        level = next((c for c in LEVELS if c in self.df.columns and self.df[c].notna().any()), None)
        return None if level is None else [float(self.df[level].min()), float(self.df[level].max())]

    @staticmethod
    def _poles(df, names, s) -> tuple[list, object]:
        """The compositions to choose from, [(family, {key: label})], and what gives (composition, name) of a key."""
        poles = {f"sample:{name}": name for name in names.unique() if name}
        poles = dict(list(poles.items())[:MAX_POLES])
        groups = {f"group:{g}": str(g) for g in sorted(df[s["group"]].dropna().astype(str).unique())} if s["group"] else {}
        standards = {f"standard:{key}": f"{STANDARDS[key].label}, {STANDARDS[key].reference}" for key in SPIDER_STANDARDS}

        def composition(key):
            kind, name = key.split(":", 1)
            if kind == "standard":
                return composition_of(STANDARDS[name].values), STANDARDS[name].name
            mine = names == name if kind == "sample" else df[s["group"]].astype(str) == name
            return df.select_dtypes("number")[mine.to_numpy()].mean(), name

        return [(family, found) for family, found in (("Moyenne d’un groupe", groups), ("Un échantillon", poles), ("Une composition publiée", standards)) if found], composition

    def _model(self, s) -> tuple[Model | None, dict | None]:
        """The model to draw on the two axes, and what the page asks for it: the poles to choose from, the elements that need a coefficient."""
        df, _, rows = self.table(s)
        axes = [own or other for own, other in zip((s["xy_x"], s["xy_y"]), default_axes(df) or (None, None))]
        if s["xy_model"] is None or None in axes:
            return None, None
        names = self._names(s).iloc[rows].reset_index(drop=True)
        families, composition = self._poles(df, names, s)
        poles = dict(families).get("Un échantillon", {})
        known = {key: label for _, found in families for key, label in found.items()}
        try:
            across = read(axes[0], df).values
            ends = [f"sample:{names[i]}" for i in (across.idxmin(), across.idxmax())] if across.notna().any() else []
            silica = df["SiO2"] if "SiO2" in df else across * np.nan
            if s["xy_model"] != "mix" and silica.notna().any():               # a magma starts with little silica, and crustal rocks have much
                primitive = df["MgO"] if "MgO" in df and df["MgO"].notna().any() else -silica
                ends = [f"sample:{names[i]}" for i in (primitive.idxmax(), silica.idxmax())]
        except FormulaError:
            ends = []
        ends = [e if e in poles else next(iter(known)) for e in ends or [None, None]]
        if s["xy_model"] == "melt" and (source := next((k for k in known if k.startswith("standard:PM_")), None)):
            ends[0] = source
        first, last = (own if own in known else other for own, other in zip((s["xy_from"], s["xy_to"]), ends))
        said = {"from": first, "to": last, "elements": [], "why": None,
                "poles": [[family, [[label, key] for key, label in found.items()]] for family, found in families]}
        try:
            (start, a), (end, b) = composition(first), composition(last)
            model = Model(s["xy_model"], start, end if s["xy_model"] in ("mix", "afc") else None, s["xy_d"], s["xy_until"], (a, b), s["xy_r"])
            if model.kind != "mix":
                said["elements"] = needed_elements(df, *axes, kind=model.kind)
                model.d = {e: d for e, d in s["xy_d"].items() if e in said["elements"]}
            model.places(*axes, df)
        except FormulaError as e:
            return None, {**said, "why": _in_french(e)}
        return model, said

    def _why_no_axes(self, name, df, s):
        """Never the fault of what is typed: the page says it beside the field."""
        if name == AXES:
            return None if default_axes(df) else "Il faut au moins 2 colonnes de nombres"
        return None if default_corners(df) else "Il faut au moins 3 colonnes dans la même unité"

    def _why_no_profile(self, df, s):
        level = next((c for c in LEVELS if c in df.columns and df[c].notna().any()), None)
        if level is None:
            return "Il manque la position des échantillons : une colonne Profondeur, Depth ou Côte"
        if core := self._core(s):
            df = df[df[s["group"]].astype(str) == core]
        df = df[df[level].notna()]
        if df[level].nunique() < 2:
            return "Il faut au moins 2 profondeurs différentes"
        return None if profile_columns(df) else "Il manque des éléments ou des minéraux mesurés"

    def _why_no_index(self, name, df, s):
        """Why no pollution index."""
        kw = self._arguments(name, s)
        if not_a_soil(df):
            return "Réservé aux sols et aux sédiments"
        if kw["background"] == DEEPEST and not any(c in df.columns and df[c].notna().any() for c in LEVELS):
            return "Il manque la profondeur, pour prendre le fond de la carotte comme référence"
        if INDICES[name] == "EF":
            if not references_of(df):
                return "Il manque Al, Fe, Ti ou Sc, pour corriger de la taille des grains"
            if kw["reference"] and kw["reference"] not in references_of(df):
                return f"Il manque {kw['reference']}"
        try:
            found = indices(df, INDICES[name], kw["background"], kw.get("reference") or next(iter(references_of(df)), None),
                            s["group"], kw["elements"])
        except ValueError as e:
            return ("L'unité de l'élément de référence (wt%, ppm) manque dans son en-tête" if "unit" in str(e)
                    else "Il faut au moins un métal mesuré (Pb, Zn, Cu, Cd…) qui a une valeur dans le fond choisi")
        return None if np.isfinite(found.to_numpy(float)).any() else "Il faut un métal et l'élément de référence dans la même analyse"

    def _why_no_statistics(self, name, df, settings):
        kw = self._arguments(name, settings)
        if name == "Densité de points (2D)":
            cols = [c for c in _numeric_cols(df) if df[c].notna().sum() > 2]
            if len(cols) < 2:
                return "Il faut au moins 2 colonnes de nombres"
            x, y = _auto_xy(df, kw["x"], kw["y"])
            x, y = kw["x"] or x, kw["y"] or y
            if x is None or y is None or (read(x, df).values.notna() & read(y, df).values.notna()).sum() < 3:
                return "Il faut au moins 3 analyses avec les deux valeurs"
            return None
        if name in ("Boîtes à moustaches", "Violons", "Histogrammes", "Matrice de nuages"):
            least = 2 if name == "Matrice de nuages" else 1
            found = _pick_elements(df, kw.get("elements"))
            return None if len(found) >= least else f"Il faut au moins {least} élément{'s'[:least - 1]}"
        cols = [c for c in _chemistry_cols(df) if df[c].notna().sum() > 2]
        if kw.get("transform") == "clr":
            cols = [c for c in cols if "/" not in c and c not in ("eNd", "eSr", "eHf")]
            df = df.assign(**{c: df[c].where(df[c] > 0) for c in cols})
        if len(cols) < 3:
            return "Il faut au moins 3 éléments"
        if name == "Matrice de corrélation":
            return None
        full = df[cols].dropna()
        if len(full) < 3:
            return "Il faut au moins 3 analyses complètes"
        if name == "ACP (biplot)" and (full.std() > 0).sum() < 3:
            return "Il faut au moins 3 éléments qui varient"
        return None

    # ── Figures ──

    def groups(self, settings) -> list[dict]:
        """Style of every group: the defaults of the settings, then its own choices."""
        s = self.usable(settings)
        if not s["group"]:
            return []
        df = self.table(s)[0]
        geochem.apply_publication_style()
        cycle = plt.cycler(color=palette_colors(s["palette"], max(df[s["group"]].nunique(), 1)))
        with plt.rc_context({"axes.prop_cycle": cycle}):
            colors = group_colors(df, s["group"])
        return [{"name": str(g), "color": color,
                 "shape": SHAPES[i % len(SHAPES)] if s["shape"] == "varied" else s["shape"],
                 "fill": FILLS[i % len(FILLS)] if s["fill"] == "varied" else s["fill"],
                 "size": s["size"], "alpha": s["alpha"], **s["groups"].get(str(g), {})}
                for i, (g, color) in enumerate(colors.items())]

    def _names(self, s) -> pd.Series:
        """One name per row of the opened table; the line in the file when no column has names."""
        column = self._names_column(s)
        names = self.df[column] if column else pd.Series(self.lines, index=self.df.index, dtype="Int64")
        if not column and self.origins:
            names = pd.Series([self._where(r) for r in range(len(self.df))], index=self.df.index)
        names = names.astype(str).where(names.notna(), "")      # "" for a nameless sample
        return names.map(stem) if s["average"] == "stem" else names

    def _where(self, row) -> str:
        """'ligne 12', or 'run2.csv, ligne 12' when there are several files."""
        line = self.lines[row] and f"{'colonne' if self.dataset.across else 'ligne'} {self.lines[row]}"
        return ", ".join(filter(None, [self.origins[row] if self.origins else None, line]))

    def _by_group(self, df, s, values: list) -> dict[str, list]:
        """One value per row of df, as customize() wants them."""
        if not s["group"]:
            return {"": values}
        return {str(g): [values[i] for i in where] for g, where in df.groupby(s["group"]).indices.items()}

    def _written_names(self, df, rows, s) -> list:
        """One per row of df, None when it is not to be written."""
        every = s["names"] and (s["named"] or len(df) <= MAX_NAMES)
        chosen = set(s["named"])

        def written(name, row):
            asked = every and (not chosen or name in chosen)
            return name if name and s["points"].get(str(row), {}).get("label", asked) else None

        return [written(name, row) for name, row in zip(self._names(s).iloc[rows], rows)]

    def _point_names(self, df, rows, s) -> dict:
        names = self._written_names(df, rows, s)
        return self._by_group(df, s, names) if any(names) else {}

    def _point_styles(self, df, rows, s) -> dict:
        def style(row):
            own = s["points"].get(str(row), {})
            return {"marker" if k == "shape" else k: own[k] for k in GROUP_RULES if k in own}

        if not s["points"]:
            return {}
        return {g: {i: own for i, own in enumerate(styles) if own}
                for g, styles in self._by_group(df, s, [style(row) for row in rows]).items()}

    def _config(self, name, df, rows, s) -> PlotConfig:
        cfg = PlotConfig()
        if s["titles"].get(name):
            cfg.title.text = s["titles"][name]
        cfg.title.fontsize = s["title_size"]
        cfg.title.fontweight = "bold" if s["title_bold"] else "normal"
        cfg.font.family = s["font"]
        for axis in (cfg.x, cfg.y):
            axis.label_fontsize, axis.tick_fontsize = s["label_size"], s["tick_size"]
            if s["grid"] and s["look"] == "simple":
                axis.grid, axis.grid_alpha = True, 0.3
        cfg.marker_size, cfg.marker_alpha, cfg.error_width = s["size"], s["alpha"], s["error_width"]
        if s["group"]:
            cfg.group_styles = {g["name"]: {"color": g["color"], "marker": g["shape"], "fill": g["fill"],
                                            "size": g["size"], "alpha": g["alpha"]}
                                for g in self.groups(s)}
        else:
            cfg.marker_shape = "o" if s["shape"] == "varied" else s["shape"]
            cfg.marker_fill = "full" if s["fill"] == "varied" else s["fill"]
            cfg.marker_color = s["color"]
        cfg.marker_edgecolor, cfg.marker_edgewidth = OUTLINES[s["outline"]], s["outline_width"]
        cfg.point_names, cfg.point_names_fontsize = self._point_names(df, rows, s), s["names_size"]
        cfg.column_styles = {c: {"marker" if k == "shape" else k: v for k, v in own.items()} for c, own in s["column_points"].items()}
        cfg.point_styles = self._point_styles(df, rows, s)
        cfg.band_color = s["band_color"] if s["look"] == "band" else None
        cfg.legend.loc, cfg.legend.fontsize = s["legend_loc"], s["legend_size"]
        if s["color_value"]:
            found = read(s["color_value"], df)
            cfg.values = ValueColors(self._by_group(df, s, list(found.values)), found.label, s["color_scale"], s["color_map"])
        return cfg

    def _arguments(self, name, s) -> dict:
        kw = dict(DIAGRAMS[name][2])
        if name in ("Boîtes à moustaches", "Violons", "Histogrammes") and s["elements"]:
            kw["elements"] = s["elements"]
        if name == "Matrice de nuages" and len(s["elements"]) > 1:
            kw["elements"] = s["elements"][:6]
        if name == "ACP (biplot)":
            kw["transform"] = "clr" if s["clr"] else "none"
        if name == PROFILE:
            kw |= {"unit": self.dataset.level_unit, "units": self._units(s), "only": self._core(s), "marks": s["marks"], "band": s["band_color"], "areas": s["column_areas"],
                   "elements": s["columns"], "colors": palette_colors(s["column_colors"], MAX_COLUMNS)}
        if name == LOG:
            kw |= {"unit": self.dataset.level_unit, "only": self._core(s), "points": s["log_points"], "areas": s["column_areas"],
                   "colors": palette_colors(s["log_colors"], MAX_COLUMNS) if s["log_colors"] else None,
                   **{k: s[k] for k in ("curves", "layers", "beds", "facies", "ages", "marks")},
                   **{k: s[f"log_{k}"] for k in ("key", "key_place", "window", "scale", "step", "band", "accent",
                                                 "facies_text", "picto_size", "language")},
                   "shown": s["log_columns"],
                   **{k: s[f"log_{of}"] / 2.54 for k, of in (("height", "height"), ("curve_width", "curve_width"),
                                                             ("log_width", "bed_width"), ("layer_width", "layer_width"),
                                                             ("facies_width", "facies_width"))},
                   "line_width": s["log_line"], "text": s["font_size"], "heading": s["label_size"], "key_size": s["legend_size"],
                   "tick_size": s["tick_size"], "names_size": s["names_size"],
                   "header": s["band_color"] if s["look"] == "band" else None}
        if name in INDICES:
            kw |= {"background": s["background"], "elements": s["metals"]}
            if INDICES[name] == "EF":
                kw["reference"] = s["reference"]
        if name == SEDIMENTS:
            kw["elements"] = s["metals"]
        if name == DRINKING:
            kw["guideline"] = s["guideline"]
        if name in (COMPARISON, DRIFT):
            kw["names_col"] = self._names_column(s)
        if name == DRIFT and s["elements"]:
            kw["elements"] = s["elements"]
        if name == REE_OTHER:
            kw["standard"] = s["norm_ree"]
        if name == SPIDER_OTHER:
            kw["standard"] = s["norm_spider"]
        if name == "Sr-Nd":
            kw |= {"age": self._age(s), "initial": self.initial}
        if name in (ARGON_SPECTRUM, ARGON_ISOCHRON):
            kw |= {"least": int(s["ar_least"]), "only": s["ar_runs"] or None}
        if name == ARGON_ISOCHRON:
            kw["every"] = s["ar_every"]
        if name == AL_MG:
            kw |= {"by_group": s["iso_by_group"], "x_error": s["al_x"], "y_error": s["al_y"]}
        if name == COOLING:
            kw |= {"by": s["cool_by"], "radius": s["cool_radius"], "method": s["cool_method"], "rate": s["cool_rate"]}
        if name == ACROSS:
            kw |= {"spot": s["ap_spot"], "system": s["ap_system"], "celsius": s["ap_t"], "only": s["ap_crystals"] or None}
            if s["ap_by"]:
                kw["group_col"] = s["ap_by"]
        if name.startswith("Isochrone"):
            kw |= {"by_group": s["iso_by_group"], "initial": self.initial} | dict(zip(("x_error", "y_error"), self._assumed(name, s)))
        if name in CONCORDIAS:
            kw |= {"fit": s["upb_fit"], "by_group": s["iso_by_group"], "error_68": s["upb_68"], "error_76": s["upb_76"]}
        if name == HAFNIUM:
            kw |= {"initial": self.initial, "crust_lines": s["hf_crust"]}
        if name == ZR_SATURATION:
            kw["method"] = s["zr_method"]
        if name in (CPX_T, GARNET_BIOTITE, OLIVINE_LIQUID, PLAGIOCLASE_LIQUID, WET):
            kw["pressure"] = s["pt_pressure"]
        if name == WET:
            kw["celsius"] = s["pt_t"]
        if name in CRYSTALS:
            kw["sample"] = s["pt_liquids"]
        if name in (CPX_LIQUID, OLIVINE_LIQUID, PLAGIOCLASE_LIQUID):
            kw["water"] = s["pt_water"]
        if name in (CPX_LIQUID, OLIVINE_LIQUID, RHODES):
            kw["ferric"] = s["pt_ferric"]
        if name == CPX_LIQUID:
            kw |= {"barometer": s["pt_barometer"], "strict": s["pt_strict"]}
        if name == MELTING:
            kw |= {**self._mantle(s), "solidus": s["mantle_solidus"]}
        if name == DURATION:
            kw |= self._diffusion(s)
            if s["diff_by"]:
                kw["group_col"] = s["diff_by"]
        if name == RHODES:
            kw["mineral"] = s["pt_mineral"]
        if name == GARNET_BIOTITE:
            kw["sample"] = s["pt_sample"]
        if name == WATERS:
            kw["local_line"] = s["water_line"]
        if name == CARBONATES:
            kw |= {"scale": s["carbonate_scale"], "given": s["carbonate_given"]}
        if name == SULFUR:
            kw["sources"] = s["sulfur_sources"]
        if name == WEIGHTED:
            kw |= {"reject": s["mean_reject"], "order": s["mean_order"], "cutoff": s["spec_cutoff"], "discordance": s["spec_discordance"]}
        if name == SPECTRUM:
            kw |= {k: s[f"spec_{k}"] for k in ("by_group", "curve", "bandwidth", "cutoff", "discordance")}
            kw |= {"bin_width": s["spec_bins"], "name_peaks": s["spec_peaks"], "youngest": s["spec_youngest"]}
        if name == SIGNAL:
            kw |= {"isotopes": s["columns"], "colors": palette_colors(s["palette"], 8), "limits": s["signal_parts"]}
        if name == AXES:
            kw |= {k: s[f"xy_{k}"] for k in ("x", "y", "log_x", "log_y", "fit")} | {"model": self._model(s)[0]}
        if name == "Altération météorique (A-CN-K, CIA)":
            kw["carbonates"] = s["cia_carbonates"]
        if name in NORMATIVE:
            kw["plutonic"] = s["norm_plutonic"]
        if name == "Minéraux normatifs (CIPW)":
            kw["names_col"] = self._names_column(s)
        if name == TRIANGLE:
            kw |= {k: s[f"tri_{k}"] for k in ("top", "left", "right")}
        if name == "Densité de points (2D)":
            kw |= {"x": s["density_x"], "y": s["density_y"]}
        return kw

    @contextmanager
    def _figure(self, name, settings, closer=1, titled=True):
        """`closer`: how many times larger its texts, points and lines are, next to the figure itself."""
        s = self._seen_by(name, self.usable(settings), self.df)
        if not titled:
            s = {**s, "titles": {}}
        df, _, rows, errors, _ = self._prepared(s)
        geochem.apply_publication_style()
        plt.rcParams["font.size"] = s["font_size"]
        kw = self._arguments(name, s)
        if name == LOG:
            kw["names"] = self._written_names(df, rows, s)
        if name in (*CONCORDIAS, SPECTRUM, WEIGHTED, ACROSS):
            df = self._upb(df, s)
        if name in (ARGON_SPECTRUM, ARGON_ISOCHRON):
            kw["only"] = self._chosen(s["ar_runs"], self._runs(df))
        if name == ACROSS:
            kw["only"] = self._chosen(s["ap_crystals"], closure.crystals(df, s["ap_by"]))
        try:
            with _laid_out_later():
                fig = DIAGRAMS[name][0](df, group_col=s["group"], **kw)
        except FormulaError as e:
            raise ValueError(_in_french(e)) from e
        fig._error_bars, fig._published = False, None
        try:
            if s["published"]:
                with _laid_out_later():
                    fig._published = published.behind(fig, lambda many: DIAGRAMS[name][0](many, group_col=None, **{k: v for k, v in kw.items() if k not in ("names", "model", "fit")}), s["published"]) if DIAGRAMS[name][1] in COMPARED else 0
            if s["errors"] and DIAGRAMS[name][1] != "Statistiques" and not name.startswith("Isochrone") and name not in (*CONCORDIAS, SPECTRUM, MAP, WEIGHTED, *OWN_ERRORS):
                with _laid_out_later():
                    error_bars(fig, lambda many: DIAGRAMS[name][0](many, group_col=s["group"], **{k: v for k, v in kw.items() if k != "names"}),
                               df, errors, s["errors"])
                fig._error_bars = True
            if closer != 1 and name != LOG:
                fig.set_size_inches(fig.get_size_inches() / closer)
                fig._legend_under = closer > 1
            if not titled:
                _without_title(fig)
            config = self._config(name, df, rows, s)
            customize(fig, config)
            fig._by_value = bool(config.values and config.values.painted)
            zones = s["zones"].get(name, [])
            if zones:
                fig.draw_without_rendering()        # limits and places are final
            fig._drawn_zones = [highlight(fig, **zone, fontsize=s["font_size"]) for zone in zones]
            yield fig, df, rows, s
        finally:
            plt.close(fig)

    def draw(self, name, settings, fmt="png", dpi=150) -> bytes:
        """One figure as a file. ValueError when the data do not allow it."""
        with self._figure(name, settings) as (fig, *_):
            out = io.BytesIO()
            fig.savefig(out, format=fmt, dpi=dpi, bbox_inches="tight")
        return out.getvalue()

    def plate(self, settings, fmt="png", dpi=150) -> tuple[bytes, dict]:
        """The chosen figures on one page, and what to know of it: the figures there, those the data do not allow, the size of the texts."""
        s = self.usable(settings)
        there = [n for n in s["plate_figures"] if self.why_not(n, s) is None]
        with ExitStack() as drawn:
            figures = [drawn.enter_context(self._figure(name, s, s["plate_text"], s["plate_titles"]))[0] for name in there]
            data, said = draw_plate(figures, fmt, s["plate_columns"], s["plate_width"], s["plate_letters"], dpi)
        return data, {**said, "figures": there, "missing": [n for n in s["plate_figures"] if n not in there]}

    def show(self, name, settings, dpi=110) -> tuple[bytes, dict]:
        """
        The picture of the page, and where each sample is in it:
        points = [x, y, row of the opened table, panel, value on x, value on y], x and y as
        shares of the picture, then the rank in columns = [{name and look of its points}] on
        a profile or a log, with its area; errors = [half a bar on x, on y] of each point, None without
        bars; panels = [name of x, name of y, elements along x of a spider].
        """
        with self._figure(name, settings) as (fig, df, rows, s):
            fig.set_dpi(dpi)
            box, whole = self._frame(fig)           # settles the layout as well
            if whole:
                fig.canvas.draw()
            panels, points, columns, errors = self._places(fig, box, df, rows, s)
            # names are only written in figures that are not small multiples
            named = name == LOG or any(isinstance(c, PathCollection) and c.get_gid() is None
                        for ax in fig.axes for c in ax.collections)
            out = io.BytesIO()
            if whole:
                _cut_out(fig, box).save(out, format="png")
            else:
                fig.savefig(out, format="png", dpi=dpi, bbox_inches=box)
        return out.getvalue(), {"panels": panels, "points": points, "columns": columns, "errors": errors, "named": named,
                                "ignored": getattr(fig, "_ignored", []), "unread": getattr(fig, "_unread", []), "not_ages": getattr(fig, "_not_ages", []), "hidden_ages": getattr(fig, "_hidden_ages", []), "own_colors": getattr(fig, "_own_colors", False), "by_value": fig._by_value, "published": fig._published,
                                "cited": [list(r) for r in self._cited(name, s, fig._published)],
                                "log": self._log(fig, box), "frames": self._frames(fig, box), "zones": fig._drawn_zones}

    def _cited(self, name, s, behind=None) -> list:
        return cited(name, s) + [PUBLISHED] * bool(behind) + (of_laser(self.reduction) if self.reduction else [])

    # ── Its caption, and how it was made ──

    def caption(self, name, settings, language="en") -> dict:
        """The caption of a figure, the paragraph on how it was made, and its references."""
        with self._figure(name, settings) as (fig, df, rows, s):
            fig.canvas.draw()
            facts = self._facts(name, fig, df, rows, s)
            behind = fig._published
        return {"caption": caption(name, facts, language), "method": method(name, facts, language), "references": written([TOOL, *self._cited(name, s, behind)])}

    def _facts(self, name, fig, df, rows, s) -> dict:
        """What geochem/captions.py says of a figure."""
        place = {row: i for i, row in enumerate(rows)}
        panels, points, *_ = self._places(fig, fig.bbox_inches, df, rows, s)
        drawn = sorted({place[p[2]] for p in points})
        if name in CRYSTALS and equilibrium.pairing(df, *self._crystals_and_liquids(name, df, s), s["pt_liquids"]) is None:
            s = {**s, "pt_liquids": equilibrium.EVERY}
        return {"analyses": len(drawn) or None, "groups": {str(g): len(i) for g, i in df.iloc[drawn].groupby(s["group"]).indices.items()} if s["group"] else {},
                "axes": next((p[:2] for p in panels if p), None), "errors": s["errors"] if fig._error_bars else None, "published": (s["published"], fig._published) if fig._published else None, "references": [r.short for r in self._cited(name, s)], **self._history(s)}

    def _history(self, s) -> dict:
        """What was done to the table."""
        by_hand = sum(bool(own.get("removed")) for own in s["points"].values())
        report, done = self._filtered(s)[1], self._corrected(s)[1]
        laser = self.reduction and {**self.reduction, "glass": MATERIALS[self._glass()].name}
        return {"rows": len(self.df), "means": bool(s["average"]), "below": out_of_limits(self.dataset)[0], "by_hand": by_hand, "materials": len(self._removed(s)) - by_hand,
                "cleaned": report, "recalibrated": (MATERIALS[s["recalibrate"]].name, done.analyses, s["recalibrate_drift"]) if done else None, "laser": laser,
                "solution": self.dilution and solution.told(self.liquid.dataset, solution.settings_from(self.dilution)), "settings": s}

    def _glass(self) -> str:
        df = self.signal.dataset.df
        return reduction.settings_from(self.reduction, df).glass or reduction.default_settings(df).glass

    @staticmethod
    def _frame(fig) -> tuple[Bbox, bool]:
        """What to show of the figure, in inches, in whole pixels; and whether all that is drawn is inside the figure."""
        tight, dpi = fig.get_tightbbox(), fig.dpi
        wide, high = fig.get_size_inches()
        whole = tight.x0 >= 0 and tight.y0 >= 0 and tight.x1 <= wide and tight.y1 <= high
        box = tight.padded(plt.rcParams["savefig.pad_inches"])
        return Bbox([np.floor(box.min * dpi) / dpi, np.ceil(box.max * dpi) / dpi]) if whole else box, bool(whole)

    @staticmethod
    def _frames(fig, box):
        """frames() of the figure, as shares of the picture, from its top: box = [left, top, right, bottom]."""
        wide, high = fig.get_size_inches()

        def across(x):
            return round(float((x * wide - box.x0) / box.width), 5)

        def down(y):
            return round(float(1 - (y * high - box.y0) / box.height), 5)

        found = frames(fig)
        for frame in found:
            left, bottom, right, top = frame["box"]
            frame["box"] = [across(left), down(top), across(right), down(bottom)]
            if "columns" in frame:
                frame["columns"] = [[name, across(a), across(b)] for name, a, b in frame["columns"]]
        return found

    @staticmethod
    def _log(fig, box):
        """
        Where a click falls on the log: its columns [what they hold, left, right], the top and the bottom of
        its scale, as shares of the picture, and the levels there; ends = the first and the last level drawn;
        curves = what is drawn, as it would be typed.
        """
        if not hasattr(fig, "_zones"):
            return None
        page, scale = ({ax.get_label(): ax for ax in fig.axes}[name] for name in ("page", "scale"))

        def across(x):
            return round(float((page.transData.transform((x, 0))[0] / fig.dpi - box.x0) / box.width), 5)

        def down(y):
            return round(float(1 - (y / fig.dpi - box.y0) / box.height), 5)

        last, first = scale.get_ylim()
        return {"zones": [[kind, across(a), across(b)] for kind, a, b in fig._zones["columns"]],
                "top": down(scale.bbox.y1), "bottom": down(scale.bbox.y0),
                "limits": [float(first), float(last)], "ends": [float(v) for v in fig._zones["ends"]],
                "curves": fig._zones["curves"]}

    @staticmethod
    def _places(fig, box, df, rows, s):
        groups = ({str(g): i for g, i in df.groupby(s["group"]).indices.items()} if s["group"]
                  else {"": np.arange(len(df))})
        corners = [ax.get_position().p0 for ax in fig.axes]
        panels, points, errors = [], [], []
        columns = [{"name": name, "area": area} for name, area in getattr(fig, "_areas", {}).items()]
        for column in columns:
            if unit := getattr(fig, "_units", {}).get(column["name"]):
                column["unit"] = unit
        known = [c["name"] for c in columns]

        def written(ax, side):
            """The name of an axis: its own, or the one at the edge of its row or column."""
            at = int(side == "y")
            here = corners[fig.axes.index(ax)][at]
            near = [a for a, corner in zip(fig.axes, corners) if abs(corner[at] - here) < 1e-3]
            return next((plain_label(t) for a in (ax, *near) if (t := getattr(a, f"get_{side}label")())), "")

        def add(ax, places, who, column=(), spread=None):
            pixels = ax.transData.transform(places)
            shares = (pixels / fig.dpi - (box.x0, box.y0)) / (box.width, box.height)
            frame = ax.bbox.padded(0.5)               # a point on the edge is seen, however its place is rounded
            points.extend([round(float(x), 5), round(1 - float(y), 5), int(rows[i]), len(panels),
                           float(f"{u:.7g}"), float(f"{v:.7g}"), *column]
                          for (x, y), pixel, i, (u, v) in zip(shares, pixels, who, places)
                          if frame.contains(*pixel))
            errors.extend([0, 0] if spread is None else [float(f"{s['errors'] * e:.4g}") for e in spread[k]]
                          for k, pixel in enumerate(pixels) if frame.contains(*pixel))

        for ax in fig.axes:
            ticks = None
            for dots in ax.collections:
                if not isinstance(dots, PathCollection) or dots.get_gid() in ("reference", "point"):
                    continue
                label, places = str(dots.get_label()), all_offsets(dots)
                if label == "_samples":              # a group alone, without a legend
                    label = dots.get_gid().removeprefix("group:")
                who = groups.get("" if label.startswith("_") else label, ())
                if len(who) == len(places):         # else rows were left out: who is who is lost
                    column = getattr(dots, "_column", None)
                    if column is not None and "shape" not in columns[known.index(column)]:
                        columns[known.index(column)] |= dots._look
                    add(ax, places, who, () if column is None else (known.index(column),), getattr(dots, "_spread", None))
            for line in ax.lines:                   # the curves of a group, one after the other
                gid = line.get_gid() or ""
                if not gid.startswith("group:"):
                    continue
                places = line.get_xydata()
                ends = np.isnan(places[:, 0])
                who = groups.get(gid.removeprefix("group:") if s["group"] else "", ())
                if ends.sum() == len(who):
                    add(ax, places[~ends], np.repeat(who, (~ends).sum() // max(len(who), 1)))
                    ticks = [] if ax.get_xscale() == "log" else [plain_label(t.get_text()) for t in ax.get_xticklabels()]
            panels.append([written(ax, "x"), written(ax, "y"), *([ticks] if ticks is not None else [])]
                          if ax.axison else None)
        return panels, points, columns, errors if any(map(any, errors)) else None

    def archive(self, settings, progress=lambda done, total: None) -> bytes:
        """ZIP of every figure the data allow, in the chosen formats."""
        s = self.usable(settings)
        names = [n for n in DIAGRAMS if self.why_not(n, s) is None]
        failed, out, facts = [], io.BytesIO(), {}
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            def put(name, content):
                name, ending = name.rsplit(".", 1)
                z.writestr(f"{file_name(_said(name))}.{ending}", content)

            for i, name in enumerate(names, 1):
                folder = file_name(_said(NAMES[name].theme))
                left = list(s["formats"])
                try:
                    with self._figure(name, s) as (fig, df, rows, own):
                        for fmt in s["formats"]:
                            drawn = io.BytesIO()
                            fig.savefig(drawn, format=fmt, dpi=s["dpi"], bbox_inches="tight")
                            z.writestr(f"{folder}/{file_name(_said(name))}.{fmt}", drawn.getvalue())
                            left.remove(fmt)
                        facts[name] = self._facts(name, fig, df, rows, own)
                except Exception as e:
                    failed += [_said(f"{name} ({fmt}) : {e}") for fmt in left]
                progress(i, len(names))
            if any(self.why_not(name, s) is None for name in s["plate_figures"]):
                for fmt in [f for f in s["formats"] if f in PLATE_FORMATS]:
                    try:
                        put(f"planche.{fmt}", self.plate(s, fmt, s["dpi"])[0])
                    except Exception as e:
                        failed.append(_said(f"planche ({fmt}) : {e}"))
            if self._materials(s).notna().any():
                put("materiaux_de_reference.csv", _spreadsheet(self.accuracy(s)))
            if told := self._recalibration(s):
                put("recalage.txt", "\n".join(map(_said,
                    [f"Concentrations recalées sur {told['name']}, {told['analyses']} analyses" + (", en suivant la dérive" if s["recalibrate_drift"] else ""),
                     *(f"{c} {factor}" for c, factor in told["factors"]),
                     *([f"Trop dispersés, non recalés : {', '.join(told['scattered'])}"] if told["scattered"] else []),
                     *([f"Sans valeur recommandée, non recalés : {', '.join(told['unknown'])}"] if told["unknown"] else [])])))
            if len(self._calculated(s)[3].columns):
                put("valeurs_calculees.csv", self.calculated_file(s))
            if self.reduction:
                put("teneurs_laser.csv", self.laser_file())
            if self.dilution:
                put("teneurs_roches.csv", self.laser_file())
            if "durations" in self._analyses(self.table(s)[0]):
                put("durees_de_diffusion.csv", self.durations(s)["file"])
            put("resume_par_groupe.csv", self.summary_file(s))
            for language, file, heading in (("fr", "legendes_et_methode", "Méthode"), ("en", "captions_and_methods", "Methods")):
                z.writestr(f"{file}.txt", "\n\n".join(
                    ["\n".join(filter(None, (in_english(name) if language == "en" else name, caption(name, own, language), details(name, own, language)))) for name, own in facts.items()]
                    + [f"{heading}\n" + method(None, self._history(s), language)]))
            sources = {name: found for name in names if (found := self._cited(name, s))}
            colon = ": " if LANGUAGE == "en" else " : "
            put("a_citer.txt", "\n".join(
                [*(_said(name) + colon + ", ".join(r.short for r in found) for name, found in sources.items()), "",
                 written([TOOL, *(r for found in sources.values() for r in found)])]))
            if removed := self._removed(s):
                names = self._names(s)
                put("analyses_retirees.txt", "\n".join(
                    f"{names[r]} ({_said(self._where(r))})" if self._where(r) else names[r]
                    for r in removed))
            if self.changes:
                put("lecture_corrigee.txt", "\n".join(
                    _said(f"« {raw} » : " + ("pas lue" if name is None else f"lue comme {name}" + (f", en {unit}" if unit in UNITS else "")))
                    for raw, (name, unit) in self.changes.items()))
            if failed:
                put("figures_manquantes.txt", "\n".join(failed))
        return out.getvalue()


def symbols() -> bytes:
    """Picture of every shape with every fill."""
    geochem.apply_publication_style()
    fig = symbol_chart(names={code: label.split(" ", 1)[1] for label, code in SHAPE_LABELS.items()},
                       fill_names={code: label.split(" ", 1)[1].replace(" ", "\n")
                                   for label, code in FILL_LABELS.items()})
    out = io.BytesIO()
    fig.savefig(out, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    return out.getvalue()


def rocks() -> bytes:
    """Picture of the pattern of each rock, one under the other, in the order of OPTIONS: 40 by 24 each."""
    fig = plt.figure(figsize=(0.4, 0.24 * len(ROCKS)))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set(xlim=(0, 0.4), ylim=(0, 0.24 * len(ROCKS)))
    ax.axis("off")
    for i, name in enumerate(reversed(ROCKS)):
        draw_bed(ax, 0.01, 0.24 * i + 0.01, 0.39, 0.24 * i + 0.23, name)
    out = io.BytesIO()
    with plt.rc_context({"savefig.bbox": None}):
        fig.savefig(out, format="png", dpi=300)
    plt.close(fig)
    return out.getvalue()


def _standard_choices(usable) -> list:
    """[family, [[key, label, where it comes from], …]], …"""
    families = {}
    for key in usable:
        s = STANDARDS[key]
        families.setdefault(s.family, []).append([key, f"{s.label}, {s.reference}", s.source])
    return [[family, sets] for family, sets in families.items()]


SCALE_LABELS = ("Viridis (daltoniens)", "Plasma", "Cividis (daltoniens)", "Magma", "Arc-en-ciel", "Bleu à rouge", "Jaune à rouge", "Bleus")
OPTIONS = {
    "standards": {"norm_ree": _standard_choices(REE_STANDARDS), "norm_spider": _standard_choices(SPIDER_STANDARDS)},
    "guidelines": [[key, g.label, g.source] for key, g in GUIDELINES.items()],
    "backgrounds": [[key, b.label, b.source] for key, b in BACKGROUNDS.items()],
    "names": name_choices(), "units": list(UNITS), "renamed": RENAMED,
    "palettes": [[label, name, [matplotlib.colors.to_hex(c) for c in palette_colors(name, 6)]]
                 for name, label in PALETTE_LABELS.items()],
    "scales": [[label, name, [matplotlib.colors.to_hex(matplotlib.colormaps[name](i / 11)) for i in range(12)]] for name, label in zip(SCALES, SCALE_LABELS)],
    "shapes": [[label, code] for label, code in SHAPE_LABELS.items()],
    "fills": [[label, code] for label, code in FILL_LABELS.items()],
    "facies": library(), "ages": chart(), "published": [[label, key] for key, label in PUBLISHED_KINDS.items()], "compared": sorted(COMPARED), "figures": {key: list(said) for key, said in NAMES.items()}, "outlines": list(OUTLINES), "formats": EXPORT_FORMATS, "plate_widths": list(WIDTHS.items()), "plate_letters": list(LETTERS),
}
