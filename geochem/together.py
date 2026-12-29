"""
Several tables that are one: the sheets of a workbook, or the files that an instrument
writes, one for each session. Those with the same columns go one below the other, those
about the same samples side by side.

    data = geochem.load_together(["run1.csv", "run2.csv"])
    df = data.canonical_df(keep=["Fichier"])                  # to color by the file
"""
from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pandas as pd

from . import recognizer as r, uncertainty
from .laser import channels
from .recognizer import DATED, LEVELS, ColumnInfo, RecognizedDataset
from .units import factor

ALL = "*"                              # asked for as a sheet: those with the same columns, together
SHEET, FILE = "Feuille", "Fichier"     # the column that says where each row comes from
_METERS = {"m": 1.0, "cm": 0.01, "mm": 0.001, "km": 1000.0}
# standards, and what the author set apart
CHECKS = re.compile(r"standard|\bstd|\bcalib|quality control|r[eé]f[eé]rence|blank|blanc|[eé]talon|plotdat|\bqc\b|"
                     r"alter(ed|ation)|alt[eé]r[eé]|reject|rejet|exclu|discard|outlier|discordant|[eé]cart[eé]", re.I)


# ── What goes with what ─────────────────────────────────────────────────────────

def _measured(data: RecognizedDataset) -> set[str]:
    return {c.canonical for c in data.columns if c.canonical in DATED or c.group not in ("metadata", "unknown")} | set(channels(data.df))


def alike(a: RecognizedDataset, b: RecognizedDataset) -> bool:
    """Whether one can go below the other: half of what the smaller one measures, two things at least."""
    a, b = _measured(a), _measured(b)
    return bool(a) and (a == b or 2 * len(a & b) >= max(min(len(a), len(b)), 4))


def surely(tables: dict[str, RecognizedDataset]) -> bool:
    """Whether these sheets are one table cut in parts: the same columns, other samples, no standards."""
    first, *others = tables.values()
    if any(CHECKS.search(name) for name in tables) or any(_measured(t) != _measured(first) for t in others):
        return False
    seen = set()
    for table in tables.values():
        names = {str(v).strip() for c in table.columns if c.canonical == "Sample" for v in table.df[c.raw_name].dropna()}
        names = {name for name in names if re.search(r"[^\W\d_]", name)}      # 1, 2, 3… in each sheet say nothing
        if names & seen:
            return False
        seen |= names
    return True


# ── One below the other ─────────────────────────────────────────────────────────

def _beside(data: RecognizedDataset) -> dict[str, tuple[str, tuple]]:
    """{header: (header it goes with, its kind, how it is given)} of the errors and correlations."""
    info = {c.raw_name: c for c in data.columns}
    of = {info[raw].canonical: raw for raw in info if raw in data.used}
    found = {header: (how.of, "error", (how.level, how.relative, how.unit or info[how.of].unit))
             for header, (_, how) in uncertainty.find(data, every_column=True).items()}
    for header, (ratio, kind) in data.companions.items():
        found[header] = of.get(ratio), kind, re.sub(r"\.\d+$", "", header).strip().lower()
    for header, ratio in data._upb_correlations().items():
        found[header] = of.get(ratio), "correlation", None
    return found


def _free(name: str, taken) -> str:
    """The name, or "name.1"… as pandas writes a header given twice."""
    if name not in taken:
        return name
    name = re.sub(r"\.\d+$", "", name)
    return next(f"{name}.{i}" for i in range(1, len(taken) + 2) if f"{name}.{i}" not in taken)


def _in_unit_of(data: RecognizedDataset, column: ColumnInfo, unit: str, comma: str) -> pd.Series | None:
    """The numbers of a column in another unit; None when it cannot be."""
    if column.canonical in LEVELS:
        if column.unit in _METERS and unit in _METERS:
            return data._numbers(column.raw_name, comma) * _METERS[column.unit] / _METERS[unit]
        return None
    ratio = factor(unit, r._canonical_unit(column.canonical), column.canonical)
    return data._numbers(column.raw_name, comma) / ratio if ratio else None


def _errors_as(wanted, given, sigma, data, column, comma, unit) -> pd.Series | None:
    """
    The errors of a column written as those of another table: level, in % or not, unit.
    None when one of them does not say its level.
    """
    if sigma is None or (wanted[0] is None) != (given[0] is None):
        return None
    error = sigma * (wanted[0] or 1)
    if wanted[1]:
        return 100 * error / data._numbers(column.raw_name, comma).abs()
    ratio = factor(wanted[2] or unit, r._canonical_unit(column.canonical), column.canonical)
    return error / ratio if ratio else None


def _with_points(data: RecognizedDataset) -> RecognizedDataset:
    """Decimal commas written as points, so that another file can be read with this one."""
    beside = _beside(data)
    numbers = [c.raw_name for c in data.columns if c.canonical not in ("Sample", "Rock_type")
               and (c.canonical or c.raw_name in beside)]
    df = data.df.copy()
    for raw in numbers:
        if any(isinstance(v, str) for v in df[raw]):
            df[raw] = df[raw].map(lambda v: v.replace(".", "").replace(",", ".") if isinstance(v, str) and re.search(r"\d,\d", v) else v)
    return replace(data, df=df)


