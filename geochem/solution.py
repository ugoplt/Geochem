"""
From the concentrations that an ICP-MS or an ICP-OES measured in a solution to those of the rock:

    C(rock) = (C(solution) x dilution - mean of the procedural blanks) x volume / mass

and, below three standard deviations of these blanks, a detection limit ("<0.03").

    data = geochem.load("run.csv")
    found = dilute(data, Settings(mass=0.1, volume=50))           # g, mL
    found.table                                                   # ppm, 1σ
"""
from __future__ import annotations

import re
from typing import NamedTuple

import numpy as np
import pandas as pd

from . import uncertainty
from .aliases import recognize
from .instruments import _plain, _to_number
from .units import parse_unit, split_unit

LEAST = 3                                       # blanks, to know how much they vary
_PER_LITER = {"g/L": 1e6, "mg/L": 1e3, "µg/L": 1.0, "ng/L": 1e-3, "ppm": 1e3, "ppb": 1.0, "ppt": 1e-3}      # in µg/L; a solution weighs 1 kg/L
_WORDS = re.compile(r"(?<![a-z])(?:[a-z]*blanks?|blks?|blancs?|[ic]cb|mb|lrb|lb|db|tpb|prb)(?![a-z])", re.I)
# what went through the chemistry with the samples, and what only checks the instrument
_CHEMISTRY = re.compile(r"proced|process|digest|method|chim|prep|total|(?<![a-z])(?:mb|lrb|lb|db|tpb|prb)(?![a-z])", re.I)
_INSTRUMENT = re.compile(r"cal|std|(?<![a-z])[ic]cb(?![a-z])|rinse|rin[cç]|instr|dilu[ea]nt|acid|hno3|tube", re.I)
_MASS = {"weight", "sampleweight", "mass", "samplemass", "masse", "prisedessai", "testportion", "powderweight", "weighed", "poids"}
_VOLUME = {"volume", "finalvolume", "finalvol", "vol", "volumefinal", "digestvolume", "samplevolume"}
_DILUTION = {"dilution", "dilutionfactor", "dilfactor", "dil", "dilratio", "manualdilution", "facteurdedilution", "facteurdilution", "totaldilution", "totaldil"}


class Settings(NamedTuple):
    mass: float | None = None                   # g of rock
    volume: float | None = None                 # mL of the solution that this mass became
    dilution: float = 1                         # of this solution before it was measured, when the software did not count it
    samples: dict = {}                          # {name: [mass, volume, dilution]}, None where the common one holds
    blanks: tuple[str, ...] | None = None       # names of the solutions to subtract; None: the procedural blanks found by their names
    applied: bool | None = None                 # the dilutions of the file are already in its concentrations
    kind: str = "rock"                          # or "water": what was measured is what is looked for


class Found(NamedTuple):
    table: pd.DataFrame
    notes: list[str]
    limits: dict[str, float]                    # {column of the table: 3σ of the blanks, µg/L in the solution}


def measured(dataset) -> dict[str, float]:
    """{header: what turns its values into µg/L} of the elements given as a content of a solution."""
    return {c.raw_name: _PER_LITER[c.unit] for c in dataset.columns
            if c.canonical and c.group not in ("metadata", "unknown", "isotope") and c.unit in _PER_LITER and c.canonical not in ("pH", "EC", "LOI", "Total")}


def _names(dataset, df) -> pd.Series:
    column = next((c.raw_name for c in dataset.columns if c.canonical == "Sample"), None)
    if column is None:
        return pd.Series([f"ligne {n or i + 1}" for i, n in enumerate(dataset.lines)] if df is dataset.df else "", index=df.index, dtype=object)
    return df[column].map(lambda v: "" if pd.isna(v) else str(v).strip())


def _beside(dataset, names: set[str], kind: str) -> tuple[str, float] | None:
    """The column of the masses, volumes or dilutions, and what turns it into g or mL."""
    for c in dataset.df.columns:
        bare = re.sub(r"[(\[].*?[)\]]", "", str(c))
        inside = re.search(r"[(\[]\s*(\w+)\s*[)\]]", str(c))
        unit = (inside[1] if inside else "").lower()
        if _plain(bare) in names and (unit in {"mass": ("g", "mg"), "volume": ("ml", "l")}.get(kind, ("",))):
            if pd.to_numeric(dataset.df[c], errors="coerce").gt(0).any():
                return str(c), {"mg": 1e-3, "l": 1e3}.get(unit, 1.0)
    return None


