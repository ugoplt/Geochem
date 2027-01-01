"""
Isotope dilution on the page: how much spike to weigh, and the contents of what was measured. It works with no table open;
the masses and the ratios of the open one fill the form when they are there.
"""
import re

import numpy as np

from geochem import doublespike, spike
from geochem.meteorites import with_error
from geochem.recognizer import _coerce_numeric

_GRAMS = {"kg": 1e3, "g": 1.0, "mg": 1e-3, "µg": 1e-6, "μg": 1e-6, "ug": 1e-6}
_MASS = re.compile(r"mass|weight|\bwt\b|masse|poids|pes[ée]e", re.I)
_UNIT = re.compile(r"[(\[/_\s](kg|mg|µg|μg|ug|g)[)\]]?\s*$", re.I)
_SPIKE = re.compile(r"spike|tracer|traceur", re.I)
_RATIO = re.compile(r"(\d{1,3})\s?([A-Z][a-z]?)\s?/\s?(\d{1,3})\s?([A-Z][a-z]?)")
_NAME = re.compile(r"sample|[ée]chantillon|name|nom\b|label|id\b", re.I)
WHY = {"missing": "Il manque une masse ou le rapport", "outside": "Ce rapport n’est pas celui d’un mélange de cet échantillon et de ce spike", "blank": "Sous le blanc",
       "under": "Trop peu de spike : l’erreur grandit", "over": "Trop de spike : l’erreur grandit"}


def _grams(df, column):
    return _coerce_numeric(df[column], file_comma="decimal").astype(float) * _GRAMS[_UNIT.search(str(column))[1].lower()] if _UNIT.search(str(column)) else None


def spike_table(df) -> dict | None:
    """{"pair": [element, tracer, reference], "rows": [[name, g, g of spike, ratio, 2σ in %]], "columns": those read}, when df has them all."""
    masses = [c for c in df.columns if _MASS.search(str(c)) and _UNIT.search(str(c))]
    added = next((c for c in masses if _SPIKE.search(str(c))), None)
    sample = next((c for c in masses if not _SPIKE.search(str(c))), None)
    if added is None or sample is None:
        return None
    for column in df.columns:
        found = _RATIO.search(str(column))
        if not found or found[2] != found[4] or found[2] not in spike.ELEMENTS:
            continue
        element, above, below = found[2], int(found[1]), int(found[3])
        known = spike.ELEMENTS[element]
        if above not in known or below not in known:
            continue
        # the spiked isotope is the rare one; it may be under the line
        turned = known[above][1] > known[below][1]
        tracer, reference = (below, above) if turned else (above, below)
        ratio, error = with_error(df, column)
        percent = 200 * error / ratio.abs()
        named = next((c for c in df.columns if c not in masses and c != column and _NAME.search(str(c))), None)
        names = df[named].astype(str) if named is not None else [str(i + 1) for i in range(len(df))]
        rows = [[name, *(None if not np.isfinite(v) else float(f"{v:.6g}") for v in (a, b, 1 / r if turned and r else r, e))]
                for name, a, b, r, e in zip(names, _grams(df, sample), _grams(df, added), ratio, percent)]
        rows = [row for row in rows if any(v is not None for v in row[1:])]
        if rows:
            return {"pair": [element, tracer, reference], "rows": rows[:500], "columns": [str(sample), str(added), str(column)]}
    return None


def spiking(df=None) -> dict:
    """What the form offers."""
    found = {"elements": {e: {"isotopes": [[mass, round(100 * share, 4)] for mass, (_, share) in sorted(own.items())], "usual": list(spike.USUAL[e])} for e, own in spike.ELEMENTS.items()},
             "poor": spike.POOR}
    held = spike_table(df) if df is not None else None
    return found | {"double": df is not None and double_table(df) is not None} | ({"columns": held} if held else {})


def _composition(how: dict) -> None:
    if how["tracer"] == how["reference"]:
        raise ValueError("Il faut deux isotopes différents")
    a, b = how.get("tracer_share"), how.get("reference_share")
    if a is None or b is None or a <= 0 or b < 0:
        raise ValueError("Il manque la composition du spike")
    if a + b > 100.001:
        raise ValueError("Les deux isotopes du spike font plus de 100 %")


