"""
Files as the software of the instruments writes them: GLITTER, iolite, Qtegra and
MassHunter, JEOL microprobes, portable XRF, core scanners, laser granulometers.

Each function takes a table, or what is above it, and gives back an ordinary table: one
row per analysis, headers that recognize() understands. What is not a concentration is
refused, or named otherwise so that no diagram takes it for one.
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from . import laser
from .aliases import ALIASES, IONS, OXIDES, TRACE_OXIDES, normalize, not_elements, oxide_fraction, recognize
from .grain_size import FEWEST, distribution, size_columns
from .units import TO_PPM, clean_text, parse_unit, split_unit

_NOT_ELEMENTS = {"Sample", "Latitude", "Longitude", "Altitude", "Rock_type", "Age", "pH", "EC", "Depth", "Height",
                 "Total", "LOI", "eNd", "eSr", "eHf"}


def _plain(text) -> str:
    """'N° of data' → 'nofdata'"""
    text = unicodedata.normalize("NFKD", clean_text(text))
    return re.sub(r"[^a-z0-9]", "", text)


def _element(header) -> str | None:
    """The element, or the oxide, of a header whose unit may be written elsewhere."""
    found = recognize(str(header)) or recognize(f"{header} (ppm)")
    return found if found in ALIASES and found not in _NOT_ELEMENTS and "/" not in found else None


def _values(column: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(column):
        return column.astype(float)
    return pd.to_numeric(column.astype(str).str.strip().str.replace(",", "."), errors="coerce")


# ── What cannot be used ─────────────────────────────────────────────────────────

# written at the start of a line above the table
_MOLES_RE = re.compile(r"^\W*(?:(?:mole?|atom(?:ic)?|at)\.?\s*(?:%|percent)|k-?\s?ratios?\b|cations?\s*(?:\t|$))", re.I | re.M)


def refuse_text(text: str) -> None:
    """The conditions of a session of the microprobe, without its analyses."""
    if text.count("Unknown Specimen No.") > 1 or re.search(r"CITZAF.{0,400}Measurement\s+Condition", text[:3000], re.S):
        raise ValueError("ce sont les conditions de mesure de la microsonde, sans les teneurs. Ouvre plutôt son "
                         "tableau récapitulatif (Summary, en mass %) ou son rapport complet")


def refuse_table(df: pd.DataFrame, above: str) -> None:
    title = _MOLES_RE.search(above)
    if title and sum(_element(c) is not None for c in df.columns) > 1:
        raise ValueError(f"ce tableau est en « {title[0].strip()} », pas en teneurs : ouvre celui en mass %")


def raw_signal(df: pd.DataFrame, above: str = "") -> pd.DataFrame | None:
    """The signal of a laser before its reduction, "Al27" as "Al27 (cps)"; None for any other table."""
    if not laser.is_signal(df, _values):
        session = laser.session_in_one(df, _values)
        return None if session is None else session.rename(columns={c: f"{c}{laser.CPS}" for c in session if laser.isotope(c)})
    df = df[_values(df.iloc[:, 0]).notna()]
    isotopes = [c for c in df.columns if laser.isotope(c)]
    return df[[df.columns[0], *isotopes]].assign(**{c: _values(df[c]) for c in (df.columns[0], *isotopes)}).rename(columns={c: f"{c}{laser.CPS}" for c in isotopes}).assign(
        **{column: said for column, said in zip((laser.RUN, laser.STARTED), laser.written_above(above)) if said})


# ── Layouts ─────────────────────────────────────────────────────────────────────

_SPECIMEN = "Unknown Specimen No."


def jeol_report(text: str) -> pd.DataFrame | None:
    """
    The full report of a JEOL microprobe, three tables for each analysis: a row for each, with the oxides
    (the elements when there is no oxide), "<" their detection limit, and 1σ of the counting.
    """
    if _SPECIMEN not in text or not re.search(r"^Element\s+El\. mass%\s+Ox mass%", text, re.M):
        return None
    rows, lines, ratios = [], [], {}
    line = 1
    for rank, block in enumerate(text.split(_SPECIMEN)):
        first, line = line, line + block.count("\n")
        if rank == 0:
            continue
        comment = re.search(r"Comment\s*:[ \t]*([^\n]*)", block)
        place = re.search(r"Stage\s*:\s*X=\s*([-\d.]+)\s+Y=\s*([-\d.]+)", block)
        counting, contents, total, part = {}, {}, None, None
        for row in map(str.split, block.replace("?", " ").splitlines()):       # "?" is its mark of doubt
            if not row:
                continue
            if row[0] == "Element":
                part = "counting" if "D.L.(ppm)" in row else "contents" if row[1:3] == ["El.", "mass%"] else None
            elif part == "counting" and len(row) >= 8 and row[0].isdigit():
                counting[row[1]] = _to_number(row[6]), _to_number(row[7])
            elif part == "contents" and re.fullmatch("[A-Z][a-z]?", row[0]) and len(row) > 2:
                contents[row[0]] = _to_number(row[1]), _to_number(row[2])
            elif row[0] == "Total:" and len(row) > 2:
                total = _to_number(row[2]) or _to_number(row[1])
        if not contents:
            continue
        for element, (content, oxide) in contents.items():
            if content and oxide and content > ratios.get(element, (0, 0))[0]:
                ratios[element] = content, oxide / content             # the highest, the least rounded
        rows.append((comment[1].strip() if comment else "", place, counting, contents, total))
        lines.append(first)
    if not rows:
        return None

    oxides = [(element, oxide, 1 / part) for oxide, (element, part) in _OF_OXIDES.items() if not oxide.endswith("T")]
    oxides += [(element, element + oxide[len(element):].upper(), 1 / part) for oxide, (element, part) in TRACE_OXIDES.items()]
    names = {}
    for element in dict.fromkeys(e for row in rows for e in row[3] if e != "O" or not ratios):
        ratio = ratios.get(element, (0, 1))[1]
        near = min(((abs(k / ratio - 1), oxide, k) for e, oxide, k in oxides if e == element), default=(1, "", 1))
        names[element] = (near[1], ratio) if near[0] < .02 else (element, 1)
    out = []
    for comment, place, counting, contents, total in rows:
        row = {"Comment": comment}
        for element, (name, ratio) in names.items():
            content, oxide = contents.get(element, (None, None))
            value = oxide if name != element and oxide is not None else content
            spread, limit = counting.get(element, (None, None))
            below = limit is not None and content is not None and content * 1e4 < limit
            row[f"{name} (wt%)"] = f"<{limit * ratio / 1e4:.4g}" if below else value
            row[f"{name} (wt%) 1s error"] = None if below or value is None or spread is None else float(f"{value * spread / 100:.3g}")
        out.append(row | {"Total": total} | ({"X (mm)": float(place[1]), "Y (mm)": float(place[2])} if place else {}))
    table = pd.DataFrame(out, index=lines).dropna(axis=1, how="all")
    table.attrs["note"] = ("Lu dans le rapport complet de la microsonde JEOL : une ligne par analyse, avec l'erreur de comptage (1σ). "
                           "Une teneur sous la limite de détection est écrite « < limite »")
    return table


_PLACE_RE = re.compile(r"(?:stage|beam|platine|pos(?:ition)?)?[\s_-]*([xy])[\s_-]*(?:pos(?:ition)?|coord(?:inate)?)?[\s_]*[(\[/]?\s*(mm|[µμu]m|microns?)?\s*[)\]]?$", re.I)
_TRAVERSE = 6                          # analyses in a row, at least
_FARTHEST = 500                        # µm between two of them


def along_the_stage(df: pd.DataFrame, names) -> pd.Series | None:
    """
    µm from the first point of its traverse, for the analyses that a microprobe did one after the other along a line. The
    stage is in mm for a JEOL and in whole µm for a CAMECA. None without any traverse.
    """
    from .uncertainty import stem                           # it reads the recognizer, that reads this module

    found = {}
    for c in df.columns:
        if place := _PLACE_RE.match(str(c).strip()):
            found.setdefault(place[1].lower(), (c, place[2]))
    if len(found) < 2:
        return None
    (x, unit), (y, _) = found["x"], found["y"]
    x, y = (pd.to_numeric(df[c], errors="coerce").to_numpy(float) for c in (x, y))
    known = np.isfinite(x) & np.isfinite(y)
    if known.sum() < _TRAVERSE:
        return None
    whole = np.all(x[known] % 1 == 0) and np.all(y[known] % 1 == 0)
    scale = 1000 if unit == "mm" else 1 if unit else 1 if whole else 1000 if max(np.abs(x[known]).max(), np.abs(y[known]).max()) < 300 else None
    if scale is None:
        return None
    x, y = x * scale, y * scale
    of = [stem(v) for v in df[names].astype(str)] if names is not None else [""] * len(df)
    steps = np.hypot(np.diff(x), np.diff(y))
    away, first = np.full(len(df), np.nan), 0
    while first < len(df) - 1:
        last = first + 1
        while last < len(df) and of[last] == of[first] and 0 < steps[last - 1] <= min(_FARTHEST, 3 * np.median(steps[first:last])):
            last += 1
        run = slice(first, last)
        straight = np.hypot(x[last - 1] - x[first], y[last - 1] - y[first]) > 0.9 * steps[first:last - 1].sum()
        if last - first >= _TRAVERSE and straight:
            away[run] = np.hypot(x[run] - x[first], y[run] - y[first]).round(3)
            first = last
        else:
            first = max(first + 1, last - 1)
    return pd.Series(away, df.index) if np.isfinite(away).any() else None


def glitter(text: str) -> pd.DataFrame | None:
    """The block of the concentrations, below their detection limits as "<0.30"; elements in rows."""
    if not text.lstrip().startswith("GLITTER"):
        return None
    lines = [re.split(r"[,;\t]", line) for line in text.splitlines()]
    unit = re.search(r"values are reported in\s+(\S+)", text)
    unit = parse_unit(unit[1]) if unit else None
    starts = [i for i, row in enumerate(lines)
              if re.search(r"trace element concentrations\s*(?:mdl filtered|,?\s*not filtered)", row[0] + " " + " ".join(row[1:]), re.I)]
    if not starts or starts[0] + 2 >= len(lines):
        return None
    names = [name.strip() for name in lines[starts[0] + 1]]
    while names and not names[-1]:
        names.pop()
    rows = []
    for row in lines[starts[0] + 2:]:
        if not row[0].strip():
            break
        rows.append([f"{row[0].strip()} ({unit or 'ppm'})", *(cell.strip() for cell in row[1:len(names)])])
    # their errors, further down: one more line for each element
    after = next((i for i, row in enumerate(lines) if re.search(r"glitter!: 1 sigma error", row[0], re.I)), None)
    if after is not None and [name.strip() for name in lines[after + 1]][:len(names)] == names:
        for row in lines[after + 2:]:
            if not row[0].strip():
                break
            rows.append([f"{row[0].strip()} ({unit or 'ppm'}) 1s error", *(cell.strip() for cell in row[1:len(names)])])
    counters = [re.match(r"(\d{3})(?=.)", name) for name in names[1:]]
    ranks = [int(c[1]) for c in counters if c]
    if len(ranks) == len(names) - 1 and ranks[:1] == [1] and all(a < b for a, b in zip(ranks, ranks[1:])):
        names[1:] = [name[3:] for name in names[1:]]
    return pd.DataFrame(rows, columns=names, index=range(starts[0] + 3, starts[0] + 3 + len(rows)))


# NPOC and POC are organic, IC is inorganic
_CARBON = {"TOC": "TOC", "TC": "TC", "IC": "TIC", "POC": "POC", "NPOC": "NPOC", "TN": "TN"}


# "std 50mg/l", "DOC Check Std", "DIW", "MilliQ Water", "AB-221027-03 ICV 1"
_VIAL_CHECK_RE = re.compile(r"(?:.*\W)?(?:std|standard)(?:\W.*)?|(?:di|dd|ro|up|mq|milli-?\s?q|pure|ultra-?pure|deioni[sz]ed|distilled)\s?w(?:ater)?"
                            r"|.*\b[ic]c[vb]\b.*|qc\b.*(?:ppm|mg).*|flush.*", re.I)


def carbon_analyzer(text: str) -> pd.DataFrame | None:
    """
    Shimadzu, TOC-L or TOC-V: "Result(TOC)", "Result(IC)"… of each vial, or a line for each injection with
    the mean in "Result", as "NPOC:2.530mg/L". A row for each vial, without the standards nor the rinses.
    """
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines[:80]) if line.startswith("Type\tAnal.\tSample Name\tSample ID\t")), None)
    if start is None:
        return None
    names = [cell.strip() for cell in lines[start].split("\t")]
    vials, aside, struck = [], 0, 0
    before = None                                   # name, identifier and rank of the last injection kept or left out
    for number, line in enumerate(lines[start + 1:], start + 2):
        cells = [cell.strip() for cell in line.split("\t")]
        if len(cells) < len(names) - 1:
            continue
        row = dict(zip(names, cells))
        said = [row["Sample Name"], row["Sample ID"]]
        name = " ".join(dict.fromkeys(part for part in said if part and part != "Untitled"))
        if row["Type"] != "Unknown" or any(_CHECK_RE.fullmatch(_plain(part)) or _BLANK_RE.fullmatch(part) or _VIAL_CHECK_RE.fullmatch(part) for part in said if part):
            aside += 1
            continue
        if "Inj. No." not in row:
            unit = parse_unit(row.get("Unit", "")) or "mg/L"
            found = {column[7:-1]: _to_number(row[column]) for column in names if column.startswith("Result(")}
            vials.append((number, name, {f"{_CARBON.get(kind, kind)} ({unit})": v for kind, v in found.items() if v is not None}, {}))
            continue
        # each injection can have its own identifier: the vial has the first one
        rank = _to_number(row["Inj. No."]) or 0
        if before is None or before[0] != said[0] or before[1] != said[1] and rank <= before[2]:
            vials.append((number, name, {}, {}))
        elif vials[-1][1] == said[0] and name != said[0]:
            vials[-1] = (vials[-1][0], name, *vials[-1][2:])
        before = (*said, rank)
        if row.get("Excluded") == "1":
            struck += 1
            continue
        _, _, results, injected = vials[-1]
        for kind, value, unit in re.findall(r"([A-Z]+):\s*(-?[\d.,]+)\s*([^\s:]*)", row.get("Result", "")):
            results[f"{_CARBON.get(kind, kind)} ({parse_unit(unit) or 'mg/L'})"] = _to_number(value)
        if (value := _to_number(row.get("Conc.", ""))) is not None:
            kind = row.get("Analysis(Inj.)") or row["Anal."]
            injected.setdefault(f"{_CARBON.get(kind, kind)} (mg/L)", []).append(value)
    rows = [{"Sample": name, **(results or {kind: float(np.mean(v)) for kind, v in injected.items()})} for _, name, results, injected in vials]
    if not any(len(row) > 1 for row in rows):
        return None
    table = pd.DataFrame(rows, index=[number for number, *_ in vials])
    table.attrs["note"] = ("Lu dans l'export d'un analyseur de carbone Shimadzu : une ligne par flacon"
                           + (f", {aside} ligne{'s' * (aside > 1)} de rinçage, de blanc ou d'étalonnage retirée{'s' * (aside > 1)}" if aside else "")
                           + (f", {struck} injection{'s' * (struck > 1)} exclue{'s' * (struck > 1)} dans le logiciel" if struck else ""))
    return table


def refuse_plate(rows: list[list]) -> None:
    """The wells of a plate, A to H and 1 to 12, that a spectrophotometer read."""
    for i, row in enumerate(rows[:20]):
        if [_to_number(cell) for cell in row[1:13]] == list(range(1, 13)) \
                and [str(under[0]).strip() for under in rows[i + 1:i + 5]] == list("ABCD"):
            raise ValueError("ce sont les puits d'une microplaque lue au spectrophotomètre (lignes A à H, colonnes 1 à 12), sans le nom des échantillons. "
                             "Fais un tableau avec une ligne par échantillon et le nom de ce qui est dosé en en-tête")


# ── Reports ─────────────────────────────────────────────────────────────────────

_ELEMENT_ROW = re.compile(r"\s*[A-Z][a-z]?\d{1,3}\s*\([LMH]R\)\s*")


def element_report(rows: list[list]) -> pd.DataFrame | None:
    """
    Thermo Element 2 and Element XR: the isotopes in the row "Isotope", then for each solution "Intensity AVG",
    "Intensity STD", "Concentration AVG", "Concentration STD" and its flags, the unit at the right of each value.
    """
    start = next((i for i, row in enumerate(rows[:30]) if any(str(c).strip() == "Isotope" for c in row)
                  and sum(bool(_ELEMENT_ROW.fullmatch(str(c))) for c in row) > 1), None)
    if start is None:
        return None
    what = next(j for j, cell in enumerate(rows[start]) if str(cell).strip() == "Isotope")
    isotopes = {j: str(cell).strip() for j, cell in enumerate(rows[start]) if _ELEMENT_ROW.fullmatch(str(cell))}

    def at(row, j):
        return row[j] if j < len(row) and not pd.isna(row[j]) and str(row[j]).strip() not in ("", "-") else None

    after = rows[start + 1:]
    unit_of = {j: next((u for row in after if str(at(row, what) or "").startswith("Concentration") and (u := parse_unit(at(row, j + 1) or ""))), None) for j in isotopes}
    headers = {j: f"{isotope} ({unit_of[j]})" if unit_of[j] else isotope for j, isotope in isotopes.items()}
    solutions, lines = [], []
    for number, row in enumerate(after, start + 2):
        kind = str(at(row, what) or "")
        if kind.startswith("Intensity AVG"):
            solutions.append({"Sample": next((str(c).strip() for c in row[:what] if not pd.isna(c) and str(c).strip()), None)})
            lines.append(number)
        elif kind.startswith("Concentration") and solutions:
            for j, header in headers.items():
                if (value := _to_number(at(row, j))) is not None:
                    solutions[-1][header if "AVG" in kind else f"{header} 1s error"] = value
    if not solutions:
        return None
    table = pd.DataFrame(solutions, index=lines)
    if table.shape[1] < 2:
        raise ValueError("cet export d'un ICP-MS Element ne contient que des intensités (cps) : fais l'étalonnage dans son logiciel, "
                         "puis exporte les concentrations (Concentration AVG)")
    values = [h for h in headers.values() if h in table]
    table = table[["Sample", *(c for v in values for c in (v, f"{v} 1s error") if c in table)]]
    table = table[table[values].notna().any(axis=1)]
    table.attrs["note"] = "Lu dans le rapport d'un ICP-MS Element 2 ou XR : une ligne par solution, avec les lignes « Concentration AVG »"
    return table


_ICAP_LINE = re.compile(r"\s*([A-Z][a-z]?)(\d{3})(\d)(?:-(\d))?\s*")


def icap_report(rows: list[list]) -> pd.DataFrame | None:
    """Thermo iCAP 6000, "Horizontal Table Report": "Al3961" is the line at 396.1 nm, and the first columns have no name."""
    if not any(str(c).strip() == "Horizontal Table Report" for row in rows[:5] for c in row[:3]):
        return None
    start = next((i for i, row in enumerate(rows[:20]) if sum(bool(_ICAP_LINE.fullmatch(str(c))) for c in row) > 1), None)
    if start is None:
        return None
    first = next(j for j, cell in enumerate(rows[start]) if _ICAP_LINE.fullmatch(str(cell)))
    names = {j: f"{m[1]} {m[2]}.{m[3]}" + (f" {{{m[4]}}}" if m[4] else "") for j, cell in enumerate(rows[start]) if (m := _ICAP_LINE.fullmatch(str(cell)))}
    kept, lines = [], []
    for number, row in enumerate(rows[start + 1:], start + 2):
        if len(row) < 2 or pd.isna(row[1]) or not str(row[1]).strip():
            continue
        # "F 1.650": the software flags a value out of its limits
        found = {name: _to_number(re.sub(r"^\s*[A-Za-z]\s+(?=[-.\d])", "", str(row[j]))) for j, name in names.items() if j < len(row)}
        kept.append({"Date": row[0], "Sample": row[1], **({"Method": row[3]} if first > 3 else {}), **found})
        lines.append(number)
    if not kept:
        return None
    table = pd.DataFrame(kept, index=lines)
    table = table[table[list(names.values())].notna().any(axis=1)]
    table.attrs["note"] = "Lu dans le rapport d'un ICP-OES iCAP 6000 : « Al3961 » est la raie à 396.1 nm. L'unité est celle de la méthode, le fichier ne la dit pas"
    return table


def chromeleon_summary(rows: list[list]) -> pd.DataFrame | None:
    """Chromeleon: a column "Amount" for each ion, whose name and unit are written on the rows below."""
    start = next((i for i, row in enumerate(rows[:20]) if [_plain(c) for c in row].count("amount") > 1), None)
    if start is None:
        return None
    plain = [_plain(c) for c in rows[start]]
    sample = next((j for name in ("samplename", "injectionname", "name", "sample") for j, p in enumerate(plain) if p == name), None)
    amounts = [j for j, p in enumerate(plain) if p == "amount"]
    first = next((i for i, row in enumerate(rows[start + 1:start + 8], start + 1) if not pd.isna(row[0]) and _to_number(row[0]) is not None), None)
    if sample is None or first is None:
        return None
    names = {}
    for j in amounts:
        under = [str(row[j]).strip() for row in rows[start + 1:first] if j < len(row) and isinstance(row[j], str)]
        ion = next((c for c in under if (name := recognize(f"{c} (mg/L)")) in ALIASES and name not in _NOT_ELEMENTS), None)
        unit = next((u for c in under if (u := parse_unit(c))), None)
        if ion:
            names[j] = f"{ion} ({unit})" if unit else ion
    if len(names) < 2:
        return None
    kept = [(number, {"Sample Name": row[sample], **{name: row[j] if j < len(row) else None for j, name in names.items()}})
            for number, row in enumerate(rows[first:], first + 1) if not pd.isna(row[0]) and _to_number(row[0]) is not None and len(row) > sample and not pd.isna(row[sample])]
    return pd.DataFrame([row for _, row in kept], index=[number for number, _ in kept])


def report(rows: list[list]) -> pd.DataFrame | None:
    """The table of a report that is not one: a row for each analysis, its line in the file as index."""
    for i, row in enumerate(rows[:80]):                    # the text of a carbon analyzer, saved as a workbook
        if len(row) > 3 and [str(c).strip() for c in row[:4]] == ["Type", "Anal.", "Sample Name", "Sample ID"]:
            return carbon_analyzer("\n".join("\t".join("" if pd.isna(c) else str(c) for c in line) for line in rows))
    for read in (element_report, icap_report, chromeleon_summary):
        if (table := read(rows)) is not None:
            return table
    return None


_CHROMATOGRAPHY = {"rettime", "retentiontime", "peakname", "peaktype"}


def is_chromatography(df: pd.DataFrame) -> bool:
    return bool(_CHROMATOGRAPHY & {_plain(c).removesuffix("min") for c in df.columns})


def one_ion_per_sheet(sheets: dict[str, pd.DataFrame]) -> pd.DataFrame | None:
    """
    Chromeleon, for an ion chromatograph: a sheet of peaks for each ion ("Ret.Time", "Area", "Amount"…),
    whose name is written under the header. One table with the amounts of all; attrs["ions"] names them.
    """
    found, names, rank = {}, {}, {}
    for raw in sheets.values():
        rows = raw.values.tolist()
        i = next((i for i, row in enumerate(rows[:15]) if _CHROMATOGRAPHY & set(plain := [_plain(c) for c in row]) and "amount" in plain), None)
        if i is None:
            continue
        plain = [_plain(c) for c in rows[i]]
        amount, sample = plain.index("amount"), plain.index("samplename") if "samplename" in plain else 0
        under = [str(row[amount]).strip() for row in rows[i + 1:i + 5] if isinstance(row[amount], str)]
        ion = next((cell for cell in under if (name := recognize(f"{cell} (mg/L)")) in ALIASES and name not in _NOT_ELEMENTS), None)
        if ion is None:
            continue
        unit = next((u for cell in under if (u := parse_unit(cell))), None)
        column = found.setdefault(f"{ion} ({unit})" if unit else ion, {})
        start = i + 1 + max((k for k, row in enumerate(rows[i + 1:i + 5]) if row[amount] in under), default=-1)
        for line, row in enumerate(rows[start:], start + 1):
            number, name = row[0], row[sample]
            if pd.isna(name) or _to_number(number) is None:
                continue                                    # "Average:" at the bottom, or the last row of the header
            names.setdefault((str(number), str(name)), name)
            rank.setdefault((str(number), str(name)), line)
            column[str(number), str(name)] = row[amount]
    if len(found) < 2:
        return None
    out = pd.DataFrame({"Sample Name": names, **{header: pd.Series(column, dtype=object) for header, column in found.items()}}, index=list(names))
    out.index = [rank[key] for key in names]
    out.attrs["ions"] = list(found)
    return out


# what is written under an element: its concentration, then what goes with it
_CONTENT_RE = re.compile(r"(?:conc|mean|average|moyenne|teneur|result)")
_BESIDE_RE = re.compile(r"rsd|sd\b|se\b|std|error|erreur|lod|mdl|cps|count|\bratio|ci\b|±|\+/-")


# "45 Sc ( ISTD ) [ He ]": put in every solution to follow the instrument
_INTERNAL_RE = re.compile(r"\(\s*istd\s*\)|\binternal\s+st(?:andar)?d", re.I)


def join_headers(df: pd.DataFrame) -> pd.DataFrame:
    """
    MassHunter writes the element over several columns, then on the next row
    "Conc. [ ug/l ]", "Conc. RSD"…: one header for each column.
    """
    if df.empty:
        return df
    headers, below = [str(c) for c in df.columns], df.iloc[0]

    def label(j):
        cell = below.iloc[j]
        return str(cell).strip() if isinstance(cell, str) and _to_number(cell) is None else ""

    unnamed = [h.startswith("Unnamed") for h in headers]
    owners = [j for j, h in enumerate(headers) if not unnamed[j] and _element(h)]
    wide = [j for j in owners if j + 1 < len(headers) and unnamed[j + 1] and label(j + 1)]
    if len(wide) < 2 or any(not label(j) for j in owners):
        return df

    def concentration(said):
        unit = parse_unit(said) or split_unit(said)[1]
        return unit and not _BESIDE_RE.search(split_unit(said)[0]) or _CONTENT_RE.search(said.lower()) and not _BESIDE_RE.search(said.lower())

    # a file of counts keeps the row that says so, for counts()
    speed = {j for j in range(len(headers)) if re.fullmatch(r"k?cps", label(j), re.I)}
    speed = speed if not any(concentration(label(j)) for j in range(len(headers))) else set()
    names, owner = [], None
    for j, header in enumerate(headers):
        said = label(j)
        if j in owners or _INTERNAL_RE.search(header) or j > owners[0] and not unnamed[j] and j + 1 < len(headers) and unnamed[j + 1] and said:
            owner = header.strip()
        elif not unnamed[j]:
            owner = None
        if owner is None:
            # "Sample" over the columns that describe it: the first may have no name of its own
            group = not unnamed[j] and j + 1 < len(headers) and unnamed[j + 1] and label(j + 1)
            names.append(said or (f"Unnamed: {j}" if group else header))
            continue
        if j in speed and j in owners:
            names.append(owner)
            continue
        unit = parse_unit(said) or split_unit(said)[1]
        names.append((f"{owner} ({unit})" if unit else owner) if concentration(said) and not _INTERNAL_RE.search(owner) else f"{owner} / {said}")
    out = df.iloc[1:].copy()
    if speed & set(owners):
        out = df.astype(object).copy()
        out.iloc[0, [j for j in range(len(headers)) if j not in speed or j not in owners]] = None
    out.columns = names
    return out


def _to_number(cell) -> float | None:
    try:
        return float(str(cell).strip().lstrip("<> ").replace(",", "."))
    except ValueError:
        return None


_ANALYTES = {"element", "elements", "elementname", "formula", "formule", "compound", "compose", "analyte", "analytes", "analytename", "oxide",
             "oxyde", "parameter", "parametre", "analysisname"}
_RESULT_RE = re.compile(r"(?:(?:sample|reported)\s+)?(?:conc|result|r[ée]sultat|valeur|value|teneur|content|mass\s*%|wt|ppm|ppb|mg/|ug/)")
_ERROR_OF_RESULT = re.compile(r"rsd|sd\b|se\b|std|error|erreur|±|\+/-")
_UNIT_HEADERS = {"unit", "units", "unite", "unites"}
REPORT = "report"


def one_row_per_analysis(df: pd.DataFrame) -> pd.DataFrame | None:
    """
    A line for each element ("AB-1, Sr, 445, ppb") becomes a column for each. Without names
    of samples the table is the report of a single one: attrs[REPORT] is set.
    """
    headers = {c: _plain(c) for c in df.columns}
    analyte = next((c for c, h in headers.items() if h in _ANALYTES), None)
    result = next((c for c in df.columns if c != analyte and _RESULT_RE.match(clean_text(c))
                   and not _BESIDE_RE.search(clean_text(c)) and _values(df[c]).notna().any()), None)
    if analyte is None or result is None or sum(_element(c) is not None for c in df.columns) > 2:
        return None
    named = df[df[analyte].notna()]
    known = named[analyte].map(lambda v: _element(str(v).strip()) is not None)
    if known.sum() < 3 or known.mean() < 0.6:
        return None
    named = named[known]
    sample = next((c for c in df.columns if recognize(str(c)) == "Sample"), None)
    every = split_unit(result)[1] or parse_unit(result)
    units = next((c for c, h in headers.items() if h in _UNIT_HEADERS), None)
    if every is None and units is None and any("netint" in h for h in headers.values()) \
            and _values(named[result]).sum() <= 101:
        every = "wt%"                                 # the report of a WD-XRF: its limits alone are in ppm

    beside = next((c for c in df.columns if c != result and _BESIDE_RE.search(clean_text(c)) and _ERROR_OF_RESULT.search(clean_text(c))
                   and _values(named[c]).notna().any()), None)
    keys = named[sample].ffill().astype(str).str.strip() if sample else pd.Series("", index=named.index)
    again = pd.Series(0, index=named.index)
    again[:] = named.assign(_k=keys).groupby(["_k", analyte], sort=False).cumcount()
    rows, lines = {}, {}
    for line, element, value, unit, key, k, error in zip(named.index, named[analyte], named[result],
                                                         named[units] if units else [None] * len(named), keys, again,
                                                         named[beside] if beside else [None] * len(named)):
        unit = every or (parse_unit(unit) if isinstance(unit, str) else None)
        element = str(element).strip()
        name = f"{element} ({unit})" if unit else element
        rows.setdefault((key, k), {"Sample": key} if sample else {})[name] = value
        if beside:
            rows[key, k][f"{name} {beside}"] = error
        lines.setdefault((key, k), line)
    out = pd.DataFrame(list(rows.values()), index=list(lines.values()))
    if sample is None:
        out.attrs[REPORT] = True
    return out


# "Dx (50)" of a Mastersizer 3000, "d (0.5)" of a Mastersizer 2000
_PERCENTILE_RE = re.compile(r"dx?\s*\(\s*\d+(?:[.,]\d+)?\s*\)")
_SIZE_RE = re.compile(r"\bsizes?\b|\btailles?\b|\bdiam[eè]t|\b(?:um|microns?)\b")
_MOST_FIELDS = 400                    # a laser has about a hundred classes


def grain_sizes_in_rows(df: pd.DataFrame) -> pd.DataFrame | None:
    """
    Mastersizer exports its records in rows or in columns. In columns the sizes are under each other:
    one row per measurement again, or None for any other table.
    """
    names = df.attrs.pop("header", [])                     # as written: pandas adds ".1" to a sample measured twice
    if df.shape[1] < 2 or not FEWEST <= len(df) <= _MOST_FIELDS or len(size_columns(df)) >= FEWEST:
        return None
    fields = df.iloc[:, 0]
    if not size_columns(pd.DataFrame(columns=fields.dropna().astype(str).unique())):
        return None
    out = df[fields.notna()].set_index(df.columns[0]).T
    out.columns = [str(c).strip() for c in out.columns]
    names = names if len(names) == df.shape[1] else list(df.columns)
    if "Sample" not in map(recognize, out.columns):
        out.insert(0, "Sample", [str(name).strip() for name in names[1:]])
    out.index = range(2, len(out) + 2)                     # the first column has the names of the fields
    out = out[df.iloc[:, 1:].notna().any().to_numpy()]
    sizes = size_columns(out)
    if len(sizes) < FEWEST or out.columns.isin(sizes).sum() > len(sizes):    # a class is given once
        return None
    if any(_PERCENTILE_RE.match(clean_text(c)) for c in out.columns):
        return out
    # without them, sizes and not depths or times: it is said, or each is so many times the one before
    values = pd.to_numeric(pd.Series(sizes).str.replace(",", "."), errors="coerce")
    steps = np.diff(np.log(values))
    if values.notna().all() and not _SIZE_RE.search(clean_text(df.columns[0])) and np.std(steps) > 0.25 * np.mean(steps):
        return None
    try:
        whole = distribution(out).share.notna().all(axis=1)
    except ValueError:
        return None
    return out if whole.all() else None


# ── Counts ──────────────────────────────────────────────────────────────────────

_SCANNER = {"mse", "kcps", "cps", "egain", "eoffset", "fslope", "foffset"}


def counts(df: pd.DataFrame, above: str) -> tuple[pd.DataFrame, list[str]]:
    """
    A core scanner, or a laser before its reduction, gives counts. "Ca" becomes "Ca (counts)",
    which only a profile down the core draws.
    """
    plain = [_plain(c) for c in df.columns]
    elements = [c for c in df.columns if _element(c) and split_unit(c)[1] is None]
    under = [str(df[c].iloc[0]) for c in elements] if len(df) else []
    speed = bool(under) and all(re.search(r"\b(?:k?cps|counts?)\b", cell, re.I) for cell in under)
    scanner = len(_SCANNER & set(plain)) >= 3 or re.search(r"peak\s*area", above, re.I)
    if not elements or not (speed or scanner):
        return df, []
    df = df.iloc[1:] if speed else df
    notes = ["Ce sont des coups du détecteur, pas des teneurs : ces éléments servent au profil en profondeur et au log, "
             "pas aux diagrammes en ppm ou en %"]
    if "validity" in plain:
        valid = _values(df.iloc[:, plain.index("validity")]) != 0
        if valid.any() and not valid.all():
            notes.append(f"{int((~valid).sum())} mesures retirées, l'appareil les donne comme non valides (validity = 0)")
            df = df[valid]
    return df.rename(columns={c: f"{c} ({'cps' if speed else 'counts'})" for c in elements}), notes


def counted(df: pd.DataFrame) -> int:
    """How many columns counts() has named as such."""
    return sum(bool(re.search(r" \((?:counts|cps)\)$", str(c))) for c in df.columns)


def is_counts(df: pd.DataFrame) -> bool:
    return counted(df) > 0


# ── Units that nobody wrote ─────────────────────────────────────────────────────

_ERROR_RE = re.compile(r"(?:^|[\s._])(?:err|error|error1s|1s|2s|\+/-|±)\s*$|err(?:or)?\d?s?$")
_LIMIT_RE = re.compile(r"(?:^|[\s._])(?:lod|mdl|dl|limit)\b|_lod")
_IN_ROCKS = {"Si": "SiO2", "Al": "Al2O3", "Fe": "FeO", "Ca": "CaO", "K": "K2O", "Mg": "MgO", "Ti": "TiO2"}
_OF_OXIDES = {"SiO2": ("Si", .46743), "TiO2": ("Ti", .59934), "Al2O3": ("Al", .52925), "FeO": ("Fe", .77731),
              "FeOT": ("Fe", .77731), "Fe2O3": ("Fe", .69943), "Fe2O3T": ("Fe", .69943), "MnO": ("Mn", .77446),
              "MgO": ("Mg", .60304), "CaO": ("Ca", .71469), "Na2O": ("Na", .74185), "K2O": ("K", .83013),
              "P2O5": ("P", .43642), "Cr2O3": ("Cr", .68420), "NiO": ("Ni", .78584)}


class Reading:
    """What is found out of a table about the columns whose header has no unit."""

    def __init__(self, df: pd.DataFrame, mapping: dict, units: dict, above: str):
        self.df, self.mapping, self.above = df, mapping, above
        self.given = units                             # on the row under the headers
        self.units: dict[str, str] = {}
        self.out: set[str] = set()                     # not concentrations at all
        self.notes: list[str] = []
        said = {**{c: split_unit(c)[1] for c in df.columns}, **units}
        self.oxides = {c: name for c, name in mapping.items() if name in _OF_OXIDES and said.get(c) in (None, "wt%")}
        self.bare = [c for c in df.columns if not said.get(c) and (name := _element(c)) is not None
                     and (name not in OXIDES or name in IONS) and oxide_fraction(c, name) == 1]
        self.elements = {c: _element(c) for c in self.bare if recognize(str(c)) or re.search(r"\d", str(c))}
        in_words = {c: _element(c) for c in self.bare if c not in self.elements}          # "Chloride", "Sulfate"
        if len(in_words) > 1:
            self.elements |= in_words
        for look in (self._stage, self._other_names, self._beyond_percent, self._cations, self._column_of_units, self._title, self._limits, self._majors, self._percent, self._halogens):
            look()
        self.elements = {c: name for c, name in self.elements.items() if c not in self.out}

    def _take(self, unit: str, columns: list[str] | None = None) -> None:
        for c in self.bare if columns is None else columns:
            self.units[c] = unit
        self.bare = [c for c in self.bare if c not in self.units and c not in self.out]

    def _leave(self, columns) -> None:
        self.out |= set(columns)
        self.bare = [c for c in self.bare if c not in self.out]

    def _stage(self) -> None:
        """X, Y and Z of the stage: neither yttrium nor an altitude."""
        if {"X", "Y"} <= {str(c).strip().upper() for c in self.df.columns}:
            self._leave(c for c in self.df.columns if str(c).strip().upper() in ("Y", "Z"))

    def _other_names(self) -> None:
        self._leave(not_elements(self.df.columns))

    def _beyond_percent(self) -> None:
        """No oxide makes more than 100 %: "Manganese" at 1056 is the metal, and NiO at 127 the end of a table in ppm."""
        def most(c):
            return _values(self.df[c]).max()

        silent = [c for c in self.df.columns if self.mapping.get(c) and not split_unit(c)[1] and c not in self.given and c not in self.out]
        words = [c for c in silent if self.mapping[c] in OXIDES and recognize(f"{c} (ppm)") not in (None, self.mapping[c])]
        if any(most(c) > 100 for c in words):
            self._take("ppm", words)
        run = []
        for c in [*self.df.columns, None]:
            if c in silent and (normalize(c) in TRACE_OXIDES or self.mapping[c] in ("NiO", "Cr2O3")):
                run.append(c)
                continue
            if any(most(k) > 100 for k in run):
                self._take("ppm", run)
            run = []
        self.oxides = {c: name for c, name in self.oxides.items() if c not in self.units}

    def _cations(self) -> None:
        """
        "Si" beside "SiO2" is in ppm, in %, per formula unit, or its detection limit. In ppm it is about ten
        thousand times the oxide; a trace measured otherwise may be some way off.
        """
        ratio = {}
        for c in self.bare:
            oxide = next((o for o, name in self.oxides.items() if _OF_OXIDES[name][0] == _element(c)), None)
            if oxide is None:
                continue
            mass = _values(self.df[oxide]) * _OF_OXIDES[self.oxides[oxide]][1]
            found = (_values(self.df[c]) / mass.where(mass > 0.02)).median()
            if found == found:
                ratio[c] = found
        low = [c for c, r in ratio.items() if r < 100]
        if len(low) < 2:
            return
        if 0.9 < np.median([ratio[c] for c in low]) < 1.1 and np.ptp([ratio[c] for c in low]) < 0.5:
            self._take("wt%", low)
            return
        # hundreds, whatever the oxide says: the detection limits of a microprobe, in ppm
        limits = sum(_values(self.df[c]).median() > 30 for c in low) > len(low) / 2
        # with the ones beside them, that have no oxide to be compared to
        order, left, beside = list(self.df.columns), set(low), True
        while beside:
            beside = [c for c in self.bare if c not in left
                      and any(0 <= order.index(c) + step < len(order) and order[order.index(c) + step] in left for step in ((-2, -1, 1, 2) if limits else (-1, 1)))
                      and (limits or not (ratio.get(c, 0) >= 100 or _values(self.df[c]).max() > 30))]
            left |= set(beside)
        self._leave(left)
        self.notes.append(f"Laissées de côté, ce sont des {'limites de détection' if limits else 'cations par formule'} et pas des teneurs : "
                          + ", ".join(str(c).strip() for c in order if c in left))

    def _column_of_units(self) -> None:
        """A portable XRF repeats the unit on each line. Others give one after each value: "As, Unit, Pb, Unit", "As, As_unit"."""
        order = list(self.df.columns)
        beside, silent = {}, {*self.bare, *(c for c in self.oxides if not split_unit(c)[1] and c not in self.given)}
        for i, c in enumerate(order[1:], 1):
            header = re.sub(r"\.\d+$", "", clean_text(c))
            if not (said := re.fullmatch(r"(.*?)[\s_.(-]*unit[eé]?s?\)?", header)) or not self.df[c].map(lambda v: isinstance(v, str) and parse_unit(v) is not None).any():
                continue
            of = next((k for k in silent if clean_text(k) == said[1]), None) if said[1] else order[i - 1] if order[i - 1] in silent else None
            if of is not None:
                beside[of] = c, bool(said[1])
        if len(beside) > 1 or any(named for _, named in beside.values()):
            for c, (column, _) in beside.items():
                self._in_the_unit_of(column, [c])
            return
        column = next((c for c in self.df.columns if _plain(c) in _UNIT_HEADERS), None)
        if column is None or not self.bare:
            return
        self._in_the_unit_of(column, self.bare)

    def _in_the_unit_of(self, column: str, columns: list[str]) -> None:
        given = self.df[column].map(lambda v: parse_unit(v) if isinstance(v, str) else None)
        found = given.dropna().unique()
        if len(found) == 1:
            self._take(found[0], columns)
        elif len(found) > 1 and all(u in TO_PPM for u in found):
            scale = given.map(TO_PPM).fillna(1.0)
            for c in columns:
                self.df[c] = [_scaled(v, k) for v, k in zip(self.df[c], scale)]
            self._take("ppm", columns)
            self.notes.append("L'unité change d'une ligne à l'autre (" + ", ".join(found) + ") : tout est converti en ppm")

    def _title(self) -> None:
        """'Weight percent' above the table of a microprobe, 'All values in ppb'."""
        if re.search(r"^\W*(?:weight|mass|wt\.?)\s*(?:percent|%)", self.above, re.I | re.M):
            self._take("wt%")
            return
        found = {parse_unit(m[0]) for m in re.finditer(r"(?<![\w/])(?:ppm|ppb|ppt|[µu]g/g|mg/kg|ng/g)(?![\w/])", clean_text(self.above))}
        if len(found) == 1 and not re.search(r"wt|%|percent", self.above, re.I):
            self._take(found.pop())

    def _limits(self) -> None:
        """Masses ("Fe_m57") with detection limits beside them are concentrations, not counts."""
        if sum(bool(_LIMIT_RE.search(clean_text(c))) for c in self.df.columns) >= 2:
            self._take("ppm", [c for c in self.bare if self.mapping.get(c) is None and re.search(r"\d", str(c))])

    def _majors(self) -> None:
        """
        The major elements in %, the traces in ppm, and nobody says it. A soil or a rock with some
        tens of ppm of zirconium holds more than 45 ppm of aluminium, of iron and of the others.
        """
        middle = {c: (_element(c), _values(self.df[c]).median()) for c in self.bare}
        found = {name: value for name, value in middle.values() if value == value}
        major = {name: found[name] for name in ("Al", "Fe", "Ca", "K", "Mg", "Na", "Si") if name in found}
        if len(major) < 5 or max(major.values()) > 45 or not 5 < sum(major.values()) < 60 or \
                not (found.get("Al", 0) > 0.5 and found.get("Fe", 0) > 0.2 and 20 < found.get("Zr", 0) < 5000):
            return
        columns = [c for c, (name, value) in middle.items() if name in major or name in ("Ti", "P", "S") and value < 5]
        self._take("wt%", columns)
        self.notes.append(f"Colonnes sans unité, lues en % d'après leurs valeurs : {', '.join(map(str, columns))}. Les autres sont en ppm")

    def _percent(self) -> None:
        """
        Some portable XRF (Bruker) write everything in % and say it nowhere. With ppm, a
        rock would have less than 100 ppm of iron and of calcium together with its silica.
        """
        fullest = {}                                 # "Zr" rather than "Zr_avg", given once per sample
        for c in self.bare:
            name, values = _element(c), _values(self.df[c])
            if name not in fullest or values.notna().sum() > fullest[name][1].notna().sum():
                fullest[name] = str(c), values
        major = {name: values for name, (_, values) in fullest.items() if name in _IN_ROCKS}
        major = {name: v for name, v in major.items() if v.notna().any()}
        if len(major) < 2 or any(name in ("Na", "HCO3", "NO3", "SO4") for name in map(_element, self.bare)) \
                or any(v.max() > 100 for v in major.values()):
            return
        given = [_values(self.df[c]) for c in self.oxides]
        total = pd.DataFrame({i: v for i, v in enumerate([*major.values(), *given])}).sum(axis=1)
        errors = sum(bool(_ERROR_RE.search(clean_text(c))) for c in self.df.columns)
        if not (given or "Si" in major) or not 1 < total.median() <= 105:
            return
        names = ", ".join(header for header, _ in fullest.values())
        if errors >= 3:
            self._take("wt%")
            self.notes.append(f"Colonnes sans unité, lues en % d'après leurs valeurs : {names}")
        elif len(given) >= 2 or len(major) >= 5:
            self.notes.append(f"Colonnes sans unité, lues en ppm : {names}. Leurs valeurs ressemblent pourtant à des % : "
                              "vérifie leur unité dans la lecture des colonnes")

    def _halogens(self) -> None:
        """F, Cl and S among the oxides of a microprobe, before the total, are in % as they are."""
        places = [i for i, c in enumerate(self.df.columns) if c in self.oxides or self.mapping.get(c) == "Total"]
        if len(self.oxides) < 2:
            return
        among = [c for i, c in enumerate(self.df.columns) if c in self.bare and _element(c) in ("F", "Cl", "S")
                 and places[0] < i < places[-1]]
        if among and not any(_values(self.df[c]).max() > 10 for c in among):
            self._take("wt%", among)


def _scaled(cell, k: float):
    if k == 1 or pd.isna(cell):
        return cell
    number = _to_number(cell)
    if number is None:
        return cell
    sign = str(cell).strip()[0]
    return f"{sign}{number * k:.12g}" if sign in "<>" else float(f"{number * k:.12g}")


# ── Rows and names ──────────────────────────────────────────────────────────────

_CHECK_RE = re.compile(
    r"(?:procedural|process|method|total|cal|calibration|instrument|reagent|acid|field)?(?:blank|blk|blanc)s?(?:chimie|chimique)?\d*"
    r"|calibration\d+|(?:rinse|rincage|wash|lavage)\d*|[ci]c[vb]\d*|(?:cal|calib|calibration)?(?:std|standard|etalon)s?\d+|(?:std|standard)check\d*|check(?:std|standard)\d*")
# "page 1 blank", "Lab_Blank_2". Not "blanc", which places are called
_BLANK_RE = re.compile(r".*[\s_-]blank[\s_-]*\d*", re.I)
# "AB-220630-02 ICV 1", "CCV-L 1", "CCB_r02": the checks of a method, after the name of their batch
_CODE_RE = re.compile(r"(?:.*[\s_])?(?:[IC]C[VB]|ICSA?B?|CRI|CRQL|LL(?:OQ|QC|QLS)|IS(?:CA|CAB))(?:[-_\s]?[ABHLM])?(?:[-_\s]?r?\d+[a-z]?)*")
# these also begin the names of samples: read so beside two of the former only
_SHORT_CODE_RE = re.compile(r"(?:.*[\s_])?(?:MB|LB|LRB|LFB|LCS|MRL|QCS?\d?|IBC|CBC)(?:[_\s]r?\d+[a-z]?)*")
# "5% HNO3 Rinse", "Diluent Blk", "100 ppb Hg QC Std", "Cal Std 1", "Standard 5 ppm"
_SAID_RE = re.compile(r"(?<![a-z])(?:rinse|rin[cç]age|qc[\s_](?:std|standard|blk|blank|check)|(?:cal(?:ibration)?|check|dilu[ea]nt)[\s_]*(?:std|standard|blk|blank)"
                      r"|(?:std|standard)[\s_-]*\d+(?:[.,]\d+)?[\s_]*(?:pp[mbt]|[mun]g/l))(?![a-z])", re.I)
_TYPES = {"calstd", "calblk", "calibration", "blank", "blk", "rinse", "std", "standard", "ccv", "ccb", "icv", "icb", "qc", "bkgnd", "blkvrfy", "driftchk", "rse", "earunin", "runin", "conditioning"}


def not_analyses(df: pd.DataFrame, names: list[str]) -> pd.Series:
    """True for the blanks, the rinses, the calibration and its checks, by their name or their type."""
    out = pd.Series(False, index=df.index)
    for c in names:
        out |= df[c].map(lambda v: isinstance(v, str) and bool(_CHECK_RE.fullmatch(_plain(v)) or _BLANK_RE.fullmatch(v.strip()) or _SAID_RE.search(v))).astype(bool)
        coded = df[c].map(lambda v: isinstance(v, str) and bool(_CODE_RE.fullmatch(v.strip()))).astype(bool)
        if coded.sum() > 1:
            coded |= df[c].map(lambda v: isinstance(v, str) and bool(_SHORT_CODE_RE.fullmatch(v.strip()))).astype(bool)
        out |= coded
        if out.sum() > 1:
            out |= df[c].map(lambda v: isinstance(v, str) and bool(re.fullmatch(r"QC[\s_-]?\w{1,4}", v.strip()))).astype(bool)
    for c in df.columns:
        if _plain(c) in ("type", "sampletype"):
            out |= df[c].map(lambda v: isinstance(v, str) and _plain(v) in _TYPES).astype(bool)
    return out if not out.all() else pd.Series(False, index=df.index)


def rejected(df: pd.DataFrame) -> pd.Series:
    """True for what the user struck out in MassHunter."""
    column = next((c for c in df.columns if _plain(c) == "rjct"), None)
    if column is None:
        return pd.Series(False, index=df.index)
    out = df[column].map(lambda v: str(v).strip().lower() in ("true", "vrai", "1")).astype(bool)
    return out if not out.all() else pd.Series(False, index=df.index)


# where the software writes what the user typed, the best first
_NAMES = ("samplename", "solutionlabel", "sampleid", "comment", "comments", "commentaire", "commentaires", "label", "object", "objet",
          "spot", "spotname", "refusuario", "userref", "analysis", "analyse", "analysisname", "point", "filename", "sourcefile", "datasetpoint", "location")
# a number, better than nothing
_NUMBERS = ("readingno", "readingnumber", "reading", "fileno")


def column_of_names(df: pd.DataFrame) -> str | None:
    """The column that names the analyses when none is called "Sample"."""
    found = {}
    for c in df.columns:
        plain, texts = _plain(c), df[c].dropna()
        if plain in _NAMES and len(texts) >= 0.8 * len(df) and len(texts) > 1 \
                and _values(texts).isna().mean() > 0.5 and 5 * texts.nunique() >= len(texts):
            found.setdefault(plain, c)
        elif plain in _NUMBERS and len(texts) == len(df) == texts.nunique():
            found.setdefault(plain, c)
    return next((found[name] for name in (*_NAMES, *_NUMBERS) if name in found), None)
