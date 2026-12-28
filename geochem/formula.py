"""
What an axis shows, typed as it would be written: "SiO2", "Na2O + K2O", "La/Yb", "(La/Yb)N",
"10000*Ga/Al", "Mg#", "Eu/Eu*".

A name is a column of the table, an element found from its oxide (or the other way round), the
total iron or one of the indices below. N after a name or a bracket divides by the chondrite.
Nothing typed is ever executed: the text is read here, one sign after the other.
"""
from __future__ import annotations

import re
import unicodedata
from typing import NamedTuple

import numpy as np
import pandas as pd

from .aliases import ALIASES, BEST_AGE, UPB_AGES
from .iron import total_fe2o3, total_feo
from .norm import MINERALS, NEEDED, cipw
from .recognizer import COMPANIONS, METADATA, _canonical_unit, _coerce_numeric

LONGEST = 200

_O = 15.999
_METALS = {"Si": 28.085, "Ti": 47.867, "Al": 26.982, "Fe": 55.845, "Mn": 54.938, "Mg": 24.305, "Ca": 40.078,
           "Na": 22.990, "K": 39.098, "P": 30.974, "Cr": 51.996, "Ni": 58.693}
# {oxide: (its metal, ppm of metal for 1 wt%, molar mass)}
_OXIDES = {}
for _name in ("SiO2", "TiO2", "Al2O3", "MnO", "MgO", "CaO", "Na2O", "K2O", "P2O5", "Cr2O3", "NiO", "FeO", "Fe2O3"):
    _metal, _n, _o = re.fullmatch(r"([A-Z][a-z]?)(\d?)O(\d?)", _name).groups()
    _mass = int(_n or 1) * _METALS[_metal] + int(_o or 1) * _O
    _OXIDES[_name] = _metal, 1e4 * int(_n or 1) * _METALS[_metal] / _mass, _mass


class FormulaError(ValueError):
    """kind: "empty", "long", "unknown", "missing", "end", "bracket", "sign", "units", "chondrite", "constant",
    and for a figure of several formulas "corners" (units that differ) or "together" (no sample has them all)."""

    def __init__(self, kind: str, message: str, what: str = ""):
        super().__init__(message)
        self.kind, self.what = kind, what


class Read(NamedTuple):
    values: pd.Series
    label: str                 # of the axis, with its unit
    unit: str | None           # "" for a ratio, None when it is not known
    name: str                  # the label without the unit


# ── What a name stands for ──────────────────────────────────────────────────────

def _moles(df, oxide):
    return df[oxide] / _OXIDES[oxide][2]


def _mg_number(df):
    magnesium, iron = _moles(df, "MgO"), total_feo(df) / _OXIDES["FeO"][2]
    return 100 * magnesium / (magnesium + iron)


def _saturation(df):
    from .diagrams.major import alumina_saturation
    return alumina_saturation(df)


def _europium(df):
    from .diagrams.ree import eu_ratio
    return eu_ratio(df)


def _weathering(df):
    from .diagrams.sediments import cia
    return cia(df)


def _alteration(df):
    from .diagrams.sediments import alteration_indices
    return alteration_indices(df)


def _cerium(df):
    from .diagrams.normalization import CHONDRITE_MCDONOUGH1995 as norm
    return df["Ce"] / norm["Ce"] / np.sqrt(df["La"] / norm["La"] * df["Pr"] / norm["Pr"])


