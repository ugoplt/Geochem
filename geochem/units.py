"""
Concentration units: read them from headers and cells, convert between them.

Every value handed to the diagrams is in the canonical unit of its column:
wt% for oxides, ppm for elements.
"""
from __future__ import annotations

import re
import unicodedata

TO_PPM = {"wt%": 1e4, "g/kg": 1e3, "ppm": 1.0, "ppb": 1e-3, "ppt": 1e-6,
          # of water, where a liter is a kilogram; seawater is 3 % heavier
          "g/L": 1e3, "mg/L": 1.0, "µg/L": 1e-3, "ng/L": 1e-6}

# Molar mass of what waters are analysed for, in g/mol, and charge of the ions
IONS = {
    "Ca": (40.078, 2), "Mg": (24.305, 2), "Na": (22.990, 1), "K": (39.098, 1), "NH4": (18.039, 1),
    "HCO3": (61.016, -1), "CO3": (60.008, -2), "SO4": (96.06, -2), "Cl": (35.45, -1), "NO3": (62.004, -1),
    "NO2": (46.005, -1), "F": (18.998, -1), "Br": (79.904, -1), "Sr": (87.62, 2), "Ba": (137.327, 2), "Li": (6.94, 1),
}
_NEUTRAL = {"Si": 28.085, "Fe": 55.845, "Mn": 54.938, "Al": 26.982, "B": 10.81}

# Amounts: {unit: millimoles, or milliequivalents, per liter}
AMOUNTS = {"meq/L": 1.0, "mmol/L": 1.0, "µmol/L": 1e-3}
UNITS = (*TO_PPM, *AMOUNTS)

# Spellings, once lowercased, with spaces and dots removed and "µ" written "u"
_SPELLINGS = {
    "wt%": ("wt%", "%wt", "wt", "%", "pct", "wtpct", "wt_percent", "wt_pct", "wtpercent", "weight%", "mass%", "weightpercent", "masspercent", "%m/m", "g/100g", "percent",
            "perc", "wtperc", "wt_perc", "weightperc", "massperc", "ox%", "oxide%", "oxidepercent", "oxidepercents", "elementalpercent", "elementalpercents", "wt%oxide", "wt%ox", "m/m%", "%w/w", "%masse", "%massique", "%pds", "%poids"),
    "g/kg": ("g/kg", "mg/g", "g_per_kg", "mg_per_g"),
    "ppm": ("ppm", "mg/kg", "ug/g", "g/t", "mg_per_kg", "ug_per_g", "g_per_t"),
    "ppb": ("ppb", "ng/g", "ug/kg", "mg/t", "ug_per_kg", "microg_per_kg", "ng_per_g"),
    "ppt": ("ppt", "pg/g", "ng/kg", "ng_per_kg"),
    "g/L": ("g/l", "gl-1"), "mg/L": ("mg/l", "mgl", "mgl-1", "mg_l", "mg_per_l", "ug/ml", "ugml-1"),
    "µg/L": ("ug/l", "ugl", "ugl-1", "ug_l", "ug_per_l", "mkg/l", "mcg/l", "ng/ml", "ngml-1"), "ng/L": ("ng/l", "ngl", "ngl-1", "pg/ml", "pgml-1"),
    "meq/L": ("meq/l", "meql-1", "meq_l"), "mmol/L": ("mmol/l", "mmoll-1"), "µmol/L": ("umol/l", "umoll-1"),
}
_UNIT_OF = {s: unit for unit, spellings in _SPELLINGS.items() for s in spellings}

_BRACKETED = re.compile(r"\s*[(\[]([^()\[\]]*)[)\]]")
_TOKEN = (r"mass\s*%|ox(?:ide)?\s*%|(?:oxide|elemental)\s+percents?|wt\.?\s*%\s*ox(?:ide)?|m/m\s*%|%\s*(?:masse|massique|pds|poids|m/m|w/w)|(?:wt|weight|mass)[_\s]?perc(?:ent)?|perc(?:ent)?|wt[_\s]?pct|(?:mg|ug|microg|ng|g)_per_(?:kg|g|t|l)|[mun]gl(?!-)|m[kc]g/l|wt\.?\s*%|%\s*wt|wt|%|pct|ppm|ppb|ppt|"
          r"g/100\s*g|(?:g|mg|ug|ng|meq|mmol|umol)(?:/l|[\s.]l-1)|[unp]g/ml|g/kg|mg/g|mg/kg|ug/kg|ng/kg|ug/g|ng/g|pg/g|mg/t|g/t")
