"""
From the raw signal of a laser session to concentrations: the gas blank taken off, the signal of
each isotope divided by that of an internal standard, a reference glass analyzed in the same
session for the sensitivities (Longerich et al., 1996).

    data = geochem.load_together(paths)                         # one file per analysis
    found = reduced(data.df, Settings(glass="NIST612", internal="Si29", oxide="SiO2", content=32.8))
    found.table                                                 # ppm, 1σ, "<" the detection limit
"""
from __future__ import annotations

import re
from typing import NamedTuple

import numpy as np
import pandas as pd

from .from_elements import SHARES
from .laser import CPS, RUN, STARTED, channels, isotope, parts, time_of
from .reference_materials import ATOMIC_ORDER, MATERIALS, find_material
from .session import drift_of

WHOLE = "100"                                   # instead of an internal standard: the oxides make 100 %
_WEIGHTS = {"O": 15.999, "F": 18.998, "Si": 28.085, "P": 30.974, "S": 32.06, "Ca": 40.078, "Ti": 47.867, "Fe": 55.845, "Cu": 63.546, "Zr": 91.224, "C": 12.011}
_OXIDES = {**SHARES, "ZrO2": ("Zr", .74031), "HfO2": ("Hf", .84798)}
_OF = {element: oxide for oxide, (element, _) in SHARES.items()}
_FIRST = ("Si", "Ca", "Zr", "Ti", "Fe", "Al", "Mg", "Cu")          # the usual internal standards


def _stoichiometry() -> dict[str, dict[str, float]]:
    """{mineral: {oxide, or element: wt%}} of the pure mineral, for what is used as internal standard."""
    minerals = {"zircon": {"Zr": 1, "Si": 1, "O": 4}, "apatite": {"Ca": 5, "P": 3, "O": 12, "F": 1}, "calcite": {"Ca": 1, "C": 1, "O": 3},
                "quartz": {"Si": 1, "O": 2}, "titanite": {"Ca": 1, "Ti": 1, "Si": 1, "O": 5}, "rutile": {"Ti": 1, "O": 2},
                "magnetite": {"Fe": 3, "O": 4}, "pyrite": {"Fe": 1, "S": 2}, "chalcopyrite": {"Cu": 1, "Fe": 1, "S": 2}}
    found = {}
    for name, formula in minerals.items():
        whole = sum(_WEIGHTS[e] * n for e, n in formula.items())
        found[name] = {}
        for element in formula:
            share = 100 * _WEIGHTS[element] * formula[element] / whole
            if element in _OF and "O" in formula:
                found[name][_OF[element]] = share / SHARES[_OF[element]][1]
            elif element in _FIRST:
                found[name][element] = share
    return found


CONTENTS = _stoichiometry()


class Settings(NamedTuple):
    glass: str | None = None                    # key in MATERIALS; None: the one recognized most often by its name
    glass_runs: tuple[str, ...] = ()            # its analyses, when their names do not say it
    internal: str | None = None                 # isotope, as "Si29"; or WHOLE
    oxide: str = ""                             # what `content` is of: "SiO2", or the element
    content: float | None = None                # wt%, for every sample but the reference materials, that have their own
    contents: dict = {}                         # {analysis, or the beginning of its name: wt%}
    drift: str = "line"                         # of the sensitivities: "line", "between" two analyses of the glass, "mean"
    skip: float = 0                             # s left out at the beginning of the ablation
    keep: float | None = None                   # s integrated after them; None: all
    windows: dict = {}                          # {analysis: (from, to)} in s
    spikes: bool = False                        # leave out the sweeps far above their neighbors


class Run(NamedTuple):
    name: str
    material: str | None
    started: pd.Timestamp | None
    signal: pd.DataFrame


class Reduced(NamedTuple):
    table: pd.DataFrame
    notes: list
    runs: dict                                  # {analysis: ((start, end) of the blank, (start, end) of what is integrated)}


# ── The analyses ────────────────────────────────────────────────────────────────