def _comma(data) -> str:
    return r._file_comma_style(data.df[c.raw_name] for c in data.columns if c.canonical and c.canonical not in ("Sample", "Rock_type"))


def _below(base: RecognizedDataset, other: RecognizedDataset, label: str) -> None:
    """Adds the rows of `other` to `base`: each column under the one that measures the same thing."""
    mine, theirs = {c.raw_name: c for c in base.columns}, {c.raw_name: c for c in other.columns}
    my_used, their_used, comma = base.used, other.used, _comma(other)
    my_errors, their_errors = _beside(base), _beside(other)
    under, converted, left = {}, {}, []              # {their header: mine}, numbers in my unit, errors left out

    def match(raw, target) -> bool:
        a, b = theirs[raw], mine[target]
        if a.unit != b.unit and a.canonical and a.canonical not in ("Sample", "Rock_type"):
            values = _in_unit_of(other, a, b.unit, comma)
            if values is None:
                return False
            converted[raw] = values
        under[raw] = target
        return True

    aside = {*my_errors, *their_errors}
    both = {raw for raw in theirs if raw in mine and raw not in aside and theirs[raw].canonical == mine[raw].canonical}
    # what is drawn goes under what is drawn, when the other table does not have that very column
    for raw in (c for c in theirs if c in their_used and theirs[c].canonical):
        same = [name for name in my_used if mine[name].canonical == theirs[raw].canonical and name not in both and name not in under.values()]
        if same:
            match(raw, same[0])
    for raw in theirs:
        if raw in both and raw not in under and raw not in under.values():
            match(raw, raw)
    names = list(base.df.columns)
    for raw, column in theirs.items():
        if raw in under or raw in their_errors:
            continue
        name = _free(raw, names)
        names.append(name)
        under[raw] = name
        base.columns.append(replace(column, raw_name=name))
        for kept, given in ((base.row_units, other.row_units), (base.without_unit, other.without_unit), (base.spelled, other.spelled)):
            if raw in given:
                kept[name] = given[raw]
    # an error goes with its element, wherever it is written
    sigmas = None
    for raw, (of, kind, how) in their_errors.items():
        target = under.get(of)
        found = next((name for name, (its, same, _) in my_errors.items() if its == target and same == kind), None)
        mine_is = my_errors[found][2] if found else how
        if target is not None and kind == "error" and (mine_is != how or of in converted):
            if sigmas is None:
                sigmas = uncertainty.table(other)
            sigma = sigmas.get(theirs[of].canonical) if of in their_used else None
            unit = mine[target].unit if target in mine else theirs[of].unit
            values = _errors_as(mine_is, how, sigma, other, theirs[of], comma, unit)
            if values is None:
                left.append(raw)
                continue
            converted[raw] = values
        elif target is None or mine_is != how:
            left.append(raw)
            continue
        if found:
            under[raw] = found
        else:
            name = _free(raw, names)
            names.insert(names.index(target) + 1, name)
            under[raw] = name
            base.columns.append(replace(theirs[raw], raw_name=name))
    if left:
        base.notes.append(f"Erreurs de « {label} » laissées de côté, données autrement que dans les autres : " + ", ".join(left))

    rows = pd.DataFrame({under[raw]: converted.get(raw, other.df[raw]) for raw in theirs if raw in under}, index=other.df.index)
    parts = [part.dropna(axis=1, how="all").astype(object) for part in (base.df, rows)]
    base.df = pd.concat(parts, ignore_index=True).reindex(columns=names).infer_objects()
    base.lines += other.lines if other.across == base.across else [None] * len(other.lines)


def _session(tables: dict[str, RecognizedDataset]) -> bool:
    """Whether these are the raw signals of a laser, all with the same isotopes: hundreds of files, one for each analysis."""
    first = next(iter(tables.values())).df.columns
    return all(first.equals(t.df.columns) for t in tables.values()) and bool(channels(next(iter(tables.values())).df))


