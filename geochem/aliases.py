"""
Alias dictionary for geochemical column recognition.
Maps any variant of an element/oxide name to a canonical key.
"""
import re
from difflib import get_close_matches
from functools import lru_cache

from .units import IONS, clean_text, split_unit

# Canonical name → list of known aliases (lowercase, no spaces, no units)
ALIASES = {

    # ── MAJOR OXIDES ──────────────────────────────────────────────────────────
    "SiO2": [
        "sio2", "si02", "siо2", "sio₂", "silice", "silicon dioxide",
        "silicon oxide", "silicium", "silica", "sio2_wt", "sio2wt",
        "%sio2", "sio2(%)", "sio2(wt%)", "sio2wt%", "wt%sio2",
    ],
    "TiO2": [
        "tio2", "ti02", "tio₂", "titanium dioxide", "titanium oxide",
        "titane", "titanium", "tio2_wt", "tio2wt", "%tio2",
    ],
    "Al2O3": [
        "al2o3", "al203", "al₂o₃", "aluminium oxide", "aluminum oxide",
        "alumine", "alumina", "al2o3_wt", "%al2o3", "aluminaoxide",
    ],
    # Fe2O3 / FeO: as reported. Totals have their own name, see geochem/iron.py
    "Fe2O3": [
        "fe2o3", "fe203", "fe₂o₃", "iron oxide", "ferric oxide",
        "fer ferrique", "%fe2o3",
    ],
    "FeO": [
        "feo", "ferrous oxide", "iron ii oxide", "fer ferreux",
        "feo_wt", "%feo",
    ],
    "Fe2O3T": [
        "fe2o3t", "fe2o3_t", "fe2o3(t)", "fe2o3tot", "fe2o3_tot", "fe2o3(tot)",
        "fe2o3total", "fe2o3_total", "fe2o3(total)", "fe2o3*", "tfe2o3",
        "totalfe2o3",
    ],
    "FeOT": [
        "feot", "feo_t", "feo(t)", "feotot", "feo_tot", "feo(tot)", "feototal",
        "feo_total", "feo(total)", "feo*", "feot_wt", "tfeo", "totalfeo",
    ],
    "MnO": [
        "mno", "mn0", "manganese oxide", "oxyde de manganèse",
        "manganèse", "manganese", "mno_wt", "%mno",
    ],
    "MgO": [
        "mgo", "mg0", "magnesium oxide", "magnésie", "magnesia",
        "magnesium", "magnésium", "mgo_wt", "%mgo",
    ],
    "CaO": [
        "cao", "ca0", "calcium oxide", "chaux", "lime", "calcium",
        "cao_wt", "%cao",
    ],
    "Na2O": [
        "na2o", "na20", "na₂o", "sodium oxide", "soude", "sodium",
        "na2o_wt", "%na2o", "na2owt",
    ],
    "K2O": [
        "k2o", "k20", "k₂o", "potassium oxide", "potasse", "potassium",
        "k2o_wt", "%k2o", "k2owt",
    ],
    "P2O5": [
        "p2o5", "p205", "p₂o₅", "phosphorus pentoxide", "phosphorus oxide",
        "phosphore", "phosphorus", "p2o5_wt", "%p2o5",
    ],
    "Cr2O3": [
        "cr2o3", "cr203", "cr₂o₃", "chromium oxide", "oxyde de chrome",
        "cr2o3_wt", "%cr2o3",
    ],
    "NiO": [
        "nio", "ni0", "nickel oxide", "nickel oxyde", "%nio",
    ],
    "H2O": ["h2o", "h2ot", "h2o_total"],
    "CO2": ["co2"],
    "TOC": ["toc", "corg", "c_org", "c-org", "orgc", "org c", "org. c", "total organic carbon", "organic carbon", "carbone organique", "carbone organique total", "cot", "totorgc", "tot org c"],
    "LOI": [
        "loi", "pf", "perte au feu", "loss on ignition", "loss_on_ignition",
        "loi_wt", "%loi", "volatile", "volatiles",
    ],
    "Total": [
        "total", "tot", "totals", "totale", "totaux", "sum", "somme", "total_wt", "%total",
    ],

    # ── ALKALI & TRANSITION TRACES (ppm unless noted) ─────────────────────────
    "B":  ["b", "boron", "bore"],
    "F":  ["f", "fluorine", "fluor"],
    "Cl": ["cl", "chlorine", "chlore"],
    "Li": ["li", "lithium", "li_ppm", "li(ppm)"],
    "Be": ["be", "beryllium", "be_ppm", "be(ppm)"],
    "Sc": ["sc", "scandium", "sc_ppm", "sc(ppm)"],
    "V":  ["v",  "vanadium",  "v_ppm",  "v(ppm)"],
    "Cr": ["cr", "chromium", "chrome", "cr_ppm", "cr(ppm)"],
    "Co": ["co", "cobalt", "co_ppm", "co(ppm)"],
    "Ni": ["ni", "nickel", "ni_ppm", "ni(ppm)"],
    "Cu": ["cu", "copper", "cuivre", "cu_ppm", "cu(ppm)"],
    "Zn": ["zn", "zinc", "zn_ppm", "zn(ppm)"],
    "Ga": ["ga", "gallium", "ga_ppm", "ga(ppm)"],
    "Rb": ["rb", "rubidium", "rb_ppm", "rb(ppm)"],
    "Sr": ["sr", "strontium", "sr_ppm", "sr(ppm)"],
    "Y":  ["y",  "yttrium",   "y_ppm",  "y(ppm)"],
    "Zr": ["zr", "zirconium", "zr_ppm", "zr(ppm)"],
    "Nb": ["nb", "niobium", "columbium", "cb", "nb_ppm", "nb(ppm)"],
    "Mo": ["mo", "molybdenum", "molybdène", "mo_ppm", "mo(ppm)"],
    "Sn": ["sn", "tin", "étain", "sn_ppm", "sn(ppm)"],
    "Cs": ["cs", "caesium", "cesium", "cs_ppm", "cs(ppm)"],
    "Ba": ["ba", "barium", "ba_ppm", "ba(ppm)"],
    "Hf": ["hf", "hafnium", "hf_ppm", "hf(ppm)"],
    "Ta": ["ta", "tantalum", "tantale", "ta_ppm", "ta(ppm)"],
    "W":  ["w",  "tungsten", "tungstène", "wolfram", "w_ppm", "w(ppm)"],
    "Pb": ["pb", "lead", "plomb", "pb_ppm", "pb(ppm)"],
    "Th": ["th", "thorium", "th_ppm", "th(ppm)"],
    "U":  ["u",  "uranium",  "u_ppm",  "u(ppm)"],
    "Tl": ["tl", "thallium", "tl_ppm"],
    "Bi": ["bi", "bismuth", "bi_ppm"],
    "In": ["in", "indium", "in_ppm"],
    "Cd": ["cd", "cadmium", "cd_ppm"],
    "Ag": ["ag", "silver", "argent", "ag_ppm"],
    "Au": ["au", "gold", "or", "au_ppm", "au_ppb"],

    "As": ["as", "arsenic"],
    "Sb": ["sb", "antimony", "antimoine"],
    "Ge": ["ge", "germanium"],
    "Se": ["se", "selenium", "sélénium"],
    "Te": ["te", "tellurium", "tellure"],
    "Br": ["br", "bromine", "brome"],
    "S":  ["s", "sulfur", "sulphur", "soufre"],
    "I":  ["i", "iodine", "iode"],
    "Hg": ["hg", "mercury", "mercure"],
    "Re": ["re", "rhenium", "rhénium"],
    "Os": ["os", "osmium"],
    "Ir": ["ir", "iridium"],
    "Ru": ["ru", "ruthenium", "ruthénium"],
    "Rh": ["rh", "rhodium"],
    "Pd": ["pd", "palladium"],
    "Pt": ["pt", "platinum", "platine"],

    # ── RARE EARTH ELEMENTS (REE) ─────────────────────────────────────────────
    "La": ["la", "lanthanum", "lanthane", "la_ppm", "la(ppm)"],
    "Ce": ["ce", "cerium", "cérium", "ce_ppm", "ce(ppm)"],
    "Pr": ["pr", "praseodymium", "praséodyme", "pr_ppm", "pr(ppm)"],
    "Nd": ["nd", "neodymium", "néodyme", "nd_ppm", "nd(ppm)"],
    "Sm": ["sm", "samarium", "sm_ppm", "sm(ppm)"],
    "Eu": ["eu", "europium", "eu_ppm", "eu(ppm)"],
    "Gd": ["gd", "gadolinium", "gd_ppm", "gd(ppm)"],
    "Tb": ["tb", "terbium", "tb_ppm", "tb(ppm)"],
    "Dy": ["dy", "dysprosium", "dy_ppm", "dy(ppm)"],
    "Ho": ["ho", "holmium", "ho_ppm", "ho(ppm)"],
    "Er": ["er", "erbium", "er_ppm", "er(ppm)"],
    "Tm": ["tm", "thulium", "tm_ppm", "tm(ppm)"],
    "Yb": ["yb", "ytterbium", "yb_ppm", "yb(ppm)"],
    "Lu": ["lu", "lutetium", "lutécium", "lu_ppm", "lu(ppm)"],

    # ── ISOTOPES & RATIOS ─────────────────────────────────────────────────────
    # and every way to write the two masses, added below
    "87Sr/86Sr": ["sr_ratio", "sr isotope", "rapportsrisotopique"],
    "143Nd/144Nd": ["nd_ratio", "nd isotope"],
    "206Pb/204Pb": ["pb_ratio1"],
    "207Pb/204Pb": ["pb_ratio2"],
    "208Pb/204Pb": ["pb_ratio3"],
    "87Rb/86Sr": [], "147Sm/144Nd": [],
    "206Pb/238U": [], "207Pb/235U": [], "238U/206Pb": [], "207Pb/206Pb": [],
    "eNd": [name + time for name in ("end", "εnd", "epsilonnd", "epsilon_nd")
            for time in ("", "(t)", "(i)", "(0)", "_t", "_i", "_0")],
    "eSr": ["esr", "εsr", "epsilon_sr", "epsilonsr"],
    "176Hf/177Hf": [], "176Lu/177Hf": [], "187Re/188Os": [], "187Os/188Os": [],
    "eHf": [name + time for name in ("ehf", "εhf", "epsilonhf", "epsilon_hf")
            for time in ("", "(t)", "(i)", "(0)", "_t", "_i", "_0")],

    # ── METADATA ──────────────────────────────────────────────────────────────
    "Sample": [
        "grain spot", "grain. spot", "grain.spot",             # of an ion probe
        "sample", "échantillon", "echantillon", "sample_id", "sampleid",
        "sample_name", "id", "nom", "name", "label", "sample_number", "sample_no", "numéro", "numero",
    ],
    "Latitude": [
        "latitude", "lat", "lati", "y_coord", "y coord", "lat_dd",
    ],
    "Longitude": [
        "longitude", "lon", "long", "lng", "x_coord", "x coord", "lon_dd",
    ],
    "Altitude": [
        "altitude", "elevation", "élévation", "alt", "elev", "z",
    ],
    "Depth": [
        "depth", "profondeur",               # down a core, and _LEVEL_RE below
    ],
    "Height": [
        "height", "hauteur", "cote", "côte",  # up a section
    ],
    "Distance": [],                           # along a profile across a crystal, in µm: _DISTANCE_RE below
    "Fo": ["fo", "fo#", "fo_mol", "fomol", "fo(mol%)", "fo(mol.%)", "fo_mol%", "forsterite", "forsterite(mol%)", "%fo", "xfo"],
    # ── WATERS ────────────────────────────────────────────────────────────────
    "HCO3": ["hco3"], "CO3": ["co3"], "SO4": ["so4"], "NO3": ["no3"], "NO2": ["no2"], "NH4": ["nh4"],
    "TDS": ["tds", "total dissolved solids", "solides dissous", "matières dissoutes"],
    "pH": ["ph", "ph_field", "field ph", "ph field", "ph_lab", "ph terrain"],
    "EC": ["ec", "conductivity", "conductivité", "conductivite", "electrical conductivity", "specific conductance",
           "conductivité électrique"],
    "Rock_type": [
        "rock_type", "rock type", "lithology", "lithologie", "type",
        "roche", "rock", "facies", "faciès", "lithotype",
    ],
    "Age": [
        "age", "âge",                       # and _AGE_RE below
    ],
}