def _when(written: pd.Series) -> pd.Series:
    """01/02/2024 is January or February: that which makes the shortest session."""
    if written.str.match(r"\d{4}-").all():
        return pd.to_datetime(written, errors="coerce")
    read = [pd.to_datetime(written, dayfirst=first, errors="coerce", format="mixed") for first in (True, False)]
    return min(read, key=lambda times: (times.isna().sum(), times.max() - times.min() if times.notna().any() else pd.Timedelta(0)))


def runs_of(df: pd.DataFrame) -> list[Run]:
    """The analyses of a session, in the order they were made when the files say it, else in that of the table."""
    if not channels(df):
        raise ValueError("Il faut le signal brut d'un laser : un temps, et des isotopes en coups par seconde")
    time = pd.to_numeric(df[time_of(df)], errors="coerce")
    said = [df[c] for c in (RUN, "Fichier", "Feuille") if c in df]
    new = pd.concat([(c != c.shift()) for c in said] + [time.diff() <= 0], axis=1).any(axis=1)
    blocks = [own for _, own in df.groupby(new.cumsum(), sort=False)]
    names = [next((str(c[own.index[0]]) for c in said if pd.notna(c[own.index[0]])), "Analyse") for own in blocks]
    names = [name if names.count(name) == 1 else f"{name} ({names[:i].count(name) + 1})" for i, name in enumerate(names)]
    times = [None] * len(blocks)
    if STARTED in df and (seen := pd.Series([own[STARTED].iloc[0] for own in blocks])).notna().all():
        found = _when(seen.astype(str))
        times = list(found) if found.notna().all() else times
    runs = [Run(name, find_material(name), at, own) for name, at, own in zip(names, times, blocks)]
    return runs if times[0] is None else sorted(runs, key=lambda run: run.started)


def _known(material: str, element: str) -> float | None:
    """ppm of an element in a reference material."""
    values = MATERIALS[material].values
    if element in values:
        return values[element]
    oxide = _OF.get(element)
    return values[oxide] * SHARES[oxide][1] * 1e4 if oxide in values else None


def internal_choices(df: pd.DataFrame, glass: str) -> dict[str, str]:
    """{isotope that can be the internal standard: what its content is given in}, the usual ones first."""
    found = {c.removesuffix(CPS): isotope(c)[0] for c in channels(df)}
    found = {c: _OF.get(e, e) for c, e in found.items() if _known(glass, e)}
    order = [*(_OF.get(e, e) for e in _FIRST)]
    return dict(sorted(found.items(), key=lambda item: order.index(item[1]) if item[1] in order else 99))


def _usual_glass(runs) -> str | None:
    seen = pd.Series([run.material for run in runs], dtype=object).dropna()
    # a glass made for that before a rock melted
    return max(seen.unique(), key=lambda key: (key.startswith("NIST"), (seen == key).sum())) if len(seen) else None


def default_settings(df: pd.DataFrame) -> Settings:
    glass = _usual_glass(runs_of(df))
    choices = internal_choices(df, glass or "NIST612")
    first = next(iter(choices), None)
    return Settings(glass=glass, internal=first, oxide=choices.get(first, ""))


# ── One analysis ────────────────────────────────────────────────────────────────

class _Counted(NamedTuple):
    ratio: np.ndarray                           # to the internal standard, blank taken off
    error: np.ndarray                           # 1σ of it
    limit: np.ndarray                           # of detection, as a ratio
    blank: tuple
    ablation: tuple


def _spikes(counts: np.ndarray) -> np.ndarray:
    """Sweeps far above their neighbors: an inclusion, or a flash of the detector."""
    around = pd.DataFrame(counts).rolling(11, center=True, min_periods=3).median().to_numpy()
    away = counts - around
    usual = 1.4826 * np.median(np.abs(away - np.median(away, axis=0)), axis=0)
    return away > np.maximum(6 * usual, 0.5 * around + 1e-9)


def _quiet(before: np.ndarray, one: np.ndarray) -> np.ndarray:
    """The sweeps of the blank without the shots that clean the surface before the analysis: they show on many isotopes at once."""
    usual = np.nanmedian(before, axis=0)
    spread = 1.4826 * np.nanmedian(np.abs(before - usual), axis=0)
    high = before > usual + 10 * np.maximum(spread, np.where(np.isfinite(one), one, 0))
    shot = high.sum(axis=1) >= max(2, before.shape[1] / 5)
    return ~(shot | np.r_[shot[1:], False] | np.r_[False, shot[:-1]])