def stack(tables: dict[str, RecognizedDataset], column: str) -> RecognizedDataset:
    """These tables one below the other; `column` says where each row comes from."""
    if len(tables) == 1:
        return next(iter(tables.values()))
    signals = _session(tables)
    commas = {} if signals else {name: _comma(table) for name, table in tables.items()}
    if len(set(commas.values())) > 1 and not signals:
        tables = {name: _with_points(t) if commas[name] == "decimal" else t for name, t in tables.items()}
    (first, base), *others = tables.items()
    base = replace(base, df=base.df.copy(), columns=list(base.columns), lines=list(base.lines), notes=[],
                   row_units=dict(base.row_units), without_unit=dict(base.without_unit), spelled=dict(base.spelled))
    origins, twice, kept = [first] * len(base.df), [], {first: base}
    for name, table in others:
        if any(len(table.df) == len(t.df) and table.df.equals(t.df) for t in kept.values()):
            twice.append(name)
            continue
        kept[name] = table
        if signals:
            base.lines += table.lines
        else:
            _below(base, table, name)
        origins += [name] * len(table.df)
    if signals:
        base.df = pd.concat([t.df for t in kept.values()], ignore_index=True)
    inner = [t.origins[i] if t.origins else None for n, t in tables.items() if n not in twice for i in range(len(t.df))]
    notes = {name: [n for n in t.notes] for name, t in tables.items() if name not in twice}
    for name, own in notes.items():
        for note in own:
            if all(note in every for every in notes.values()):
                base.notes += [note] * (note not in base.notes)
            else:
                base.notes.append(f"{name} : {note}")
    if twice:
        base.notes.append("Laissés de côté, identiques à un autre : " + ", ".join(twice))
    if len(set(origins)) > 1:
        title = _free(column, base.df.columns)
        shown = {name: Path(name).stem if column == FILE else name for name in origins}        # in a legend
        base.df[title] = [shown[name] if len(set(shown.values())) == len(shown) else name for name in origins]
        base.origin_column = title
        base.columns.append(ColumnInfo(title, None, "unknown", ""))
        base.origins = [f"{name}, {deeper}" if deeper else name for name, deeper in zip(origins, inner)]
    return base


def gather(tables: dict[str, RecognizedDataset], column: str,
           order: list[str]) -> tuple[RecognizedDataset, list[str], list[str], list[str]]:
    """
    One table of all those that go with the first, their rows in this order. And the names
    of those one below the other with it, of those beside, of those left apart.
    """
    families: list[dict] = []
    for name, table in tables.items():
        family = next((f for f in families if alike(next(iter(f.values())), table)), None)
        if family is None:
            families.append(family := {})
        family[name] = table
    order = [*order, *tables]
    families = [{name: family[name] for name in sorted(family, key=order.index)} for family in families]
    main, *others = families
    data, beside, apart = stack(main, column), [], []
    for family in others:
        other = stack(family, column)
        rows = len(data.df)
        if r._join(data, other):
            beside += family
            if data.origins:
                data.origins += [", ".join(family)] * (len(data.df) - rows)
        else:
            apart += family
    return data, list(main), beside, apart


# ── Files ───────────────────────────────────────────────────────────────────────

def load_together(paths, names: list[str] | None = None) -> RecognizedDataset:
    """
    Several files as one table. With the same columns, one below the other, whatever their order,
    their headers and their units: the column "Fichier" says which one each row is from, and
    `origins` and `lines` where. About the same samples, side by side. `notes` says which were left
    out. names : of the files, to show instead of theirs.
    """
    paths = [Path(p) for p in paths]
    labels = []
    for name in names or [p.name for p in paths]:
        labels.append(name if name not in labels else f"{name} ({labels.count(name) + 1})")
    if len(paths) == 1:
        return r.load(paths[0])
    tables, refused, unknown = {}, {}, {}            # unknown: with samples, and columns that no figure knows
    for path, label in zip(paths, labels):
        try:
            table = r._read(path)
            if _measured(table):
                tables[label] = table
            elif any(c.canonical == "Sample" for c in table.columns):
                unknown[label] = table
            else:
                raise ValueError("aucune colonne reconnue")
        except Exception as e:                       # one bad file does not lose the others
            refused[label] = str(e) or type(e).__name__
    if not tables:
        refused |= dict.fromkeys(unknown, "aucune colonne reconnue")
        raise ValueError(" ; ".join(f"« {name} » : {why}" for name, why in refused.items()))
    if not _session(tables):
        richest = max(tables, key=lambda n: sum(alike(tables[n], t) for t in tables.values()) * 1000 + len(_measured(tables[n])))
        tables = {richest: tables[richest], **tables}
    data, below, beside, apart = gather(tables, FILE, labels)
    for name, table in unknown.items():
        rows = len(data.df)
        if r._join(data, table):
            beside.append(name)
            if data.origins:
                data.origins += [name] * (len(data.df) - rows)
        else:
            refused[name] = "aucune colonne reconnue, ni les mêmes échantillons que les autres"
    if len(below) > 1:
        data.notes.insert(0, f"{len(below)} fichiers réunis : {', '.join(below)}. La colonne « {FILE} » dit d'où vient chaque ligne")
    if beside:
        data.notes.insert(0, "Fichiers réunis par nom d'échantillon : " + ", ".join([*below, *beside]))
    if apart:
        data.notes.append(f"Fichiers laissés de côté, ni les mêmes colonnes ni les mêmes échantillons : {', '.join(apart)}")
    data.notes += [f"« {name} » laissé de côté : {why}" for name, why in refused.items()]
    data.sheet, data.sheets, data.together = "", [], []
    data.notes += r._isotope_notes(data) + r._limit_notes(data) + r._calculated_notes(data)
    return data