# Elemental forms of the major-element formers (LA-ICP-MS / EPMA report these as
# elements in ppm, not as oxides). Symbol-only aliases to avoid colliding with the
# oxide full-word aliases above.
ELEMENT_FORMS = {
    "Mg": ["mg"], "Al": ["al"], "Si": ["si"], "P": ["p"], "K": ["k"],
    "Ca": ["ca"], "Ti": ["ti"], "Mn": ["mn"], "Fe": ["fe"], "Na": ["na"],
}
for _el, _vars in ELEMENT_FORMS.items():
    ALIASES.setdefault(_el, _vars)

# Element names that, without a unit, mean the oxide in a table of majors.
# With a ppm unit they mean the element itself.
_ELEMENT_WORDS = {
    "silicium": "Si", "silicon": "Si", "titanium": "Ti", "titane": "Ti",
    "aluminium": "Al", "aluminum": "Al", "iron": "Fe", "fer": "Fe",
    "manganese": "Mn", "manganèse": "Mn", "magnesium": "Mg", "magnésium": "Mg",
    "calcium": "Ca", "sodium": "Na", "potassium": "K",
    "phosphorus": "P", "phosphore": "P",
}

# The salts, in waters only: "Carbonate (%)" is a mineral
_ION_WORDS = {
    "bicarbonate": "HCO3", "hydrogenocarbonate": "HCO3", "hydrogénocarbonate": "HCO3", "carbonate": "CO3",
    "sulfate": "SO4", "sulphate": "SO4", "nitrate": "NO3", "nitrite": "NO2", "ammonium": "NH4",
    "chloride": "Cl", "chlorure": "Cl", "fluoride": "F", "flouride": "F", "fluorure": "F", "bromide": "Br", "bromure": "Br",
}
_FORMULA = r"(ca|mg|na|k|nh4|hco3|co3|so4|no3|no2|cl|f|br|sr|ba|li)"
# "HCO3-", "Ca2+", "Ca++", "SO4 2-", "SO4--", and "Calcium (Ca2+)", whatever sign was typed
_ION_RE = re.compile(rf"(?:[^\W\d]+\s*[(\[]\s*)?{_FORMULA}\s*(?:\d?[+-]|[+-]\d|\+\+|--)\s*[)\]]?$")

