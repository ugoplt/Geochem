"""
What crystallized between two magmas: parent = F daughter + minerals, for all the major elements at once, by least squares
(Bryan, Finger & Chayes 1969, Science 163, 926-927), no share below zero.

    found = balance(parent, daughter, {"olivine": 82, "clinopyroxene": 84, "plagioclase": None})
    found.melt, found.minerals, found.residual

The analyses are brought to 100 % without water, all the iron as FeO. A mineral is given by its share of an end-member: Fo, An, Mg#…
None for the plagioclase lets the balance find its anorthite. The minerals are pure solid solutions: a real one, with its
aluminum or its chromium, may be given instead, as its analysis.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np
import pandas as pd

from . import equilibrium
from .iron import total_feo
from .minerals import _oxides, cations

OXIDES = ("SiO2", "TiO2", "Al2O3", "FeOT", "MnO", "MgO", "CaO", "Na2O", "K2O", "P2O5")
_NEEDED = ("SiO2", "TiO2", "Al2O3", "MgO", "CaO", "Na2O", "K2O")
_MASS = {"SiO2": 60.084, "TiO2": 79.866, "Al2O3": 101.961, "FeOT": 71.844, "MnO": 70.937, "MgO": 40.304, "CaO": 56.077, "Na2O": 61.979, "K2O": 94.196, "P2O5": 141.943}
# {mineral: (name of its end-member, usual share, moles of oxides of the end-member, of the other one)}
MINERALS = {
    "olivine": ("Fo", 82, {"MgO": 2, "SiO2": 1}, {"FeOT": 2, "SiO2": 1}),
    "clinopyroxene": ("Mg#", 84, {"CaO": 1, "MgO": 1, "SiO2": 2}, {"CaO": 1, "FeOT": 1, "SiO2": 2}),
    "orthopyroxene": ("Mg#", 80, {"MgO": 1, "SiO2": 1}, {"FeOT": 1, "SiO2": 1}),
    "plagioclase": ("An", 60, {"CaO": 1, "Al2O3": 1, "SiO2": 2}, {"Na2O": .5, "Al2O3": .5, "SiO2": 3}),
    "hornblende": ("Mg#", 70, {"CaO": 2, "Na2O": .5, "MgO": 4, "Al2O3": 1.5, "SiO2": 6}, {"CaO": 2, "Na2O": .5, "FeOT": 4, "Al2O3": 1.5, "SiO2": 6}),
    "biotite": ("Mg#", 60, {"K2O": .5, "MgO": 3, "Al2O3": .5, "SiO2": 3}, {"K2O": .5, "FeOT": 3, "Al2O3": .5, "SiO2": 3}),
    "K-feldspar": ("Or", 85, {"K2O": .5, "Al2O3": .5, "SiO2": 3}, {"Na2O": .5, "Al2O3": .5, "SiO2": 3}),
    "magnetite": ("Usp", 40, {"FeOT": 2, "TiO2": 1}, {"FeOT": 3}),
    "ilmenite": (None, None, {"FeOT": 1, "TiO2": 1}, None),
    "apatite": (None, None, {"CaO": 10, "P2O5": 3}, None),
    "quartz": (None, None, {"SiO2": 1}, None),
}
_FREE = "plagioclase"                          # its two ends are two unknowns when its composition is not given
SETS = ("olivine", "clinopyroxene", "orthopyroxene", "plagioclase", "hornblende", "biotite", "K-feldspar", "magnetite", "ilmenite", "apatite")
_FELSIC = {"K-feldspar", "biotite"}                                           # searched only when the parent has more than 57 wt% SiO2
_KD = {"olivine": 0.30, "clinopyroxene": 0.28, "orthopyroxene": 0.29}          # Fe-Mg, mineral over melt: Roeder & Emslie (1970), Putirka (2008)


@dataclass
class Balance:
    melt: float                        # % of the parent left as the daughter
    minerals: dict                     # {mineral: % of the parent}
    compositions: dict                 # {mineral: share of its end-member}
    oxides: pd.DataFrame               # parent, calculated, difference, in wt%
    residual: float                    # sum of the squares of the differences
    freedom: int                       # oxides over unknowns: nothing is proved when it is 0
    kind: str                          # "crystallization", or "none" when nothing has crystallized

    @property
    def cumulate(self) -> dict:
        """The minerals as shares of what crystallized."""
        total = sum(self.minerals.values())
        return {name: 100 * share / total if total else 0.0 for name, share in self.minerals.items()}


def measured(df: pd.DataFrame) -> dict:
    """{mineral of MINERALS: (mean of its analyses in this table, how many)}, nothing in a table of rocks."""
    names = equilibrium.kinds(df)
    if names.isna().all():
        return {}
    oxides = _oxides(df)
    potash = names.eq("Feldspar") & (cations(df, 8)["K"] > 0.4)
    found = {"olivine": names == "Olivine", "clinopyroxene": equilibrium.clinopyroxenes(df), "orthopyroxene": equilibrium.orthopyroxenes(df),
             "plagioclase": equilibrium.plagioclases(df), "hornblende": names == "Amphibole", "biotite": names == "Biotite", "K-feldspar": potash,
             "magnetite": names.eq("Spinel") & (oxides["FeO"] > 60),
             "ilmenite": oxides["TiO2"].between(35, 60) & oxides["FeO"].between(30, 60) & (oxides["SiO2"] < 2)}
    analyses = df.select_dtypes("number")
    return {name: (analyses[mine].mean(), int(mine.sum())) for name, mine in found.items() if mine.any()}


def _of_moles(moles: dict) -> pd.Series:
    grams = pd.Series({oxide: n * _MASS[oxide] for oxide, n in moles.items()}, dtype=float).reindex(OXIDES).fillna(0)
    return 100 * grams / grams.sum()


def composition(mineral: str, share: float = None) -> pd.Series:
    """The oxides of a mineral, in wt%, for this % of its end-member (its usual one without)."""
    _, usual, first, second = MINERALS[mineral]
    if second is None:
        return _of_moles(first)
    share = (usual if share is None else share) / 100
    return _of_moles({oxide: share * first.get(oxide, 0) + (1 - share) * second.get(oxide, 0) for oxide in {*first, *second}})


def _rock(rock: pd.Series, who: str) -> pd.Series:
    """Its oxides brought to 100 %, all the iron as FeOT."""
    one = pd.DataFrame([rock])
    iron = total_feo(one)
    found = pd.to_numeric(one[[c for c in OXIDES if c in one]].iloc[0], errors="coerce")
    if iron is not None:
        found["FeOT"] = float(iron.iloc[0])
    gone = [c for c in (*_NEEDED, "FeOT") if not np.isfinite(found.get(c, np.nan))]
    if gone:
        raise ValueError(f"Missing in the {who}: {', '.join(gone)}")
    found = found.reindex(OXIDES).fillna(0)
    return 100 * found / found.sum()


def _crystal(given: pd.Series, name: str) -> np.ndarray:
    """Its oxides brought to 100 %, 0 for one that was not analyzed."""
    return _rock(given.reindex([*OXIDES, *(c for c in given.index if c not in OXIDES)]).fillna({c: 0 for c in OXIDES if c != "FeOT"}).dropna(), name).to_numpy()


def _solve(columns: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Least squares without a share below zero: when there is one, every smaller set of columns is tried, there are few."""
    n = columns.shape[1]
    first, *_ = np.linalg.lstsq(columns, target, rcond=None)
    if (first >= 0).all():
        return first
    best, least = np.zeros(n), np.inf
    for size in range(1, n + 1):
        for some in combinations(range(n), size):
            shares, *_ = np.linalg.lstsq(columns[:, some], target, rcond=None)
            if (shares < -1e-9).any():
                continue
            left = float(((columns[:, some] @ shares - target) ** 2).sum())
            if left < least - 1e-9:
                least, best = left, np.zeros(n)
                best[list(some)] = shares
    return best


