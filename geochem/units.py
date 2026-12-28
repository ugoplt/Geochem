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
    "wt%": ("wt%", "%wt", "wt", "%", "pct", "wtpct", "wt_percent", "wt_pct", "wtpercent", "weight%", "mass%", "weightpercent", "masspercent", "%m/m", "g/100g", "percent"),
    "g/kg": ("g/kg", "mg/g", "g_per_kg", "mg_per_g"),
    "ppm": ("ppm", "mg/kg", "ug/g", "g/t", "mg_per_kg", "ug_per_g", "g_per_t"),
    "ppb": ("ppb", "ng/g", "ug/kg", "mg/t", "ug_per_kg", "microg_per_kg", "ng_per_g"),
    "ppt": ("ppt", "pg/g", "ng/kg", "ng_per_kg"),
    "g/L": ("g/l", "gl-1"), "mg/L": ("mg/l", "mgl", "mgl-1", "mg_l", "mg_per_l"),
    "µg/L": ("ug/l", "ugl", "ugl-1", "ug_l", "ug_per_l", "mkg/l", "mcg/l"), "ng/L": ("ng/l", "ngl", "ngl-1"),
    "meq/L": ("meq/l", "meql-1", "meq_l"), "mmol/L": ("mmol/l", "mmoll-1"), "µmol/L": ("umol/l", "umoll-1"),
}
_UNIT_OF = {s: unit for unit, spellings in _SPELLINGS.items() for s in spellings}

_BRACKETED = re.compile(r"\s*[(\[]([^()\[\]]*)[)\]]")
_TOKEN = (r"(?:wt|weight|mass)[_\s]?percent|percent|wt[_\s]?pct|(?:mg|ug|microg|ng|g)_per_(?:kg|g|t|l)|[mun]gl(?!-)|m[kc]g/l|wt\.?\s*%|%\s*wt|wt|%|pct|ppm|ppb|ppt|"
          r"g/100\s*g|(?:g|mg|ug|ng|meq|mmol|umol)(?:/l|[\s.]l-1)|g/kg|mg/g|mg/kg|ug/kg|ng/kg|ug/g|ng/g|pg/g|mg/t|g/t")
# after a separator ("Sr_ppm", "Mg24_ppm_mean"), or glued for unambiguous ones ("SiO2%")
_TRAILING = re.compile(rf"(?:[\s_,;-]+({_TOKEN})|(wt\.?\s*%|%|ppm|ppb))(?:_(?:mean|median))?$")
# "SiO2_%_ME_XRF26", "Dy_ppm_MS61L_REE": the code of the method, as ALS writes it
_LAB_METHOD = re.compile(r"([\s_](?:%|pct|ppm|ppb|ppt))[\s_]+(?:[a-z]{1,4}[\s_-]+)?(?:\d?(?:xrf|icp|ms|aa|gra|vol|og|acd|ir)\d+[a-z]{0,3}|ogree|p?xrf|icp[-_]?(?:ms|oes|aes)?|inaa)(?:_ree)?$")
# "Al_by_fusion", "Na by multi-acid": how the sample was dissolved or measured
_BY_METHOD = re.compile(r"(?<=[a-z\d)])[\s_]+by[\s_]+(?:(?:lithium|sodium|na2o2)?[\s_]*(?:borate|peroxide)?[\s_]*fusion|(?:multi|four|4|three|3)[\s_-]*acids?|aqua[\s_-]*regia|cvaas?"
                        r"|p?xrf|icp[-_]?(?:ms|oes|aes)|inaa|aas|fire[\s_-]*assay)$")
# "Fe_ppm_m57", of iolite: "57fe_ppm"
_ISOTOPE_LAST = re.compile(r"^([a-z]{1,2})((?:_[a-z%]+)?)_m(\d{1,3})$")
# "%Fe", "Weight% SiO2" of CAMECA, "Wt: SiO2", and "ppm U" of SQUID
_LEADING = re.compile(r"^(?:(wt\.?\s*%|(?:weight|mass)[\s_]*(?:%|percent)|%|wt(?=[\s_:]+(?:[a-z]{1,2}\d?o\d?|loi)\b))[\s_:]*|(ppm|ppb|ppt|[mun]g/k?g)\s+)(?=\S)")
# "ng g⁻¹", "mg.kg-1", "µg·L−1", "mg kg^-1"
_POWER = re.compile(r"(?<![a-z])([munp]?g|meq|[mu]mol)[\s.·•⋅∙*_]*(kg|g|t|l)\s*\^?\s*[-−–‐‑]\s*1(?!\d)")