def _counted(run: Run, columns: list[str], internal: int, how: Settings) -> _Counted | str:
    time = pd.to_numeric(run.signal[time_of(run.signal)], errors="coerce").to_numpy(float)
    counts = run.signal[columns].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    seen = parts(time, counts)
    if seen is None:
        return "pas d'ablation trouvée"
    blank, ablation = seen
    if blank is None:
        return "pas de blanc de gaz avant l'ablation"
    if run.name in how.windows:
        ablation = tuple(how.windows[run.name])
    elif how.skip or how.keep:
        start = ablation[0] + how.skip
        ablation = start, min(ablation[1], start + (how.keep or np.inf))
    before, on = counts[(time >= blank[0]) & (time <= blank[1])], counts[(time >= ablation[0]) & (time <= ablation[1])]
    if len(on) < 5:
        return "moins de cinq balayages à intégrer"
    usable = ~np.isnan(on)
    if how.spikes:
        usable &= ~_spikes(np.nan_to_num(on))
    one = np.nanmin(np.where(counts > 0, counts, np.nan), axis=0, initial=np.inf)
    before = before[_quiet(before, one)]
    if len(before) < 5:
        return "blanc de gaz trop court"
    level, noise = np.nanmean(before, axis=0), np.nanstd(before, axis=0, ddof=1)
    # a blank without a single count is known to one count at best
    noise = np.maximum(np.nan_to_num(noise), np.where(np.isfinite(one), one, 0) / np.sqrt(len(before)))
    x = on[:, internal] - level[internal]
    if not np.nanmean(x) > 3 * noise[internal]:
        return f"{columns[internal].removesuffix(CPS)} absent du signal"
    y, both = on - level, usable & usable[:, [internal]]
    number, given = both.sum(axis=0), np.where(both, x[:, None], 0).sum(axis=0)
    ratio = np.where(both, y, 0).sum(axis=0) / given
    away = np.where(both, y - ratio * x[:, None], 0)
    scatter = np.sqrt((away ** 2).sum(axis=0) / np.maximum(number - 1, 1) / number)
    error = np.hypot(scatter, noise / np.sqrt(len(before))) / (given / number)
    limit = 3 * noise * np.sqrt(1 / len(before) + 1 / number) / (given / number)
    return _Counted(ratio, error, limit, blank, ablation)


# ── The session ─────────────────────────────────────────────────────────────────

def _own(contents: dict, name: str) -> float | None:
    """The content given for this analysis, or for the sample its name begins with."""
    keys = [k for k in contents if name == k or name.startswith(k) and not name[len(k)].isalnum()]
    return contents[max(keys, key=len)] if keys else None


def _content(run: Run, material: str | None, element: str, how: Settings) -> float | None:
    """ppm of the internal standard in what was analyzed."""
    given = _own(how.contents, run.name)
    if given is None:
        if material and (known := _known(material, element)):
            return known
        given = how.content
    share = SHARES[how.oxide][1] if how.oxide in SHARES else 1
    return None if given is None else given * share * 1e4


def _sensitivities(at, own, order, drift: str) -> tuple[np.ndarray, np.ndarray]:
    """Those of each analysis (row) for each isotope (column), and their relative error, from those of the glass."""
    out, error = np.full((len(order), own.shape[1]), np.nan), np.full(own.shape[1], np.nan)
    for k in range(own.shape[1]):
        good = own[:, k] > 0
        x, y = at[good], own[good, k]
        if not len(y):
            continue
        if drift == "between" and len(y) > 1:
            out[:, k], about = np.interp(order, x, y), np.full(len(y), y.mean())
        elif drift == "line" and drift_of(x, y) is not None:
            line = np.polyfit(x, y, 1)
            # not beyond what the glass was seen to do
            out[:, k], about = np.polyval(line, np.clip(order, x.min(), x.max())), np.polyval(line, x)
        else:
            out[:, k], about = y.mean(), np.full(len(y), y.mean())
        error[k] = np.std(y - about, ddof=1) / y.mean() / np.sqrt(len(y)) if len(y) > 1 else 0
    return out, error