# Published in %, ppm or ppb alike: without its unit, the column is not read rather than
# read a thousand times too high. "Pt" and "I" are also a point and a numeral.
NEEDS_UNIT = {"H2O", "CO2", "TOC", "S", "I", "Hg", "Re", "Os", "Ir", "Ru", "Rh", "Pd", "Pt"}

# The masses measured for the whole element. S10 is a sample; 187Re and 187Os, a clock.
_MASSES = {
    "S": {"32", "33", "34"}, "As": {"75"}, "Sb": {"121", "123"}, "Ge": {"72", "73", "74"},
    "Se": {"77", "78", "80", "82"}, "Te": {"125", "126", "128", "130"}, "Br": {"79", "81"},
    "I": {"127"}, "Hg": {"200", "201", "202"}, "Re": {"185"}, "Os": {"189"}, "Ir": {"191", "193"},
    "Ru": {"99", "101", "102"}, "Rh": {"103"}, "Pd": {"105", "106", "108"}, "Pt": {"194", "195"},
}

# Total iron without saying whether it is expressed as FeO or Fe2O3: 11 % apart,
# so the column is reported as unrecognized rather than guessed.
_AMBIGUOUS = {"fet", "fe_t", "fe(t)", "fetot", "fe_tot", "fetotal", "fe_total",
              "totaliron", "irontotal", "fertotal"}