# {index: (what it needs, how)}; "iron" is any column of iron
INDICES = {
    "Mg#": (("MgO", "iron"), _mg_number),
    "A/CNK": (("Al2O3", "CaO", "Na2O", "K2O"), lambda df: _saturation(df)[0]),
    "A/NK": (("Al2O3", "CaO", "Na2O", "K2O"), lambda df: _saturation(df)[1]),
    "Eu/Eu*": (("Eu", "Sm", "Gd"), _europium),
    "CIA": (("Al2O3", "CaO", "Na2O", "K2O"), _weathering),
    "AI": (("MgO", "K2O", "Na2O", "CaO"), lambda df: _alteration(df)[0]),
    "CCPI": (("MgO", "K2O", "Na2O", "CaO", "iron"), lambda df: _alteration(df)[1]),
    "Ce/Ce*": (("Ce", "La", "Pr"), _cerium),
}
# {name to type: normative mineral}, in wt%: "Q_norm"
NORM = {f"{name}_norm": name for name in MINERALS}


def _has(df, name) -> bool:
    return total_feo(df) is not None if name == "iron" else name in df.columns


def _column(df, name) -> tuple[pd.Series, str | None] | None:
    """The values of a name and their unit, None when the table does not give it."""
    if name in INDICES:
        needed, how = INDICES[name]
        try:
            return (how(df), "") if all(_has(df, n) for n in needed) else None
        except ValueError:                         # columns without any value
            return None
    if name in NORM and name not in df.columns:
        if not all(_has(df, n) for n in (*NEEDED, "iron")):
            return None
        return cipw(df)[NORM[name]], "wt%"
    if name in ("FeOT", "Fe2O3T") and _has(df, "iron"):
        return (total_feo if name == "FeOT" else total_fe2o3)(df), "wt%"
    water = "mg/L" if df.attrs.get("water") else "ppm"
    if name in df.columns:
        values = df[name]
        if name not in ALIASES and name not in UPB_AGES:
            if not pd.api.types.is_numeric_dtype(values):
                values = _coerce_numeric(values, file_comma="decimal")
            return values, None
        unit = "Ma" if name in ("Age", BEST_AGE, *UPB_AGES) else None if name in METADATA else _canonical_unit(name)
        return values, {"ratio": "", "ppm": water}.get(unit, unit)
    if name == "Fe" and _has(df, "iron"):
        return total_feo(df) * _OXIDES["FeO"][1], "ppm"
    for oxide, (metal, ppm, _) in _OXIDES.items():
        if name == metal and oxide in df.columns:
            return df[oxide] * ppm, "ppm"
        if name == oxide and metal in df.columns and metal != "Fe" and not df.attrs.get("water"):
            return df[metal] / ppm, "wt%"
    return None


def names_of(df: pd.DataFrame) -> list[str]:
    """What a formula on this table can hold: its columns of numbers, then what is found from them."""
    def numbers(name):
        if name in COMPANIONS or pd.api.types.is_bool_dtype(df[name]):
            return False
        if pd.api.types.is_numeric_dtype(df[name]):
            return df[name].notna().any()
        if name in ALIASES:
            return False
        given = df[name].notna().sum()
        return bool(given) and _coerce_numeric(df[name], file_comma="decimal").notna().sum() > 0.5 * given

    from .diagrams.fertility import is_mineral

    own = [c for c in df.columns if numbers(c)]
    more = ["FeOT", *INDICES, *_METALS, *_OXIDES]
    if all(_has(df, n) for n in (*NEEDED, "iron")) and not df.attrs.get("water") and not is_mineral(df):
        norm = cipw(df)
        more += [n for n, mineral in NORM.items() if norm[mineral].max() > 0]
    return own + [n for n in more if n not in own and (found := _column(df, n)) is not None and found[0].notna().any()]


def _in_print(name: str) -> str:
    """'SiO2' → 'SiO$_2$', '87Sr/86Sr' → '$^{87}$Sr/$^{86}$Sr'."""
    if name in ("eNd", "eSr", "eHf"):
        return "ε" + name[1:]
    if name in ("FeOT", "Fe2O3T"):
        return "FeO$_T$" if name == "FeOT" else "Fe$_2$O$_{3T}$"
    if name in NORM:
        return f"{NORM[name]} (norm)"
    if name in INDICES or name not in ALIASES and name not in _OXIDES:
        return name.replace("$", r"\$")
    text = re.sub(r"(?<![A-Za-z\d])(\d{2,3})(?=[A-Z])", r"$^{\1}$", name)
    return re.sub(r"(?<=[A-Za-z])(\d)", r"$_\1$", text) if text == name else text


