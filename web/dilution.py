"""
Isotope dilution on the page: how much spike to weigh, and the contents of what was measured. It works with no table open;
the masses and the ratios of the open one fill the form when they are there.
"""
import re

import numpy as np

from geochem import spike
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
    return found | ({"columns": held} if held else {})


def spiked(how: dict) -> dict:
    """The dose for what is expected, and the contents of the rows. ValueError, in French, when the spike is not described."""
    tracer, reference = how["tracer"], how["reference"]
    if tracer == reference:
        raise ValueError("Il faut deux isotopes différents")
    if not (how.get("content") or 0) > 0:
        raise ValueError("Il manque la teneur du spike")
    a, b = how.get("tracer_share"), how.get("reference_share")
    if a is None or b is None or a <= 0 or b < 0:
        raise ValueError("Il manque la composition du spike")
    if a + b > 100.001:
        raise ValueError("Les deux isotopes du spike font plus de 100 %")
    if how.get("ratio") is not None and how["ratio"] < 0:
        raise ValueError("Le rapport de l’échantillon doit être positif")
    own = spike.Spike(how["element"], tracer, reference, how["content"], a, b, how.get("unit") or "element", how.get("ratio"))
    if spike.pure_ratio(own) <= spike.natural_ratio(own):
        raise ValueError(f"Le spike doit être plus riche en {tracer}{own.element} que l’échantillon")
    from studio import _spreadsheet as spreadsheet                                # which is written with this file
    plan = spike.plan(own, how["ppm"], how["sample"]) if (how.get("ppm") or 0) > 0 and (how.get("sample") or 0) > 0 else None
    found = spike.contents(own, how.get("rows") or [], how.get("error") or 0, how.get("blank") or 0)
    values = [f["ppm"] for f in found if f["ppm"] is not None]
    unit, times = ("ppb", 1e3) if values and max(values) < 0.1 else ("ppm", 1)

    def said(value, digits=4):
        return "" if value is None else np.format_float_positional(float(f"{value:.{digits}g}"), trim="-").replace(".", ",")

    head = ["Nom", f"Teneur ({unit})", "± 2σ", "À savoir", "Rapport mesuré", "Erreur du rapport multipliée par"]
    rows = [[f["name"], said(f["ppm"] and f["ppm"] * times), said(f["error"] and f["error"] * times, 2), WHY.get(f["why"], ""), said(f["ratio"], 6), said(f["amplification"], 3)] for f in found]
    if plan:                                                                      # numbers of Python for json
        plan = {k: [[None if v is None or not np.isfinite(v) else float(v) for v in line] for line in own] if k == "table" else None if own is None or not np.isfinite(own) else float(own)
                for k, own in plan.items()}
    return {"plan": plan, "head": head, "rows": rows, "file": spreadsheet([head, *rows], {0: False}) if rows else None}
