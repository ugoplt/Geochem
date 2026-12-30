"""
The structural formula of every analysis of a microprobe table: formulas(df), one row per analysis.

Each is recognized (minerals.mineral_of), given the oxygens of its mineral and, where its cations allow it, its ferric iron:
Droop (1987) for pyroxenes, garnets and spinels, the middle of the two limits of Leake et al. (1997) for the amphiboles.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .minerals import _oxides, amphibole_formula, cations, described, ferric, mineral_of, mostly_minerals

CATIONS = ("Si", "Ti", "Al", "Cr", "Fe3+", "Fe2+", "Mn", "Mg", "Ni", "Ca", "Na", "K")
# {mineral: (oxygens, cations when it is perfect, whether it gives Fe3+, its usual total)}
KINDS = {
    "Feldspar": (8, 5, False, (98, 102)), "Pyroxene": (6, 4, True, (98, 102)), "Olivine": (4, 3, False, (98, 102)), "Garnet": (12, 8, True, (98, 102)),
    "Spinel": (4, 3, True, (98, 102)), "Amphibole": (23, None, None, (95, 99.5)), "Biotite": (11, None, False, (92, 98)), "Muscovite": (11, 7, False, (92, 98)),
    "Chlorite": (28, 20, False, (84, 91)),
}
_LOOSE = 0.015                    # of the cations, before they are said to be wrong
_FE2O3 = 1.11134                  # Fe2O3 over the FeO of the same iron


def formulas(df: pd.DataFrame) -> pd.DataFrame:
    """Mineral, total, oxygens, cations, their sum, Fe2O3 and FeO, end-members, and a remark on what does not look right. Empty for rocks and sulfides."""
    if not mostly_minerals(df):
        return pd.DataFrame(index=df.index)
    names, oxides = mineral_of(df), _oxides(df)
    if not names.isin(list(KINDS)).any():
        return pd.DataFrame(index=df.index)
    total = oxides.sum(axis=1).where(lambda v: v > 0)
    table = pd.DataFrame(np.nan, index=df.index, columns=list(CATIONS))
    oxygens = pd.Series(np.nan, index=df.index)
    for mineral, (count, ideal, iron, _) in KINDS.items():
        here = (names == mineral).to_numpy()
        if not here.any():
            continue
        if mineral == "Amphibole":
            found = amphibole_formula(df).rename(columns={"Fe2": "Fe2+", "Fe3": "Fe3+"})
        elif iron:
            found = ferric(cations(df, count), count, ideal).rename(columns={"Fe2": "Fe2+", "Fe3": "Fe3+"})
        else:
            found = cations(df, count).rename(columns={"Fe": "Fe2+"})
        table.loc[here] = found.reindex(columns=list(CATIONS)).to_numpy()[here]
        oxygens[here] = count
    known = oxygens.notna()
    out = pd.DataFrame({"Mineral": names.where(known), "Total (wt%)": total, "Oxygens": oxygens})
    out = out.join(table.dropna(axis=1, how="all"))
    out["Sum of cations"] = table.sum(axis=1).where(known)
    share = (table["Fe3+"] / (table["Fe3+"] + table["Fe2+"]).where(lambda v: v > 0)).fillna(0)
    if (share > 0).any():
        out["Fe2O3 (wt%)"] = (oxides["FeO"] * share * _FE2O3).where(known)
        out["FeO (wt%)"] = (oxides["FeO"] * (1 - share)).where(known)
        out["Total with Fe2O3 (wt%)"] = (total + oxides["FeO"] * share * (_FE2O3 - 1)).where(known)
    more = {name: values for name, values in described(df).items() if name != "Mineral (calculated)"}
    out = out.join(pd.DataFrame(more, index=df.index).dropna(axis=1, how="all"))
    out["Remark"] = [_remark(*row) for row in zip(out["Mineral"], out.get("Total with Fe2O3 (wt%)", total).fillna(total), _found(df, names))]
    return out


def _found(df, names) -> pd.Series:
    """The cations of each formula before its iron was split, over those of a perfect one."""
    out = pd.Series(np.nan, index=df.index)
    per_oxygen = cations(df, 1).sum(axis=1)
    for mineral, (count, ideal, *_) in KINDS.items():
        if ideal:
            here = names == mineral
            out[here] = per_oxygen[here] * count / ideal
    return out


def _remark(mineral, total, found) -> str:
    if not isinstance(mineral, str):
        return "no formula fits: a rock, a glass, a mixture or another mineral" if total > 0 else ""
    _, ideal, iron, (low, high) = KINDS[mineral]
    said = [] if low <= total <= high else [f"total {total:.1f} %"]
    # with ferric iron, more cations than a perfect formula are normal
    if ideal and (found < 1 - _LOOSE or found > 1 + _LOOSE and not iron):
        said.append(f"{found * ideal:.2f} cations for {ideal}")
    return ", ".join(said)
