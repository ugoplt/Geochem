"""
Column recognizer: reads any spreadsheet and classifies columns.
"""
from __future__ import annotations

import io
import re
import unicodedata
import numpy as np
import pandas as pd
from pathlib import Path
from dataclasses import dataclass, field, replace

from . import instruments, layouts, results, uncertainty, workbook
from .aliases import ALIASES, BEST_AGE, ISOTOPE_RATIOS, UPB_AGES, distance_factor, not_elements, other_than_u_pb, oxide_fraction, recognize, recognize_dataframe, recognize_level
from .places import degrees
from .from_elements import SHARES, oxides_of
from .units import AMOUNTS, TO_PPM, UNITS, clean_text, factor, names_a_method, of_something_else, parse_unit, split_unit, unit_in, written_unit

# Which canonical names belong to which geochemical group
MAJOR_OXIDES = {"SiO2","TiO2","Al2O3","Fe2O3","FeO","Fe2O3T","FeOT","MnO","MgO","CaO","Na2O","K2O","P2O5","Cr2O3","NiO","H2O","CO2","TOC","LOI","Total"}
REE = {"La","Ce","Pr","Nd","Sm","Eu","Gd","Tb","Dy","Ho","Er","Tm","Yb","Lu"}
ISOTOPES = {*ISOTOPE_RATIOS, "eNd", "eSr", "eHf"}
HF, LU_HF = "176Hf/177Hf", "176Lu/177Hf"
LEVELS = ("Depth", "Height")
METADATA = {"Sample","Latitude","Longitude","Altitude","Rock_type","Age", BEST_AGE, *UPB_AGES, "pH", "EC", "Distance", "Fo", *LEVELS}
TRACES = set(ALIASES.keys()) - MAJOR_OXIDES - REE - ISOTOPES - METADATA


@dataclass
class ColumnInfo:
    raw_name: str
    canonical: str | None
    group: str  # "major", "ree", "trace", "isotope", "metadata", "unknown"
    unit: str   # as written in the file: "wt%", "ppm", "ppb", "ppt", "ratio", ""
    chosen: bool = field(default=False, repr=False)  # by read_as(): goes before the others