# "milligrams per liter", "parts per billion"
_IN_FULL = re.compile(r"(?<![a-z])(?:(milli|micro|nano|pico)?(gram|mole|equivalent)s?[\s_]+per[\s_]+(kilogram|gram|liter|litre|ton)(?:ne)?s?|parts[\s_]+per[\s_]+([mbt])[a-z]+)(?![a-z])")
# "mg/L as HCO3", what the column is about anyway. As N, or as CaCO3, is another number
_AS_ITSELF = re.compile(r"\s+as\s+(?:hco3|no3|so4)$")


def _abbreviated(m) -> str:
    if m[4]:
        return "pp" + m[4]
    prefix = {"milli": "m", "micro": "u", "nano": "n", "pico": "p", None: ""}[m[1]]
    return prefix + {"gram": "g", "mole": "mol", "equivalent": "eq"}[m[2]] + "/" + {"kilogram": "kg", "gram": "g", "ton": "t"}.get(m[3], "l")


def clean_text(text) -> str:
    """Lowercase, plain digits for ₂ and ⁸⁷, one single way to write "µ"."""
    s = unicodedata.normalize("NFKC", str(text)).strip().lower()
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
    return written_unit(_split(_ISOTOPE_LAST.sub(r"\3\1\2", clean_text(header)))[1] or "")


# "Alkalinity (mg/L as CaCO3)", "Alk (as HCO3) mg/L"
_ALKALINITY = re.compile(r"(?:(?:total|field|lab)[\s_]*)?alk(?:alinity)?(?=[\s_,(\[])(.*)$")
_BASIS = re.compile(r"(?:[\s_(]+as)?[\s_(]+(hco3|caco3)(?![a-z0-9])")

# "NO3-N (mg/L)", "Nitrate (mg/L as N)", "SO4-S": the mass of the nitrogen, or of the sulfur, alone
_ION_NAME = re.compile(r"(?:nitrate|nitrite|ammonium|ammonia|sul(?:f|ph)ate)s?|no[23]|nh[34]|so4")
_AS_ELEMENT = re.compile(r"[\s_]as[\s_]+([ns])(?![a-z0-9])|^(?:[-\s_](?=n)|-)([ns])(?![a-z0-9])")


def split_unit(header) -> tuple[str, str | None]:
    """'Sr (mg/kg)' → ('sr', 'ppm'); 'Fe2O3(T)' → ('fe2o3(t)', None)."""
    if alkalinity := _ALKALINITY.match(clean_text(header)):
        basis = _BASIS.search(alkalinity[1])
        unit = parse_unit(re.sub(r"[_,\s]", "", _BASIS.sub("", alkalinity[1])))
        if unit and (basis or unit == "meq/L"):
            return f"alkalinity as {basis[1] if basis else 'hco3'}", unit
    if ion := _ION_NAME.match(clean_text(header)):
        rest = ion.string[ion.end():]
        if basis := _AS_ELEMENT.search(rest):
            name, unit = _split(ion[0] + rest[:basis.start()] + rest[basis.end():])
            return f"{name} as {basis[1] or basis[2]}", parse_unit(unit or "")
    name, unit = _split(_ISOTOPE_LAST.sub(r"\3\1\2", clean_text(header)))
    return _ISOTOPE_LAST.sub(r"\3\1\2", name), parse_unit(unit or "")


def names_a_method(header) -> bool:
    """True for "SiO2_%_ME_XRF26" and "Zr_ICPMS"."""
    return bool(_LAB_METHOD.search(clean_text(header)) or _BY_METHOD.search(clean_text(header)) or re.search(r"[_\s(](?:icp[-_]?(?:ms|oes|aes)?|p?xrf|inaa)\)?$", _split(clean_text(header))[0]))


def _split(s: str) -> tuple[str, str | None]:
    """What is before and after the unit, and the unit as it is written."""
    s = _BY_METHOD.sub("", _LAB_METHOD.sub(r"\1", s))
    if s.endswith("_mass"):                      # mass %, beside the atomic %
        return s.removesuffix("_mass"), "wt%"
    for m in _BRACKETED.finditer(s):
        if parse_unit(m.group(1)):
            return (s[:m.start()] + s[m.end():]).strip(), m.group(1)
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