# What a microprobe or an XRF gives as an oxide and the diagrams want as an element: the
# mass of the element in it, from the standard atomic weights (IUPAC 2021, abridged)
_OXYGEN = 15.999
_WEIGHTS = {
    "Li": 6.94, "Be": 9.0122, "B": 10.81, "S": 32.06, "Sc": 44.956, "V": 50.942, "Co": 58.933, "Cu": 63.546,
    "Zn": 65.38, "Ga": 69.723, "Ge": 72.630, "As": 74.922, "Rb": 85.468, "Sr": 87.62, "Y": 88.906, "Zr": 91.224,
    "Nb": 92.906, "Mo": 95.95, "Cd": 112.41, "Sn": 118.71, "Sb": 121.76, "Cs": 132.91, "Ba": 137.33, "La": 138.91,
    "Ce": 140.12, "Pr": 140.91, "Nd": 144.24, "Sm": 150.36, "Eu": 151.96, "Gd": 157.25, "Tb": 158.93, "Dy": 162.50,
    "Ho": 164.93, "Er": 167.26, "Tm": 168.93, "Yb": 173.05, "Lu": 174.97, "Hf": 178.49, "Ta": 180.95, "W": 183.84,
    "Pb": 207.2, "Bi": 208.98, "Th": 232.04, "U": 238.03,
}
TRACE_OXIDES = {
    formula.lower(): (element, _WEIGHTS[element] * n / (_WEIGHTS[element] * n + _OXYGEN * oxygens))
    for formula in ("Li2O BeO B2O3 SO3 Sc2O3 V2O3 V2O5 CoO CuO ZnO Ga2O3 GeO2 As2O3 As2O5 Rb2O SrO Y2O3 ZrO2 "
                    "Nb2O5 MoO3 CdO SnO2 Sb2O3 Cs2O BaO La2O3 Ce2O3 CeO2 Pr2O3 Nd2O3 Sm2O3 Eu2O3 Gd2O3 Tb2O3 Dy2O3 "
                    "Ho2O3 Er2O3 Tm2O3 Yb2O3 Lu2O3 HfO2 Ta2O5 WO3 PbO Bi2O3 ThO2 UO2 Pr6O11 Tb4O7 U3O8").split()
    for element, n, oxygens in [(lambda m: (m[1], int(m[2] or 1), int(m[3] or 1)))(
        re.fullmatch(r"([A-Z][a-z]?)(\d?)O(\d*)", formula))]
}

ISOTOPE_RATIOS = ("87Sr/86Sr", "143Nd/144Nd",
                  "206Pb/204Pb", "207Pb/204Pb", "208Pb/204Pb",
                  "87Rb/86Sr", "147Sm/144Nd", "176Hf/177Hf", "176Lu/177Hf", "187Re/188Os", "187Os/188Os",
                  "206Pb/238U", "207Pb/235U", "238U/206Pb", "207Pb/206Pb")

for _ratio in ISOTOPE_RATIOS:
    _heavy, _light = re.findall(r"(\d+)([A-Z][a-z]?)", _ratio)
    for _sep in ("/", "_", "-", ""):
        ALIASES[_ratio] += ["".join(_heavy) + _sep + "".join(_light),
                            "".join(_heavy[::-1]) + _sep + "".join(_light[::-1])]

OXIDES = {c for c in ALIASES if re.fullmatch(r"[A-Z][a-z]?\d?O\d?", c)}

# The only names where a typing error is forgiven. A formula is read, never guessed:
# SO2 is not SiO2, εHf is not εNd, chlorite is not chlorine.
_WORDS = {"Sample", "Latitude", "Longitude", "Altitude", "Rock_type", "Total", "LOI"}

# Build reverse lookup: alias → canonical. Keys carry no space, like normalize().
_REVERSE: dict[str, str] = {}
for canonical, variants in ALIASES.items():
    for v in variants:
        # first definition wins (oxide word forms keep priority)
        _REVERSE.setdefault(clean_text(v).replace(" ", ""), canonical)

_WORD_ALIASES = [alias for alias, canonical in _REVERSE.items() if canonical in _WORDS and len(alias) > 4]


def normalize(raw: str) -> str:
    """Lowercase, without unit nor whitespace."""
    return re.sub(r"\s+", "", split_unit(raw)[0])


# Substrings that mark a column as uncertainty / detection-limit / derived ratio /
# geochronology age — i.e. NOT a concentration value. Such columns are ignored.
_REJECT_SUBSTR = (
    "2se", "2sd", "se(int)", "se(prop)", "_se", "se_", "_2s", "(int)", "(prop)",
    "lod", "rsd", "stdev", "std_", "_sd", "rho ", "rho_", " age", "age_", "age(",
    "final ", "final_", "/", "duration", "interpret", "comment",
)

# LA-ICP-MS / iolite style:  El[mass]_unit[_mean]  e.g.  Mg24_ppm_mean, P31_ppm
# and, once the unit is known, the mass alone: "49Ti", "La139"
_MASS_RE = re.compile(r"(?:\d{2,3}|[79])([a-z]{1,2})|([a-z]{1,2})(?:\d{2,3}|[79])")
_LAICPMS_RE = re.compile(r"^\s*([A-Za-z]{1,2})(\d{0,3})_(?:ppm|ppb|wt%?|pct)(?:_(?:mean|median))?\s*$", re.I)

