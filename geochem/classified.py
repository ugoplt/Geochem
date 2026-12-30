"""
Every rock through every classification at once, with the limits of the figures: classified(df), one column per diagram.

agreement() says what the diagrams that answer the same question say together, certainty() how often each rock would keep its
name if it were analyzed again: its contents are drawn again, many times, within their errors.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib.path import Path

from .diagrams.fertility import _ADAKITE_LAYB_N, _ADAKITE_SRY, _CH, is_mineral
from .diagrams.granite import BOUNDARIES, MIN_SIO2
from .diagrams.major import AFM_BOUNDARY, ALKALINE_BOUNDARY, K2O_BANDS, MALI_BOUNDARIES, TAS_FIELDS, afm_to_xy, alumina_saturation, mali_boundary
from .diagrams.sediments import HERRON, PETTIJOHN, herron_places, pettijohn_places
from .diagrams.series import JENSEN, MAX_SIO2, fe_number_places, jensen_places, miyashiro_places
from .diagrams.trace import MORB_OIB_TH_NB, delta_nb
from .formula import FormulaError, read
from .iron import total_feo

DRAWS = 300
MAJOR, TRACE = 0.01, 0.05          # relative error (1σ) of what the table gives without any


def _in(polygons: dict, x, y) -> np.ndarray:
    """The polygon that holds each point, None outside them all."""
    places = np.column_stack([np.asarray(x, float), np.asarray(y, float)])
    known = np.isfinite(places).all(axis=1)
    names = np.full(len(places), None, object)
    for name, corners in polygons.items():
        # a hair to the left and below: a limit belongs to the field on its right
        names[known & Path([*corners, corners[0]]).contains_points(np.where(known[:, None], places, 0) + 1e-9)] = " ".join(name.replace("-\n", "-").split())
    return names


def _line(x, points, log=True) -> np.ndarray:
    """The height of a broken line at x, its first and last parts going on beyond its ends."""
    a, b = np.array(points, float).T
    x = np.asarray(x, float)
    if log:
        a, b = np.log10(a), np.log10(b)
        with np.errstate(invalid="ignore", divide="ignore"):
            x = np.log10(x)
    order = np.argsort(a, kind="stable")
    a, b = a[order], b[order]
    y = np.interp(x, a, b)
    y = np.where(x < a[0], b[0] + (x - a[0]) * (b[1] - b[0]) / (a[1] - a[0]), y)
    y = np.where(x > a[-1], b[-1] + (x - a[-1]) * (b[-1] - b[-2]) / (a[-1] - a[-2]), y)
    return 10 ** y if log else y


def _side(y, points) -> np.ndarray:
    """Where a line that goes up is, at the height y."""
    return _line(y, [(b, a) for a, b in points])


def _pick(known, *cases, other) -> np.ndarray:
    return np.where(known, np.select([c for c, _ in cases], [np.array(n, object) for _, n in cases], np.array(other, object)), None)


def _numbers(*values):
    return [np.asarray(v, float) for v in values]


# ── One function per figure: the field of each row of df, None where it has no place ────────────

def _tas(df):
    return _in(TAS_FIELDS, df["SiO2"], df["Na2O"] + df["K2O"])


def _alkaline(df):
    silica, alkalis = _numbers(df["SiO2"], df["Na2O"] + df["K2O"])
    limit = _line(silica, ALKALINE_BOUNDARY, log=False)
    return _pick(np.isfinite(limit + alkalis), (alkalis > limit, "Alkaline"), other="Sub-alkaline")


def _potassium(df):
    silica, k = _numbers(df["SiO2"], df["K2O"])
    limits = [(_line(silica, up, False) + _line(silica, down, False)) / 2 for up, down in K2O_BANDS.values()]
    return _pick(np.isfinite(silica + k) & (silica >= 45), (k < limits[0], "Low-K"), (k < limits[1], "Medium-K"), (k < limits[2], "High-K"), other="Shoshonitic")


def _winchester(df):
    x, y = _numbers(df["Nb"] / df["Y"], df["Zr"] / (df["TiO2"] * 1e4))
    roof = _line(x, [(0.3311, 0.7094), (0.9250, 0.1300)])
    right = np.where(y > 1.3401, _side(y, [(1.8575, 1.3401), (1.5747, 4.9055)]), _side(y, [(1.1850, 0.0963), (1.8575, 1.3401)]))
    foot = _line(x, [(0.6409, 0.0845), (0.9250, 0.1300), (1.1800, 0.0957), (5.3345, 0.0395), (8.9797, 0.0398)])
    dacite = np.where(x < 0.5685, _line(x, [(0.1948, 0.1186), (0.5685, 0.0869)]), _line(x, [(0.5685, 0.0869), (0.6409, 0.0845)]))
    andesite = _line(x, [(0.0229, 0.0597), (0.3190, 0.0250), (0.6409, 0.0269)])
    basaltic = _line(x, [(0.0735, 0.0122), (0.4440, 0.0138), (0.4822, 0.0139), (0.6409, 0.0187)])
    basalt = _line(x, [(0.0277, 0.0047), (0.2127, 0.0055), (0.4822, 0.0139), (0.6409, 0.0187)])
    phonolite = _line(x, [(1.9093, 1.1504), (2.0547, 0.5975), (2.9656, 0.3286), (4.2025, 0.2516), (5.9009, 0.1889), (8.9166, 0.1484)])
    alkali = _line(x, [(0.6409, 0.0191), (1.3850, 0.0247), (2.8587, 0.0152), (5.3345, 0.0395), (8.9797, 0.0398)])
    left = x < 0.6409
    acid = np.where(x < 0.9250, y > np.maximum(roof, 0), (y > foot) & (x < right))
    return _pick(np.isfinite(x + y) & (x > 0) & (y > 0),
                 (acid & (x > 0.3311) & (y > np.where(x < 0.925, roof, foot)), "Comendite / pantellerite"),
                 (acid & (x <= 0.3311) & (y > roof), "Comendite / pantellerite"),
                 (left & (y > dacite), "Rhyolite"), (~left & (x < 0.925) & (y > foot), "Rhyolite"),
                 (left & (y > andesite), "Rhyodacite / dacite"), (left & (y > basaltic), "Andesite"),
                 (left & (y > basalt), "Andesite / basalt"), (left, "Sub-alkaline basalt"),
                 ((y > foot) & (y > phonolite) & (x >= right), "Phonolite"), (y > foot, "Trachyte"),
                 (y > alkali, "Trachy-andesite"), (x < 2.8587, "Alkali basalt"), other="Basanite / nephelinite")


def _afm(df):
    a, f, m = _numbers(df["Na2O"] + df["K2O"], total_feo(df), df["MgO"])
    with np.errstate(invalid="ignore", divide="ignore"):
        x, y = afm_to_xy(a, f, m)
    line = list(zip(*afm_to_xy(*np.transpose(AFM_BOUNDARY).astype(float))))
    limit = _line(x, line, log=False)
    # beyond its end, half of MgO, are cumulates and komatiites
    return _pick(np.isfinite(x + y) & (x <= line[-1][0] + 0.05), (y > limit, "Tholeiitic"), other="Calc-alkaline")


def _miyashiro(df):
    silica, ratio = _numbers(*miyashiro_places(df))
    return _pick(np.isfinite(silica + ratio) & (silica >= 45), (ratio > 0.157 * silica - 6.719, "Tholeiitic"), other="Calc-alkaline")


def _jensen(df):
    x, y = triangle_places(*jensen_places(df))
    return _in({name: list(zip(*triangle_places(*np.transpose(corners).astype(float)))) for name, corners in JENSEN.items()}, x, y)


def triangle_places(top, left, right):
    total = top + left + right
    return (right + 0.5 * top) / total, top / total


def _frost(df):
    silica, number = _numbers(*fe_number_places(df))
    return _pick(np.isfinite(silica + number) & (silica >= 48), (number > 0.46 + 0.005 * silica, "Ferroan"), other="Magnesian")


def _mali(df):
    silica, index = _numbers(df["SiO2"], df["Na2O"] + df["K2O"] - df["CaO"])
    first, second, third = (mali_boundary(name, silica) for name in MALI_BOUNDARIES)
    return _pick(np.isfinite(silica + index) & (silica >= 51), (index > first, "Alkalic"), (index > second, "Alkali-calcic"), (index > third, "Calc-alkalic"), other="Calcic")


def _shand(df):
    cnk, nk = _numbers(*alumina_saturation(df))
    return _pick(np.isfinite(cnk + nk), (nk < 1, "Peralkaline"), (cnk > 1, "Peraluminous"), other="Metaluminous")


def _granites(df, x, y):
    """The rocks that may be granites, and their place."""
    x, y = _numbers(x, y)
    known = np.isfinite(x + y) & (x > 0) & (y > 0)
    return x, y, known & (np.asarray(df["SiO2"], float) >= MIN_SIO2) if "SiO2" in df else known


def _rubidium(df, x, name):
    x, y, known = _granites(df, x, df["Rb"])
    (one, _), (two, _), _, (foot, _), (flat, _) = BOUNDARIES[name]
    roof = np.where(x < two[0][0], _line(x, one), _line(x, two))
    edge = flat[0][0] if foot[0][0] == foot[1][0] else np.where(y < 8, _side(y, foot), _side(y, BOUNDARIES[name][2][0]))
    return _pick(known, (y > roof, "Syn-collision"), (x < edge, "Volcanic arc"), (y > _line(x, flat), "Within plate"), other="Ocean ridge")


def _niobium_yttrium(df):
    x, y, known = _granites(df, df["Y"], df["Nb"])
    plate = np.where(x < 50, _line(x, [(1, 2000), (50, 10)]), _line(x, [(50, 10), (1000, 100)]))
    return _pick(known, (y > plate, "Within plate"), (x > _side(y, [(40, 1), (50, 10)]), "Ocean ridge"), other="Volcanic arc and syn-collision")


def _tantalum_ytterbium(df):
    x, y, known = _granites(df, df["Yb"], df["Ta"])
    left = np.where(x < 3, _line(x, [(0.55, 20), (3, 2)]), np.where(x < 5, _line(x, [(3, 2), (5, 1)]), _line(x, [(5, 1), (100, 7)])))
    return _pick(known, (y > left, "Within plate"), (x > 5, "Ocean ridge"), ((x < 3) & (y > _line(x, [(0.1, 0.35), (3, 2)])), "Syn-collision"), other="Volcanic arc")


def _basalts(df, known):
    return known & (np.asarray(df["SiO2"], float) <= MAX_SIO2) if "SiO2" in df else known


def _titanium_vanadium(df):
    ratio = np.asarray(read("Ti", df).values / df["V"], float)
    return _pick(_basalts(df, np.isfinite(ratio) & (ratio > 0)), (ratio < 10, "Ti/V below 10"), (ratio < 20, "Arc"), (ratio < 50, "Mid-ocean ridge and back-arc"),
                 (ratio < 100, "Alkaline"), other="Ti/V above 100")


def _thorium(df):
    ratio = np.asarray(df["Th"] / df["Nb"], float)
    low, high = sorted(MORB_OIB_TH_NB)
    return _pick(np.isfinite(ratio) & (ratio > 0), (ratio > high, "Above the array"), (ratio < low, "Below the array"), other="MORB-OIB array")


def _iceland(df):
    with np.errstate(invalid="ignore", divide="ignore"):
        delta = np.asarray(delta_nb(df["Nb"], df["Zr"], df["Y"]), float)
    return _pick(_basalts(df, np.isfinite(delta)), (delta > 0, "Plume (ΔNb > 0)"), other="N-MORB (ΔNb < 0)")


def _adakite(df):
    strontium, lanthanum = _numbers(df["Sr"] / df["Y"], (df["La"] / _CH["La"]) / (df["Yb"] / _CH["Yb"]))
    both = (strontium >= _ADAKITE_SRY).astype(int) + (lanthanum >= _ADAKITE_LAYB_N)
    return _pick(np.isfinite(strontium + lanthanum), (both == 2, "Adakite-like"), (both == 1, "One ratio of the two"), other="Not adakite-like")


# {figure of the catalog: (the columns it needs, "iron" for any total iron, its function)}
IGNEOUS = {
    "TAS": (("SiO2", "Na2O", "K2O"), _tas),
    "Zr/TiO₂ vs Nb/Y": (("Zr", "TiO2", "Nb", "Y"), _winchester),
    "K₂O vs SiO₂": (("SiO2", "K2O"), _potassium),
    "AFM": (("Na2O", "K2O", "MgO", "iron"), _afm),
    "Tholéiitique ou calco-alcalin (Miyashiro)": (("SiO2", "MgO", "iron"), _miyashiro),
    "Volcanites, cations (Jensen)": (("Al2O3", "MgO", "TiO2", "iron"), _jensen),
    "Indice de Shand": (("Al2O3", "CaO", "Na2O", "K2O"), _shand),
    "MALI (Frost 2001)": (("SiO2", "Na2O", "K2O", "CaO"), _mali),
    "Ferreux ou magnésien (Frost)": (("SiO2", "MgO", "iron"), _frost),
    "Th/Yb vs Nb/Yb (Pearce)": (("Th", "Nb", "Yb"), _thorium),
    "Nb/Y vs Zr/Y": (("Nb", "Zr", "Y"), _iceland),
    "Contexte des basaltes (Ti, V)": (("V",), _titanium_vanadium),
    "Contexte des granites (Rb, Y + Nb)": (("Rb", "Y", "Nb"), lambda df: _rubidium(df, df["Y"] + df["Nb"], "rb_ynb")),
    "Contexte des granites (Nb, Y)": (("Nb", "Y"), _niobium_yttrium),
    "Contexte des granites (Rb, Yb + Ta)": (("Rb", "Yb", "Ta"), lambda df: _rubidium(df, df["Yb"] + df["Ta"], "rb_ybta")),
    "Contexte des granites (Ta, Yb)": (("Ta", "Yb"), _tantalum_ytterbium),
    "Sr/Y vs (La/Yb)N": (("Sr", "Y", "La", "Yb"), _adakite),
}
SEDIMENTARY = {
    "Grès et argilites (Herron)": (("SiO2", "Al2O3", "K2O", "iron"), lambda df: _in(HERRON, *herron_places(df))),
    "Grès (Pettijohn)": (("SiO2", "Al2O3", "Na2O", "K2O"), lambda df: _in(PETTIJOHN, *pettijohn_places(df))),
}

# What several figures answer
QUESTIONS = {
    "Tholeiitic or calc-alkaline": ("AFM", "Tholéiitique ou calco-alcalin (Miyashiro)", "Volcanites, cations (Jensen)"),
    "Alkaline or sub-alkaline": ("TAS", "Zr/TiO₂ vs Nb/Y"),
    "Setting of a granite": ("Contexte des granites (Rb, Y + Nb)", "Contexte des granites (Nb, Y)", "Contexte des granites (Rb, Yb + Ta)", "Contexte des granites (Ta, Yb)"),
}
_SUBALKALINE = {"Rhyolite", "Rhyodacite / dacite", "Andesite", "Andesite / basalt", "Sub-alkaline basalt"}


def _names(df, kind) -> dict[str, np.ndarray]:
    found = {}
    for name, (needed, answer) in (SEDIMENTARY if kind == "sedimentary" else IGNEOUS).items():
        if any(c not in df.columns if c != "iron" else total_feo(df) is None for c in needed):
            continue
        try:
            with np.errstate(invalid="ignore", divide="ignore"):
                found[name] = answer(df)
        except (ValueError, FormulaError):                     # not a figure for these rocks
            pass
    return found


def classified(df: pd.DataFrame, kind: str = "igneous") -> pd.DataFrame:
    """One row per row of df, one column per figure that places at least one of them. kind : "igneous" or "sedimentary"."""
    if is_mineral(df) or df.attrs.get("water"):
        return pd.DataFrame(index=df.index)
    found = pd.DataFrame({name: pd.Series(fields, df.index, object) for name, fields in _names(df, kind).items()}, index=df.index)
    return found.where(found.notna(), np.nan).dropna(axis=1, how="all")


def _answers(names: pd.DataFrame, question: str) -> pd.DataFrame:
    """What each figure says of a question, in the same words."""
    asked = names[[c for c in QUESTIONS[question] if c in names]].astype(object)
    if question == "Tholeiitic or calc-alkaline" and "Volcanites, cations (Jensen)" in asked:
        jensen = asked["Volcanites, cations (Jensen)"]
        asked["Volcanites, cations (Jensen)"] = jensen.map(lambda v: np.nan if pd.isna(v) else "Tholeiitic" if "(T)" in v else "Calc-alkaline" if "(CA)" in v else np.nan)
    if question == "Alkaline or sub-alkaline" and "Zr/TiO₂ vs Nb/Y" in asked:
        asked["Zr/TiO₂ vs Nb/Y"] = asked["Zr/TiO₂ vs Nb/Y"].map(lambda v: np.nan if pd.isna(v) else "Sub-alkaline" if v in _SUBALKALINE else "Alkaline")
    return asked


def agreement(names: pd.DataFrame, df: pd.DataFrame = None) -> pd.DataFrame:
    """The answer of most figures to each of the QUESTIONS, with their number: "Calc-alkaline (2 of 3)". df : for the alkalis, that the names do not tell."""
    out = {}
    for question in QUESTIONS:
        answers = _answers(names, question)
        if question == "Alkaline or sub-alkaline" and "TAS" in answers:
            answers["TAS"] = pd.Series(_alkaline(df), df.index, object).where(lambda v: v.notna(), np.nan) if df is not None else np.nan
        if answers.shape[1] < 2:
            continue

        def together(row):
            said = row.dropna()
            if len(said) < 2:
                return np.nan
            if question == "Setting of a granite":           # one of the figures does not tell two settings from each other
                count = {one: sum(one.lower() in v.lower() for v in said) for one in ("Volcanic arc", "Syn-collision", "Within plate", "Ocean ridge")}
            else:
                count = said.value_counts().to_dict()
            most = max(count.values())
            first = [name for name, n in count.items() if n == most]
            return f"{first[0]} ({most} of {len(said)})" if len(first) == 1 else f"{' or '.join(first)} ({most} of {len(said)} each)"

        out[question] = answers.apply(together, axis=1).astype(object)
    return pd.DataFrame(out, index=names.index).dropna(axis=1, how="all")


def certainty(df: pd.DataFrame, errors: pd.DataFrame = None, kind: str = "igneous", draws: int = DRAWS) -> pd.DataFrame:
    """
    How often (0 to 1) each rock stays in its field when its contents are drawn again within their errors: those of the table
    (`errors`, 1σ), else 1 % of an oxide and 5 % of a trace element. Without the error of the limits themselves, that nobody gave.
    """
    from .aliases import ALIASES
    from .recognizer import _canonical_unit

    names = classified(df, kind)
    if names.empty:
        return names.astype(float)
    base = df.reset_index(drop=True)
    rng = np.random.default_rng(0)
    contents = [c for c in base.columns if c in ALIASES and _canonical_unit(c) in ("wt%", "ppm") and pd.api.types.is_numeric_dtype(base[c])]
    kept = {}
    for name in contents:
        value = base[name].to_numpy(float)
        sigma = np.abs(value) * (MAJOR if _canonical_unit(name) == "wt%" else TRACE)
        if errors is not None and name in errors:
            given = errors[name].to_numpy(float)
            sigma = np.where(np.isfinite(given) & (given >= 0), given, sigma)
        kept[name] = np.clip(value + sigma * rng.standard_normal((draws, len(value))), 0, None).ravel()
    many = pd.DataFrame(kept)
    fields = _names(many, kind)
    out = {}
    for name in names:
        first = names[name].to_numpy(object)
        if name not in fields:
            out[name] = np.where(names[name].notna(), np.nan, np.nan)
            continue
        again = fields[name].reshape(draws, len(first))
        out[name] = np.where(names[name].notna(), (again == first).mean(axis=0), np.nan)
    return pd.DataFrame(out, index=df.index)