def _dilution(dataset) -> dict | None:
    """The column of the dilutions. "Total Dil." of MassHunter is already in its concentrations."""
    found = _beside(dataset, _DILUTION, "dilution")
    if found is None or pd.to_numeric(dataset.df[found[0]], errors="coerce").dropna().eq(1).all():
        return None
    return {"column": found[0], "applied": True if _plain(found[0]) == "totaldil" else None}


def _blanks(dataset) -> tuple[list[str], list[str]]:
    """The solutions whose name is that of a blank, and those of them that went through the chemistry."""
    every = [*(_names(dataset, dataset.apart) if dataset.apart is not None else []), *_names(dataset, dataset.df)]
    every = [n for n in every if n]
    named = [n for n in dict.fromkeys(every) if n and _WORDS.search(re.sub(r"[_\d]", " ", n))]
    if 2 * sum(n in named for n in _names(dataset, dataset.df)) > len(dataset.df):          # "DB-1", "DB-2"…: the samples of a place
        named = [n for n in named if re.search(r"blank|blk|blanc", n, re.I)]
    procedural = [n for n in named if _CHEMISTRY.search(re.sub(r"[_\d]", " ", n)) and not re.search(r"cal|std", n, re.I)]
    return named, procedural or [n for n in named if not _INSTRUMENT.search(n)]


def choices(dataset) -> dict:
    """What to ask for, with a first answer."""
    named, blanks = _blanks(dataset)
    columns, dilution = measured(dataset), _dilution(dataset)
    mass, volume = _beside(dataset, _MASS, "mass"), _beside(dataset, _VOLUME, "volume")
    samples = {}
    if mass or volume:
        def read(found):
            return pd.to_numeric(dataset.df[found[0]], errors="coerce") * found[1] if found else pd.Series(np.nan, index=dataset.df.index)

        samples = {name: [round(m, 9) if m > 0 else None, round(v, 9) if v > 0 else None, None]
                   for name, m, v in zip(_names(dataset, dataset.df), read(mass), read(volume)) if name and (m > 0 or v > 0)}
    solid = any(c.unit in ("wt%", "g/kg") and c.canonical and c.group != "metadata" for c in dataset.columns)
    asides = len(named) > 0 and dataset.apart is not None
    return {"possible": bool(columns), "offered": len(columns) >= 3 and not solid and bool(asides or dilution or mass or volume),
            "names": list(dict.fromkeys(n for n in _names(dataset, dataset.df) if n)), "blanks": named, "dilution": dilution,
            "columns": len(columns),
            "first": {"mass": None, "volume": None, "dilution": 1, "samples": samples, "blanks": blanks, "applied": dilution and dilution["applied"], "kind": "rock"}}


def _header(raw: str) -> str:
    """'52  Cr  [ He ] (ppb)' → '52  Cr  [ He ]'"""
    for m in re.finditer(r"[(\[]([^)\]]*)[)\]]", raw):
        if parse_unit(m[1]):
            return (raw[:m.start()] + raw[m.end():]).strip()
    words = re.split(r"[\s_]+", raw.strip())
    return raw.strip()[:-len(words[-1])].strip(" _") if len(words) > 1 and parse_unit(words[-1]) else raw.strip()


def _own(name: str, given: dict):
    """What is given for this sample: under its name, or under the beginning of it."""
    if name in given:
        return given[name]
    return next((v for k, v in given.items() if re.match(re.escape(k) + r"(?![A-Za-z0-9])", name)), None)


def _cells(column: pd.Series) -> tuple[pd.Series, pd.Series]:
    """The values, and the limits of those that are written "<0.5"."""
    below = column.map(lambda v: isinstance(v, str) and v.strip()[:1] == "<").astype(bool)
    values = column.map(lambda v: np.nan if pd.isna(v) else float(v) if not isinstance(v, str) else _to_number(v)).astype(float)
    return values.mask(below), values.where(below)