# "Age", "Age (Ma)", "w_mean_age_Ma": the age of the sample. Spot ages, errors and dates are not.
_AGE_RE = re.compile(r"(?:(?:w(?:eigh)?te?d\.?|w)[\s_]*mean[\s_]*)?[aâ]ge[\s_]*(\(?ma\)?)?$")

# "Sediment depth (cm)", "Côte (m)", "mbsf": where the sample is in a core or a section.
# Not the depth of the water, nor the bottom of an interval whose top is there too.
_LEVEL_RE = re.compile(
    r"(?:(?P<up>(?:strat(?:igraphic|\.)?\s*)?height|hauteur|c[oô]te)"
    r"|(?:(?:mid(?:point)?|mean|average|top|sample|sampling|sediment|core|soil)[\s_-]*)?depth(?:[\s_-]*(?:top|mid))?"
    r"|profondeur|prof\.?|(?P<along>(?:core[\s_-]*)?position))"
    r"[\s_]*[(\[]?(?P<unit>mm|cm|m|ft|mbsf|cmbsf|mcd|mbgs|cmbgs)?[)\]]?$")
_LEVEL_UNITS = ("mbsf", "cmbsf", "mcd")
# "Distance (µm)", "Rim-core distance_um", "x (µm)": across a crystal. Not "Distance (km)", nor "Distance to fault"
_ACROSS = r"(?:rim|core|edge|bord|c(?:oe|œ)ur|traverse|profile?|line|spot|cumulative|cum\.?)"
_DISTANCE_RE = re.compile(
    rf"(?:(?:{_ACROSS}[\s_-]*(?:to[\s_-]*)?){{0,2}}(?P<plain>dist(?:ance|\.)?)(?:[\s_]*(?:from|to|along|au|du|depuis|le)?[\s_]*(?:the|le|la)?[\s_]*{_ACROSS})?|(?P<along>x|position|depth|length))"
    r"[\s_]*[(\[]?(?P<unit>[µμu]m|microns?|micrometers?|micromètres?|mm|nm)?[)\]]?$")
_MICRONS = {"mm": 1000.0, "nm": 0.001}

# "(87Sr/86Sr)i", "143Nd/144Nd initial"
_RATIO_SUFFIX_RE = re.compile(r"(initial|init|measured|meas|i|m|t|0)$")

# "SiO2b", "87Sr/86Sr(i)d", "K2O*": the note is under the table. Not h, FeOH is a formula
_FOOTNOTE_RE = re.compile(r"[a-g*#†‡]$")


# "7  Li  [ He ]", "137Ba (KED)", "75 -> 91  As  [ O2 ]": the gas in the cell, the mass after it
_GAS_RE = re.compile(r"^(\d{1,3})\s*(?:->\s*\d{1,3}\s*)?\[?([a-z]{1,2})\]?\s*(?:[\[(]\s*(?:no\s*gas|he|hehe|h2|o2|nh3|ked|std|dt|cct|stdr?)\s*[\])])?$")
# "Al 396.153", "Al 396.152 {85} (Axial)": the wavelength of an ICP-OES
_LINE_RE = re.compile(r"^([a-z]{1,2})\s*\(?\d{3}[.,]\d{1,4}(?:\s*nm)?\)?(?:\s*\{[^}]*\})?(?:\s*[\[(]?\s*(?:axial|radial)\s*[\])]?)?$")
# "Zn_icp", "Al Concentration", "Mg, filtered"
_METHOD_RE = re.compile(r"(?:[_\s]+(?:icp(?:[-_]?(?:ms|oes|aes))?|p?xrf|epma|edx|eds|concentration|conc\.?)|,\s*(?:un)?filtr?er?ed)$")


_AS_ELEMENT = {ion: (f" as {element}", IONS[ion][0] / mass) for ion, element, mass in
               (("NO3", "n", 14.007), ("NO2", "n", 14.007), ("NH4", "n", 14.007), ("SO4", "s", 32.06))}


def oxide_fraction(raw: str, canonical: str | None) -> float:
    """What to multiply a column by to have the element: 0.8957 for "BaO", 1 for "Ba"."""
    if canonical == "HCO3" and split_unit(raw)[0] == "alkalinity as caco3":
        return 2 * 61.016 / 100.086
    if canonical in _AS_ELEMENT and split_unit(raw)[0].endswith(_AS_ELEMENT[canonical][0]):
        return _AS_ELEMENT[canonical][1]
    element, fraction = TRACE_OXIDES.get(normalize(raw), (None, 1.0))
    return fraction if element == canonical else 1.0


def _recognize_laicpms(raw: str) -> str | None:
    """Recognize 'Mg24_ppm_mean'-style concentration headers → element symbol."""
    m = _LAICPMS_RE.match(str(raw))
    if not m:
        return None
    sym = m.group(1).capitalize()          # 'AL'→'Al', 'mg'→'Mg', 'p'→'P'
    if sym in _MASSES and m.group(2) and m.group(2) not in _MASSES[sym]:
        return None
    return sym if sym in ALIASES else None


