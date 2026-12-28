"""
Names and compositions of minerals, for analyses by electron microprobe.

The fields of the feldspars and of the spinels are those transcribed in pyrolite (MIT licence,
© CSIRO). Analyses of other minerals in the same table are left out.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .. import minerals as formulas
from ..style import mark_reference, shared_legend
from .free import by_group, triangle

_HEIGHT = np.sqrt(3) / 2

# (An, Ab, Or) of the corners: a simplified version of the figure of Deer, Howie & Zussman (2013)
FELDSPARS = {
    "K-feldspar": [(0, 0, 1), (.1, 0, .9), (.1, .567, .333), (0, .63, .37)],
    "Anorthoclase": [(0, .63, .37), (.1, .567, .333), (.2, .6, .2), (1 / 11, 9 / 11, 1 / 11), (0, .9, .1)],
    "Albite": [(0, .9, .1), (0, 1, 0), (.1, .9, 0), (1 / 11, 9 / 11, 1 / 11)],
    "Oligoclase": [(.1, .9, 0), (1 / 11, 9 / 11, 1 / 11), (.2, .6, .2), (9 / 35, .6, 1 / 7), (.3, .7, 0)],
    "Andesine": [(.3, .7, 0), (9 / 35, .6, 1 / 7), (.45, .45, .1), (.5, .5, 0)],
    "Labradorite": [(.5, .5, 0), (.45, .45, .1), (.63, .27, .1), (.7, .3, 0)],
    "Bytownite": [(.7, .3, 0), (.63, .27, .1), (.81, .09, .1), (.9, .1, 0)],
    "Anorthite": [(.9, .1, 0), (.81, .09, .1), (.9, 0, .1), (1, 0, 0)],
}

# (Cr, Al, Fe3+) of the corners, and where the name goes
SPINELS = {
    "Chromite": [(1, 0, 0), (.75, .25, 0), (.5, .25, .25), (.75, 0, .25)],
    "Ferrian\nchromite": [(.75, 0, .25), (.5, 0, .5), (.25, .25, .5), (.375, .375, .25), (.5, .25, .25)],
    "Cr-magnetite": [(.5, 0, .5), (.25, .25, .5), (.125, .125, .75), (.25, 0, .75)],
    "Magnetite": [(0, .25, .75), (.25, 0, .75), (0, 0, 1)],
    "Al-magnetite": [(0, .25, .75), (.125, .125, .75), (.25, .25, .5), (0, .5, .5)],
    "Ferrian\npicotite": [(0, .75, .25), (.25, .5, .25), (.375, .375, .25), (.25, .25, .5), (0, .5, .5)],
    "Hercynite": [(0, 1, 0), (0, .75, .25), (.25, .5, .25), (.25, .75, 0)],
    "Picotite": [(.25, .75, 0), (.25, .5, .25), (.375, .375, .25), (.5, .5, 0)],
    "Al-chromite": [(.5, .5, 0), (.375, .375, .25), (.5, .25, .25), (.75, .25, 0)],
}

# Morimoto et al. (1988): limits at Wo 5, 20, 45 and 50, and halfway between Mg and Fe
_WO = (5, 20, 45, 50)


def _outline(ax, corners, where):
    ax.add_patch(plt.Polygon(np.array([where(*(np.float64(v) for v in c)) for c in corners]), fill=False, edgecolor="0.45", lw=0.8, zorder=1))


def _name(ax, x, y, text, **how):
    ax.text(x, y, text, **{"ha": "center", "va": "center", "fontsize": 8, "color": "0.4", "style": "italic", "zorder": 1, **how})


def feldspar(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 7)) -> plt.Figure:
    """Names of the feldspars: anorthite, albite and orthoclase, in moles."""
    an, ab, orth = formulas.feldspar_shares(df)
    fig, ax, where = triangle("An", "Ab", "Or", figsize, grid=False)
    for name, corners in FELDSPARS.items():
        _outline(ax, corners, where)
        edge = {"K-feldspar": (.05, .32, .63), "Anorthoclase": (0, .765, .235)}.get(name)
        if name == "K-feldspar":
            _name(ax, *where(*edge), name)
        elif name == "Anorthoclase":
            x, y = where(*edge)
            _name(ax, x, y - .035, name)
        else:                                      # outside, along the plagioclases
            side = np.mean([c for c in corners if c[2] == 0], axis=0)
            x, y = where(*side)
            _name(ax, x - .015, y + .01, name, ha="right")
    mark_reference(ax)
    by_group(ax, df, *where(an, ab, orth), group_col)
    ax.set_title("Feldspars")
    ax.set_xlim(-.18, 1.12)
    fig.tight_layout()
    return fig


def pyroxene(df: pd.DataFrame, group_col: str = None, figsize=(9, 5.2)) -> plt.Figure:
    """Names of the Ca-Mg-Fe pyroxenes: the lower half of the triangle enstatite - ferrosilite - wollastonite."""
    wo, en, fs = formulas.pyroxene_shares(df)
    if wo.isna().all():
        raise ValueError("No Ca-Mg-Fe pyroxene")

    def where(wo, fs):
        """Fs to the right, Wo upwards."""
        return (fs + wo / 2) / 100, wo / 100 * _HEIGHT

    fig, ax = plt.subplots(figsize=figsize)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(plt.Polygon([where(0, 0), where(0, 100), where(50, 50), where(50, 0)], fill=False, edgecolor="black", lw=1))
    for limit in _WO[:3]:
        ax.plot(*zip(where(limit, 0), where(limit, 100 - limit)), color="0.45", lw=0.8, zorder=1)
        x, y = where(limit, 0)
        ax.text(x - .012, y, limit, ha="right", va="center", fontsize=8)
    for low, high in ((0, 5), (45, 50)):
        ax.plot(*zip(where(low, (100 - low) / 2), where(high, (100 - high) / 2)), color="0.45", lw=0.8, zorder=1)
    for name, spot in {"Enstatite": (0, 25), "Ferrosilite": (0, 75)}.items():
        x, y = where(*spot)
        _name(ax, x, y - .025, name, va="top")
    for name, spot in {"Pigeonite": (12.5, 43.75), "Augite": (32.5, 33.75)}.items():
        _name(ax, *where(*spot), name, fontsize=9)
    for name, spot in {"Diopside": (50, 12.5), "Hedenbergite": (50, 37.5)}.items():
        x, y = where(*spot)
        _name(ax, x, y + .02, name, va="bottom")
    for name, spot, side in (("En", (0, 0), "right"), ("Fs", (0, 100), "left"), ("Di", (50, 0), "right"), ("Hd", (50, 50), "left")):
        x, y = where(*spot)
        ax.text(x + (-.02 if side == "right" else .02), y, name, ha=side, va="top" if spot[0] == 0 else "bottom", fontsize=11)
    mark_reference(ax)
    by_group(ax, df, *where(wo, fs), group_col)
    ax.set_xlim(-.08, 1.08)
    ax.set_ylim(-.09, .52)
    ax.set_title("Pyroxenes (Morimoto et al. 1988)")
    fig.tight_layout()
    return fig


def spinel_trivalent(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 7)) -> plt.Figure:
    """Names of the spinels: Cr, Al and Fe3+. The ferric iron is calculated from the charge balance."""
    f = formulas.spinel_formula(df)
    fig, ax, where = triangle("Cr", "Al", "Fe$^{3+}$", figsize, grid=False)
    for name, corners in SPINELS.items():
        _outline(ax, corners, where)
        _name(ax, *where(*np.mean(corners, axis=0)), name)
    mark_reference(ax)
    by_group(ax, df, *where(f["Cr"], f["Al"], f["Fe3"]), group_col)
    ax.set_title("Spinels")
    fig.tight_layout()
    return fig


def spinel_cr_mg(df: pd.DataFrame, group_col: str = None, figsize=(7, 6)) -> plt.Figure:
    """Cr/(Cr + Al) against Mg/(Mg + Fe2+), Mg decreasing to the right as is usual."""
    x, y = formulas.spinel_places(df)
    if x.isna().all():
        raise ValueError("No analyses of spinel with Cr or Al")
    fig, ax = plt.subplots(figsize=figsize)
    by_group(ax, df, x, y, group_col)
    ax.set_xlim(1.02, -.02)
    ax.set_ylim(-.02, 1.02)
    ax.set_xlabel("Mg# [Mg/(Mg + Fe$^{2+}$)]")
    ax.set_ylabel("Cr# [Cr/(Cr + Al)]")
    ax.set_title("Spinels")
    fig.tight_layout()
    return fig


def olivine(df: pd.DataFrame, group_col: str = None, figsize=(7, 6)) -> plt.Figure:
    """NiO (wt%) against forsterite (mol%)."""
    x, y = formulas.olivine_places(df)
    if x.isna().all():
        raise ValueError("No analyses of olivine with nickel")
    fig, ax = plt.subplots(figsize=figsize)
    by_group(ax, df, x, y, group_col)
    ax.set_xlabel("Fo (mol%)")
    ax.set_ylabel("NiO (wt%)")
    ax.set_title("Olivine")
    fig.tight_layout()
    return fig


def garnet(df: pd.DataFrame, group_col: str = None, figsize=(7, 7)) -> plt.Figure:
    """Pyrope, almandine + spessartine, and the calcic garnets, in moles. Andradite counts with grossular."""
    mg, fe, ca = formulas.garnet_shares(df)
    fig, ax, where = triangle("Prp (Mg)", "Alm + Sps (Fe$^{2+}$ + Mn)", "Grs + Adr (Ca)", figsize)
    mark_reference(ax)
    by_group(ax, df, *where(mg, fe, ca), group_col)
    ax.set_title("Garnets")
    fig.tight_layout()
    return fig


# Leake et al. (1997): {(Si, Mg#) of the middle: name}, for less then more than 0.5 (Na + K) in A
AMPHIBOLES = (
    {(7.75, .95): "Tremolite", (7.75, .7): "Actinolite", (7.75, .25): "Ferro-\nactinolite", (7, .75): "Magnesiohornblende",
     (7, .25): "Ferrohornblende", (6, .75): "Tschermakite", (6, .25): "Ferrotschermakite"},
    {(7, .75): "Edenite", (7, .25): "Ferro-edenite", (6, .75): "Pargasite\nMagnesiohastingsite", (6, .25): "Ferropargasite\nHastingsite"})


def amphibole(df: pd.DataFrame, group_col: str = None, figsize=(11, 5.4)) -> plt.Figure:
    """Names of the calcic amphiboles: Mg/(Mg + Fe2+) against Si, one panel for each filling of the A site."""
    f = formulas.calcic_amphiboles(df)
    si, mg = formulas.amphibole_places(df)
    if si.isna().all():
        raise ValueError("No calcic amphibole")
    fig, axes = plt.subplots(1, 2, figsize=figsize, sharey=True)
    full = f["NaKA"].round(6) >= 0.5
    for ax, here, names, sign in zip(axes, (~full, full), AMPHIBOLES, ("<", "≥")):
        low, high = min(5.5, np.floor(2 * si.min()) / 2), 8.1
        ax.plot([low, 8 if sign == "<" else 7.5], [.5, .5], color="0.45", lw=0.8, zorder=1)
        for x in (6.5, 7.5):
            ax.plot([x, x], [0, 1], color="0.45", lw=0.8, zorder=1)
        if sign == "<":
            ax.plot([7.5, 8], [.9, .9], color="0.45", lw=0.8, zorder=1)
        for spot, name in names.items():
            _name(ax, *spot, name)
        mark_reference(ax)
        by_group(ax, df, si.where(here), mg.where(here), group_col, legend=False)
        ax.set_xlim(high, low)
        ax.set_ylim(0, 1)
        ax.set_xlabel("Si (atoms for 23 O)")
        ax.set_title(f"(Na + K) in A {sign} 0.5")
    axes[0].set_ylabel("Mg/(Mg + Fe$^{2+}$)")
    fig.suptitle("Calcic amphiboles (Leake et al. 1997)")
    fig.tight_layout()
    if group_col and group_col in df.columns:
        shared_legend(fig)
    return fig


def white_mica(df: pd.DataFrame, group_col: str = None, figsize=(11, 5.4)) -> plt.Figure:
    """
    White micas: Al against Si, along the line from muscovite to celadonite, and the share of Na, that of paragonite.

    Si + (Mg, Fe2+) takes the place of 2 Al on that line; a mica under it has ferric iron instead of Al.
    """
    si, al, sodium = formulas.white_mica_places(df)
    fig, (left, right) = plt.subplots(1, 2, figsize=figsize)
    left.plot([3, 4], [3, 1], color="0.45", lw=0.8, zorder=1)
    _name(left, 3.02, 3.02, "Muscovite", ha="left", va="bottom", fontsize=10)
    _name(left, 3.98, .96, "Celadonite", ha="right", va="top", fontsize=10)
    mark_reference(left)
    by_group(left, df, si, al, group_col, legend=False)
    left.set_xlim(min(2.9, si.min() - .05), 4.05)
    left.set_ylim(.8, max(3.2, al.max() + .1))
    left.set_ylabel("Al (atoms for 11 O)")
    by_group(right, df, si, sodium, group_col, legend=False)
    right.set_xlim(left.get_xlim())
    right.set_ylim(-.005, max(.1, min(1.02, sodium.max() * 1.3)))
    right.set_ylabel("Na/(Na + K)")
    for ax in (left, right):
        ax.set_xlabel("Si (atoms for 11 O)")
    fig.suptitle("White micas")
    fig.tight_layout()
    if group_col and group_col in df.columns:
        shared_legend(fig)
    return fig


# (Cu, Fe, S) of the formulas, and where the name goes: beside the point, in points
SULFIDES = {"Pyrite": (0, 1, 2, "left"), "Pyrrhotite": (0, 7, 8, "left"), "Chalcopyrite": (1, 1, 2, "right"), "Cubanite": (1, 2, 3, "left"),
            "Bornite": (5, 1, 4, "right"), "Covellite": (1, 0, 1, "right"), "Digenite": (9, 0, 5, "right"), "Chalcocite": (2, 0, 1, "right")}


def sulfides(df: pd.DataFrame, group_col: str = None, figsize=(7.5, 7)) -> plt.Figure:
    """Sulfides of copper and iron, in atoms, with the formulas of the usual ones. Those of other metals are left out."""
    cu, fe, s = formulas.sulfide_shares(df)
    fig, ax, where = triangle("S", "Fe", "Cu", figsize)
    for name, (copper, iron, sulfur, side) in SULFIDES.items():
        whole = copper + iron + sulfur
        x, y = where(*(np.float64(v / whole) for v in (sulfur, iron, copper)))
        ax.scatter([x], [y], s=60, marker="o", facecolor="none", edgecolor="0.35", lw=0.9, zorder=2)
        apart = {"Digenite": .012, "Chalcocite": -.012}.get(name, 0)
        _name(ax, x + (.022 if side == "right" else -.022), y + apart, name, ha="left" if side == "right" else "right", color="0.25", zorder=6)
    mark_reference(ax)
    by_group(ax, df, *where(s, fe, cu), group_col)
    ax.set_xlim(-.14, 1.16)
    ax.set_title("Sulfides (atoms)")
    fig.tight_layout()
    return fig


def dark_mica(df: pd.DataFrame, group_col: str = None, figsize=(7, 6)) -> plt.Figure:
    """The micas between phlogopite, annite, siderophyllite and eastonite: tetrahedral Al against Fe/(Fe + Mg)."""
    x, y = formulas.dark_mica_places(df)
    fig, ax = plt.subplots(figsize=figsize)
    ax.add_patch(plt.Rectangle((0, 1), 1, 1, fill=False, edgecolor="0.45", lw=0.8, zorder=1))
    ax.plot([.5, .5], [1, 2], color="0.45", lw=0.8, ls="--", zorder=1)
    for (a, b), name in {(0, 1): "Phlogopite", (1, 1): "Annite", (0, 2): "Eastonite", (1, 2): "Siderophyllite"}.items():
        _name(ax, a, b + (.02 if b == 2 else -.02), name, ha="right" if a else "left", va="bottom" if b == 2 else "top", fontsize=10)
    mark_reference(ax)
    by_group(ax, df, x, y, group_col)
    ax.set_xlim(-.04, 1.04)
    ax.set_ylim(min(.85, y.min() - .05), max(2.12, y.max() + .05))
    ax.set_xlabel("Fe/(Fe + Mg)")
    ax.set_ylabel("Tetrahedral Al (atoms for 11 O)")
    ax.set_title("Dark micas")
    fig.tight_layout()
    return fig
