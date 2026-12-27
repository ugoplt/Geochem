"""
Tectonic setting of granites: the four diagrams of Pearce, Harris & Tindle (1984),
J. Petrology 25, 956-983, doi:10.1093/petrology/25.4.956.
"""
from __future__ import annotations
import matplotlib.pyplot as plt
import pandas as pd

from ..style import log_scale, mark_reference
from .trace import _req, _widen

SOLID, DASHED = "-", "--"
MIN_SIO2 = 55       # a rock below has hardly the 5 % of quartz that these diagrams ask for

# Ends of the limits, as the captions of figures 3 and 4 give them. Checked against two
# transcriptions: BIRDS (Torres Sánchez, 2026) and GeoplotR (Yu & Vermeesch). Two misprints
# are corrected: "55,20" for (0.55, 20) and "6,2000" for (6, 200), where three limits meet.
# Dashed: upper limit of the granites from anomalous ridge segments.
BOUNDARIES = {
    "rb_ynb": [
        ([(2, 80), (55, 300)], SOLID), ([(55, 300), (400, 2000)], SOLID), ([(55, 300), (51.5, 8)], SOLID),
        ([(51.5, 8), (50, 1)], SOLID), ([(51.5, 8), (2000, 400)], SOLID),
    ],
    "nb_y": [
        ([(1, 2000), (50, 10)], SOLID), ([(40, 1), (50, 10)], SOLID), ([(50, 10), (1000, 100)], SOLID),
        ([(25, 25), (1000, 400)], DASHED),
    ],
    "rb_ybta": [
        ([(0.5, 140), (6, 200)], SOLID), ([(6, 200), (50, 2000)], SOLID), ([(6, 200), (6, 8)], SOLID),
        ([(6, 8), (6, 1)], SOLID), ([(6, 8), (200, 400)], SOLID),
    ],
    "ta_yb": [
        ([(0.55, 20), (3, 2)], SOLID), ([(0.1, 0.35), (3, 2)], SOLID), ([(3, 2), (5, 1)], SOLID),
        ([(5, 0.05), (5, 1)], SOLID), ([(5, 1), (100, 7)], SOLID), ([(3, 2), (100, 20)], DASHED),
    ],
}

ARC, COLLISION, PLATE, RIDGE = ("Volcanic arc\n(VAG)", "Syn-collision\n(syn-COLG)", "Within plate\n(WPG)", "Ocean ridge\n(ORG)")
FIELDS = {
    "rb_ynb": [(COLLISION, 9, 800), (ARC, 7, 8), (PLATE, 420, 520), (RIDGE, 420, 6)],
    "nb_y": [("Volcanic arc and syn-collision\n(VAG + syn-COLG)", 5, 1.7), (PLATE, 70, 500), (RIDGE, 260, 4)],
    "rb_ybta": [(COLLISION, 1.7, 800), (ARC, 1.6, 8), (PLATE, 60, 600), (RIDGE, 45, 5)],
    "ta_yb": [(COLLISION, 0.32, 5), (ARC, 0.6, 0.15), (PLATE, 7, 11), (RIDGE, 26, 0.2)],
}


def _granite(df, group_col, figsize, name, x_of, y_of, frame):
    _req(df, *x_of, y_of)
    if "SiO2" in df.columns and df["SiO2"].max() < MIN_SIO2:
        raise ValueError(f"These diagrams are for granites, and every rock here has less than {MIN_SIO2} % SiO2")

    # a zero is a value below the detection limit: it has no place on a logarithmic axis
    values = df[[*x_of, y_of]].where(df[[*x_of, y_of]] > 0)
    x, y = values[list(x_of)].sum(axis=1, skipna=False), values[y_of]
    if not (x.notna() & y.notna()).any():
        raise ValueError(f"No analysis has {', '.join(x_of)} and {y_of} above zero")

    fig, ax = plt.subplots(figsize=figsize)

    for line, style in BOUNDARIES[name]:
        ax.plot(*zip(*line), style, color="0.35", lw=0.8)
    for field, lx, ly in FIELDS[name]:
        ax.text(lx, ly, field, ha="center", va="center", fontsize=8, color="0.4", style="italic")

    mark_reference(ax)
    if group_col and group_col in df.columns:
        for cat, grp in df.groupby(group_col):
            ax.scatter(x[grp.index], y[grp.index], label=cat, s=35, zorder=5)
        ax.legend(frameon=False)
    else:
        ax.scatter(x, y, s=35, zorder=5, color="#0072B2")

    log_scale(ax)
    ax.set_xlim(*_widen(frame[0], x))
    ax.set_ylim(*_widen(frame[1], y))
    ax.set_xlabel(" + ".join(x_of) + " (ppm)")
    ax.set_ylabel(f"{y_of} (ppm)")
    ax.set_title("Tectonic setting of granites (Pearce et al. 1984)")
    fig.tight_layout()
    return fig


def granite_rb_ynb(df: pd.DataFrame, group_col: str = None, figsize=(7, 6)) -> plt.Figure:
    """Rb vs Y + Nb: volcanic arc, syn-collision, within-plate and ocean-ridge granites."""
    return _granite(df, group_col, figsize, "rb_ynb", ("Y", "Nb"), "Rb", ((2, 2000), (1, 2000)))


def granite_nb_y(df: pd.DataFrame, group_col: str = None, figsize=(7, 6)) -> plt.Figure:
    """Nb vs Y: does not tell volcanic arc from syn-collision, but needs no mobile element."""
    return _granite(df, group_col, figsize, "nb_y", ("Y",), "Nb", ((1, 1000), (1, 2000)))


def granite_rb_ybta(df: pd.DataFrame, group_col: str = None, figsize=(7, 6)) -> plt.Figure:
    """Rb vs Yb + Ta: the same four settings as Rb vs Y + Nb."""
    return _granite(df, group_col, figsize, "rb_ybta", ("Yb", "Ta"), "Rb", ((0.5, 200), (1, 2000)))


def granite_ta_yb(df: pd.DataFrame, group_col: str = None, figsize=(7, 6)) -> plt.Figure:
    """Ta vs Yb: the four settings without a mobile element."""
    return _granite(df, group_col, figsize, "ta_yb", ("Yb",), "Ta", ((0.1, 100), (0.05, 20)))