def _recognize_mass(key: str) -> str | None:
    """'49ti' → 'Ti'. 206Pb or 235U are parts of the lead and the uranium, not the content."""
    m = _MASS_RE.fullmatch(key)
    symbol = next(filter(None, m.groups())).capitalize() if m else None
    if symbol not in ALIASES or {"Pb": "208", "U": "238"}.get(symbol, "") not in key:
        return None
    if symbol in _MASSES and re.sub(r"\D", "", key) not in _MASSES[symbol]:
        return None
    return symbol


# iolite: "Final206_238", "FInal207_206", "Final Pb206/U238 mean", "Final 206Pb/238U". Not "FinalAge206_238"
_FINAL_RE = re.compile(r"final[\s_]*(?:pb|u)?(\d{3})(?:pb|u)?[/_](?:pb|u)?(\d{3})(?:pb|u)?(?:[\s_]*mean)?$")
_UPB = {("206", "238"): "206Pb/238U", ("207", "235"): "207Pb/235U", ("238", "206"): "238U/206Pb", ("207", "206"): "207Pb/206Pb"}


# The ages of one grain: "206Pb/238U age (Ma)", "FinalAge206_238", "7/6 age", "207Pb/206Pb (Ma)", "Best age"
UPB_AGES = ("206Pb/238U age", "207Pb/235U age", "207Pb/206Pb age")
BEST_AGE = "Best age"
_GRAIN_RE = r"(?:pb)?(20[67])(?:pb)?/?(?:u|pb)?(23[58]|206)(?:u|pb)?|([67])/?([586])"
_GRAIN_AGE_RE = re.compile(rf"(?:final)?(?:apparent)?(?:(?:pb)?(?:20)?[478](?:pb)?-?corr(?:ected)?)?(?:(?:age|date)s?(?:pb)?(?:{_GRAIN_RE})(?:ma)?|(?:{_GRAIN_RE})(?:(?:age|date)s?(?:mean)?(?:ma)?|ma))$")
_BEST_AGE_RE = re.compile(r"(?:(?:best|preferred|assigned)(?:shrimp)?(?:age|date)|(?:meilleur|bon)[aâ]ge|[aâ]geretenu)s?(?:ma)?$")


# "Re-Os age (Ma)", "Molybdenite_ReOs_Date", "40Ar/39Ar age", "(U-Th)/He age". The model age of Sm-Nd is not that of a mineral
_METHOD_AGE_RE = re.compile(r"(?:molybdenite)?(?:(?:187)?re[-/]?(?:187)?os(?:model)?|(?:40)?ar[-/]?(?:39)?ar(?:plateau)?|k-?ar|u(?:-?th)?-?pb|u-?th/?-?he|aft|zft)(?:age|date)s?(?:ma)?$")


def other_than_u_pb(header) -> bool:
    """Whether an age column is of another method than U-Pb."""
    key = re.sub(r"[\s()\[\]_*.]", "", clean_text(header))
    return bool(_METHOD_AGE_RE.match(key)) and not re.match(r"u(?:-?th)?-?pb", key)


def recognize_grain_age(text: str) -> str | None:
    key = re.sub(r"[\s()\[\]_*.]", "", text)
    if _BEST_AGE_RE.match(key) or _METHOD_AGE_RE.match(key):
        return BEST_AGE
    if not (found := _GRAIN_AGE_RE.match(key)):
        return None
    top, bottom = [g for g in found.groups() if g][:2]
    return next((age for age in UPB_AGES if age.startswith(f"20{top[-1]}") and age.split("/")[1].startswith(
        {"5": "235", "8": "238", "6": "206"}[bottom[-1]])), None)


# "207Pb_235Uc_Ratio", c for corrected
# "4corr_206_238", "Total 238/206", "207corr 206Pb*/238U": corrected for common lead, or not
_ION_PROBE_RE = re.compile(r"(?:(?:20)?[478][\s_-]?corr(?:ected)?|total)[\s_]*(?:pb|u)?(\d{3})(?:pb|u)?[*r]?\s*[/_]\s*(?:pb|u)?(\d{3})(?:pb|u)?[*r]?(?:[\s_]ratio)?$")
_UNDERSCORED_RE = re.compile(r"(\d{3})(?:pb|u)_(\d{3})(?:pb|u)c?_(ratio|(?:age|date)s?)$")


def _recognize_isotope_ratio(name: str) -> str | None:
    """Exact spellings only: an age or a ±2s column must not slip through."""
    if re.search(r"[\s(\[_]ma[)\]]?$", name):                 # "207Pb/206Pb (Ma)", an age
        return None
    key = re.sub(r"[\s()\[\]_*]", "", name)                    # 206Pb*, the radiogenic lead
    for spelling in (key, _FOOTNOTE_RE.sub("", key)):
        hit = _REVERSE.get(spelling) or _REVERSE.get(_RATIO_SUFFIX_RE.sub("", spelling))
        if hit in ISOTOPE_RATIOS:
            return hit
    return None


def recognize_level(raw: str) -> tuple[str, str] | None:
    """'Côte (m)' → ('Height', 'm'); 'Depth' → ('Depth', '')."""
    text = re.sub(r"(?<=\w)\s+/\s*(mm|cm|m)$", r" (\1)", clean_text(raw))         # "Depth /m"
    if text in _LEVEL_UNITS:
        return "Depth", text
    found = _LEVEL_RE.match(text)
    if found and found["along"] and not found["unit"]:           # a place, or a rank
        return None
    return ("Height" if found["up"] else "Depth", found["unit"] or "") if found else None