# after a separator ("Sr_ppm", "Mg24_ppm_mean"), or glued for unambiguous ones ("SiO2%")
_TRAILING = re.compile(rf"(?:[\s_,;-]+({_TOKEN})|(wt\.?\s*%|%|ppm|ppb))(?:[\s_](?:mean|median|avg|average|moy(?:enne)?))?$")
# "SiO2_%_ME_XRF26", "Dy_ppm_MS61L_REE": the code of the method, as ALS writes it
_LAB_METHOD = re.compile(r"([\s_](?:%|pct|ppm|ppb|ppt))[\s_]+(?:[a-z]{1,4}[\s_-]+)?(?:\d?(?:xrf|icp|ms|aa|gra|vol|og|acd|ir)\d+[a-z]{0,3}|ogree|p?xrf|icp[-_]?(?:ms|oes|aes)?|inaa)(?:_ree)?$")
# "Ag_ppm_ICPOES_MS", "Al2O3_pctWDXRF", "Ca_pct_AES_ST", "Au_ppb_NiS-FA-INAA", as the USGS writes it. Not "Ag_ppm_MS_AR_P", partly dissolved by aqua regia
_SURVEY_METHOD = re.compile(r"([\s_](?:%|(?:wt[\s_]?)?(?:pct|perc(?:ent)?)|wt\s?%|ppm|ppb|ppt))(?:[\s_]+(?:[a-z]{1,2}[\s_])?|(?=(?:wd|ed)xrf))"
                            r"(?:(?:la[-_]?)?icp[-_]?(?:ms|oes|aes)(?:[-_]ms)?(?:[-_]\d{1,2})?|(?:wd|ed)-?xrf|wdx|edx|epma|hg-?aas|cv-?a[af]s|aas|ise|titr|grav|ir"
                            r"|(?:nis[-_])?fa(?:[-_](?:icp(?:[-_]?ms)?|inaa|aas?))?|(?:ms|aes)_(?:st|fuse))$")
# "Ag_ICP49_ppm", "AgICPppm", "AuFAppb"
_METHOD_BETWEEN = re.compile(r"^([a-z]{1,2})[\s_]?(?:icp\d{0,2}|fa)[\s_]?(ppm|ppb|pct|percent)$")
# "Li /ppm", "SO4 / mg L-1": a quantity divided by its unit
_DIVIDED = re.compile(r"(?<=[^\s/])\s*/\s*(ppm|ppb|ppt|wt\.?\s*%|%|(?:[mun]?g|meq|[mu]?mol)/(?:l|kg|g|t))$")
# "Al_by_fusion", "Na by multi-acid": how the sample was dissolved or measured
_BY_METHOD = re.compile(r"(?<=[a-z\d)])[\s_]+by[\s_]+(?:(?:lithium|sodium|na2o2)?[\s_]*(?:borate|peroxide)?[\s_]*fusion|(?:multi|four|4|three|3)[\s_-]*acids?|aqua[\s_-]*regia|cvaas?"
                        r"|p?xrf|icp[-_]?(?:ms|oes|aes)|inaa|aas|fire[\s_-]*assay)$")