def _plain(value: float, digits: int) -> str:
    return np.format_float_positional(value, digits, unique=False, fractional=False, trim="-")


def reduced(df: pd.DataFrame, how: Settings) -> Reduced:
    """
    The concentrations of each analysis in ppm, with their 1σ (scatter of the ablation, of the blank
    and of the glass; not what the content of the internal standard is known to). Below three times
    the scatter of the blank: "<" that limit.
    """
    runs, columns = runs_of(df), channels(df)
    glass = how.glass or _usual_glass(runs)
    if glass is None:
        raise ValueError("Aucun nom d'analyse ne dit le verre de référence (NIST 610, NIST 612, BCR-2G…) : choisis-le, avec ses analyses")
    title = MATERIALS[glass].name
    mine = {run.name for run in runs if (run.name in how.glass_runs if how.glass_runs else run.material == glass)}
    if not mine:
        raise ValueError(f"Aucune analyse de {title} dans cette séance")
    names = [c.removesuffix(CPS) for c in columns]
    elements = [isotope(c)[0] for c in columns]
    whole = how.internal == WHOLE
    if whole:
        internal = next((i for e in _FIRST for i, own in enumerate(elements) if own == e and _known(glass, e)), None)
        if internal is None or not {"Si", "Ca"} & set(elements):
            raise ValueError("Pour que les oxydes fassent 100 %, il faut les éléments majeurs dans le signal")
        how = how._replace(oxide=elements[internal], content=1.0, contents={})
    else:
        if how.internal not in names or not _known(glass, elements[names.index(how.internal)]):
            raise ValueError(f"Il faut un étalon interne mesuré, avec une teneur connue dans {title}")
        internal = names.index(how.internal)
        if how.content is None and not how.contents:
            raise ValueError(f"Il faut la teneur en {how.oxide or elements[internal]} des échantillons, en %, pour l'étalon interne")

    notes, seen, left = [], [], []
    for place, run in enumerate(runs):
        counted = _counted(run, columns, internal, how)
        if isinstance(counted, str):
            left.append(f"{run.name} ({counted})")
            continue
        content = _content(run, glass if run.name in mine else run.material, elements[internal], how)
        if content is None:
            left.append(f"{run.name} (teneur en {how.oxide or elements[internal]} non donnée)")
            continue
        seen.append((place, run, counted, content))
    aside = ", ".join(left[:8]) + (f", et {len(left) - 8} autres" if len(left) > 8 else "")
    if left:
        notes.append(f"Analyses laissées de côté : {aside}")
    dated = runs[0].started is not None
    order = np.array([run.started.timestamp() if dated else place for place, run, *_ in seen], float)
    order -= order[0] if len(order) else 0
    calibrating = np.array([run.name in mine for _, run, *_ in seen], bool)
    if not calibrating.any():
        raise ValueError(f"Aucune analyse de {title} utilisable : {aside}")

    recommended = np.array([_known(glass, e) or np.nan for e in elements]) / _known(glass, elements[internal])
    ratios, errors, limits = (np.array([getattr(c, what) for _, _, c, _ in seen]) for what in ("ratio", "error", "limit"))
    own = np.where(ratios[calibrating] > limits[calibrating], ratios[calibrating], np.nan) / recommended
    sensitivity, repeat = _sensitivities(order[calibrating], own, order, how.drift)
    contents = np.array([content for *_, content in seen])[:, None]
    ppm, limit = ratios / sensitivity * contents, limits / sensitivity * contents
    if whole:
        shares = {element: share for element, share in _OXIDES.values()}
        total = sum(np.where(ppm[:, i] > limit[:, i], ppm[:, i], 0) / shares[e] for i, e in enumerate(elements) if e in shares and elements.index(e) == i and np.isfinite(ppm[:, i]).any())
        ppm, limit = ppm * (1e6 / total)[:, None], limit * (1e6 / total)[:, None]
    sigma = ppm * np.hypot(errors / np.where(ratios > 0, ratios, np.nan), repeat)
    if not whole:
        sigma[:, internal] = np.nan                                  # it is given, not measured

    table, twice = {"Sample": [run.name for _, run, *_ in seen]}, []
    unknown = sorted({e for i, e in enumerate(elements) if not np.isfinite(sensitivity[:, i]).any()}, key=elements.index)
    for element in dict.fromkeys(e for e in [*ATOMIC_ORDER, *elements] if e in elements and e not in unknown):
        same = [i for i, e in enumerate(elements) if e == element and np.isfinite(sensitivity[:, i]).any()]
        best = internal if internal in same else min(same, key=lambda i: np.nanmedian(np.where(ratios[:, i] > limits[:, i], errors[:, i] / ratios[:, i], 9)))
        twice += [f"{names[i]} (gardé : {names[best]})" for i in same if i != best]
        detected = ppm[:, best] > limit[:, best]
        table[f"{element} (ppm)"] = [_plain(v, 4) if ok else "<" + _plain(low, 2) for v, low, ok in zip(ppm[:, best], limit[:, best], detected)]
        table[f"{element} 1σ (ppm)"] = [_plain(s, 2) if ok and np.isfinite(s) else None for s, ok in zip(sigma[:, best], detected)]
    table = pd.DataFrame(table)

    how_many = int(calibrating.sum())
    told = {"line": "dérive suivie par une droite quand elle se voit", "between": "sensibilités interpolées entre deux verres", "mean": "sans correction de dérive"}[how.drift]
    standard = "somme des oxydes à 100 %" if whole else f"étalon interne {how.internal}" + (f" ({how.oxide or elements[internal]} {how.content:.4g} %)" if how.content is not None else "")
    notes.insert(0, f"Teneurs calculées depuis le signal brut : {title} ({how_many} analyse{'s' * (how_many > 1)}), {standard}, {told}")
    if not dated and how.drift != "mean":
        notes.append("L'heure des analyses n'est pas dans les fichiers : la dérive suit l'ordre des noms")
    if unknown:
        notes.append(f"Sans valeur recommandée ou sans signal dans {title}, laissés de côté : {', '.join(unknown)}")
    if twice:
        notes.append("Isotopes d'un même élément laissés de côté : " + ", ".join(twice))
    return Reduced(table, notes, {run.name: (c.blank, c.ablation) for _, run, c, _ in seen})


