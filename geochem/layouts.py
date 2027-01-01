"""
Tables where a line in two is an error: "Mean" then "StdErr" in a column that says it, or "±" for
the name of the sample. One line per analysis again, with the error in a column after its value.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .instruments import _to_number
from .units import clean_text, parse_unit

_LEVEL = r"(?P<level>[12])\s?-?(?:σ|sigma|sd|sem|se|s)"
_ERROR = re.compile(rf"(?:[±(%\s]|\+/-)*(?:{_LEVEL}|(?P<sd>(?:st(?:andar)?d?[.\s_]*dev(?:iation)?\.?|sd|[ée]cart[\s-]*type))|(?P<se>st(?:andar)?d?[.\s_]*err(?:or)?\.?|sem?)"
                    r"|(?P<rsd>rsd)|(?:abs(?:olute)?|rel(?:ative)?)?\.?\s*(?:err(?:or|eur)?s?\.?|uncert(?:ainty|ainties)?|unc\.?|incertitudes?)|σ|sigma|±|\+/-)"
                    r"(?:[\s)(]|%|abs(?:olute|olue)?\.?|rel(?:ative)?\.?|mean|±|\+/-)*")
_VALUE = re.compile(r"(?:means?|averages?|avg?\.?|values?|conc(?:entrations?|\.)?|results?|ratios?|measured|contents?|moyennes?|valeurs?|teneurs?|r[ée]sultats?)")
_BESIDE = re.compile(r"n|n\s?=\s?\d+|nb|count|number|min(?:imum)?|max(?:imum)?|range|median|m[ée]diane|lod|loq|mdl|dl|%?\s?rsd\s?%?")
_RELATIVE = re.compile(r"rsd|rel|%")
_FIRST_COLUMNS = 6


def _said(cell) -> str:
    return re.sub(r"\.\d+$", "", clean_text(cell)) if isinstance(cell, str) else ""


def _numbers(cells: pd.Series) -> pd.Series:
    """"±0.4" is a number here."""
    return cells.map(lambda v: _to_number(re.sub(r"^\s*(?:±|\+/-)", "", v) if isinstance(v, str) else v)).astype(float)


def _by_a_column(cells: pd.Series) -> list[str] | None:
    """"value", "error" or "beside" for each line, when the column says nothing else."""
    found = []
    for said in cells.map(_said):
        kind = "beside" if _BESIDE.fullmatch(said) else "error" if _ERROR.fullmatch(said) else "value" if _VALUE.fullmatch(said) else None
        if kind is None:
            return None
        found.append(kind)
    if "error" not in found:                               # the relative one is all there is
        found = ["error" if _ERROR.fullmatch(_said(cell)) else kind for cell, kind in zip(cells, found)]
    return found


def _by_the_names(cells: pd.Series) -> tuple[list[str], list[str]]:
    """"±" or "AB-1 2σ" under "AB-1", and what each line says without the name of the sample."""
    kinds, words, name = [], [], None
    for cell in cells:
        said = _said(cell)
        after = re.fullmatch(r"[\s_(,;:-]+(\S.*)", said[len(name):]) if name and said.startswith(name) else None
        word = after[1] if after else said
        if name is not None and _ERROR.fullmatch(word):
            kinds.append("error")
        else:
            kinds.append("value")
            name = said
        words.append(word)
    return kinds, words


def _suffix(word: str) -> str:
    found = _ERROR.fullmatch(word)
    what = f"{found['level']}σ" if found["level"] else "SD" if found["sd"] else "SE" if found["se"] else "±"
    return f"{what} %" if _RELATIVE.search(found[0]) else what


def errors_under(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """The table with the errors beside their values, and what to tell the reader; any other table as it is."""
    if len(df) < 4 or df.shape[1] < 3:
        return df, []
    # the units, under the header
    first = df.iloc[0]
    head = int(any(parse_unit(v) for v in first if isinstance(v, str)) and not any(_to_number(v) is not None for v in first.dropna()))
    body = df.iloc[head:]
    for column in df.columns[:_FIRST_COLUMNS]:
        cells = body[column]
        if pd.api.types.is_numeric_dtype(cells) or not cells.map(_said).map(bool).any():
            continue
        by_column = _by_a_column(cells)
        kinds, words = (by_column, list(cells.map(_said))) if by_column else _by_the_names(cells)
        if kinds.count("error") < 2 or kinds[0] != "value":
            continue
        group = np.cumsum([k == "value" for k in kinds]) - 1
        values = np.flatnonzero([k == "value" for k in kinds])
        labels = [_suffix(word) if kind == "error" else None for word, kind in zip(words, kinds)]
        suffix = next(label for label in labels if label)
        of = {}
        for i, label in enumerate(labels):                  # the first kind of error, when each value has several
            if label == suffix:
                of.setdefault(group[i], i)
        if len(of) < 0.8 * len(values):
            continue
        errors = [of.get(g) for g in range(len(values))]
        under = body.iloc[[i or 0 for i in errors]].set_axis(body.index[values], axis=0)
        under = under.where(pd.Series([i is not None for i in errors], index=under.index), axis=0)
        kept, beside = body.iloc[values], {}
        for c in df.columns:
            if c == column:
                continue
            value, error = _numbers(kept[c]), _numbers(under[c])
            if error.notna().sum() < 0.5 * under[c].notna().sum() or not error.notna().any() or value.notna().mean() < error.notna().mean() / 2 \
                    or (error.isna() | (error == value)).all():               # a depth, written on both lines
                continue
            beside[c] = error
        if not beside:
            continue
        if not by_column and "%" not in suffix:             # "KB_1S" may be another sample than "KB"
            share = pd.concat([(e / _numbers(kept[c])).abs() for c, e in beside.items()]).replace(np.inf, np.nan).median()
            if not share < 0.5:
                continue
        columns = {}
        whole = pd.concat([df.iloc[:head], kept])
        for c in df.columns:
            if c == column and by_column:
                continue
            columns[c] = whole[c]
            if c in beside and (name := f"{c} {suffix}") not in df:
                columns[name] = beside[c].reindex(whole.index)
        out = pd.DataFrame(columns).infer_objects()
        out.attrs = df.attrs
        return out, [f"L'erreur était sous chaque valeur, une ligne sur deux : {len(values)} analyses, avec leur erreur (« {suffix} ») dans une colonne à côté"]
    return df, []