def spiked(how: dict) -> dict:
    """The dose for what is expected, and the contents of the rows. ValueError, in French, when the spike is not described."""
    tracer, reference = how["tracer"], how["reference"]
    if tracer == reference:
        raise ValueError("Il faut deux isotopes différents")
    if not (how.get("content") or 0) > 0:
        raise ValueError("Il manque la teneur du spike")
    _composition(how)
    if how.get("ratio") is not None and how["ratio"] < 0:
        raise ValueError("Le rapport de l’échantillon doit être positif")
    own = _own(how, how["content"])
    if spike.pure_ratio(own) <= spike.natural_ratio(own):
        raise ValueError(f"Le spike doit être plus riche en {tracer}{own.element} que l’échantillon")
    from studio import _spreadsheet as spreadsheet                                # which is written with this file
    plan = spike.plan(own, how["ppm"], how["sample"]) if (how.get("ppm") or 0) > 0 and (how.get("sample") or 0) > 0 else None
    factor = _factor(how, own)
    found = spike.contents(own, _scaled(how.get("rows") or [], factor), how.get("error") or 0, how.get("blank") or 0)
    values = [f["ppm"] for f in found if f["ppm"] is not None]
    unit, times = ("ppb", 1e3) if values and max(values) < 0.1 else ("ppm", 1)

    head = ["Nom", f"Teneur ({unit})", "± 2σ", "À savoir", "Rapport mesuré" if factor == 1 else "Rapport corrigé", "Erreur du rapport multipliée par"]
    rows = [[f["name"], _said(f["ppm"] and f["ppm"] * times), _said(f["error"] and f["error"] * times, 2), WHY.get(f["why"], ""), _said(f["ratio"], 6), _said(f["amplification"], 3)] for f in found]
    if plan:                                                                      # numbers of Python for json
        plan = {k: [[None if v is None or not np.isfinite(v) else float(v) for v in line] for line in own] if k == "table" else None if own is None or not np.isfinite(own) else float(own)
                for k, own in plan.items()}
    return {"plan": plan, "head": head, "rows": rows, "file": spreadsheet([head, *rows], {0: False}) if rows else None}


def _own(how: dict, content: float) -> spike.Spike:
    return spike.Spike(how["element"], how["tracer"], how["reference"], content, how["tracer_share"], how["reference_share"], how.get("unit") or "element", how.get("ratio"))


def _factor(how: dict, own: spike.Spike) -> float:
    """What corrects the mass bias of the measured ratios, 1 without a standard."""
    if how.get("standard_measured") is None:
        return 1.0
    if how["standard_measured"] <= 0 or (how.get("standard_true") is not None and how["standard_true"] <= 0):
        raise ValueError("Les rapports du standard doivent être positifs")
    if how.get("standard_true") is None and not own.isotopes[own.tracer][1]:
        raise ValueError("Ce traceur n’existe pas dans la nature : donne le vrai rapport du standard")
    return spike.bias(own, how["standard_measured"], how.get("standard_true"))


def _said(value, digits=4):
    return "" if value is None or not np.isfinite(value) else np.format_float_positional(float(f"{value:.{digits}g}"), trim="-").replace(".", ",")


def _scaled(rows, factor):
    return [[*row[:3], row[3] and row[3] * factor, *row[4:]] for row in rows]


def calibrated(how: dict) -> dict:
    """The content of the spike from mixtures with a known solution (how["known"], µg/g; how["known_rows"]): {"content", "error", "count", "head", "rows"}."""
    if not (how.get("known") or 0) > 0:
        raise ValueError("Il manque la teneur de la solution connue")
    _composition(how)
    own = _own(how, 1.0)._replace(ratio=None)
    if spike.pure_ratio(own) <= spike.natural_ratio(own):
        raise ValueError(f"Le spike doit être plus riche en {own.tracer}{own.element} que la solution connue")
    found = spike.calibrate(own, how["known"], _scaled(how.get("known_rows") or [], _factor(how, own)))
    rows = [[f["name"], _said(f["content"]), _said(f["error"] or None, 2), WHY.get(f["why"], ""), _said(f["amplification"], 3)] for f in found["rows"]]
    return {"content": found["content"] and float(f"{found['content']:.6g}"), "error": found["error"], "count": found["count"],
            "head": ["Mélange", "Teneur du spike", "± 2σ", "À savoir", "Erreur du rapport multipliée par"], "rows": rows}