@dataclass
class RecognizedDataset:
    df: pd.DataFrame
    columns: list[ColumnInfo] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)   # what load() changed or left out
    sheet: str = ""                                  # sheet of the workbook that was read
    sheets: list[str] = field(default_factory=list)  # every sheet with chemistry in it
    together: list[str] = field(default_factory=list)       # those that can be read as one table, sheet="*"
    # where each row of df is in the file: its line as a spreadsheet numbers it, None for a
    # sample that only another sheet has; the number of its column when `across`
    lines: list[int | None] = field(default_factory=list)
    origins: list[str] = field(default_factory=list)         # the sheet or file of each row, when there are several
    origin_column: str = ""                                  # the column added to say it, to color by
    across: bool = False                             # the samples were in columns
    row_units: dict[str, str] = field(default_factory=dict)   # units written under the headers
    without_unit: dict[str, str] = field(default_factory=dict)      # {header: element}, when the file says no unit
    aside: list[str] = field(default_factory=list)            # those of them that are not read, said in the notes
    spelled: dict[str, str] = field(default_factory=dict)     # row_units as the file writes them: "mg/kg" for "ppm"
    apart: pd.DataFrame | None = None                         # the blanks, the calibration and its checks, that are not in df
    _converted: dict = field(default_factory=dict, init=False, repr=False, compare=False)    # by _values()

    @property
    def majors(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "major"]

    @property
    def ree_cols(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "ree"]

    @property
    def traces(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "trace"]

    @property
    def isotopes(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "isotope"]

    @property
    def metadata(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "metadata"]

    @property
    def unknown(self) -> list[str]:
        return [c.raw_name for c in self.columns if c.group == "unknown"]

    def read_as(self, changes: dict[str, str | None | tuple[str, str]]) -> RecognizedDataset:
        """
        The same table with some columns read otherwise, by header:

            ds.read_as({"Zirconio": "Zr", "Ba": ("Ba", "wt%"), "Total": None})

        A canonical name, with its unit when the header does not say it, or None to leave
        the column out. A column named here is used rather than any other of the same name.
        """
        columns = {c.raw_name: c for c in self.columns}
        for raw, wanted in changes.items():
            name, unit = wanted if isinstance(wanted, tuple) else (wanted, None)
            if raw not in columns:
                raise ValueError(f"pas de colonne « {raw} » dans ce tableau")
            if name is not None and name not in ALIASES:
                raise ValueError(f"« {name} » n'est pas un nom connu")
            if unit is not None and unit not in UNITS:
                raise ValueError(f"« {unit} » n'est pas une unité connue ({', '.join(UNITS)})")
            if _canonical_unit(name) not in TO_PPM and name not in LEVELS:
                unit = _canonical_unit(name)
            columns[raw] = ColumnInfo(raw, name, _detect_group(name),
                                      unit if unit is not None
                                      else self.row_units.get(raw) or _detect_unit(name, raw),
                                      chosen=name is not None)
        fixed = replace(self, columns=list(columns.values()))
        stale = _isotope_notes(self) + _limit_notes(self) + _calculated_notes(self)
        fixed.aside = [raw for raw in self.aside if raw not in changes]
        said = {_aside_note(self.aside): _aside_note(fixed.aside)} if self.aside else {}
        fixed.notes = [said.get(n, n) for n in self.notes if n not in stale and said.get(n, n)] + _isotope_notes(fixed) + _limit_notes(fixed) + _calculated_notes(fixed)
        return fixed

    def _best(self, found: dict[str, pd.Series]) -> str:
        """
        Which column of the same name to use: the one chosen by read_as(), else _best_column().
        Names go before numbers, and the element measured for itself before its oxide.
        """
        chosen = {c.raw_name for c in self.columns if c.chosen}
        if taken := {raw: v for raw, v in found.items() if raw in chosen}:
            return _best_column(taken)
        names = {c.raw_name: c.canonical for c in self.columns}
        better = {raw: v for raw, v in found.items() if 2 * v.notna().sum() >= len(v) and (
            not pd.api.types.is_numeric_dtype(v) and _coerce_numeric(v).isna().mean() > 0.5 if names.get(raw) == "Sample"
            else oxide_fraction(raw, names.get(raw)) == 1)}
        if all(_GAS_MODE.search(raw) and raw in self.df for raw in found):       # the mode that sees the lowest values
            below = {raw: self.df[raw].map(lambda v: isinstance(v, str) and v.lstrip().startswith("<")).sum() for raw in found}
            found = dict(sorted((better or found).items(), key=lambda item: below[item[0]]))
            return _best_column(found)
        return _best_column(better or found)

    @property
    def water(self) -> bool:
        """True for analyses of water: something is given per liter, or there is bicarbonate."""
        return any(c.canonical and (c.unit.endswith("/L") or c.canonical == "HCO3") for c in self.columns)

    @property
    def level_unit(self) -> str:
        """Unit of the Depth, else the Height, of canonical_df(): "cm", "m"… as in the file, or ""."""
        for name in LEVELS:
            columns = {c.raw_name: c for c in self.columns if c.canonical == name}
            if columns:
                return columns[self._best({raw: self._numbers(raw) for raw in columns})].unit
        return ""

    @property
    def shown_units(self) -> dict[str, str]:
        """{name: unit} of the concentrations of canonical_df(), as the file writes it: "mg/kg", where the table is in ppm."""
        used, found = self.used, {}
        for c in self.columns:
            if c.raw_name in used and _canonical_unit(c.canonical) in ("wt%", "ppm") and oxide_fraction(c.raw_name, c.canonical) == 1:
                spelled = self.spelled.get(c.raw_name) or unit_in(c.raw_name)
                found[c.canonical] = spelled if spelled and parse_unit(spelled) == c.unit else c.unit
        return found

    @property
    def used(self) -> set[str]:
        """Headers of the columns that canonical_df() takes: one per name, and the measured ratios."""
        same: dict[str, dict[str, pd.Series]] = {}
        for c in self.columns:
            if c.canonical:
                text = c.canonical in ("Sample", "Rock_type")
                same.setdefault(c.canonical, {})[c.raw_name] = (
                    self.df[c.raw_name] if text else self._numbers(c.raw_name))
        measured = [{r: v for r, v in found.items() if not _INITIAL_RE.search(clean_text(r))}
                    for name, found in same.items() if name in ISOCHRON_RATIOS]
        return {self._best(found) for found in [*same.values(), *measured] if found}

    @property
    def companions(self) -> dict[str, tuple[str, str]]:
        """Headers of the columns beside a ratio that canonical_df() takes too: {header: (ratio, ERROR or CORRELATION)}."""
        found = {}
        for ratio in ISOCHRON_RATIOS:
            raws = [c.raw_name for c in self.columns if c.canonical == ratio]
            found |= {header: (ratio, kind) for kind, header in self._companions(ratio, raws, None, "thousands")[1].items()}
        return found | {header: (ratio, CORRELATION) for header, ratio in self._upb_correlations().items()}

    def _upb_correlations(self) -> dict[str, str]:
        """{header: 206Pb/238U for its correlation with 207Pb/235U, or 238U/206Pb for the one with 207Pb/206Pb}."""
        names = {c.raw_name: c.canonical for c in self.columns}
        found, before = {}, None
        for raw in self.df.columns:
            if names.get(raw) in UPB_RATIOS:
                before = names[raw]
            text = re.sub(r"\.\d+$", "", clean_text(raw))
            if before is None or names.get(raw) or not _UPB_CORRELATION_RE.search(text):
                continue
            inverse = _INVERSE_RE.search(text) or not re.search(r"\d", text) and (
                before == U8PB6 or before == PB7PB6 and U8PB6 in names.values())
            ratio = U8PB6 if inverse else PB6U8
            if ratio not in found.values():
                found[raw] = ratio
        return found

    def resolve_group(self, name: str | None) -> str | None:
        """
        Name under which canonical_df(keep=[...]) holds the grouping column `name`,
        given as written in the spreadsheet or as a canonical name.
        """
        if name is None:
            return None
        for c in self.columns:
            if name in (c.raw_name, c.canonical):
                return c.canonical or c.raw_name
        raise ValueError(f"No column named '{name}'. Available columns: "
                         + ", ".join(str(c.raw_name) for c in self.columns))

    @property
    def initial(self) -> set[str]:
        """Isotope columns of canonical_df() that already are at the age of the rock."""
        found = set()
        for ratio in {c.canonical for c in self.columns} & {"87Sr/86Sr", "143Nd/144Nd", "eNd", HF, "eHf", "187Os/188Os"}:
            columns = {c.raw_name: self._numbers(c.raw_name) for c in self.columns if c.canonical == ratio}
            if _INITIAL_RE.search(clean_text(self._best(columns))):
                found.add(ratio)
        return found

    @property
    def fillers(self) -> dict[str, str]:
        """
        {header: header of the column whose gaps it fills}: the same element by another method, when
        the headers name them. It also gives what was above the limit of the first method.
        """
        same: dict[str, dict[str, pd.Series]] = {}
        for c in self.columns:
            if c.canonical and c.group not in ("metadata", "isotope", "unknown") and names_a_method(c.raw_name):
                same.setdefault(c.canonical, {})[c.raw_name] = self._numbers(c.raw_name)
        everything = {name: [c for c in self.columns if c.canonical == name] for name in same}
        found = {}
        for name, columns in same.items():
            if len(columns) < 2 or any(c.chosen for c in everything[name]):
                continue
            best = self._best({c.raw_name: self._numbers(c.raw_name) for c in everything[name]})
            if best not in columns:
                continue
            missing = columns[best].isna() | _above(self.df[best])
            for raw in sorted(columns.keys() - {best}, key=lambda raw: -columns[raw].notna().sum()):
                helps = missing & columns[raw].notna() & ~_above(self.df[raw])
                if helps.any():
                    found[raw] = best
                    missing &= ~helps
        return found

    def canonical_df(self, keep: list[str] = (), reset: bool = True) -> pd.DataFrame:
        """
        Return analytic DataFrame with canonical column names.

        keep : unrecognized columns to carry along as text labels (facies, pluton…),
               to color the diagrams by them
        reset : False keeps as index the position of each row in df and lines

        - drops unrecognized columns
        - when several headers map to the same element, keeps the column with
          the MOST data (e.g. a sparse summary 'La' vs the full 'La139_ppm_mean');
          of a measured and an initial isotope ratio, the initial one
        - coerces numeric columns, handling detection-limit markers
          ("<0.5"→0.25, "b.d.l."/"n.d."/"-"→NaN) and decimal commas
        - converts every concentration: oxides in wt%, elements in ppm
        - adds the oxides of a rock given in elements only (attrs["from_elements"])
        """
        from collections import OrderedDict
        text_meta = {"Sample", "Rock_type"}

        # group the raw columns that share a canonical name (preserve order)
        canon_to_raws: "OrderedDict[str, list[str]]" = OrderedDict()
        for c in self.columns:
            if c.canonical:
                canon_to_raws.setdefault(c.canonical, []).append(c.raw_name)

        file_comma = _file_comma_style(
            self.df[c.raw_name] for c in self.columns
            if c.canonical and c.canonical not in text_meta)

        data, fillers = {}, self.fillers
        for canon, raws in canon_to_raws.items():
            found = {r: _clean_labels(self.df[r]) if canon in text_meta else self._numbers(r, file_comma)
                     for r in raws}
            best = self._best(found)
            values = found[best]
            if others := [raw for raw, of in fillers.items() if of == best]:
                values = values.mask(_above(self.df[best]) & pd.DataFrame({r: found[r].mask(_above(self.df[r])) for r in others}).notna().any(axis=1))
                for raw in others:
                    values = values.fillna(found[raw].mask(_above(self.df[raw])))
            data[canon] = values.reset_index(drop=True)
            if canon == "Rock_type":
                data[canon] = _in_legend(data[canon])

        for ratio in ISOCHRON_RATIOS:
            if ratio in data:
                data |= self._companions(ratio, canon_to_raws[ratio], data[ratio], file_comma)[0]
        if any(name in data for name in (*UPB_RATIOS, *DATED)):
            sigmas = uncertainty.table(self, calculated=False)
            data |= {name + ERROR: 2 * sigmas[name].reset_index(drop=True) for name in (*UPB_RATIOS, *DATED) if name in sigmas}
            data |= {ratio + CORRELATION: self._numbers(raw, file_comma).reset_index(drop=True)
                     for raw, ratio in self._upb_correlations().items()}

        data |= (calculated := {} if self.water else oxides_of(data))

        # an unused "Ba" in % must not take the place of the Ba in ppm, nor a "MgO"
        # left out by read_as() be drawn as text
        labels = [c for c in keep if c in self.unknown and c not in data and c not in ALIASES]
        for c in labels:
            values = self.df[c].reset_index(drop=True)
            data[c] = _in_legend(_clean_labels(values.astype(str).where(values.notna())))

        out = pd.DataFrame(data)

        # drop rows with no analytic data at all (stray units row, blank rows)
        numeric_cols = [c for c in out.columns if c not in text_meta and c not in labels]
        if numeric_cols:
            out = out.dropna(axis=0, how="all", subset=numeric_cols)
        if calculated:
            out.attrs["from_elements"] = list(calculated)
        if self.water:
            out.attrs["water"] = True              # once in ppm, nothing else tells it from a rock
        if any(c.canonical == BEST_AGE and c.raw_name in self.df and other_than_u_pb(c.raw_name) for c in self.columns):
            out.attrs["other_dates"] = True        # Re-Os, Ar-Ar…: not the grains of a sediment dated by U-Pb
        return out.reset_index(drop=True) if reset else out

    def _companions(self, ratio, raws, used, file_comma) -> tuple[dict[str, pd.Series], dict[str, str]]:
        """The measured ratio when `used` is the initial one, its error at 2σ and its correlation; and their headers."""
        measured = {r: self._numbers(r, file_comma) for r in raws if not _INITIAL_RE.search(clean_text(r))}
        if not measured:
            return {}, {}
        raw = self._best(measured)
        values, out, headers = measured[raw].reset_index(drop=True), {}, {}
        if not values.equals(used):
            out[ratio + MEASURED] = values

        def beside(name, pattern):
            """The next column, when its header fits."""
            position = self.df.columns.get_loc(name) + 1
            if position >= len(self.df.columns):
                return None, None
            header = self.df.columns[position]
            return header, pattern.search(re.sub(r"\.\d+$", "", clean_text(header)))

        header, found = beside(raw, _ERROR_RE)
        if not found:
            return out, headers
        error = self._numbers(header, file_comma).reset_index(drop=True) * 2 / int(found[1])
        if "%" in header:
            error *= values.abs() / 100
        # "7" for 0.000007: the header does not always say it
        if (error / values).abs().median() < (0.05 if ratio in ("87Sr/86Sr", "143Nd/144Nd", HF) else 1):
            out[ratio + ERROR], headers[ERROR] = error, header
            header, found = beside(header, _CORRELATION_RE)
            if found:
                out[ratio + CORRELATION] = self._numbers(header, file_comma).reset_index(drop=True)
                headers[CORRELATION] = header
        return out, headers

    @property
    def uncertainties(self) -> dict[str, tuple[str, uncertainty.Uncertainty]]:
        """The columns that give the error of an element that canonical_df() takes: {header: (element, how it is given)}."""
        return uncertainty.find(self)

    def errors(self, unsaid: int = 1) -> pd.DataFrame:
        """
        1σ of the elements whose error is in the file, beside canonical_df(): same rows, same units.
        `unsaid`: how many σ an error is worth when its header does not say.
        """
        return uncertainty.table(self, unsaid).loc[self.canonical_df(reset=False).index].reset_index(drop=True)

    def _numbers(self, raw_name: str, file_comma: str = "thousands", of: str | None = None, unit: str | None = None) -> pd.Series:
        """The column in the unit of canonical_df(); or the column `of`, that has the same unit, or `unit`."""
        column = next(c for c in self.columns if c.raw_name == raw_name)
        if of is not None:
            column = replace(column, unit=unit or column.unit)
        cells = self.df[of or raw_name]
        if column.canonical in LEVELS:
            return _middles(cells, file_comma)
        if column.canonical == "Distance":                                      # µm
            return _coerce_numeric(cells, file_comma=file_comma) * (distance_factor(raw_name) or 1)
        if column.canonical in ("Latitude", "Longitude"):
            places = degrees(cells)
            # "Longitude W" with plain numbers
            return -places if re.search(r"[\s_(°](?:w|west|ouest|o|s|south|sud)\)?$", clean_text(raw_name)) and not (places < 0).any() else places
        target = _canonical_unit(column.canonical)
        if column.unit in AMOUNTS:                      # a mole of nitrogen is a mole of nitrate: "NO3-N (µmol/L)"
            return self._values(cells, "", "", file_comma) * factor(column.unit, target, column.canonical)
        fraction = oxide_fraction(raw_name, column.canonical)
        if fraction != 1:
            return fraction * self._values(cells, column.unit, target, file_comma)
        return self._values(cells, column.unit, target, file_comma)

    def _values(self, cells: pd.Series, unit: str, target: str, file_comma: str) -> pd.Series:
        """_coerce_numeric(), once for the same cells: a column is asked for about ten times while a table opens."""
        if pd.api.types.is_numeric_dtype(cells):
            return _coerce_numeric(cells, unit=unit, target=target)
        written = tuple(cells)
        key = written, tuple(map(type, written)), unit, target, file_comma      # the types, as True == 1
        if key not in self._converted:
            self._converted[key] = _coerce_numeric(cells, unit=unit, file_comma=file_comma, target=target).to_numpy()
        return pd.Series(self._converted[key], index=cells.index, name=cells.name, copy=True)

    def summary(self) -> str:
        lines = ["=== Column recognition summary ==="]
        for group in ("major", "ree", "trace", "isotope", "metadata", "unknown"):
            cols = [c for c in self.columns if c.group == group]
            if cols:
                lines.append(f"\n[{group.upper()}]")
                for c in cols:
                    tag = f"→ {c.canonical} ({c.unit})" if c.canonical else "→ NOT RECOGNIZED"
                    lines.append(f"  {c.raw_name:30s} {tag}")
        return "\n".join(lines)