def dilute(dataset, settings: Settings) -> Found:
    """The table of the rocks. ValueError when something is missing."""
    columns, s = measured(dataset), settings
    if not columns:
        raise ValueError("aucune colonne de ce tableau n'est la teneur d'une solution (ppb, µg/L, mg/L…)")
    water, notes = s.kind == "water", []
    given = _dilution(dataset)
    applied = given["applied"] if given and s.applied is None else s.applied
    if given and applied is None:
        raise ValueError(f"la colonne « {given['column']} » est-elle déjà comptée dans les teneurs ? Dis-le pour que la dilution ne soit pas appliquée deux fois")
    whole = pd.concat([dataset.apart, dataset.df]) if dataset.apart is not None else dataset.df
    names = pd.concat([_names(dataset, dataset.apart), _names(dataset, dataset.df)]) if dataset.apart is not None else _names(dataset, dataset.df)
    whole, names = whole.reset_index(drop=True), names.reset_index(drop=True)
    first = len(whole) - len(dataset.df)
    chosen = set(_blanks(dataset)[1] if s.blanks is None else s.blanks)
    blank = names.isin(chosen)
    if chosen and not blank.any():
        raise ValueError("aucune solution ne porte le nom de ces blancs : " + ", ".join(sorted(chosen)[:5]))
    rows = pd.Series(range(len(whole)), index=whole.index).ge(first) & ~blank
    if not rows.any():
        raise ValueError("toutes les solutions sont prises comme blancs : il ne reste pas d'échantillon")

    own = [_own(n, s.samples) or [None] * 3 for n in names]
    mass, volume, dilution = (pd.Series([o[k] if o[k] is not None else common for o in own], index=whole.index, dtype=float)
                              for k, common in enumerate((s.mass, s.volume, s.dilution or 1)))
    if given and not applied:
        dilution *= pd.to_numeric(whole[given["column"]], errors="coerce").where(lambda v: v > 0).fillna(1)
    if water:
        factor = pd.Series(1.0, index=whole.index)
    else:
        for what, values in (("la masse de roche dissoute, en g", mass), ("le volume de la solution mère, en mL", volume)):
            if values[rows].isna().all():
                raise ValueError(f"donne {what}")
        factor = volume / mass / 1000                         # µg/L x mL / g = ng/g
        if (gone := rows & factor.isna()).any():
            notes.append("Sans masse ou sans volume, laissés de côté : " + ", ".join(names[gone].head(8)) + ("…" if gone.sum() > 8 else ""))
            rows &= ~gone

    error_of = {how.of: (raw, how) for raw, (_, how) in uncertainty.find(dataset, every_column=True).items() if how.of in columns}
    kept = [c.raw_name for c in dataset.columns if c.raw_name in whole and c.canonical not in (None, "Sample") and c.group == "metadata" and _plain(c.raw_name) not in ("type", "sampletype")]
    out = {"Sample": names[rows], **{c: whole.loc[rows, c] for c in kept}}
    limits, heavy, empty, named = {}, [], 0, {c.raw_name: c.canonical for c in dataset.columns}
    for raw, to_ug in columns.items():
        values, under = _cells(whole[raw])
        values, under = values * to_ug * dilution, under * to_ug * dilution
        blanks = values[blank].where(under[blank].isna(), 0.0).dropna()
        mean, spread = (blanks.mean(), blanks.std() if len(blanks) >= LEAST else np.nan) if len(blanks) else (0.0, np.nan)
        limit = 3 * spread if spread > 0 else np.nan
        net = values - mean
        unit = "µg/L" if water else "ppm"
        header = f"{_header(str(raw))} ({unit})"
        if recognize(header) != named[raw] and f"{named[raw]} ({unit})" not in out:            # a name that the user gave
            header = f"{named[raw]} ({unit})"
        result = (net * factor)[rows]
        low = net[rows] < limit if limit == limit else pd.Series(False, index=result.index)
        cells = result.map(lambda v: float(f"{v:.6g}")).astype(object).where(result.notna(), None)
        cells[low] = [f"<{v:.3g}" for v in (limit * factor)[rows][low]]
        lost = result.notna() & ~low & ~(result > 0)
        cells[lost] = None
        empty += int(lost.sum())
        already = under[rows].notna()
        cells[already] = [f"<{v:.3g}" if v > 0 else None for v in (under.where(~(under < limit), limit) * factor)[rows][already]]
        if limit == limit:
            limits[header] = limit
        if mean > 0 and (share := (mean / values[rows].where(values[rows] > 0)).median()) >= 0.1:
            heavy.append(f"{_header(str(raw))} ({min(share, 1):.0%})".replace("%", " %"))
        out[header] = cells
        if raw in error_of:
            of, how = error_of[raw]
            error, _ = _cells(whole[of])
            error = (error.abs() * values.abs() / 100 if how.relative else error.abs() * _PER_LITER.get(how.unit, to_ug) * dilution) / (how.level or 1)
            error = np.hypot(error, spread if spread == spread else 0.0) * factor
            out[f"{header} 1s error"] = error[rows].where(result.gt(0) & ~low & ~already).map(lambda v: float(f"{v:.4g}")).astype(object).where(lambda v: v.notna(), None)
    table = pd.DataFrame(out)
    lines = [n if n is not None else -i - 1 for i, n in enumerate(dataset.lines)]
    table.index = [lines[i - first] for i in table.index]
    said = ", ".join(names[blank].unique()[:6]) + ("…" if names[blank].nunique() > 6 else "")
    notes.insert(0, ("Teneurs des eaux calculées" if water else "Teneurs des roches calculées, en ppm,") + " à partir de celles des solutions"
                 + (f", moins la moyenne de {int(blank.sum())} blanc{'s' * bool(blank.sum() > 1)} ({said})" if blank.any() else ", sans blanc soustrait"))
    if blank.any() and blank.sum() < LEAST:
        notes.append(f"Pas de limite de détection : il faut au moins {LEAST} blancs pour la calculer (3σ)")
    if empty:
        notes.append(f"{empty} valeur{'s' * (empty > 1)} plus basse{'s' * (empty > 1)} que le blanc, laissée{'s' * (empty > 1)} vide{'s' * (empty > 1)}")
    if heavy:
        notes.append("Le blanc fait au moins 10 % de ce qui est mesuré (médiane) pour : " + ", ".join(heavy[:8]) + ("…" if len(heavy) > 8 else ""))
    return Found(table, notes, limits)


