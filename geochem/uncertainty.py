"""
Uncertainties: the columns that give them, their bars on any figure of points, and the
mean of the analyses of a same sample.

    data = geochem.load("run.csv")
    df, errors = data.canonical_df(), data.errors()            # both one row per analysis, errors at 1σ
    draw = lambda table: geochem.diagrams.tas(table)
    fig = draw(df)
    geochem.error_bars(fig, draw, df, errors, times=2)         # 2σ
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import lru_cache

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PathCollection

from .aliases import recognize
from .from_elements import SHARES
from .instruments import _OF_OXIDES
from .units import clean_text, is_content, parse_unit, split_unit


# ── The columns that give them ──────────────────────────────────────────────────

@dataclass(frozen=True)
class Uncertainty:
    of: str                        # header of the column it goes with
    level: int | None              # 1 or 2 σ, None when the header does not say
    relative: bool = False         # in % of the value
    unit: str | None = None        # when it has its own
    beside: str | None = None      # header of the error on the other side: one below the value, one above


_LEVEL = r"[12]\s?-?(?:σ|sigma|sig|sd|sem|se|s)(?![a-z])"
_KIND = (r"%?rsd|err(?:or|eur)?s?(?![a-z])|uncert(?:ainty|ainties)?(?![a-z])|unc(?![a-z])|incertitudes?|st(?:andar)?d?[.\s]*dev(?:iation)?\.?"
         r"|ecart[\s-]*type|±|\+/-|σ|sigma")
_TOKEN = re.compile(rf"(?<![a-z])(?:{_KIND}|{_LEVEL})|(?<=[a-z\d_]{{2}})error[12]s|(?<=age)unc(?![a-z])|(?:(?<=[_\s]int)|(?<=[_\s]prop)){_LEVEL}")
_WEAK = re.compile(r"(?:^|(?<=[\s_./(\[-]))(?:sd|se|std)(?=[)\]]?(?:\s*[(\[][^()\[\]]*[)\]])?$)")            # not the start of a name: "Se" is an element
_SIDE = re.compile(r"(?:[\s_.(]*(?:minus|moins|plus|lower|upper)|[\s_(]+[+-])\)?$")
_AROUND = r"[\s_./:,()\[\]-]"
# all that may follow the word itself
_REST = re.compile(rf"(?:{_AROUND}|{_KIND}|{_LEVEL}|sd|se|std|int|prop(?:agated)?|rel(?:ative)?|abs(?:olute)?|absolue?|analytical|%|perc(?:ent)?|of|de|ma)*$")
_VALUE = re.compile(rf"(?:{_AROUND}|\b(?:conc(?:entration)?|mean|median|average|avg|value|result|ratio|moyenne|teneur|de|of|on)\b|_(?:mean|median|conc|average|avg|value|ratio)(?![a-z]))+$")


@lru_cache(maxsize=20000)
def _plain(header) -> str:
    text = clean_text(re.sub(r"\.\d+$", "", str(header)))
    return text.replace("\u00e9", "e").replace("\u0301", "").replace("\u2212", "-")


def _key(text: str) -> str:
    return re.sub(r"[\s_./:,()\[\]-]", "", _VALUE.sub("", text))


@lru_cache(maxsize=20000)
def _parse(header) -> tuple[str, Uncertainty] | None:
    """What the uncertainty is about, "" for the column before, and how it is given."""
    # "abs err (238/206) (2s)", "% err of 238U/206Pb"
    text = re.sub(r"\s*[(\[]\d{3}/\d{3}[)\]]", "", re.sub(r"^(?:abs|rel)[a-z.]*\s+(?=err|unc)", "", _plain(header)))
    text = re.sub(r"(?<=unc)(?=abs$)", " ", _SIDE.sub("", text))                        # "Unc_Minus", "Hf176Hf177UncAbs"
    text = re.sub(r"(?<=\d{3})((?:_[12]s)?)_pct_err$", r"\1 err %", text)              # "4corr_206_238_1s_pct_err"
    text = re.sub(r"[\s_]+(abs|rel)[a-z.]*[\s_]+(err\w*|unc\w*|std?)(?![a-z])", r" \2 \1", text)      # "Zr abs. error"
    if (ahead := re.match(r"(sd|se|std)[\s_]+(.+)$", text)) and is_content(ahead[2]):     # "SD Zr (ppm)"
        text = f"{ahead[2]} {ahead[1]}"
    found = _TOKEN.search(text) or _WEAK.search(text)
    if not found:
        return None
    base, rest = re.sub(r"[\s_](?:int|prop)$", "", text[:found.start()]), text[found.start():]
    if not base.strip(" %"):                             # "% err": in % of the column before
        base, rest = "", base + rest
    unit = None
    if inside := re.search(r"[(\[]([^()\[\]]*)[)\]]\s*$", rest):
        if (unit := parse_unit(inside[1])) and inside[1].strip() != "%":
            rest = rest[:inside.start()]
        else:
            unit = None
    if not _REST.match(rest):
        first = re.match(rf"(?:{_KIND}|{_LEVEL}|{_AROUND}|%|de|of|on)+", rest)     # "Err Zn"
        if base.strip(" _-.(%") or not first:
            return None
        base, rest = re.sub(rf"[\s_]*[(\[]?{_LEVEL}[)\]]?$", "", rest[first.end():]), base + first[0]
    level = re.search(_LEVEL, text)
    return base, Uncertainty("", int(level[0][0]) if level else None, bool(re.search(r"rsd|rel|%|perc", rest)), unit)


def find(dataset, every_column: bool = False) -> dict[str, tuple[str, Uncertainty]]:
    """{header: (element, how it is given)}: the uncertainties of the columns that canonical_df() takes, or of all, one for each."""
    from .recognizer import DATED, HF

    used, taken = {c.raw_name for c in dataset.columns if c.canonical} if every_column else dataset.used, {}
    info = {c.raw_name: c for c in dataset.columns}
    elements = {raw: c.canonical for raw, c in info.items()
                if raw in used and (c.group not in ("metadata", "unknown") or c.canonical in DATED) and c.canonical not in ("Total", "LOI", "pH", "EC")}
    exact, loose = {}, {}
    for raw in elements:
        exact.setdefault(_key(_plain(raw)), raw)
        loose.setdefault(_key(split_unit(_plain(raw))[0]), raw)
        if elements[raw] in DATED:                              # "age (Ma)", "age 2σ (Ma)"
            loose.setdefault(re.sub(r"ma$", "", _key(_plain(raw))), raw)
    # a zircon holds so little Lu that its initial 176Hf/177Hf is as uncertain as the measured one
    if start := next((raw for raw, name in elements.items() if name == HF), None):
        for raw, c in info.items():
            if c.canonical == HF:
                exact.setdefault(_key(_plain(raw)), start)
    every = {_key(_plain(raw)) for raw, c in info.items() if c.canonical or c.group == "unknown"}
    of_element = {_OF_OXIDES[name][0]: raw for raw, name in elements.items() if name in _OF_OXIDES}
    before = None
    for raw in (c for c in dataset.df.columns if c in info):
        if info[raw].canonical:
            before = raw
            continue
        parsed = _parse(raw)
        if parsed is None:
            if not re.search(r"lod|mdl|limit", _plain(raw)):
                before = None
            continue
        base, how = parsed
        key = _key(base)
        if not key:
            of = before if before in elements else None
        elif key in exact:
            of = exact[key]
        elif before and re.search(r"\d{3}", _plain(before)) and re.sub(r"ma$", "", _key(_plain(before))).endswith(key):
            of = before if before in elements else None         # "Total_238_206", "238_206_pct_err"
        elif key in every:                                      # goes with a column that is not used
            of = None
        else:
            name, unit = split_unit(base)
            of = loose.get(_key(name))
            if of is None and how.relative:
                of = of_element.get(recognize(f"{_key(name)} (ppm)"))
            if of is not None and unit and info[of].unit and unit != info[of].unit:
                how = Uncertainty("", how.level, how.relative, unit)
        if of is None:
            continue
        better = "prop" in _plain(raw)                          # beside the internal error alone
        if of not in taken or better and "prop" not in _plain(taken[of][0]):
            taken[of] = raw, Uncertainty(of, how.level, how.relative, how.unit)
        elif taken[of][1].beside is None and _SIDE.sub("", _plain(raw)) == _SIDE.sub("", _plain(taken[of][0])) and _plain(raw) != _plain(taken[of][0]):
            taken[of] = taken[of][0], replace(taken[of][1], beside=raw)
    order = {raw: i for i, raw in enumerate(dataset.df.columns)}
    return {raw: (elements[of], how) for of, (raw, how) in sorted(taken.items(), key=lambda kv: order[kv[1][0]])}


def _below(cells: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(cells):
        return pd.Series(False, index=cells.index)
    return cells.map(lambda v: isinstance(v, str) and v.strip()[:1] in ("<", ">")).astype(bool)


def table(dataset, unsaid: int = 1, calculated: bool = True) -> pd.DataFrame:
    """
    1σ of each element of canonical_df(reset=False), in the same units and on the rows of
    dataset.df. `unsaid`: how many σ an error is worth when its header does not say.
    `calculated`: with those of the oxides calculated from the elements.
    """
    from .recognizer import DATED, UPB_RATIOS, _coerce_numeric

    out, share = {}, {}
    for raw, (element, how) in dataset.uncertainties.items():
        values = dataset._numbers(how.of)

        def read(column):
            return (_coerce_numeric(dataset.df[column]) * values.abs() / 100 if how.relative
                    else dataset._numbers(how.of, of=column, unit=how.unit))

        error = read(raw)
        if how.beside:                         # the bars are as long on both sides
            error = pd.concat([error.abs(), read(how.beside).abs()], axis=1).mean(axis=1)
        error = error / (how.level or unsaid)
        # nothing was measured below a limit: neither the value nor its error means anything
        out[element] = error.where((error > 0) & values.notna() & ~_below(dataset.df[how.of]) & ~_below(dataset.df[raw]))
        if "/" in element and element not in DATED:
            share[element] = (error / values.abs()).median(), how.relative
    # "7" for 0.000007, or 2 for 2 %, without a word about it. Written so, the error of a small ratio
    # would be larger than the ratio itself: when it is not, the errors of this dating are what they seem.
    plain = any(share.get(ratio, (1, True))[0] < 0.15 and not share[ratio][1] for ratio in ("206Pb/238U", "207Pb/206Pb"))
    for element, (part, relative) in share.items():
        if not part < (0.3 if relative or plain and element in UPB_RATIOS else 0.05):
            del out[element]
    if calculated and any(element in out for element, _ in SHARES.values()):
        for oxide in dataset.canonical_df(reset=False).attrs.get("from_elements", ()):
            element, per_oxide = SHARES[oxide]
            if element in out:
                out[oxide] = out[element] / per_oxide / 1e4
    return pd.DataFrame(out, index=dataset.df.index)


# ── Their bars ──────────────────────────────────────────────────────────────────

MOST = 1000                # analyses; beyond, bars would only be a stain


def _dots(fig):
    """Every set of samples of a figure, by its place: which axes, which group, which column."""
    from .customize import _group

    found = {}
    for i, ax in enumerate(fig.axes):
        if not ax.axison:                                       # a triangle has no axis to give an error on
            continue
        for dots in ax.collections:
            if isinstance(dots, PathCollection) and dots.get_gid() not in ("reference", "point"):
                key = i, _group(dots), getattr(dots, "_column", None)
                found[(*key, sum(k[:3] == key for k in found))] = ax, dots
    return found


def error_bars(fig, draw, df: pd.DataFrame, errors: pd.DataFrame, times: float = 1, width: float = 0.8) -> bool:
    """
    Add to `fig`, that draw(df) gave, the bars of `errors` (1σ, one row per row of df, one column
    per element), `times` as long. Before customize(), which gives them the colors of the points.

    draw() is called once more on the table repeated with each error added in turn: the way a
    point moves is what this error does to it, in a sum or a ratio as well (errors taken as
    independent of each other). A diagram that does not place each row by itself gets no bars.

    Returns whether there is any. Each set of points then has its 1σ on x and y as `_spread`.
    """
    from .customize import all_offsets

    used = [c for c in errors.columns if c in df.columns and errors[c].notna().any()]
    here = _dots(fig)
    if not used or not here or len(df) > MOST:
        return False
    base = df.reset_index(drop=True)
    copies = [base] + [base.assign(**{c: base[c] + errors[c].reset_index(drop=True).fillna(0)}) for c in used]
    many = pd.concat(copies, ignore_index=True)
    many.attrs = dict(df.attrs)
    probe = draw(many)
    try:
        moved = {key: np.asarray(all_offsets(dots), float) for key, (_, dots) in _dots(probe).items()}
    finally:
        plt.close(probe)

    some = False
    for key, (ax, dots) in here.items():
        place, found = np.asarray(all_offsets(dots), float), moved.get(key)
        if found is None or not len(place) or len(found) != len(copies) * len(place):
            continue
        found = found.reshape(len(copies), len(place), 2)
        if not np.allclose(found[0], place, equal_nan=True):
            continue
        spread = np.sqrt(np.nansum((found[1:] - found[0]) ** 2, axis=0))
        spread[~np.isfinite(place).all(axis=1)] = 0
        spread[spread < 1e-9 * np.maximum(np.abs(np.nan_to_num(place)), 1e-300)] = 0
        if not spread.any():
            continue
        some, dots._spread = True, spread
        for side, name in enumerate("xy"):
            who = np.flatnonzero(spread[:, side] > 0)
            if not len(who):
                continue
            ends = np.repeat(place[who][:, None, :], 2, axis=1)
            ends[:, 0, side] -= times * spread[who, side]
            ends[:, 1, side] += times * spread[who, side]
            log = getattr(ax, f"get_{name}scale")() == "log"
            free, limits = getattr(ax, f"get_autoscale{name}_on")(), getattr(ax, f"get_{name}lim")()
            if log:
                ends[:, 0, side] = np.where(ends[:, 0, side] > 0, ends[:, 0, side], min(limits) / 10)
            bars = LineCollection(list(ends), linewidths=width, colors="0.3", zorder=dots.get_zorder() - 0.1, gid="error")
            bars._bars_of, bars._samples = dots, who
            ax.add_collection(bars, autolim=False)
            if free and not log:
                margin = 0.03 * np.ptp(limits)
                low, high = min(*limits, ends[:, 0, side].min() - margin), max(*limits, ends[:, 1, side].max() + margin)
                getattr(ax, f"set_{name}lim")((low, high) if limits[0] <= limits[1] else (high, low), auto=True)
    return some


# ── Repeated analyses ───────────────────────────────────────────────────────────

_LAST = re.compile(r"(?<=[^\s_.#-])\s*(?:[\s_.-]\s*#?|#)\s*(?:\d{1,3}|[a-z])$", re.I)


def stem(name: str) -> str:
    """'AB-1_2' → 'AB-1': the name without the number of the analysis."""
    return _LAST.sub("", str(name).strip())


def average(df: pd.DataFrame, names, errors: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame, list[list[int]]]:
    """
    One row for each of the `names` (one per row of df; a row without a name stays alone): the
    mean of the numbers, the most frequent of the texts.

    Returns this table, the standard deviation of the analyses of each sample (1σ), and the
    positions in df of these analyses. Measured only once, an element keeps its own error.
    """
    df = df.reset_index(drop=True)
    ranks, seen = [], {}
    for i, name in enumerate(names):
        alone = name is None or name != name or name == ""
        ranks.append(seen.setdefault((i,) if alone else ("", name), len(seen)))
    rank = pd.Series(ranks, index=df.index, dtype=int)
    sets = rank.groupby(rank)
    numbers = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    groups = df[numbers].groupby(rank)
    mean, spread, count = groups.mean(), groups.std(ddof=1), groups.count()
    if errors is not None and len(errors.columns):
        own = errors.reset_index(drop=True)
        own = own[[c for c in own.columns if c in numbers]].groupby(rank).mean()
        for c in own.columns:
            spread[c] = spread[c].where(count[c] > 1, own[c].where(count[c] == 1))
    out = {}
    for c in df.columns:
        if c in numbers:
            out[c] = mean[c]
        else:
            said = df[c].notna()
            times = pd.DataFrame({"of": rank[said], "text": df[c][said].astype(object)}).groupby(["of", "text"], sort=False).size()
            most = times.reset_index(name="n").sort_values("n", ascending=False, kind="stable").drop_duplicates("of")
            first = most.set_index("of")["text"].reindex(mean.index)
            out[c] = first.astype(df[c].dtype) if first.notna().all() else first
    result = pd.DataFrame(out).reset_index(drop=True)
    result.attrs = dict(df.attrs)
    return result, spread.reset_index(drop=True).dropna(axis=1, how="all"), [list(map(int, i)) for i in sets.groups.values()]