# "Fe_ppm_m57", of iolite: "57fe_ppm"
_ISOTOPE_LAST = re.compile(r"^([a-z]{1,2})((?:_[a-z%]+)?)_m(\d{1,3})$")
# "%Fe", "Weight% SiO2" of CAMECA, "Wt: SiO2", and "ppm U" of SQUID
_LEADING = re.compile(r"^(?:(wt\.?\s*%|(?:weight|mass)[\s_]*(?:%|percent)|%|wt(?=[\s_:]+(?:[a-z]{1,2}\d?o\d?|loi)\b))[\s_:]*|(ppm|ppb|ppt|[mun]g/k?g)[\s_]+)(?=\S)")
_ELEMENTS = ("ac ag al ar as au b ba be bi br c ca cd ce cl co cr cs cu dy er eu f fe ga gd ge h he hf hg ho i in ir k kr la li lu mg mn mo n na nb nd ne ni o os p pa pb "
             "pd pr pt ra rb re rh rn ru s sb sc se si sm sn sr ta tb te th ti tl tm u v w xe y yb zn zr").split()
# "zr", "fe2o3t", "zr90", "90 -> 90 zr [ no gas ]", "zr (343.823 nm)": one content, and nothing else
_CONTENT = re.compile(rf"(?:\d{{1,3}}\s*(?:->\s*\d{{1,3}}\s*)?)?(?:{'|'.join(_ELEMENTS)})(?:\d?o\d?(?:\(?t(?:ot(?:al)?)?\)?)?)?(?:\s*-?\s*\d{{2,3}})?"
                      r"(?:\s*[\[(][^\[\]()]*[\])])*(?:\s*\d{3}[.,]\d{2,4}(?:\s*nm)?)?(?:\s*[\[({][^\[\](){}]*[\])}])*")
_AVERAGE = r"(?:conc(?:entrations?)?|average|avg|mean|median|moy(?:enne)?|m[eé]diane?|teneurs?|values?|valeurs?)\.?"
# "zr conc. mean", "zn_icp", "mg, filtered"
_SAID_AFTER = re.compile(rf"(?:[\s_]+(?:{_AVERAGE}|icp(?:[-_]?(?:ms|oes|aes))?|p?xrf|epma|edx|eds)|,\s*(?:un)?filtr?er?ed)+$")
# "mean zr", "concentration of zr", "teneur moyenne en zr", "m_zr" beside a unit
_SAID_BEFORE = re.compile(rf"(?:(?:{_AVERAGE}|approx(?:imate|\.)?|(?:wd|ed|p)?xrf|icp(?:[-_]?(?:ms|oes|aes))?)[\s_]+)+(?:(?:of|en|de|in)\s+)?")
# "w%(si)", "ox%(si)" of a CAMECA
_OF = re.compile(r"(w|ox)\s*%\s*\(([a-z]{1,2})\)$")
_OXIDE_OF = {"si": "sio2", "ti": "tio2", "zr": "zro2", "al": "al2o3", "cr": "cr2o3", "v": "v2o3", "fe": "feo", "mn": "mno", "mg": "mgo", "ca": "cao", "ni": "nio", "zn": "zno",
             "co": "coo", "ba": "bao", "sr": "sro", "na": "na2o", "k": "k2o", "p": "p2o5", "nb": "nb2o5", "ta": "ta2o5", "la": "la2o3", "ce": "ce2o3", "nd": "nd2o3", "y": "y2o3",
             "th": "tho2", "u": "uo2"}
# "ng g⁻¹", "mg.kg-1", "µg·L−1", "mg kg^-1"
_POWER = re.compile(r"(?<![a-z])([munp]?g|meq|[mu]mol)[\s.·•⋅∙*_]*(kg|g|t|ml|l)\s*\^?\s*[-−–‐‑]\s*1(?!\d)")


# "milligrams per liter", "parts per billion"
_IN_FULL = re.compile(r"(?<![a-z])(?:(milli|micro|nano|pico)?(gram|mole|equivalent)s?[\s_]+per[\s_]+(kilogram|gram|liter|litre|ton)(?:ne)?s?|parts[\s_]+per[\s_]+([mbt])[a-z]+)(?![a-z])")
# "mg/L as HCO3", what the column is about anyway. As N, or as CaCO3, is another number
_AS_ITSELF = re.compile(r"\s+as\s+(?:hco3|no3|so4)$")


# "[µM]", "mM": the capital says that it is not a length
_MOLAR = re.compile(r"(?<![A-Za-z\d])([\u03bc\u00b5um])M(?![A-Za-z\d])")