# --- double spike ---
# the four isotopes offered first, the one under the line before the others, and the spiked ones
QUARTETS = {
    "Ca": ((44, 40, 42, 48), (42, 48)), "Ti": ((48, 46, 47, 49), (47, 49)), "Cr": ((52, 50, 53, 54), (50, 54)), "Fe": ((56, 54, 57, 58), (57, 58)), "Ni": ((58, 60, 61, 62), (61, 62)),
    "Zn": ((64, 66, 67, 68), (64, 67)), "Zr": ((90, 91, 94, 96), (91, 96)), "Mo": ((95, 97, 98, 100), (97, 100)), "Cd": ((112, 110, 111, 113), (111, 113)), "Ba": ((134, 130, 135, 137), (130, 135)),
    "Sm": ((147, 149, 152, 154), (149, 152)), "Gd": ((156, 155, 158, 160), (155, 158)), "Dy": ((161, 162, 163, 164), (161, 163)), "Er": ((166, 167, 168, 170), (167, 170)),
    "Yb": ((172, 171, 174, 176), (171, 176)), "W": ((184, 180, 183, 186), (180, 183)), "Pt": ((195, 194, 196, 198), (196, 198)),
}
DOUBLE_WHY = {"missing": "Il manque un rapport", "outside": "Ces rapports ne sont pas ceux d’un mélange de cet échantillon et de ce spike",
              "under": "Peu de spike : l’erreur grandit", "over": "Beaucoup de spike : l’erreur grandit"}
_POWERS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def double_table(df) -> dict | None:
    """{"element", "isotopes", "rows": [[name, three ratios, g, g of spike]], "columns"} when the table has three ratios of an element to the same isotope."""
    held = {}
    for column in df.columns:
        found = _RATIO.search(str(column))
        if found and found[2] == found[4] and found[2] in doublespike.DELTAS and {int(found[1]), int(found[3])} <= set(spike.ELEMENTS[found[2]]) and not re.search(r"err|\bsd\b|\bse\b|σ|±", str(column), re.I):
            held.setdefault((found[2], int(found[3])), {}).setdefault(int(found[1]), column)
    whole = {k: v for k, v in held.items() if len(v) >= 3}
    if not whole:
        return None
    (element, below), columns = next(iter(whole.items()))
    usual = QUARTETS[element][0]
    above = sorted(sorted(columns, key=lambda k: k not in usual)[:3])
    used = [columns[k] for k in above]
    masses = [c for c in df.columns if _MASS.search(str(c)) and _UNIT.search(str(c))]
    added = next((c for c in masses if _SPIKE.search(str(c))), None)
    sample = next((c for c in masses if not _SPIKE.search(str(c))), None)
    named = next((c for c in df.columns if c not in masses and c not in used and _NAME.search(str(c))), None)
    names = df[named].astype(str) if named is not None else [str(i + 1) for i in range(len(df))]
    values = [_coerce_numeric(df[c], file_comma="decimal").astype(float) for c in used] + [_grams(df, c) if c is not None else [np.nan] * len(df) for c in (sample, added)]
    rows = [[name, *(float(f"{v:.9g}") if np.isfinite(v) else None for v in line)] for name, *line in zip(names, *values)]
    rows = [row for row in rows if any(v is not None for v in row[1:4])]
    return {"element": element, "isotopes": [below, *above], "rows": rows[:500], "columns": [str(c) for c in (*used, sample, added) if c is not None]} if rows else None


