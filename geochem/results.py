"""
Tables with one result per line, as databases of waters and of laboratories give them: the Water Quality
Portal, NWIS, Naïades, ADES and Hub'Eau, the USGS laboratories. One line per sample again, a column per
parameter, in one unit; what is below the detection limit stays so, and the dissolved share is never mixed
with the total.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from .aliases import ALIASES, OXIDES, recognize
from .units import TO_PPM, clean_text, parse_unit

_PARAMETER = ("characteristicname", "analyte", "analytename", "constituentname", "constituent", "parametername", "parameter", "lblongparametre", "libelleparametre",
              "nomparametre", "parametre", "lbparametre", "paramshortname", "parmnm", "param", "element", "elementname", "species", "compound", "substance", "variable")
_VALUE = ("resultmeasurevalue", "resultva", "reportedvalue", "rsana", "resultat", "resultatanalyse", "datavalue", "resultvalue", "resultval", "result", "results",
          "measuredvalue", "valeur", "value", "concentration", "conc")
_UNIT = ("resultmeasuremeasureunitcode", "symunitemesure", "symboleunite", "units", "unit", "unite", "unites", "unittext", "resultunit", "resultunits", "unitcode", "unitofmeasure")
_REMARK = ("remark", "remarkcd", "remarkcode", "resultremark", "qualifier", "qual", "resultqualifier", "sign", "censored", "resultdetectionconditiontext", "detectioncondition",
           "mnemorqana", "mnemoremarque", "cdrqana", "coderemarque", "flag")
_LIMIT = ("detectionquantitationlimitmeasuremeasurevalue", "detectlimit", "detectionlimit", "reportinglimit", "reportinglevel", "limitequantification", "lqana")
_FRACTION = ("resultsamplefractiontext", "fraction", "samplefraction", "lbfractionanalysee", "libellefraction", "fractionanalysee")
_METHOD = ("method", "analyticmethod", "methodname", "analyticalmethod", "resultanalyticalmethodmethodname", "nommethodeana", "methode")
_BASIS = ("methodspecificationname", "methodspeciationname", "speciation")
_KIND = ("activitytypecode", "sampletypename", "sampletype", "qcsample")
_SAMPLE = ("sample", "sampleid", "samplename", "samplenumber", "sampleno", "uniquesampleid", "echantillon", "nomechantillon", "labid", "labnumber", "labno")
_SITE = ("monitoringlocationname", "stationname", "stationnm", "usgsstationname", "sitename", "locationname", "lbstationmesureeauxsurface", "libellestation", "nomstation", "nompointeau", "site",
         "station", "location", "well", "puits", "monitoringlocationidentifier", "siteno", "siteid", "stationid", "locationid", "cdstationmesureeauxsurface", "codestation", "codebss",
         "bssid", "codenationalbss", "identifiantbss", "siteidfinal", "usgssiteid", "nwisid")
_MOMENT = ("activitystartdate", "activitystarttimetime", "sampledt", "sampletm", "sampledate", "sampletime", "datetime", "sampledatetime", "date", "time", "heure", "collectiondate", "datecollected",
           "dateprel", "dateprelevement", "heureprel", "heureprelevement", "datedebutprelevement", "year", "month")
_WHERE = ("activitydepthheightmeasuremeasurevalue", "depth", "sampledepth", "profondeur", "subsampleid", "subsample", "sizefraction", "replicate", "fieldreplicateofsample", "labreplicateofsample")
_BELOW = re.compile(r"\s*(?:<|lt|nd|n\.d\.|bdl|bql|<\s*(?:lq|ld|ldm|lod|loq|mdl)|u|(?:not|non)[\s-]?d[eé]tect\w*|present below quantification limit|below\b.*|inf[eé]rieur.*)\s*$", re.I)
_CENSORED = {"2", "7", "10"}                     # Sandre: under the detection limit, a trace, under the quantification limit
_ERROR = re.compile(r"rsd|\bsd\b|\bse\b|std|standard dev|uncertainty|incertitude|error|erreur|±|\+/-")
_RELATIVE = re.compile(r"rsd|relative|%|percent")
_NOT_A_SAMPLE = re.compile(r"blank|blanc|spike|reference material|reference sample", re.I)
_EXTRACTED = re.compile(r"leach|extract|ivba|bioacc|soluble|\b13(?:1[1-6]|40)\b", re.I)     # EPA 1311 to 1316 and 1340: a part of the element
_SHARE = re.compile(r"ivba|bioacc|recover", re.I)                       # in % of the element, and not of the sample
_DISSOLVED = re.compile(r"dissolved|filtered|filtr[eé]e|dissoute?|soluble", re.I)
_NUMBER = re.compile(r"([<>])?\s*([-+]?(?:\d[\d\s]*)?[.,]?\d+(?:e[-+]?\d+)?)\s*(?:\([a-z]+\)|\*+)?", re.I)
MOST_OTHERS = 60                                 # parameters the tool does not know, kept to be plotted freely


def _plain(text) -> str:
    text = unicodedata.normalize("NFKD", str(text).lower())
    return re.sub(r"[^a-z0-9]", "", text)


def is_header(cells) -> bool:
    """The names of the columns of a table with one result per line."""
    said = {_plain(c) for c in cells if isinstance(c, str)}
    return bool(len(said) > 3 and said.intersection(_PARAMETER) and said.intersection(_VALUE) and said.intersection((*_SAMPLE, *_SITE))
                and said.intersection((*_MOMENT, *_UNIT, *_METHOD, *_FRACTION)))


def _known(name: str) -> str | None:
    found = recognize(name) or recognize(f"{name} (mg/L)")
    return found if found in ALIASES and found not in ("Sample", "Rock_type", "Latitude", "Longitude", "Altitude", "Age", "Depth", "Height") else None


def _said(name: str, unit, basis) -> tuple[str, str | None, str]:
    """("Nitrate", "mg/l as N", None) → ("Nitrate as N", "mg/L", ""): what is measured, the unit, or the words of a unit that is none of a content."""
    name = re.sub(r"^alk\w*,?\s*(?:total)?$", "Alkalinity", name, flags=re.I)
    unit = "" if pd.isna(unit) else str(unit).strip()
    basis = "" if pd.isna(basis) else str(basis).strip()
    of = re.search(r"\(([A-Z][A-Za-z0-9]*)\)|\b(?:as\s*)?(N|P|S|Si|NO3|NO2|NH4|PO4|SO4|CaCO3|HCO3|SiO2)\b(?!/)", unit)
    plain = unit
    if of:
        plain = re.sub(r"\s*\bas\s*$", "", (unit[:of.start()] + unit[of.end():]).strip())
        basis = basis or of[1] or of[2]
    parsed = parse_unit(plain) if plain else None
    basis = re.sub(r"^as\s+", "", basis)
    if basis in ("N", "P", "S", "Si", "CaCO3") and not re.search(rf"\bas {basis}\b", name) and parsed and _known(f"{name} as {basis}") and _known(name) != basis:
        name = f"{name} as {basis}"
    if not parsed and recognize(name) in OXIDES and (element := recognize(f"{name} (mg/L)")) not in (None, recognize(name)):
        name = element                                                         # "Calcium" without a unit is not CaO in %
    return name, parsed, "" if parsed else unit


def _numbers(cells: pd.Series) -> tuple[pd.Series, pd.Series]:
    """The values, and whether each is written "<"."""
    if pd.api.types.is_numeric_dtype(cells):
        return cells.astype(float), pd.Series(False, index=cells.index)
    found = {}
    for cell in cells.dropna().unique():
        m = _NUMBER.fullmatch(str(cell).strip())
        if m:
            found[cell] = float(re.sub(r"\s", "", m[2]).replace(",", ".")), m[1] == "<"
    return (cells.map(lambda c: found.get(c, (np.nan,))[0]).astype(float), cells.map(lambda c: found.get(c, (0, False))[1]).astype(bool))


def one_line_per_sample(df: pd.DataFrame) -> pd.DataFrame | None:
    """The table with a column per parameter, or None for any other table. attrs["said"]: what to tell the reader."""
    plain: dict[str, object] = {}
    for c in df.columns:
        plain.setdefault(_plain(c), c)

    def one(names):
        return next((plain[n] for n in names if n in plain and df[plain[n]].notna().any()), None)

    def every(names):
        return [plain[n] for n in names if n in plain and df[plain[n]].notna().any()]

    parameter, best = None, (0, 0)                                             # "Al2O3" of a column rather than "Al2O3_pct_WDX_Fuse" of another
    for c in every(_PARAMETER):
        given = df[c].dropna().unique()
        known = [k for v in given[:2000] if (k := _known(str(v)))]
        if len(set(known)) >= 3 and (score := (len(set(known)) / len(known), len(set(known)))) > best:
            parameter, best = c, score
    if parameter is None:
        return None
    egret = "conclow" in plain and "conchigh" in plain                         # the R package EGRET: [0, limit] when below it
    value = plain["conchigh"] if egret else one(_VALUE)
    samples, sites, moments = every(_SAMPLE), every(_SITE), every(_MOMENT)
    unit, remark, fraction, method = one(_UNIT), every(_REMARK), one(_FRACTION), one(_METHOD)
    if value is None or not (samples or sites) or not (moments or unit or method or fraction):
        return None
    if parameter in (*samples, *sites) or value == parameter:
        return None

    rows = df[df[parameter].notna()].copy()
    names = rows[parameter].astype(str).str.strip()
    if names.duplicated().mean() < 0.5:                                        # a list of the parameters
        return None
    number, below = _numbers(rows[value])
    if number.notna().mean() < 0.3 and not remark:
        return None
    if egret:
        below |= _numbers(rows[plain["conclow"]])[0].fillna(0) < number
    for c in remark:
        codes = rows[c].astype(str).str.strip().str.replace(r"\.0$", "", regex=True)
        if _plain(c) in ("cdrqana", "coderemarque"):
            below |= codes.isin(_CENSORED)
        else:
            below |= rows[c].notna() & codes.str.fullmatch(_BELOW)
    if "qualifiedvalue" in plain:                                              # the USGS writes what is not detected as less than nothing
        below |= _numbers(rows[plain["qualifiedvalue"]])[0] < 0
    if limit := one(_LIMIT):                                                   # the value is empty, and the limit beside
        number = number.where(number.notna() | ~below, _numbers(rows[limit])[0])
    below &= number > 0

    notes = []
    kept = number.notna()
    for c in every(_KIND):
        blank = rows[c].astype(str).str.contains(_NOT_A_SAMPLE)
        if blank.any() and not blank.all():
            kept &= ~blank
    if blanks := int((number.notna() & ~kept).sum()):
        notes.append(f"{blanks} résultats de blancs ou de matériaux de référence retirés")
    rows, names, number, below = rows[kept], names[kept], number[kept], below[kept]
    if rows.empty:
        return None

    basis = one(_BASIS)
    triples = pd.DataFrame({"name": names, "unit": rows[unit] if unit else None, "basis": rows[basis] if basis else None}, index=rows.index, dtype=object)
    of = {t: _said(*t) for t in triples.fillna("").drop_duplicates().itertuples(index=False, name=None)}
    keys = list(triples.fillna("").itertuples(index=False, name=None))
    long = pd.DataFrame({"name": [of[k][0] for k in keys], "unit": [of[k][1] for k in keys], "words": [of[k][2] for k in keys],
                         "number": number, "below": below}, index=rows.index)
    error = next((c for c in rows.columns if c not in (value, *samples, *sites, *remark) and _ERROR.search(clean_text(c).replace("_", " "))
                  and _numbers(rows[c])[0].notna().any()), None)
    long["error"] = _numbers(rows[error])[0] if error else np.nan
    absolute = error and not _RELATIVE.search(clean_text(error))
    long["fraction"] = rows[fraction].fillna("").astype(str).str.strip() if fraction else ""
    long["method"] = rows[method].fillna("").astype(str).str.strip() if method else ""

    part = (long["unit"] == "wt%") & long["method"].str.contains(_SHARE)
    long.loc[part, "name"] = long["name"] + ", " + long["method"]
    long.loc[part, "method"] = ""

    # one unit for each parameter, that of most of its results
    for name, group in long.groupby("name", sort=False):
        units = group["unit"].dropna()
        if units.nunique() > 1:
            main = units.mode()[0]
            same = [u for u in units.unique() if u in TO_PPM and main in TO_PPM and ("/L" in u) == ("/L" in main)]
            for u in set(same) - {main}:
                at = group.index[group["unit"] == u]
                long.loc[at, ["number", "error"] if absolute else "number"] *= TO_PPM[u] / TO_PPM[main]
                long.loc[at, "unit"] = main
    long["label"] = [f"{n} ({u})" if u else n if not w or _known(n) else f"{n} ({w})" for n, u, w in zip(long["name"], long["unit"].fillna(""), long["words"])]

    # what tells a sample from another. Subsamples and depths only matter with it
    identity = [*samples, *sites, *moments, *every(_WHERE)]
    key = pd.Series(["\x1f".join(cells) for cells in zip(*(rows[c].fillna("").astype(str) for c in identity))], index=rows.index, dtype=object)

    # the dissolved share and the total, or two methods on the same sample, are different columns
    for by, first in (("fraction", _DISSOLVED), ("method", None)):
        said = long[by]
        if said.nunique() < 2:
            continue
        detected = long[~long["below"]].groupby(["label", by]).size().to_dict()
        total = said.value_counts().to_dict()

        def rank(label, v):                                                    # a method is judged on each element, the dissolved share on all
            return (bool(_EXTRACTED.search(v)), -detected.get((label, v), 0), -total[v]) if first is None else (not first.search(v), -total[v])
        counts = pd.DataFrame({"key": key, "label": long["label"], "by": said})
        if by == "method":                                                     # a laboratory changes its method over the years
            twice = counts.drop_duplicates().duplicated(["key", "label"], keep=False)
            apart = set(counts.drop_duplicates()[twice]["label"])
        else:
            apart = set(counts.drop_duplicates(["label", "by"]).loc[lambda d: d.duplicated("label", keep=False), "label"])
        if not apart:
            continue
        best = {}
        for label, v in counts.drop_duplicates(["label", "by"])[["label", "by"]].itertuples(index=False):
            if label in apart and (label not in best or rank(label, v) < rank(label, best[label])):
                best[label] = v
        other = long["label"].isin(apart) & (said != long["label"].map(best))
        long.loc[other, "label"] = [re.sub(r"( \([^()]*\))?$", lambda m, v=v: f", {v or '?'}{m[0] or ''}", label, count=1) for label, v in zip(long.loc[other, "label"], said[other])]
        chosen = pd.Series(best).value_counts().index
        what = "part" if by == "fraction" else "méthode"
        notes.append(f"Plusieurs {what}s pour un même paramètre : « {chosen[0] or 'non précisée'} » est lue en premier, les autres sont dans des colonnes à part")

    labels = long["label"].drop_duplicates()
    others = [label for label in labels if _known(re.sub(r" \([^()]*\)$", "", label)) is None and _known(label) is None and "," not in label]
    if len(others) > MOST_OTHERS:
        notes.append(f"{len(others)} paramètres que l'outil ne connaît pas, laissés de côté : " + ", ".join(others[:5]) + "…")
        stay = ~long["label"].isin(others)
        long, key, rows = long[stay], key[stay], rows[stay]

    again = pd.Series(key.values + "\x1e" + long["label"].values, index=long.index)
    turn = again.groupby(again, sort=False).cumcount()
    line, first = pd.factorize(pd.Series(key.values + "\x1e" + turn.astype(str).values))
    column, wide = pd.factorize(long["label"])
    cells = np.full((len(first), len(wide)), np.nan)
    cells[line, column] = long["number"]
    errors = np.full(cells.shape, np.nan)
    errors[line, column] = long["error"]
    under = np.zeros(cells.shape, bool)
    under[line, column] = long["below"]
    at = pd.Series(range(len(line))).groupby(line).first().to_numpy()
    lines = rows.index[at]

    suffix = re.sub(r"(?i)^.*\b(?:std|standard)[\s_]*dev(?:iation)?\b", "SD", str(error).replace("_", " "))
    values = {}
    for j, name in enumerate(wide):
        values[name] = pd.Series(cells[:, j], index=lines)
        if under[:, j].any():
            values[name] = values[name].astype(object)
            values[name][under[:, j]] = [f"<{v:.12g}" for v in cells[under[:, j], j]]
        if not np.isnan(errors[:, j]).all() and _known(re.sub(r" \([^()]*\)$", "", name)):
            values[f"{name} {suffix}"] = pd.Series(errors[:, j], index=lines)
    used = {parameter, error, value, unit, fraction, method, basis, limit, *remark, *(plain[n] for n in ("conclow", "uncen") if n in plain)}
    name = next(iter([c for c in samples if _plain(c) not in ("labid", "uniquesampleid")] or sites or samples))
    out = {"Sample": rows[name].iloc[at]}
    code = pd.Series(line, index=rows.index)
    for c in rows.columns:                                                     # what describes the sample, and not the result
        if c in used or c == name or not rows[c].notna().any():
            continue
        if c in identity or rows[c].nunique() > 1 and rows[c].groupby(code.values).nunique().max() <= 1:
            out[c if _plain(c) != "sample" else "Sample.1"] = rows[c].iloc[at]
    result = pd.DataFrame({**out, **{k: v for k, v in values.items() if k not in out}}, index=lines)
    result = result[~result.index.duplicated()]
    result.attrs["said"] = [f"Un résultat par ligne : {len(long)} résultats rangés en {len(result)} lignes, une par prélèvement, avec {len(wide)} paramètres", *notes]
    return result