def settings_from(given: dict, df: pd.DataFrame) -> Settings:
    """What a page or a kept work asks for, what makes no sense left out."""
    def number(value, low, high):
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        return value if low < value <= high else None

    def table(value, read):
        rows = {str(k): read(v) for k, v in value.items()} if isinstance(value, dict) else {}
        return {k: v for k, v in rows.items() if v is not None}

    def window(ends):
        ends = [number(v, -1, 1e6) for v in ends] if isinstance(ends, (list, tuple)) and len(ends) == 2 else [None]
        return tuple(ends) if None not in ends and ends[0] < ends[1] else None

    runs = given.get("glass_runs")
    glass, internal = (v if isinstance(v := given.get(k), str) else None for k in ("glass", "internal"))
    glass = glass if glass in MATERIALS else None
    choices = internal_choices(df, glass or "NIST612")
    return Settings(
        glass=glass, glass_runs=tuple(map(str, runs)) if isinstance(runs, (list, tuple)) else (), internal=internal, oxide=choices.get(internal, ""),
        content=number(given.get("content"), 0, 100), contents=table(given.get("contents"), lambda v: number(v, 0, 100)),
        drift=given["drift"] if given.get("drift") in ("line", "between", "mean") else "line",
        skip=number(given.get("skip"), 0, 1e4) or 0, keep=number(given.get("keep"), 0, 1e4),
        windows=table(given.get("windows"), window), spikes=bool(given.get("spikes")))


def from_table(table: pd.DataFrame, notes=()):
    """The table read as a file would be, to open the figures with it."""
    from . import recognizer
    data = recognizer._recognize_table(table.astype(object))
    data.notes = [*notes, *data.notes, *recognizer._limit_notes(data)]
    data.lines = [None] * len(data.df)
    return data