def balance(parent: pd.Series, daughter: pd.Series, minerals: dict) -> Balance:
    """minerals : {name of MINERALS: share of its end-member, None for the usual one}; for another mineral, {its name: its analysis}."""
    start, end = _rock(parent, "parent"), _rock(daughter, "daughter")
    names, columns = ["melt"], [end.to_numpy()]
    for name, given in minerals.items():
        if isinstance(given, pd.Series):
            names.append(name), columns.append(_crystal(given, name))
        elif name == _FREE and given is None:
            names += [(name, 1), (name, 0)]
            columns += [composition(name, 100).to_numpy(), composition(name, 0).to_numpy()]
        else:
            names.append(name), columns.append(composition(name, given).to_numpy())
    columns = np.column_stack(columns)
    shares = dict(zip(names, _solve(columns, start.to_numpy())))
    calculated = columns @ np.array(list(shares.values()))
    compositions = {name: MINERALS[name][1] if given is None else given for name, given in minerals.items() if not isinstance(given, pd.Series) and MINERALS[name][0]}
    if (_FREE, 1) in shares:
        calcic, sodic = shares.pop((_FREE, 1)), shares.pop((_FREE, 0))
        shares[_FREE] = calcic + sodic
        moles = calcic / 278.21, sodic / 262.22                        # An and Ab, in g/mol
        compositions[_FREE] = 100 * moles[0] / sum(moles) if sum(moles) > 0 else None
    oxides = pd.DataFrame({"parent": start, "calculated": calculated, "difference": start - calculated}, index=list(OXIDES))
    found = {name: 100 * float(shares[name]) for name in minerals}
    return Balance(100 * float(shares["melt"]), found, compositions, oxides, float((oxides["difference"] ** 2).sum()), len(OXIDES) - columns.shape[1],
                   "crystallization" if sum(found.values()) > 0.5 else "none")