def told(dataset, settings: Settings) -> dict:
    """What the paragraph on the methods says of it: the common mass, volume and dilution, the blanks."""
    chosen = set(_blanks(dataset)[1] if settings.blanks is None else settings.blanks)
    every = [*(_names(dataset, dataset.apart) if dataset.apart is not None else []), *_names(dataset, dataset.df)]
    given = _dilution(dataset)
    return {"kind": settings.kind, "mass": settings.mass, "volume": settings.volume, "dilution": settings.dilution, "own": bool(settings.samples),
            "blanks": sum(n in chosen for n in every), "file": bool(given) and settings.applied is False}


def opened(dataset, found: Found):
    """The table read as a file would be, each row with its line in the file of the instrument."""
    from . import recognizer
    data = recognizer._recognize_table(found.table.astype(object))
    data.notes = [*found.notes, *data.notes, *recognizer._limit_notes(data)]
    return data


def settings_from(given: dict) -> Settings:
    """What a page or a kept work asks for, what makes no sense left out."""
    def number(value, most):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        return value if 0 < value <= most else None

    def three(value):
        if not isinstance(value, (list, tuple)):
            return None
        value = [number(v, most) for v, most in zip([*value, None, None][:3], (1e4, 1e6, 1e9))]
        return value if any(v is not None for v in value) else None

    samples = given.get("samples")
    samples = {str(k): row for k, v in samples.items() if (row := three(v))} if isinstance(samples, dict) else {}
    blanks = given.get("blanks")
    return Settings(mass=number(given.get("mass"), 1e4), volume=number(given.get("volume"), 1e6), dilution=number(given.get("dilution"), 1e9) or 1, samples=samples,
                    blanks=tuple(map(str, blanks)) if isinstance(blanks, (list, tuple)) else None,
                    applied=given["applied"] if isinstance(given.get("applied"), bool) else None, kind="water" if given.get("kind") == "water" else "rock")