def distance_factor(raw: str) -> float | None:
    """What brings a distance across a crystal to µm: 1 for 'Distance (µm)', 1000 for 'Distance (mm)'. None for another column."""
    found = _DISTANCE_RE.match(clean_text(raw))
    if not found or found["along"] and (not found["unit"] or found["unit"] == "mm"):       # a place, or a level down a core
        return None
    return _MICRONS.get(found["unit"], 1.0)


def _recognize_ion(name: str, unit: str | None) -> str | None:
    name = re.sub("[−–]", "-", name)
    if found := _ION_RE.match(name):
        return _REVERSE[found[1]]
    if unit not in (None, "wt%"):
        return _ION_WORDS.get(name.removesuffix("s"))
    return None


# "Calcium (Ca)", "Flouride (F)": the symbol, when the word is the name of this very element
_NAMED_RE = re.compile(r"([^\W\d_]{3,}(?:[\s_-][^\W\d_]+){0,2})\s*[(\[]\s*([a-z][a-z0-9]{0,4})\s*[)\]]$")
_ELEMENT_OF = {word: re.match("[A-Z][a-z]?", canonical)[0]
               for word, canonical in (*_REVERSE.items(), *_ION_WORDS.items(), *_ELEMENT_WORDS.items())
               if len(word) > 2 and word.isalpha() and (canonical in OXIDES or canonical in IONS or re.fullmatch("[A-Z][a-z]?", canonical))}
# "Lat_WGS84", "Longitude (NAD83)", "Lon_WGS84dd", "Longitude (degrees W)"
_PLACE_RE = re.compile(r"(lat|long?)(?:itude)?\.?[\s_(\[]*(?:(?:wgs|nad)[\s_]?\d{2}(?:[\s_]?dd)?|dd|°?\s*[nsewo]?|deg(?:rees)?(?:\s*[nsewo])?|decimal[\s_]?degrees?)?[)\]]?$")
# "Arsenic, water, filtered", the way the USGS writes it
_IN_WATER_RE = re.compile(r",\s*water(?:,\s*(?:un)?filtered)?$")


def _named_symbol(name: str) -> str | None:
    """'calcium (ca)' → 'Ca'. Not 'temperature (k)'."""
    found = _NAMED_RE.match(name)
    canonical = _REVERSE.get(found[2]) if found else None
    if canonical is None or canonical in _WORDS:
        return None
    if not canonical[0].isupper():                       # "Potentiel en hydrogène (pH)"
        return canonical if canonical == "pH" and re.search(r"potenti|hydrog", found[1]) else None
    element = re.match("[A-Z][a-z]?", canonical)[0]
    spelled = [_ELEMENT_OF[close] for word in re.split(r"[\s_-]", found[1]) for close in get_close_matches(word, _ELEMENT_OF, n=1, cutoff=0.82)]
    return canonical if element in spelled else None