_INITIAL_RE = re.compile(r"(?:[)\]_\s(](?:initial|init|i|t)|(?<=sr|nd|pb|hf)(?:initial|i|t))[)\]]?[a-g]?$")


# "0-2", "2 – 4", "4 à 6"
_INTERVAL_RE = re.compile(r"\s*(\d[\d.,]*)\s*(?:-|–|—|à|to)\s*(\d[\d.,]*)\s*(?:mm|cm|m)?\s*$", re.I)


def _middles(levels: pd.Series, file_comma: str) -> pd.Series:
    """Depths as numbers, the middle for an interval."""
    if pd.api.types.is_numeric_dtype(levels):
        return levels
    ends = levels.astype(str).str.extract(_INTERVAL_RE)
    alone = _coerce_numeric(levels.where(ends[0].isna()), file_comma=file_comma)
    ends = [_coerce_numeric(ends[i], file_comma=file_comma) for i in (0, 1)]
    return alone.fillna((ends[0] + ends[1]) / 2)


def _clean_labels(values: pd.Series) -> pd.Series:
    """Tabs, double spaces and full-width brackets would show as squares, or split a group."""
    if pd.api.types.is_numeric_dtype(values):
        return values
    return pd.Series([" ".join(v.translate(_FULL_WIDTH).split()) if isinstance(v, str) else v for v in values],
                     index=values.index, dtype=values.dtype, name=values.name)


def _in_legend(groups: pd.Series) -> pd.Series:
    """matplotlib leaves the names that start with "_" out of the legend."""
    return groups.map(lambda v: v.lstrip("_ ") or v if isinstance(v, str) else v)


def _above(cells: pd.Series) -> pd.Series:
    """True for ">10000"."""
    if pd.api.types.is_numeric_dtype(cells):
        return pd.Series(False, index=cells.index)
    return cells.map(lambda v: isinstance(v, str) and v.strip().startswith(">")).astype(bool)


# "208  Pb  [ He ]": the gas in the cell of an ICP-MS
_GAS_MODE = re.compile(r"[\[(]\s*(?:no\s*gas|he|hehe|h2|o2|nh3|ked|std)\s*[\])]", re.I)


def _best_column(found: dict[str, pd.Series]) -> str:
    """
    Which of the columns of the same element to use: the fullest, the first when equal.
    Initial isotope ratios go before the measured ones, unless they are mostly missing,
    so that Sr and Nd are not taken at two different times. A ratio of an ion probe corrected
    for common lead goes before the total one.
    """
    counts = {raw: int(values.notna().sum()) for raw, values in found.items()}
    initial = [raw for raw in counts if _INITIAL_RE.search(clean_text(raw))
               and 2 * counts[raw] >= max(counts.values())]
    corrected = [raw for raw in counts if not re.match(r"total[\s_]*(?:pb|u)?2\d\d", clean_text(raw)) and counts[raw]]
    return max(initial or corrected or counts, key=counts.get)


# Ratios that make isochrons. canonical_df() adds what goes with them, under these names
ISOCHRON_RATIOS = ("87Rb/86Sr", "87Sr/86Sr", "147Sm/144Nd", "143Nd/144Nd", LU_HF, HF, "187Re/188Os", "187Os/188Os")
MEASURED, ERROR, CORRELATION = " measured", " 2σ", " ρ"
PB6U8, PB7U5, U8PB6, PB7PB6 = UPB_RATIOS = ("206Pb/238U", "207Pb/235U", "238U/206Pb", "207Pb/206Pb")
COMPANIONS = {ratio + suffix for ratio in (*ISOCHRON_RATIOS, *UPB_RATIOS) for suffix in (MEASURED, ERROR, CORRELATION)}
DATED = (*UPB_AGES, BEST_AGE, "Age")
COMPANIONS |= {age + ERROR for age in DATED}

# "2SE", "±2σ", "87Sr/86Sr 1s". Without 1 or 2, "error" does not say what it is worth
_ERROR_RE = re.compile(r"(?:^|[\s_(±-])([12])\s?(?:σ|sigma|se|sem|sd|s)(?![a-z])")
_CORRELATION_RE = re.compile(r"[\s(]*(?:ρ|⍴|rho)\b")
# "rho", "Err. corr.", "ErrorCorrelation_6_38vs7_35", "207Pb/206Pb v 238U/206Pb err corr"
_UPB_CORRELATION_RE = re.compile(r"(?:^|[\s_(])(?:ρ|⍴|rho)(?![a-z])|^rho(?=wetherill|tera)|err(?:or|\.)?[\s_.]*corr|corr(?:elation|\.)?[\s_.]*(?:coef|$)")
_INVERSE_RE = re.compile(r"tera|238\s*u?\s*/\s*(?:pb)?\s*206|u238|38_6")
# above these, a column named after a ratio holds the age that goes with it
_LARGEST = {PB7PB6: 1.5, PB6U8: 3, PB7U5: 200}


# Tokens meaning "no value" → NaN
_NULL_TOKENS = {
    "", "-", "--", "n.d.", "nd", "n/a", "na", "b.d.l.", "bdl", "<dl",
    "below detection", "?", "nan", "none", "null", "lod", "<lod",
}


_NUMBER_RE = re.compile(r"[-+]?[\d.,]+(?:e[-+]?\d+)?", re.I)
_GROUPED_RE = re.compile(r"[-+]?\d{1,3}(,\d{3})+")


def _comma_role(num: str) -> str | None:
    """
    What the comma is in this one number: "decimal", "thousands", or None when it
    cannot be told ("1,234"). A decimal point says the comma is not decimal.
    """
    if "," in num and "." in num:
        return "decimal" if num.rfind(",") > num.rfind(".") else "thousands"
    if "." in num:
        return "thousands"
    if "," not in num:
        return None
    if not _GROUPED_RE.fullmatch(num) or num.lstrip("+-").startswith("0"):
        return "decimal"
    return "thousands" if num.count(",") > 1 else None


def _split_cell(cell) -> tuple[str, str | None]:
    """'<250 ppb' → ('<250', 'ppb')"""
    s = re.sub(r"\s", "", str(cell))
    m = re.fullmatch(r"([<>]?[-+]?[\d.,]+(?:e[-+]?\d+)?)(\D+)", s, re.I)
    unit = parse_unit(m.group(2)) if m else None
    return (m.group(1), unit) if unit else (s, None)


def _comma_roles(series: pd.Series) -> set[str]:
    if pd.api.types.is_float_dtype(series):
        return {"thousands"}                     # pandas read "49.2" with a point
    if pd.api.types.is_numeric_dtype(series):
        return set()
    nums = (_split_cell(v)[0].lstrip("<>") for v in series.dropna())
    return {_comma_role(n) for n in nums if _NUMBER_RE.fullmatch(n)} - {None}


def _file_comma_style(columns) -> str:
    """Role of an ambiguous comma ("1,234"), judged on the rest of the file."""
    roles = set().union(*(_comma_roles(s) for s in columns))
    return "decimal" if roles == {"decimal"} else "thousands"


def _to_float(num: str, ambiguous: str) -> float:
    if (_comma_role(num) or ambiguous) == "decimal":
        return float(num.replace(".", "").replace(",", "."))
    return float(num.replace(",", ""))


# "12.3 ± 0.4"; "¬±" and "Â±" when the file was read in another encoding
_ITS_ERROR_RE = re.compile(r"(?<=\d)\s*(?:[¬Â]?±|\+/-).*$")


def _errors_apart(df: pd.DataFrame) -> pd.DataFrame:
    """'12.3 ± 0.4' in one cell: the error in a column of its own, after that of the value."""
    split = {}
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]):
            continue
        written = df[c].map(lambda v: isinstance(v, str) and bool(_ITS_ERROR_RE.search(v)))
        if written.sum() >= max(2, 0.5 * df[c].notna().sum()):
            errors = df[c].where(written).map(lambda v: re.split(r"[¬Â]?±|\+/-", v)[-1].strip(), na_action="ignore")
            share = errors.dropna().str.contains("%").mean() > 0.5
            split[c] = (f"{c} ± %" if share else f"{c} ±"), errors.str.replace("%", "").str.strip()
    if not split:
        return df
    columns = {}
    for c in df.columns:
        columns[c] = df[c]
        if c in split and split[c][0] not in df:
            columns[split[c][0]] = split[c][1]
    apart = pd.DataFrame(columns, index=df.index)
    apart.attrs = df.attrs
    return apart