# ── Reading ─────────────────────────────────────────────────────────────────────

_SIGNS = str.maketrans({"×": "*", "·": "*", "⋅": "*", "∗": "*", "÷": "/", "−": "-", "–": "-", "ε": "e", "[": "(", "]": ")"})
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?")
_WORD = re.compile(r"[^\s+\-*/()]+")
_NORMALIZED = re.compile(r"_?N(?![A-Za-z0-9])")
_CONCENTRATIONS = ("wt%", "ppm", "mg/L")


def _same(text: str) -> str:
    """One way to write a sign, with as many characters as there were in most texts."""
    return unicodedata.normalize("NFKC", text).translate(_SIGNS)


class Formula:
    """
    A text read on a table. names : what it takes from it. FormulaError when it cannot be read.
    """

    def __init__(self, text: str, df: pd.DataFrame):
        self.df, self.names, self.at = df, [], 0
        self.text = _same(str(text)).strip()
        if not self.text:
            raise FormulaError("empty", "The formula is empty")
        if len(self.text) > LONGEST:
            raise FormulaError("long", f"The formula is too long: {LONGEST} characters at most")
        self.known = {_same(name): name for name in (*_OXIDES, *_METALS, *INDICES, *NORM, "FeOT", "Fe2O3T", *ALIASES, *df.columns)}
        self.by_length = sorted(self.known, key=len, reverse=True)
        self.values, self.unit, self.name = self._sum(False)
        if self.at < len(self.text):
            if self.text[self.at] == ")":
                raise FormulaError("bracket", "A ) closes nothing")
            raise FormulaError("sign", f"A sign is missing before '{self.text[self.at:]}'", self.text[self.at:])
        if not self.names:
            raise FormulaError("constant", "The formula holds no column of the table")

    def _next(self) -> str:
        while self.at < len(self.text) and self.text[self.at].isspace():
            self.at += 1
        return self.text[self.at:self.at + 1]

    def _sum(self, norm):
        values, unit, name = self._product(norm)
        while (sign := self._next()) and sign in "+-":
            self.at += 1
            other, its_unit, its_name = self._product(norm)
            if unit != its_unit and unit in _CONCENTRATIONS and its_unit in _CONCENTRATIONS:
                raise FormulaError("units", f"{unit} and {its_unit} cannot be added", f"{unit}, {its_unit}")
            values = values + other if sign == "+" else values - other
            name = f"{name} {'+' if sign == '+' else '−'} {its_name}"
            # a number takes the unit of what it is added to
            unit = its_unit if unit == "number" else unit if its_unit in (unit, "number") else None
        return values, unit, name

    def _product(self, norm):
        values, unit, name = self._signed(norm)
        while (sign := self._next()) and sign in "*/":
            self.at += 1
            other, its_unit, its_name = self._signed(norm)
            if sign == "*":
                values, name = values * other, f"{name} × {its_name}"
                unit = its_unit if unit == "number" else unit if its_unit == "number" else None if unit or its_unit else ""
            else:
                other = other.where(other != 0) if isinstance(other, pd.Series) else other or np.nan
                values, name = values / other, f"{name}/{its_name}"
                if its_unit != "number":
                    unit = ("" if unit == its_unit and unit is not None else unit if its_unit == ""
                            else f"{unit}/{its_unit}" if unit in _CONCENTRATIONS and its_unit in _CONCENTRATIONS else None)
        return values, unit, name

    def _signed(self, norm):
        if (sign := self._next()) and sign in "+-":
            self.at += 1
            values, unit, name = self._signed(norm)
            return (values, unit, name) if sign == "+" else (-values, unit, f"−{name}")
        return self._one(norm)

    def _one(self, norm):
        text, sign = self.text, self._next()
        if not sign:
            raise FormulaError("end", "The formula stops too early, at its end")
        if found := re.compile(r"(log10|log|ln)\s*\(").match(text, self.at):
            self.at = found.end()
            values, _, name = self._closed(norm)
            values = values.where(values > 0) if isinstance(values, pd.Series) else values
            return (np.log if found[1] == "ln" else np.log10)(values), "", f"{found[1]}({name})"
        if (name := self._find()) is not None:
            return self._named(name, norm)
        if sign == "(":
            start = self.at = self.at + 1
            closed = self._closed(norm)
            if _NORMALIZED.match(text, self.at) and not norm:
                self.at = start                          # read once more, over the chondrite
                values, _, name = self._closed(True)
                self.at = _NORMALIZED.match(text, self.at).end()
                return values, "", f"({name})$_N$"
            return *closed[:2], f"({closed[2]})"
        if found := _NUMBER.match(text, self.at):
            word = text[self.at:self.at + len(_WORD.match(text, self.at)[0])]
            self.at = found.end()
            after = text[self.at:self.at + 1]
            value = float(found[0].replace(",", "."))
            if after.isalpha():                         # 2Nb, 3Y; but 207Pb is an isotope that the table lacks
                if value > 5 or "." in found[0] or "," in found[0] or (name := self._find()) is None:
                    raise FormulaError("unknown", f"'{word}' is not in the table", word)
                values, unit, written = self._named(name, norm)
                return value * values, unit, f"{found[0]}{written}"
            return value, "number", f"{value:g}"
        if sign in "*/)":
            raise FormulaError("sign", f"'{sign}' has nothing before it", sign)
        word = _WORD.match(text, self.at)[0]
        raise FormulaError("unknown", f"'{word}' is not in the table", word)

    def _closed(self, norm):
        inside = self._sum(norm)
        if self._next() != ")":
            raise FormulaError("bracket", "A ) is missing")
        self.at += 1
        return inside

    def _find(self) -> str | None:
        """The longest name written here."""
        rest = self.text[self.at:]

        def ends(name):
            after = rest[len(name):]
            return not (name[-1].isalnum() and after[:1].isalnum()) or _NORMALIZED.match(after)

        exact = next((n for n in self.by_length if rest.startswith(n) and ends(n)), None)
        if exact is None:
            low = rest.casefold()
            some = [n for n in self.by_length if low.startswith(n.casefold()) and ends(n)]
            some = [n for n in some if len(n) == len(some[0])]
            given = [n for n in some if self.known[n] in self.df.columns]
            exact = (given or some or [None])[0]
        if exact is None:
            return None
        self.at += len(exact)
        return self.known[exact]

    def _named(self, name, norm):
        from .diagrams.normalization import CHONDRITE_MCDONOUGH1995 as chondrite

        found = _column(self.df, name)
        if found is None or name in self.df.columns and name in ALIASES and not pd.api.types.is_numeric_dtype(self.df[name]):
            raise FormulaError("missing", f"The table has no {name}", name)
        self.names = list(dict.fromkeys([*self.names, name]))
        values, unit = found
        suffix = None if norm else _NORMALIZED.match(self.text, self.at)
        if not (norm or suffix):
            return values, unit, _in_print(name)
        if name not in chondrite:
            raise FormulaError("chondrite", f"{name} has no value in the chondrite (rare earth elements only)", name)
        if suffix:
            self.at = suffix.end()
        return values / chondrite[name], "", _in_print(name) + ("$_N$" if suffix else "")


def read(text: str, df: pd.DataFrame) -> Read:
    """The values of a formula for each row, and the name of its axis."""
    found = Formula(text, df)
    values = found.values.astype(float).replace([np.inf, -np.inf], np.nan)
    return Read(values, f"{found.name} ({found.unit})" if found.unit else found.name, found.unit, found.name)