@lru_cache(maxsize=20000)                                        # the same names come back with each delimiter tried
def recognize(raw: str) -> str | None:
    """
    Return canonical element name for a column header, or None if unrecognized.
    Order: isotope ratio → reject uncertainty/derived columns → exact match →
    LA-ICP-MS pattern → typing errors in plain words.
    """
    name, unit = split_unit(raw)
    if re.match(r"f[\s_]?20[678]c?$", name):                       # the share of common lead: no fluorine
        return None
    if name.startswith("alkalinity as "):
        return "HCO3"
    if name.endswith((" as n", " as s")):
        ion = re.sub(r"^(nh3|ammonia)(?= as)", "nh4", name)[:-5]
        found = _named_symbol(ion) or _recognize_ion(ion, unit or "mg/L") or _REVERSE.get(ion)
        return found if _AS_ELEMENT.get(found, (None,))[0] == name[-5:] else None
    name = _IN_WATER_RE.sub("", name)
    name = re.sub(r"^tot(?:al)?[\s_]+(?:s|sul(?:f|ph)ur)$", "s", name)        # not the total of the oxides
    if place := _PLACE_RE.match(name):
        return "Latitude" if place[1] == "lat" else "Longitude"
    if named := _named_symbol(name):
        return named if unit or named not in NEEDS_UNIT else None
    if unit and unit.endswith("/L"):                             # "As_T", "Alk_HCO3"
        name = re.sub(r"^alk(?:alinity)?[\s_]+(?=hco3)|[\s_]+t(?:ot(?:al)?)?$", "", name)
    if re.match(r"(ec|(?:[flc]|(?:sp(?:ec(?:ific)?)?|field|lab)[\s_.]*)?cond\.?(?:uctance)?|conductivit[yeé]+)[\s_]*[(\[]?\s*[um]?s[/.\s]*[cm]*m(-1)?[)\]]?$", name):
        return "EC"                                              # "EC (µS/cm)"
    if corrected := re.match(r"(?:pb)?20[478](?:pb)?[\s_-]*corr(?:ected)?[\s_]*(?=(?:pb)?20\d|(?:u)?23\d)", name):   # for common lead
        rest = name[corrected.end():]
        ratio = recognize(rest)
        if ratio in _UPB.values() and not rest.endswith("age"):
            return ratio
    if probe := _ION_PROBE_RE.match(name):
        return _UPB.get(probe.groups())
    if (ratio := _UNDERSCORED_RE.match(name)) and ratio[3] == "ratio":
        return _UPB.get((ratio[1], ratio[2]))
    if hafnium := re.match(r"176(hf|lu)[_-]177hf(?:[\s_]ratio)?([\s_(]*(?:t|i|initial)\)?)?$", name):
        return "176Hf/177Hf" if hafnium[1] == "hf" else None if hafnium[2] else "176Lu/177Hf"
    if re.match(r"loi[\s_(@]*\d{3,4}\s*(?:°?\s*c)?\)?$", name):          # "LOI 1000", the temperature
        return "LOI"
    if grain := recognize_grain_age(re.sub(r"(?<=\d{3}u)c(?=_)", "", clean_text(raw))):
        return grain
    if final := _FINAL_RE.match(name):
        return _UPB.get(final.groups())
    if "/" in name and not recognize_level(raw):                 # "Sample/Spot"
        first = _REVERSE.get(name.split("/")[0].strip())
        return "Sample" if first == "Sample" else _recognize_isotope_ratio(name)
    if _AGE_RE.match(clean_text(raw)):
        return "Age"
    if level := recognize_level(raw):
        return level[0]
    if distance_factor(raw):
        return "Distance"
    if ion := _recognize_ion(name, unit):
        return ion
    if any(tok in name for tok in _REJECT_SUBSTR):
        return None
    if gas := _GAS_RE.match(name):
        name = gas[1] + gas[2]
    if line := _LINE_RE.match(name):
        name = line[1]
    if (method := _METHOD_RE.search(name)) and _REVERSE.get(re.sub(r"\s+", "", name[:method.start()])) not in (None, *_WORDS):
        name = name[:method.start()]
    key = re.sub(r"_(mean|median)$", "", re.sub(r"\s+", "", name))
    key = re.sub(r"^([a-z]{1,2})-(\d{2,3})$", r"\1\2", key)      # "Zr-90"
    key = re.sub(r"^\[([a-z]+)\]$", r"\1", key)                 # "[U]", a concentration
    if mass := re.fullmatch(r"([a-z]{1,2})\[(\d{1,3})\]", key):  # "As [75]"
        return _recognize_mass(mass[1] + mass[2]) if unit else None
    if key in _AMBIGUOUS:
        return None
    if unit not in (None, "wt%") and key in _ELEMENT_WORDS:
        return _ELEMENT_WORDS[key]
    if key == "se" and not ("Se" in str(raw) or unit and "se" in str(raw)):
        return None                                              # "SE", the standard error
    if key in _REVERSE:
        if _REVERSE[key] in ("H2O", "CO2", "TOC") and unit not in ("wt%", "g/kg", "ppm"):       # not the gas of a water, nor a flux
            return None
        said = _REVERSE[key] in ("S", "Hg") and re.search(r"\bconcentration\b", str(raw), re.I)       # what "Hg" alone does not say
        return _REVERSE[key] if unit or said or _REVERSE[key] not in NEEDS_UNIT else None
    hit = _recognize_laicpms(raw) or (_recognize_mass(key) if unit else None)
    if hit:
        return hit
    # "SiO[2]", "SiO_2"
    formula = re.sub(r"(?<=[a-z])[\[_](\d)\]?", r"\1", key)
    for oxide in (formula, _FOOTNOTE_RE.sub("", formula)):
        if _REVERSE.get(oxide) in OXIDES | {"LOI", "eNd"}:
            return _REVERSE[oxide]
    if key in TRACE_OXIDES:
        return TRACE_OXIDES[key][0]
    close = get_close_matches(key, _WORD_ALIASES, n=1, cutoff=0.82)
    if close and _REVERSE[close[0]] == "Total" and set(key) - set("totalesum%w"):
        return None                                              # "TotalHf", a signal, and "TotAlk"
    return _REVERSE[close[0]] if close else None


# "NA" is also what R writes for no name, "CO" a gas and "MO" the organic matter (matière organique, matéria orgânica)
_ALSO_WORDS = {"NA": {"MG", "CA", "AL", "FE", "SI", "MN", "TI", "CL", "LI"}, "CO": set(), "MO": set()}
_METALS_IN_CAPITALS = {"CU", "ZN", "NI", "PB", "CR", "CD", "SR", "ZR", "RB", "BA"}
_NORM = {"ab", "an"}


def not_elements(columns) -> list[str]:
    """The headers that look like an element and are something else, by the company they keep."""
    names = {c: re.sub(r"\.\d+$", "", str(c)).strip() for c in columns}
    symbols = {c: found[0] for c, name in names.items() if (found := re.match(r"[A-Z]{2}(?![A-Za-z0-9])", name))}
    others = set(symbols.values())
    out = []
    for c, symbol in symbols.items():
        if symbol in _ALSO_WORDS and recognize(names[c]) in ("Na", "Co", "Mo"):
            organic = symbol == "MO" and split_unit(names[c])[1] in ("wt%", "g/kg")
            if organic or not others & (_ALSO_WORDS[symbol] | _METALS_IN_CAPITALS):
                out.append(c)
    if _NORM <= {name.lower() for name in names.values()}:              # orthoclase, beside albite and anorthite
        out += [c for c, name in names.items() if name == "Or"]
    return out


def recognize_dataframe(df) -> dict[str, str | None]:
    """
    Given a pandas DataFrame, return a dict mapping each column → canonical name.
    Unrecognized columns map to None.
    """
    return {col: recognize(col) for col in df.columns}