def _coerce_numeric(series: pd.Series, dl_fraction: float = 0.5, *,
                    unit: str = "", target: str = "",
                    file_comma: str = "thousands") -> pd.Series:
    """
    Convert a possibly-dirty column to numeric, in the `target` unit.

    Handles:
      - already-numeric columns (converted from `unit` only)
      - detection limits "<0.5" → 0.5 * dl_fraction (default half)
      - upper limits ">100" → 100
      - null tokens (n.d., b.d.l., -, ?, n/a…) → NaN
      - decimal commas ("49,2" → 49.2), thousands separators, stray spaces;
        "1,234" follows the rest of the column, then of the file (`file_comma`)
      - units written in the cell ("250 ppb"), which win over `unit`
      - the error after the value ("12.3 ± 0.4"), left out
    """
    if pd.api.types.is_numeric_dtype(series):
        return series * factor(unit, target)

    plain = pd.to_numeric(series, errors="coerce")
    if plain.notna().equals(series.notna()):                 # nothing but numbers, as text
        return plain.astype(float) * factor(unit, target)

    series = series.map(lambda v: _ITS_ERROR_RE.sub("", v) if isinstance(v, str) else v)
    roles = _comma_roles(series)
    ambiguous = roles.pop() if len(roles) == 1 else file_comma

    def conv(v):
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return np.nan
        if str(v).strip().lower() in _NULL_TOKENS:
            return np.nan
        s, cell_unit = _split_cell(v)
        scale = factor(cell_unit or unit, target)
        if s.startswith("<"):
            scale *= dl_fraction
        s = re.sub(r"^[<>]", "", s)
        try:
            return _to_float(s, ambiguous) * scale
        except ValueError:
            return np.nan

    return series.map(conv).astype(float)


def _canonical_unit(canonical: str | None) -> str:
    """Unit of the values returned by canonical_df()."""
    if canonical is None or canonical in METADATA:
        return ""
    if canonical in MAJOR_OXIDES:
        return "wt%"
    if canonical in ISOTOPES:
        return "ratio"
    return "ppm"


def _detect_unit(canonical: str | None, raw: str) -> str:
    """Unit written in the header, else the canonical one."""
    if canonical in LEVELS:
        found = recognize_level(raw)
        return found[1] if found else ""
    expected = _canonical_unit(canonical)
    if expected in ("", "ratio"):
        return expected
    if oxide_fraction(raw, canonical) != 1:
        expected = "wt%"
    return split_unit(raw)[1] or expected


def _detect_group(canonical: str | None) -> str:
    if canonical is None:
        return "unknown"
    if canonical in MAJOR_OXIDES:
        return "major"
    if canonical in REE:
        return "ree"
    if canonical in ISOTOPES:
        return "isotope"
    if canonical in METADATA:
        return "metadata"
    return "trace"


def _score_columns(cols) -> int:
    """
    How many headers in this iterable are recognized geochemical columns. "49Ti" is one
    although its unit, which may be on the next row, is needed to read it. "ND" and "NA",
    which often mark what was not measured, count once each however many they are.
    """
    named = [c for c in cols if any(map(str.isalpha, str(c)))]       # quicker without the numbers
    known = [str(c) for c in named if recognize(str(c)) or recognize(f"{c} (ppm)")]
    marks = [c for c in known if c.strip(" .").upper().replace(".", "") in ("ND", "NA")]
    return len(known) - len(marks) + len(set(marks))


def _filled(row) -> list[str]:
    return [str(c).strip() for c in row if pd.notna(c) and str(c).strip()]


def _find_header(rows: list) -> tuple[int, int, int]:
    """
    (score, filled cells, -index) of the header row: the one with the most recognized
    names. In a transposed table the names are in the first column instead, and the
    header is the first row with several cells (a title has only one).
    """
    for i, row in enumerate(rows[:200]):         # one result per line: what the first lines hold may be better known than the names
        if results.is_header(row):
            return 50, len(_filled(row)), -i
    best = (0, 0, 0)
    for i, row in enumerate(rows[:20]):
        cells = _filled(row)
        best = max(best, (_score_columns(cells), len(cells), -i))
    if best[0] < 3:
        firsts = [row[0] for row in rows[:200] if len(row) > 1 and _filled(row[:1])]
        score = _score_columns(firsts)
        if score >= 3 and any({recognize(f"{c}"), recognize(f"{c} (ppm)")} - {None, *METADATA} for c in firsts):   # not a form about one sample
            i, row = next((i, r) for i, r in enumerate(rows) if len(_filled(r)) > 1)
            best = max(best, (score, len(_filled(row)), -i))
    if best[0] < 3:                              # further, under a form about the sample
        further = max(((_score_columns(_filled(row)), len(_filled(row)), -i) for i, row in enumerate(rows[20:80], 20)), default=best)
        best = further if further[0] >= 3 else best
    return best


def _regular(rows: list) -> bool:
    """True when the lines have as many cells as the first one, two at least."""
    widths = [len(row) for row in rows if _filled(row)]
    return len(widths) > 1 and widths[0] > 1 and np.mean([w == widths[0] for w in widths]) >= 0.9