def _abbreviated(m) -> str:
    if m[4]:
        return "pp" + m[4]
    prefix = {"milli": "m", "micro": "u", "nano": "n", "pico": "p", None: ""}[m[1]]
    return prefix + {"gram": "g", "mole": "mol", "equivalent": "eq"}[m[2]] + "/" + {"kilogram": "kg", "gram": "g", "ton": "t"}.get(m[3], "l")


def clean_text(text) -> str:
    """Lowercase, plain digits for ₂ and ⁸⁷, one single way to write "µ"."""
    s = _MOLAR.sub(r"\1mol/l", unicodedata.normalize("NFKC", str(text)).strip()).lower()
    # "µ" and the open "ɛ" of phonetics, typed for the Greek "ε"
    s = s.replace("\u03bc", "u").replace("\u00b5", "u").replace("\u025b", "\u03b5")
    if "per" in s:
        s = _IN_FULL.sub(_abbreviated, s)
    return _POWER.sub(r"\1/\2", s)


def parse_unit(text) -> str | None:
    """'mg/kg' → 'ppm', '(wt. %)' → 'wt%', anything else → None."""
    return _UNIT_OF.get(re.sub(r"[\s.()\[\]]", "", _AS_ITSELF.sub("", clean_text(text))))


def of_something_else(text) -> bool:
    """True for "mg/L as N" and "mg/L as CaCO3"."""
    unit, basis, _ = clean_text(text).partition(" as ")
    return bool(basis) and parse_unit(text) is None and parse_unit(unit) is not None


def written_unit(text) -> str | None:
    """The unit as a figure writes it, whatever its spelling: 'ug g-1' → 'µg/g', '%' → 'wt%'."""
    unit = parse_unit(text)
    s = re.sub(r"[\s.()\[\]]", "", clean_text(text)).replace("_per_", "/").replace("microg", "ug")
    weights = re.fullmatch(r"([munp]?g)/(kg|g|t)", s)
    return f"{weights[1].replace('u', 'µ')}/{weights[2]}" if unit and weights else unit


def unit_in(header) -> str | None:
    """The unit of a header, as written_unit() writes it: 'Hg (ng/g)' → 'ng/g', where split_unit() says 'ppb'."""
    return written_unit(_split(_spelled(header))[1] or "")


# "Alkalinity (mg/L as CaCO3)", "Alk (as HCO3) mg/L"
_ALKALINITY = re.compile(r"(?:(?:total|field|lab)[\s_]*)?alk(?:alinity)?(?=[\s_,(\[])(.*)$")
_BASIS = re.compile(r"(?:[\s_(]+as)?[\s_(]+(hco3|caco3)(?![a-z0-9])")

# "NO3-N (mg/L)", "Nitrate (mg/L as N)", "SO4-S": the mass of the nitrogen, or of the sulfur, alone
_ION_NAME = re.compile(r"(?:nitrate|nitrite|ammonium|ammonia|sul(?:f|ph)ate)s?|no[23]|nh[34]|so4")
_AS_ELEMENT = re.compile(r"[\s_]as[\s_]+([ns])(?![a-z0-9])|^(?:[-\s_](?=n)|-)([ns])(?![a-z0-9])|^-?\s*\(([ns])\)")


def _content(name: str, unit: str | None) -> str:
    """'zr conc. mean', 'mean zr' → 'zr'. The name as it is when what is left is not a content."""
    if _CONTENT.fullmatch(name):
        return name
    bare = re.sub(r"\s*\|\s*([a-z0-9]+)(?=\s|$)", r" (\1)", name)            # "90zr | ked concentration"
    bare = _SAID_BEFORE.sub("", _SAID_AFTER.sub("", bare), count=1) if not _CONTENT.fullmatch(bare) else bare
    if unit and bare.startswith("m_"):
        bare = bare[2:]
    return bare if _CONTENT.fullmatch(bare) else name


def is_content(name: str) -> bool:
    """True for 'zr', 'zr (ppm)' and 'mean sio2', False for 'rock' or 'zr/hf'."""
    return bool(_CONTENT.fullmatch(split_unit(name)[0]))