def default_minerals(parent: pd.Series) -> dict:
    """{mineral: usual share of its end-member}, the Fe-Mg ones in equilibrium with this magma."""
    usual = {name: share for name, (_, share, *_) in MINERALS.items()}
    one = pd.DataFrame([parent])
    iron = total_feo(one)
    if iron is not None and one.get("MgO", pd.Series([0])).iloc[0] > 0 and iron.iloc[0] > 0:
        ratio = (iron.iloc[0] / _MASS["FeOT"]) / (one["MgO"].iloc[0] / _MASS["MgO"])
        usual |= {name: round(100 / (1 + kd * ratio)) for name, kd in _KD.items()}
    return usual


def best_balances(parent: pd.Series, daughter: pd.Series, compositions: dict = None, among=SETS, most: int = 5, n: int = 5) -> list[Balance]:
    """
    The sets of minerals that explain the daughter best, each mineral with a share of its own. A set with one more mineral comes
    before only when it halves the residual: a mineral more always fits a little better. K-feldspar and biotite are left out of
    a basic magma: they would fit its potassium, and hardly ever crystallize from it.
    """
    given = {**default_minerals(parent), _FREE: None, **(compositions or {})}
    start, end = _rock(parent, "parent").to_numpy(), _rock(daughter, "daughter").to_numpy()
    if start[OXIDES.index("SiO2")] < 57:
        among = [name for name in among if name not in _FELSIC]
    solids = {name: _crystal(given[name], name)[:, None] if isinstance(given[name], pd.Series) else np.column_stack([composition(name, 100), composition(name, 0)]) if given[name] is None and name == _FREE
              else composition(name, given[name]).to_numpy()[:, None] for name in among}
    found = []
    for size in range(1, most + 1):
        for some in combinations(among, size):
            shares, *_ = np.linalg.lstsq(np.column_stack([end, *(solids[name] for name in some)]), start, rcond=None)
            if (shares < 0).any():                       # the smaller set without that one is tried too
                continue
            one = balance(parent, daughter, {name: given[name] for name in some})
            if min(one.minerals.values()) > 0.1 and one.freedom > 0:
                found.append(one)
    return sorted(found, key=lambda b: max(b.residual, 0.01) * 2 ** len(b.minerals))[:n]


def bulk_coefficients(parent: pd.Series, daughter: pd.Series, melt: float) -> pd.Series:
    """
    The bulk partition coefficient that each trace element asks for, D = 1 + ln(daughter / parent) / ln F: Rayleigh with the F
    of the balance. Below 0, the crystallization alone cannot enrich the magma that much.
    """
    from .aliases import ALIASES
    from .recognizer import _canonical_unit

    both = [c for c in parent.index if c in daughter.index and c in ALIASES and _canonical_unit(c) == "ppm"]
    share = melt / 100
    out = {}
    for name in both:
        a, b = pd.to_numeric(pd.Series([parent[name], daughter[name]]), errors="coerce")
        if a > 0 and b > 0 and 0 < share < 1:
            out[name] = 1 + np.log(b / a) / np.log(share)
    return pd.Series(out, dtype=float)