def doubling(df=None) -> dict:
    """What the form of the double spike offers."""
    found = {"elements": {e: {"isotopes": [[mass, round(100 * share, 4)] for mass, (_, share) in sorted(spike.ELEMENTS[e].items())], "usual": list(q), "delta": list(doublespike.DELTAS[e])}
                          for e, (q, _) in QUARTETS.items()}}
    held = double_table(df) if df is not None else None
    return found | ({"columns": held} if held else {})


def pairs(element: str) -> list:
    """The best pairs, for who has no double spike yet: [[pair, the four isotopes, % of the first one, % of spike in the mixture, error]], written."""
    return [["-".join(map(str, f["pair"])), ", ".join(map(str, f["isotopes"])), _said(100 * f["share"], 3), _said(100 * f["proportion"], 3), _said(f["error"], 2)]
            for f in doublespike.best_pairs(element)]


def doubled(how: dict) -> dict:
    """The proportion to aim at, and δ of the rows against the standard. ValueError, in French, when the spike is not described."""
    isotopes, shares = how["isotopes"], how["shares"]
    if len(set(isotopes)) != 4:
        raise ValueError("Il faut quatre isotopes différents")
    if any(v is None or v < 0 for v in shares) or sum(shares) <= 0:
        raise ValueError("Il manque la composition du double spike")
    if sum(shares) > 100.5:
        raise ValueError("Les isotopes du spike font plus de 100 %")
    own = doublespike.DoubleSpike(how["element"], tuple(isotopes), tuple(shares))
    try:
        plan = doublespike.plan(own)
    except ValueError:
        raise ValueError("Ce spike ne se distingue pas assez de la nature : il doit être riche en deux isotopes") from None
    wanted = (how.get("standard") or "").strip().lower()
    found = []
    for name, *values in how.get("rows") or []:
        ratios, (sample, solution) = values[:3], (values[3:] + [None, None])[:2]
        held = None if any(v is None or v <= 0 for v in ratios) else doublespike.invert(own, ratios)
        why = "missing" if any(v is None or v <= 0 for v in ratios) else "outside" if held is None else "under" if held.proportion < plan["low"] else "over" if held.proportion > plan["high"] else None
        ppm = doublespike.content(own, held.proportion, sample, solution, how["content"]) if held and (how.get("content") or 0) > 0 and (sample or 0) > 0 and (solution or 0) > 0 else None
        found.append({"name": str(name), "held": held, "why": why, "ppm": ppm, "standard": bool(wanted) and wanted in str(name).lower()})
    standards = [f["held"].natural for f in found if f["standard"] and f["held"]]
    zero = float(np.mean(standards)) if standards else 0.0
    values = [doublespike.delta(a - zero, own.element) for a in standards]
    spread = 2 * float(np.std(values, ddof=1)) if len(values) > 2 else None
    above, below = doublespike.DELTAS[own.element]
    masses = [own_mass for own_mass, _ in (spike.ELEMENTS[own.element][k] for k in (above, below))]
    head = ["Nom", f"δ{str(above).translate(_POWERS)}{own.element} (‰)", "À savoir", "Part du spike (%)", "Biais de masse (% par u)", *(["Teneur (ppm)"] if any(f["ppm"] is not None for f in found) else [])]
    rows = []
    for f in found:
        held = f["held"]
        value = doublespike.delta(held.natural - zero, own.element) if held else None
        drift = 100 * np.expm1(held.bias * np.log(masses[0] / masses[1])) / (masses[0] - masses[1]) if held else None
        rows.append([f["name"], "" if value is None else f"{value:.3f}".replace("-0.000", "0.000").replace(".", ","), DOUBLE_WHY.get(f["why"], "Standard" if f["standard"] else ""),
                     _said(held and 100 * held.proportion, 3), _said(drift, 3), *([_said(f["ppm"])] if len(head) > 5 else [])])
    from studio import _spreadsheet as spreadsheet                                # which is written with this file
    return {"plan": plan, "delta": [above, below], "standards": {"count": len(standards), "spread": spread}, "head": head, "rows": rows, "file": spreadsheet([head, *rows], {0: False}) if rows else None}