# "li7(lr)", "as75_hr_conc", of an Element 2 or XR: the resolution of the mass spectrometer
_RESOLUTION = re.compile(r"^([a-z]{1,2}\d{1,3})(?:\s*\([lmh]r\)|_[lmh]r(?=[\s_(]|$))(?:_conc)?")


def _spelled(header) -> str:
    """The mass before the symbol, the oxide of 'Ox%(Si)' by its name."""
    text = _RESOLUTION.sub(r"\1", _ISOTOPE_LAST.sub(r"\3\1\2", clean_text(header)))
    if of := _OF.match(text):
        return f"{of[2] if of[1] == 'w' else _OXIDE_OF.get(of[2], text)} (wt%)"
    return text


def split_unit(header) -> tuple[str, str | None]:
    """'Sr (mg/kg)' → ('sr', 'ppm'); 'Fe2O3(T)' → ('fe2o3(t)', None)."""
    if alkalinity := _ALKALINITY.match(clean_text(header)):
        basis = _BASIS.search(alkalinity[1])
        unit = parse_unit(re.sub(r"[_,\s]", "", _BASIS.sub("", alkalinity[1])))
        if unit and (basis or unit == "meq/L"):
            return f"alkalinity as {basis[1] if basis else 'hco3'}", unit
    text = re.sub(r"^(so4|po4)\s*=", r"\1", clean_text(header))                     # "SO4=", its two charges
    if ion := _ION_NAME.match(text):
        rest = ion.string[ion.end():]
        if basis := _AS_ELEMENT.search(rest):
            name, unit = _split(ion[0] + rest[:basis.start()] + rest[basis.end():])
            return f"{name} as {basis[1] or basis[2] or basis[3]}", parse_unit(unit or "")
    name, unit = _split(_spelled(text))
    return _content(_ISOTOPE_LAST.sub(r"\3\1\2", name), unit), parse_unit(unit or "")


def names_a_method(header) -> bool:
    """True for "SiO2_%_ME_XRF26" and "Zr_ICPMS"."""
    return bool(_LAB_METHOD.search(clean_text(header)) or _SURVEY_METHOD.search(clean_text(header)) or _BY_METHOD.search(clean_text(header)) or re.search(r"[_\s(](?:icp[-_]?(?:ms|oes|aes)?|p?xrf|inaa)\)?$", _split(clean_text(header))[0]))


def _split(s: str) -> tuple[str, str | None]:
    """What is before and after the unit, and the unit as it is written."""
    s = _BY_METHOD.sub("", _SURVEY_METHOD.sub(r"\1", _LAB_METHOD.sub(r"\1", s)))
    if (between := _METHOD_BETWEEN.match(s)) and between[1] in _ELEMENTS:
        return between[1], between[2]
    s = _DIVIDED.sub(r" (\1)", s)
    if s.endswith("_mass"):                      # mass %, beside the atomic %
        return s.removesuffix("_mass"), "wt%"
    for m in _BRACKETED.finditer(s):
        if parse_unit(m.group(1)):
            return (s[:m.start()] + s[m.end():]).strip(" _"), m.group(1)
    m = _TRAILING.search(s) or _LEADING.search(s)
    if m and m.group(0) != s:
        return (s[:m.start()] + s[m.end():]).strip(), next(g for g in m.groups() if g)
    return s, None


def factor(unit: str | None, target: str | None, name: str | None = None) -> float | None:
    """
    Multiplier from `unit` to `target`; 1 when either is not a concentration. None for an
    amount ("meq/L") of something whose mass, or charge, is not known.
    """
    if unit in AMOUNTS:
        mass, charge = IONS.get(name, (_NEUTRAL.get(name), None))
        if mass is None or unit == "meq/L" and charge is None:
            return None
        return AMOUNTS[unit] * mass / (abs(charge) if unit == "meq/L" else 1) / TO_PPM.get(target, 1.0)
    if unit not in TO_PPM or target not in TO_PPM:
        return 1.0
    return TO_PPM[unit] / TO_PPM[target]