def _read_csv_smart(path: Path) -> pd.DataFrame:
    """
    Robust CSV reader: auto-detects encoding, delimiter, and header row
    (skipping preamble/comment lines), and tolerates blank/ragged rows.
    The index is the line of each row, as a spreadsheet numbers it.
    """
    import csv as _csv

    # UTF-16 is the "Unicode text" of Excel; any bytes are valid latin-1
    raw = Path(path).read_bytes()
    utf16 = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    for enc in ("utf-16",) if utf16 else ("utf-8-sig", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = raw.decode("utf-8", errors="replace")

    text = text.replace("\r\n", "\n").replace("\r", "\n")          # an old Mac ends its lines with \r alone
    text = re.sub(r"\A\s*\"?sep\s*=[^\n]{1,6}\n", "\n", text)        # "sep=;", for Excel; the lines keep their numbers
    if (report := instruments.jeol_report(text)) is not None:
        return report
    instruments.refuse_text(text)
    if (carbon := instruments.carbon_analyzer(text)) is not None:
        return carbon
    if (concentrations := instruments.glitter(text)) is not None:
        return concentrations

    if (report := instruments.report(list(_csv.reader(io.StringIO(text), delimiter="\t" if text.count("\t") > text.count(",") else ",")))) is not None:
        return report

    # the delimiter whose header is best recognized; at equality, spaces come last
    # because they also cut the names ("Mean Creek 3")
    best = plain = None  # (header, not spaces, delimiter); plain: when no name is recognized
    tables, emptied = {}, {}
    for delim in (",", ";", "\t", "|", r"\s+"):
        if delim == r"\s+":
            rows = [re.split(delim, line.strip()) for line in text.splitlines()]
        else:
            try:
                rows = list(_csv.reader(io.StringIO(text), delimiter=delim))
            except _csv.Error:
                continue
        rows, emptied[delim] = _join_split_names(rows)
        tables[delim] = rows
        candidate = (_find_header(rows), delim != r"\s+", delim)
        # "In" and "As" of a description: the lines all have the same cells once cut elsewhere
        words = {str(c).lower() for c in rows[-candidate[0][2]] if recognize(str(c))} if delim == r"\s+" and rows else ()
        if delim == r"\s+" and len(words) < 3 and any(_regular(t) for d, t in tables.items() if d != delim):
            continue
        # "sample surface" cut in two is not one more name
        if delim == r"\s+" and best and best[0][0] >= 3 and 2 * best[0][0] >= candidate[0][0]:
            continue
        # some words of a text, "copper" and "in", among many others
        if delim == r"\s+" and 8 * len(words) < candidate[0][1]:
            continue
        # nor does a header with spaces make columns that the rows below do not have
        if delim == r"\s+" and best:
            start = -candidate[0][2]
            below = [len(row) for row in rows[start + 1:start + 20] if _filled(row)]
            if below and np.median(below) < len(rows[start]) / 2:
                continue
        if candidate[0][0] > 0 and (best is None or candidate > best):
            best = candidate
        if candidate[0][1] > 1 and candidate[1] and (plain is None or candidate > plain):
            plain = candidate

    best = best or plain
    if best is None:
        # nothing recognized in any layout — fall back to a plain read
        df = pd.read_csv(io.StringIO(text), engine="python",
                         sep=None, skip_blank_lines=True, on_bad_lines="skip")
        return df.set_axis(range(-len(df), 0), axis=0)

    (_, _, minus_i), _, sep = best
    width = len(tables[sep][-minus_i])
    df = pd.read_csv(
        io.StringIO(text), sep=sep, skiprows=-minus_i,
        index_col=False,                 # a trailing delimiter must not shift the columns
        engine="python", skip_blank_lines=True,
        on_bad_lines=lambda row: row[:width],              # else recent pandas skips the sample
    )
    lines = [i for i, row in enumerate(tables[sep], 1)
             if i > 1 - minus_i and (len(row) > 1 or _filled(row))]        # as pandas skips them
    df.index = lines if len(lines) == len(df) else range(-len(df), 0)      # negative: not known
    names = _whole_header(tables[sep], -minus_i)
    if names is not tables[sep][-minus_i] and len(names) == df.shape[1]:
        df.columns = [name if name else f"Unnamed: {k}" for k, name in enumerate(names)]
        df = _unique_names(df)
    if emptied[sep] is not None:
        df = df.set_axis([name or f"Unnamed: {k}" for k, name in enumerate(names)], axis=1).pipe(_unique_names).iloc[1:]
    df.attrs["above"] = "\n".join("\t".join(_filled(row)) for row in tables[sep][:-minus_i])
    df.attrs["header"] = list(names)
    df.attrs["wide"] = [i for i in lines if _filled(tables[sep][i - 1][width:])]
    return df


_LEAD_RE, _UNDER_RE = re.compile(r"(?:20[67]pb|238u)\*?$"), re.compile(r"(?:23[58]u|20[467]pb)\*?$")
# SQUID, of the ion probes: "206Pb/" above "238U"
_OVER_RE, _BELOW_RE = re.compile(r"\(?(?:20[4678]pb|23[258]u)(?:\*|r)?\s*/$"), re.compile(r"(?:20[4678]pb|23[258]u|232th)(?:\*|r)?\)?$")
_FOOTNOTE_RE = re.compile(r"(?<=pb|.u)\*?/[a-z]$", re.IGNORECASE)          # "206Pb/c": see the note c


_VALUE_RE = re.compile(r"(?:value|conc(?:entration)?|average|mean|result)\b\.?\s*(?=[(\[])")


def _above_their_values(top, under) -> list | None:
    """Qtegra: "88Sr" above "Value (ppb)", and nothing above the names of the other columns. One header for both."""
    cells = [clean_text(cell) if _filled([cell]) else "" for cell in under]
    valued = {k for k, cell in enumerate(cells) if _VALUE_RE.match(cell) and split_unit(cell)[1]}
    if not valued or len(_filled(under)) < 3 or any(re.search("rsd|sd|error", cell) for cell in cells):
        return None
    if any(k >= len(top) or not _filled([top[k]]) or not recognize(f"{top[k]} (ppm)") for k in valued):
        return None
    return [f"{str(top[k]).strip()} ({split_unit(cells[k])[1]})" if k in valued else cell for k, cell in enumerate(under)]


def _join_split_names(rows: list) -> tuple[list, int | None]:
    """
    (rows, the emptied one). The Arizona LaserChron Center, and the many papers it dated, write
    "206Pb*" above "238U*" and "±2s" above "(%)": one name again. The same ratio comes twice,
    its value then its age, told apart by the "(%)" or "(Ma)" of the error that follows.
    """
    def text(row, k):
        return _FOOTNOTE_RE.sub("", clean_text(row[k])) if k < len(row) and _filled([row[k]]) else ""

    def dated(i, k):
        """Under the title "Dates" or "Ages" of the rows above."""
        titles = [title for row in rows[max(i - 3, 0):i] if (title := next((text(row, j) for j in range(k, 0, -1) if text(row, j)), ""))]
        return any(re.match(r"(?:dates?|[aâ]ges?)\b", title) for title in titles)

    for i in range(min(len(rows) - 1, 20)):
        top, under = rows[i], rows[i + 1]
        width = range(len(top))
        if valued := _above_their_values(top, under):
            return [*rows[:i], valued, [None] * len(under), *rows[i + 2:]], i + 1
        over = [k for k in width if _OVER_RE.match(text(top, k)) and _BELOW_RE.match(text(under, k))]
        if len(over) > 1:
            names = []
            for k in width:
                above, below = (str(row[k]).strip() if text(row, k) else "" for row in (top, under))
                if k in over:
                    name = re.sub(r"[*()\s]", "", above + below)
                    total = next((title for j in range(k, 0, -1) if i and (title := text(rows[i - 1], j))), "").startswith("total")
                    names.append(f"{name} age (Ma)" if dated(i, k) else f"Total {name}" if total else name)
                elif not above and clean_text(below) == "r" and names[-1] and "±" in names[-1]:
                    names.append("err. corr.")
                else:
                    names.append(f"{above} {below}".strip() or None)
            return [*rows[:i], names, [None] * len(under), *rows[i + 2:]], i + 1
        cut = [k for k in width if _LEAD_RE.match(text(top, k)) and _UNDER_RE.match(text(under, k))]
        if len(cut) < 2:
            continue
        names = []
        for k in width:
            above, below = (_FOOTNOTE_RE.sub("", str(row[k]).strip()) if text(row, k) else "" for row in (top, under))
            if k not in cut:
                names.append(f"{above} {below}".strip() or None)
            elif text(under, k).startswith("204"):               # as measured, before any correction
                names.append(f"{above}/{below} raw")
            elif "ma" in text(under, k + 1) or dated(i, k):
                pair = [cell.strip("*") for cell in (above, below)]
                names.append("/".join(sorted(pair, reverse=True) if "U" not in below else pair) + " age (Ma)")
            else:
                names.append(f"{above.strip('*')}/{below.strip('*')}")
        return [*rows[:i], names, [None] * len(under), *rows[i + 2:]], i + 1
    return rows, None


def _whole_header(rows: list, i: int) -> list:
    """
    The names of row i. Tables of U-Pb ages have two rows of them: "Th (ppm)" is written above
    an empty cell, and "207Pb/206Pb" stands under "Isotopic ratios", then under "Ages (Ma)".
    """
    row, above = rows[i], rows[i - 1] if i else []
    if i > 1 and not _filled(above):                         # an empty line between
        above = rows[i - 2]
    if sum(recognize(str(cell)) in UPB_RATIOS for cell in row) < 2 or len(_filled(above)) < 2:
        return row
    names, section = [], ""
    for k, cell in enumerate(row):
        top = next(iter(_filled(above[k:k + 1])), None)
        section = top or section
        if not _filled([cell]):
            names.append(top if top else cell)
        elif re.search(r"\b[aâ]ges?\b", clean_text(section)) and recognize(str(cell)) in UPB_RATIOS:
            names.append(f"{str(cell).strip()} age (Ma)")
        else:
            names.append(cell)
    return names


def _ages_named_as_ratios(df: pd.DataFrame, mapping: dict) -> dict[str, str | None]:
    """The columns "207Pb/206Pb" that hold 1762 rather than 0.108, and those written with them."""
    def rank(raw):
        return (re.findall(r"\.(\d+)$", str(raw)) or ["0"])[0]

    ratios = [raw for raw, canon in mapping.items() if canon in UPB_RATIOS]
    ages = [raw for raw in ratios if _coerce_numeric(df[raw]).median() > _LARGEST.get(mapping[raw], np.inf)]
    ranks = {rank(raw) for raw in ages} - {"0"}
    return {raw: f"{mapping[raw]} age" if f"{mapping[raw]} age" in UPB_AGES else None
            for raw in ratios if raw in ages or rank(raw) in ranks}


def _holds_units(cells: pd.Series) -> bool:
    cells = cells.dropna()
    return len(cells) > 1 and not pd.api.types.is_numeric_dtype(cells) and cells.map(lambda v: isinstance(v, str) and parse_unit(v) is not None).mean() > 0.6


def _maybe_transpose(df: pd.DataFrame) -> pd.DataFrame:
    """
    Detect a transposed table (elements as ROWS, samples as columns) and
    transpose it back to the standard one-sample-per-row layout.
    """
    n_col_rec = _score_columns(df.columns)
    if n_col_rec >= 3 or df.shape[1] < 2:
        return df
    first = df.iloc[:, 0].astype(str)
    n_row_rec = len({recognize(v) for v in first} - {None})      # "B" on twenty rows is a sample
    if n_row_rec >= 3 and n_row_rec > n_col_rec:
        t = df.set_index(df.columns[0]).T
        if not any(recognize(c) == "Sample" for c in t.columns):
            t.insert(0, "Sample", t.index.astype(str))
        t = t.set_axis(range(2, len(t) + 2), axis=0)         # the first column has the names
        # the column of the units, wherever it is, is the row under the names
        units = next((k for k in range(1, df.shape[1]) if _holds_units(df.iloc[:, k])), 1)
        return t.iloc[[units - 1, *(k for k in range(len(t)) if k != units - 1)]]
    return df


def _sheet_table(raw: pd.DataFrame) -> pd.DataFrame:
    """The table of a sheet read without header: titles above it are left out."""
    if raw.empty:
        return raw
    rows, emptied = _join_split_names(raw.values.tolist())
    if emptied is not None:
        raw = raw.astype(object)
        raw.iloc[emptied] = None
    i = -_find_header(rows)[2]
    names, seen, written = [], {}, []
    for k, cell in enumerate(_whole_header(rows, i)):
        if isinstance(cell, float) and cell.is_integer():
            cell = int(cell)                               # a sample named 12
        name = f"Unnamed: {k}" if pd.isna(cell) else str(cell)
        written.append(name)
        seen[name] = seen.get(name, -1) + 1
        names.append(f"{name}.{seen[name]}" if seen[name] else name)
    table = raw.set_axis(range(1, len(raw) + 1), axis=0).iloc[i + 1:].dropna(how="all")
    if len(table) > 1000:                                  # a formula pulled down to the last row of the sheet
        full = np.flatnonzero(table.notna().sum(axis=1) > 1)
        after = table.iloc[full[-1] + 1 if len(full) else 0:]
        if len(after) > 0.5 * len(table) and after.stack().nunique() <= 1:
            table = table.iloc[:len(table) - len(after)]
    table = table.infer_objects()
    table.columns = names
    table.attrs["header"] = written
    table.attrs["above"] = "\n".join("\t".join(_filled(row)) for row in raw.iloc[:i].values.tolist())
    return table


def _unique_names(df: pd.DataFrame) -> pd.DataFrame:
    """One name per column: "SiO2", " SiO2" → "SiO2", "SiO2.1", as pandas does."""
    given = [str(c).strip() for c in df.columns]
    names, among, taken, last = [], set(given), set(), {}
    for name in given:
        base = re.sub(r"\.\d+$", "", name)
        if base not in among and recognize(base):
            name = base                          # the first of the two was empty
        free, k = name, last.get(name, 0)
        while free in taken:
            k += 1
            free = f"{name}.{k}"
        last[name] = k
        taken.add(free)
        names.append(free)
    return df.set_axis(names, axis=1)


TITLES = "Titre de section"
_REFUSED_RE = re.compile(r"^(?:rejected|discarded|excluded)\b|\b(?:rejected|discarded)$", re.I)
_FULL_WIDTH = {code: code - 0xFEE0 for code in range(0xFF01, 0xFF5F)}


def _titles_to_column(df: pd.DataFrame) -> pd.DataFrame:
    """
    Papers write "Tonga rear arc" alone on a row above its samples: make it a column.
    Lonely cells that are notes, or samples without analyses, stay as they are.
    """
    lonely = df.notna().sum(axis=1) == 1
    if lonely.sum() < 2 or df.shape[1] < 4:
        return df
    titles = df[lonely].apply(lambda row: str(row.dropna().iloc[0]).strip(), axis=1)

    def shape(name):
        return re.sub(r"\d+", "0", str(name).strip())

    # any text cell of the ordinary rows may be a sample name
    texts = df[~lonely].select_dtypes(exclude="number").iloc[:, :3]
    samples = {shape(v) for column in texts for v in texts[column].dropna()}
    titles = titles[[len(t) <= 60 and re.search(r"[^\W\d]", t) is not None
                     and parse_unit(t) is None and not _is_not_a_sample(t)
                     and shape(t) not in samples for t in titles]]
    if titles.nunique() < 2:
        return df
    refused = titles.str.contains(_REFUSED_RE)
    column = titles.reindex(df.index).ffill()
    if refused.any():                       # by the authors, under the samples they keep
        out = column.str.contains(_REFUSED_RE, na=False) & ~lonely & (df.notna().sum(axis=1) > 0)
        df = df[~out]
        column, lonely = titles[~refused].reindex(df.index).ffill(), lonely[df.index]
        df.attrs["refused"] = int(out.sum())
    rows = df[~lonely & (df.notna().sum(axis=1) > 0)].index
    if column[rows].nunique() < 2:
        return df
    return df.copy().assign(**{TITLES: column}).drop(index=titles.index)


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Drop fully-empty columns and unnamed/blank-named columns."""
    df = _unique_names(df.dropna(axis=1, how="all"))

    def unnamed(c):
        return c in ("", "nan", "None") or c.startswith("Unnamed")

    if df.shape[1] and unnamed(df.columns[0]) and _names_samples(df, df.columns[0]) \
            and not any(recognize(c) == "Sample" for c in df.columns):
        df = df.rename(columns={df.columns[0]: "Sample"})
    return df[[c for c in df.columns if not unnamed(c)]]


def _names_samples(df: pd.DataFrame, column) -> bool:
    """A text column where every row has its own name."""
    values = df[column].dropna()
    return (len(values) > 1 and values.is_unique
            and not pd.api.types.is_numeric_dtype(values)
            and _coerce_numeric(values.astype(str)).isna().mean() > 0.5)


# First cell of the rows that laboratories and papers add around the samples
_NOT_SAMPLES = {
    "detectionlimit", "detectionlimits", "limitofdetection", "lowerdetectionlimit",
    "limitededetection", "limitesdedetection", "lod", "loq", "lld", "mdl", "dl", "ldd",
    "analysismethod", "analyticalmethod", "method", "methode", "methodedanalyse",
    "isotopicmass", "isotope", "isotopes", "massnumber", "noofdata", "numberofdata", "sigma",
    "average", "avg", "mean", "moyenne", "median", "mediane", "min", "minimum", "max", "maximum",
    "stddev", "stdev", "std", "sd", "standarddeviation", "ecarttype", "rsd", "count",
}


def _is_not_a_sample(label) -> bool:
    text = unicodedata.normalize("NFKD", re.sub(r"\(.*?\)", "", clean_text(label)))
    return re.sub(r"[^a-z0-9]", "", text) in _NOT_SAMPLES


def _pop_units_row(df: pd.DataFrame, mapping: dict, strangers=()) -> tuple[pd.DataFrame, dict[str, str], dict[str, str]]:
    """
    Split off a row of units ("wt%", "ppb"…) sitting right under the header:
    the units of the columns that can be recognized, then those of all.
    """
    if df.empty:
        return df, {}, {}
    cells = {raw: df[raw].iloc[0] for raw, canon in mapping.items()
             if raw not in strangers and _canonical_unit(canon or recognize(f"{raw} (ppm)")) in ("wt%", "ppm")
             and pd.notna(df[raw].iloc[0]) and str(df[raw].iloc[0]).strip() and f"({df[raw].iloc[0]})" not in str(raw)}
    units = {raw: parse_unit(v) for raw, v in cells.items()}
    other = [raw for raw, v in cells.items() if units[raw] is None and of_something_else(v)]
    for raw in other:
        del units[raw]
    if not units or None in units.values():
        return df, {}, {}
    mapping |= dict.fromkeys(other)
    # a merged cell, or a lazy one: the unit is written once, over the first of its columns
    last = None
    for raw, canon in mapping.items():
        last = units.get(raw, last)
        kind = _canonical_unit(canon or recognize(f"{raw} (ppm)"))
        if last and raw not in units and raw not in other and split_unit(raw)[1] is None and kind == ("wt%" if last == "wt%" else "ppm") \
                and recognize(raw if canon else f"{raw} (ppm)"):
            units[raw] = last
    every = {raw: unit for raw in mapping if (unit := units.get(raw) or parse_unit(df[raw].iloc[0]))}
    every |= {raw: level[1] for raw, canon in mapping.items() if canon in LEVELS
              and (level := recognize_level(f"depth ({df[raw].iloc[0]})"))}
    return df.iloc[1:], units, every


def _is_percent_of(first: pd.Series, second: pd.Series) -> bool:
    """Ba 0.06 among the oxides, then Ba 614 among the traces: % and ppm."""
    ratio = (_coerce_numeric(second) / _coerce_numeric(first)).replace(np.inf, np.nan).median()
    return bool(5e3 < ratio < 2e4)


def _in_words(cells: pd.Series) -> bool:
    """Text and no number, under "Copper" or "in": a list of deposits or of references, not analyses."""
    cells = cells.dropna()
    return len(cells) > 0 and cells.map(lambda v: isinstance(v, str)).all() \
        and cells.str.contains(r"[^\W\d_]{4}").mean() > 0.5 and _coerce_numeric(cells).isna().all()


def _has_carbon_isotopes(df: pd.DataFrame) -> bool:
    from .stable import _rest                               # it reads this module

    return any(_rest(c, "13C") is not None for c in df.columns)


def _recognize_table(df: pd.DataFrame) -> RecognizedDataset:
    """One table: orientation, rows that are not samples, units, meaning of the columns."""
    above = df.attrs.pop("above", "")
    df = instruments.join_headers(df)
    if len(df):                                              # the header alone does not say what "Alkalinity" is
        df = df.rename(columns={c: f"{c} ({cell})" for c, cell in df.iloc[0].items() if isinstance(cell, str) and " as " in cell
                                and of_something_else(cell) | clean_text(c).startswith("alk") and recognize(f"{c} ({cell})")})
    instruments.refuse_table(df, above)
    if (signal := instruments.raw_signal(df, above)) is not None:
        return RecognizedDataset(df=signal.reset_index(drop=True), columns=[ColumnInfo(c, None, "unknown", "") for c in signal.columns],
                                 notes=["C'est le signal brut du laser, en coups par seconde, et pas encore des teneurs. Pour les autres figures, "
                                        "calcule d'abord les teneurs, avec un verre de référence passé dans la même séance"],
                                 lines=[int(i) if i > 0 else None for i in signal.index])
    if (pivoted := results.one_line_per_sample(df)) is None:
        pivoted = instruments.one_row_per_analysis(df)
    arranged = pivoted.attrs.pop("said", []) if pivoted is not None else []
    df = df if pivoted is None else pivoted
    df, notes = instruments.counts(df, above)
    notes += arranged
    table, upright = df, instruments.grain_sizes_in_rows(df)
    upright = _maybe_transpose(df) if upright is None else upright
    df = _titles_to_column(df) if upright is df else upright
    if note := df.attrs.pop("note", None):
        notes.append(note)
    if refused := df.attrs.pop("refused", 0):
        notes.append(f"{refused} analyse{'s' * (refused > 1)} sous un titre « Rejected », rejetée{'s' * (refused > 1)} par les auteurs : laissée{'s' * (refused > 1)} de côté")
    df, under = layouts.errors_under(_unique_names(df.dropna(axis=1, how="all")))
    df, notes = _errors_apart(_clean_frame(df)), notes + under
    mapping = recognize_dataframe(df)
    mapping |= _ages_named_as_ratios(df, mapping) | dict.fromkeys(strangers := not_elements(df.columns))
    if instruments.is_chromatography(df):                   # the height of a peak, not of a bed
        mapping |= {raw: None for raw, canon in mapping.items() if canon in LEVELS}

    called = [raw for raw, canon in mapping.items() if canon == "Sample"]
    if len(called) > 1 and pd.to_numeric(df[called[0]], errors="coerce").notna().all():
        better = next((raw for raw in called[1:] if df[raw].notna().mean() > 0.8 and pd.to_numeric(df[raw], errors="coerce").isna().mean() > 0.5), None)
        mapping |= dict.fromkeys(called[:called.index(better)]) if better else {}          # "ID" is a number, "Name" says more
    names = next((raw for raw, canon in mapping.items() if canon == "Sample"), None)
    first = df.columns[0] if df.shape[1] else None
    if names is None and first is not None and mapping[first] is None:
        names = first
    if names is not None:
        extra = df[names].map(lambda v: pd.notna(v) and _is_not_a_sample(v)).astype(bool)
        if extra.any():
            notes.append("Lignes retirées, ce ne sont pas des échantillons : "
                         + ", ".join(df.loc[extra, names].astype(str)))
            df = df[~extra]

    carbon = next((raw for raw in df.columns if split_unit(raw) == ("c", "wt%")), None)
    if carbon and "TOC" not in mapping.values() and any(split_unit(raw) == ("n", "wt%") for raw in df.columns) and _has_carbon_isotopes(df):
        mapping[carbon] = "TOC"
        notes.append(f"« {carbon} » est lue comme le carbone organique, à côté de δ13C et de l'azote. Si les carbonates n'ont pas été retirés "
                     "avant la mesure, laisse cette colonne de côté")
    under, before = df.iloc[0] if len(df) else {}, dict(mapping)
    df, row_units, every_unit = _pop_units_row(df, mapping, strangers)
    apart = [raw for raw, canon in before.items() if canon and mapping[raw] is None]
    notes += [f"« {raw} » laissée de côté : donnée en « {under[raw]} », et non en {before[raw]}" for raw in apart]
    spelled = {raw: unit for raw in every_unit if (unit := written_unit(under[raw]))}
    reading = instruments.Reading(df, mapping, row_units, above)
    df, notes = reading.df, notes + reading.notes
    row_units |= reading.units
    every_unit |= reading.units
    from .organic import is_pyrolysis                       # it reads this module

    if is_pyrolysis(df.columns):
        percent = {raw: "wt%" for raw, canon in mapping.items() if canon is None and raw not in row_units and split_unit(raw)[1] is None
                   and recognize(f"{raw} (wt%)") in ("TOC", "S")}
        row_units |= percent
        reading.elements = {raw: element for raw, element in reading.elements.items() if raw not in percent}
    mapping |= dict.fromkeys(reading.out)
    # "49Ti" and "Titanium" need their unit to be understood
    mapping |= {raw: recognize(f"{raw} ({unit})") or mapping[raw] for raw, unit in row_units.items() if raw not in reading.out}
    twice = []
    for raw, canon in mapping.items():
        again = f"{raw}.1"
        canon = canon or (recognize(f"{raw} (ppm)") if again in df else None)
        if _canonical_unit(canon) == "ppm" and raw not in row_units and again in df \
                and _is_percent_of(df[raw], df[again]):
            mapping[raw], mapping[again] = None, canon
            twice.append(raw)
    if twice:
        notes.append("Colonnes données deux fois, en % puis en ppm (celles en ppm sont utilisées) : "
                     + ", ".join(twice))
    masses = [raw for raw, canon in mapping.items() if canon is None
              and raw not in (*reading.out, *apart) and recognize(f"{raw} (ppm)") not in (None, *mapping.values())]
    if len(masses) > 1 or masses and not re.search(r"\d", masses[0]):
        notes.append(_aside_note(masses))
    else:
        masses = []
    if names is not None and mapping[names] is None and _names_samples(df, names) \
            and not df[names].dropna().astype(str).str.fullmatch(r"\s*\d+\s*/\s*\d+\s*\.?\s*").all() \
            and len(df) == df[names].notna().sum():
        mapping[names] = "Sample"
    if "Sample" not in mapping.values() and (written := instruments.column_of_names(df)) is not None:
        mapping[written] = "Sample"
    checks = instruments.not_analyses(df, [raw for raw, canon in mapping.items() if canon == "Sample" or raw == first])
    blanks = None
    if checks.any():
        label = next((raw for raw, canon in mapping.items() if canon == "Sample"), first)
        gone = list(dict.fromkeys(df.loc[checks, label].map(lambda v: "sans nom" if pd.isna(v) else str(v))))
        notes.append(("1 ligne de blanc ou d'étalonnage retirée : " if checks.sum() == 1 else f"{checks.sum()} lignes de blancs ou d'étalonnage retirées : ") + ", ".join(gone[:8]) + ("…" if len(gone) > 8 else ""))
        blanks, df = df[checks], df[~checks]
    if (struck := instruments.rejected(df)).any():
        label = next((raw for raw, canon in mapping.items() if canon == "Sample"), first)
        notes.append(f"{struck.sum()} analyse{'s' * int(struck.sum() > 1)} rejetée{'s' * int(struck.sum() > 1)} dans le logiciel de l'appareil (Rjct) : " + ", ".join(df.loc[struck, label].dropna().astype(str)))
        df = df[~struck]
    if {"SiO2", "MgO"} <= set(mapping.values()) and "LOI" not in mapping.values() and "Fo" not in mapping.values() \
            and (away := instruments.along_the_stage(df, next((raw for raw, canon in mapping.items() if canon == "Sample"), None))) is not None \
            and not any(canon == "Distance" and split_unit(raw)[0][:1] == "d" for raw, canon in mapping.items()):
        mapping |= {raw: None for raw, canon in mapping.items() if canon == "Distance"} | {"Distance (µm)": "Distance"}
        df = df.assign(**{"Distance (µm)": away})
        notes.append("Distance le long de chaque traversée calculée depuis les coordonnées X et Y de la platine, à partir de son premier point")
    for raw, canon in mapping.items():
        unit = row_units.get(raw) or _detect_unit(canon, raw)
        if canon and factor(unit, _canonical_unit(canon), canon) is None:
            mapping[raw] = None
            notes.append(f"« {raw} » laissée de côté : masse molaire inconnue de l'outil, écris-la en mg/L")
    df = df.infer_objects()
    for raw, canon in mapping.items():
        if canon == "Sample":                             # 12, that a gap in the column turned into 12.0
            if any(isinstance(v, float) and v.is_integer() for v in df[raw]):
                df[raw] = pd.Series([int(v) if isinstance(v, float) and v.is_integer() else v for v in df[raw]],
                                    index=df.index, dtype=object)
    mapping |= {raw: None for raw, canon in mapping.items() if _canonical_unit(canon) in ("wt%", "ppm") and _in_words(df[raw])}
    columns = [ColumnInfo(raw_name=raw, canonical=canonical, group=_detect_group(canonical),
                          unit=row_units.get(raw) or (every_unit.get(raw) if canonical in LEVELS else None)
                          or _detect_unit(canonical, raw))
               for raw, canonical in mapping.items()]
    return RecognizedDataset(df=df.reset_index(drop=True), columns=columns, notes=notes,
                             lines=[int(i) if i > 0 else None for i in df.index], across=upright is not table,
                             row_units=every_unit, without_unit=reading.elements, spelled=spelled, aside=masses, apart=blanks)


def _chemistry(dataset: RecognizedDataset) -> list[str]:
    return [c.canonical for c in dataset.columns if c.group not in ("metadata", "unknown")]


def _sample_keys(dataset: RecognizedDataset) -> pd.Series | None:
    """The sample names as text, or None when they cannot identify the rows."""
    found = {c.raw_name: dataset.df[c.raw_name] for c in dataset.columns if c.canonical == "Sample"}
    if not found:
        return None
    raw = dataset._best(found)
    keys = dataset.df[raw].map(lambda v: int(v) if isinstance(v, float) and v.is_integer() else v)
    if keys.isna().any() or not keys.astype(str).str.strip().is_unique:
        return None
    return keys.astype(str).str.strip()


def _join(base: RecognizedDataset, other: RecognizedDataset) -> bool:
    """Add to `base` the columns it lacks, if both sheets describe the same samples."""
    left, right = _sample_keys(base), _sample_keys(other)
    if left is None or right is None or 2 * right.isin(left).sum() < min(len(left), len(right)):
        return False
    known = {c.canonical for c in base.columns if c.canonical}
    again = [name for name in _chemistry(other) if name in known]
    if 2 * len(again) > len(_chemistry(other)):           # measured twice, another season or another method
        return False
    added = [c for c in other.columns
             if c.raw_name not in base.df and c.canonical not in known]
    if not added:
        return False

    joined = base.df.set_axis(left).join(other.df[[c.raw_name for c in added]].set_axis(right),
                                         how="outer")
    joined = joined.loc[[*left, *right[~right.isin(left)]]]
    sample = next(c.raw_name for c in base.columns if c.canonical == "Sample")
    joined[sample] = joined.index
    base.lines += [None] * (len(joined) - len(base.lines))
    base.df = joined.reset_index(drop=True)
    base.columns += added
    base.without_unit |= {c.raw_name: other.without_unit[c.raw_name] for c in added if c.raw_name in other.without_unit}
    base.spelled |= {c.raw_name: other.spelled[c.raw_name] for c in added if c.raw_name in other.spelled}
    base.notes += [note for note in other.notes if note not in base.notes]
    return True


def _only_words(ds: RecognizedDataset) -> bool:
    """A sheet that explains the columns: "SiO2" is there, with not one number under it."""
    numbers = [c.raw_name for c in ds.columns if c.canonical and c.canonical not in ("Sample", "Rock_type", "Group")]
    if any(ds._numbers(raw).notna().any() for raw in numbers):
        return False
    return any(re.search(r"[^\W\d_]{4}", str(v)) for raw in numbers for v in ds.df[raw].dropna())       # not "n.d."


def _load_excel(path: Path, sheet: str | None = None, kind: str = workbook.EXCEL) -> RecognizedDataset:
    """
    The sheet asked for, else the richest one, completed by the sheets that describe
    the same samples.
    """
    from . import together

    tables, reports, refused = {}, {}, None
    sheets = workbook.sheets(path, kind)
    if sheet is None and (ions := instruments.one_ion_per_sheet(sheets)) is not None:
        dataset = _recognize_table(ions)
        dataset.notes.insert(0, f"Une feuille par ion : {len(ions.attrs['ions'])} feuilles réunies, avec leur colonne « Amount »")
        return dataset
    for name, raw in sheets.items():
        if raw.empty:
            continue
        rows = raw.values.tolist()
        instruments.refuse_plate(rows)
        try:
            table = instruments.report(rows)
        except ValueError as e:
            refused = e
            continue
        table = _sheet_table(raw) if table is None else table
        single = instruments.one_row_per_analysis(table)
        if single is not None and single.attrs.get(instruments.REPORT):
            reports[name] = single
            continue
        try:
            tables[name] = _recognize_table(table)
        except ValueError as e:
            refused = e
    if reports:                                  # a sheet for each sample
        rows = pd.concat([single.assign(Sample=name) for name, single in reports.items()])
        main, rows.index = next(iter(reports)), range(-len(rows), 0)
        tables[main] = _recognize_table(rows)
        if len(reports) > 1:
            tables[main].notes.insert(0, f"Une feuille par échantillon : {len(reports)} feuilles réunies")
    if not tables:
        raise refused or ValueError("classeur vide")
    tables = {name: table for name, table in tables.items() if not _only_words(table)} or tables
    sheets = [name for name, table in tables.items() if _chemistry(table) or instruments.is_counts(table.df)
              or any(c.canonical in (*UPB_AGES, BEST_AGE) for c in table.columns)]
    if sheet not in (None, together.ALL, *sheets):
        raise ValueError(f"pas de chimie dans une feuille « {sheet} ». Feuilles possibles : "
                         + ", ".join(sheets))
    def known(name):
        return sum(c.canonical is not None for c in tables[name].columns)

    # the solutions of the calibration, or its checks, may have more elements than the samples
    measured = [name for name in sheets if not together.CHECKS.search(name) and (known(name) > 2 or instruments.is_counts(tables[name].df))]
    main = sheet if sheet in tables else max(tables, key=lambda name: (known(name), len(tables[name].without_unit)))
    if sheet is None and measured and together.CHECKS.search(main):
        main = max(measured, key=lambda name: known(name) + instruments.counted(tables[name].df))
    richest = main if sheet is None and main in sheets else max(sheets or tables, key=known)
    alike = [name for name in sheets if name == richest or together.alike(tables[richest], tables[name])]
    samples = [name for name in alike if not together.CHECKS.search(name)]
    if len(samples) > 1:                         # the standards are not samples
        alike = samples
    others = [name for name in sheets if name not in alike and not together.CHECKS.search(name)]
    if sheet == together.ALL and len(alike) < 2:
        raise ValueError("pas deux feuilles avec les mêmes colonnes")
    if sheet == together.ALL or sheet is None and len(alike) > 1 and not others and together.surely({n: tables[n] for n in alike}):
        order = [*([richest] if richest in alike else []), *alike,
                 *[name for name in tables if name not in alike and (name not in sheets or not together.alike(tables[richest], tables[name]))]]
        dataset, below, beside, _ = together.gather({name: tables[name] for name in order}, together.SHEET, sheets)
        dataset.sheet, dataset.sheets, dataset.together = together.ALL, sheets, alike
        apart = [name for name in sheets if name not in (*below, *beside)]
        if beside:
            dataset.notes.insert(0, "Feuilles réunies par nom d'échantillon : " + ", ".join([*below, *beside]))
        dataset.notes.insert(0, f"{len(below)} feuilles réunies, elles ont les mêmes colonnes : {', '.join(below)}. "
                                f"La colonne « {together.SHEET} » dit d'où vient chaque ligne")
        if apart:
            dataset.notes.append("Feuilles laissées de côté : " + ", ".join(apart))
        return dataset
    dataset = tables.pop(main)
    dataset.sheet, dataset.sheets, dataset.together = main, sheets, alike if len(alike) > 1 else []
    joined = [name for name, table in tables.items() if _join(dataset, table)]
    apart = [name for name in sheets if name not in (main, *joined)]
    if joined:
        dataset.notes.insert(0, "Feuilles réunies par nom d'échantillon : " + ", ".join([main, *joined]))
    if apart:
        dataset.notes.append(f"Feuille « {main} » lue. Laissées de côté (autres échantillons, noms "
                             "répétés ou mêmes colonnes) : " + ", ".join(apart))
    return dataset


def _aside_note(columns: list[str]) -> str:
    return "Colonnes sans unité, laissées de côté : " + ", ".join(columns) \
        + f". Si ce sont des ppm, écris « {columns[0]} ppm » dans l'en-tête" if columns else ""


def _calculated_notes(dataset: RecognizedDataset) -> list[str]:
    names = {c.canonical for c in dataset.columns}
    if not names & {"Si", "SiO2"} or not names & {element for element, _ in SHARES.values()}:
        return []
    found = dataset.canonical_df().attrs.get("from_elements")
    return ["Oxydes calculés d'après les éléments : " + ", ".join(found) + (" (tout le fer compté en FeO)" if "FeOT" in found else "")] if found else []


def out_of_limits(dataset: RecognizedDataset) -> tuple[int, int]:
    """How many values are given as below ("<0.5") and as above (">100") what the method measures."""
    cells = [str(v).strip() for c in dataset.columns if c.group not in ("metadata", "unknown")
             for v in dataset.df[c.raw_name] if isinstance(v, str)]
    cells = [v for v in cells if re.match(r"[<>]\s*[\d.,]", v)]
    below = sum(v[0] == "<" for v in cells)
    return below, len(cells) - below


def _limit_notes(dataset: RecognizedDataset) -> list[str]:
    below, above = out_of_limits(dataset)
    notes = []
    if below:
        notes.append(f"{below} valeur{'s' * (below > 1)} sous la limite de détection, "
                     "comptée" + "s" * (below > 1) + " à la moitié de cette limite")
    if above:
        notes.append(f"{above} valeur{'s' * (above > 1)} au-dessus de la limite de mesure, "
                     "comptée" + "s" * (above > 1) + " à cette limite")
    if fillers := dataset.fillers:
        names = sorted({c.canonical for c in dataset.columns if c.raw_name in fillers})
        notes.append("Éléments mesurés par plusieurs méthodes, les trous de l'une comblés par l'autre : "
                     + ", ".join(names[:12]) + (f" et {len(names) - 12} autres" if len(names) > 12 else ""))
    return notes


def _one_line(header) -> str:
    return re.sub(r"\s*\n\s*(?=/)", "", str(header)).replace("\n", " ")


def _isotope_notes(dataset: RecognizedDataset) -> list[str]:
    """Which ratio is used when a table gives the measured and the initial one."""
    notes = []
    for ratio in sorted({c.canonical for c in dataset.columns if c.group == "isotope" or c.canonical in UPB_AGES}):
        found = {c.raw_name: dataset._numbers(c.raw_name)
                 for c in dataset.columns if c.canonical == ratio}
        found = {raw: values for raw, values in found.items() if values.notna().any()}
        if len(found) > 1:
            used = dataset._best(found)
            notes.append(f"{ratio} : colonne « {_one_line(used)} » utilisée, pas "
                         + ", ".join(f"« {_one_line(raw)} »" for raw in found if raw != used))
    return notes


def load(path: str | Path, sheet: str | None = None) -> RecognizedDataset:
    """Load a CSV or Excel file and recognize all geochemical columns.

    sheet : sheet of the workbook to read; by default the one with the most
            recognized columns, or all of them when they are one table cut in parts (the same
            columns, other samples). `sheets` lists those that hold chemistry; "*" puts together
            those of `together`, and `origins` says where each row comes from.

    Robust to: wrong/auto delimiters, decimal commas, titles above the table,
    blank or ragged rows, UTF-8 BOM and UTF-16, transposed tables, trailing empty
    columns, rows of detection limits, methods or averages, rows that only name the
    group of the next samples, and Excel files with majors and traces on separate sheets. `notes` says what was changed or left out.
    """
    dataset = _read(path, sheet)
    dataset.notes += _isotope_notes(dataset) + _limit_notes(dataset) + _calculated_notes(dataset)
    return dataset


def _read(path: str | Path, sheet: str | None = None) -> RecognizedDataset:
    """load(), without the remarks that depend on the whole table."""
    path = Path(path)
    with open(path, "rb") as file:
        start = file.read(4000)
    kind = workbook.kind(start)
    if kind == workbook.TEXT and path.suffix.lower() in (".xlsx", ".xls") and start[:2] not in (b"\xff\xfe", b"\xfe\xff") \
            and (b"\0" in start or not re.search(rb"[\t;,]", start)):
        raise ValueError("ce n'est pas un vrai classeur Excel. Ouvre-le dans ton tableur et enregistre-le en .xlsx ou en .csv")
    if kind != workbook.TEXT:
        dataset = _load_excel(path, sheet, kind)
    elif sheet is not None:
        raise ValueError("seul un classeur Excel a des feuilles")
    else:
        table = _read_csv_smart(path)
        dataset = _recognize_table(table)
        if wide := table.attrs.pop("wide", None):
            dataset.notes.append("Cellules laissées de côté, à droite du dernier en-tête, lignes : "
                                 + ", ".join(map(str, wide[:10])) + ("…" if len(wide) > 10 else ""))
    return _marks_of_databases(dataset)


# -9999, -8888 and -7777 of the USGS: no data, not measured, not reported
_MISSING = (-999, -999.25, -99999, -999999, *(-1111 * k for k in range(1, 10)))


def _marks_of_databases(dataset: RecognizedDataset) -> RecognizedDataset:
    """
    "-9999" for what is missing, and "-0.1" for "<0.1", as geological surveys write them.

    Small negative values are also what a probe or a laser gives around zero. They are all
    different then, where the same limits come back.
    """
    numbers = {c.raw_name: pd.to_numeric(dataset.df[c.raw_name], errors="coerce") for c in dataset.columns
               if c.canonical not in ("Sample", "Rock_type")}
    empty = {raw: v.isin(_MISSING) for raw, v in numbers.items()}
    empty = {raw: v for raw, v in empty.items() if v.any()}
    amounts = [c.raw_name for c in dataset.columns if _canonical_unit(c.canonical) in ("wt%", "ppm") and c.canonical not in ("LOI", "Total")]
    below = {raw: numbers[raw].where((numbers[raw] < 0) & ~numbers[raw].isin(_MISSING)) for raw in amounts}
    below = {raw: v for raw, v in below.items() if v.notna().any()}
    count, different = sum(int(v.notna().sum()) for v in below.values()), sum(v.nunique() for v in below.values())
    if count < 3 or different > 0.7 * count:
        below = {}
    if not empty and not below:
        return dataset
    df = dataset.df.copy()
    for raw, cells in empty.items():
        df[raw] = df[raw].mask(cells)
    for raw, limits in below.items():
        df[raw] = df[raw].astype(object).where(limits.isna(), "<" + (-limits).map("{:g}".format))
    notes = list(dataset.notes)
    if empty:
        written = sorted({f"{v:g}" for raw, cells in empty.items() for v in numbers[raw][cells]})
        notes.append(f"Cases vidées : {' et '.join(written)} y marque une valeur absente")
    if below:
        shown = f"{next(iter(below.values())).dropna().iloc[0]:g}"
        notes.append(f"{count} teneurs négatives lues comme des limites de détection : {shown} pour « <{shown[1:]} »")
    return replace(dataset, df=df, notes=notes)
