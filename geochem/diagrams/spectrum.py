"""
Age spectra of detrital grains: histogram, density curve, one panel for each group.
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MaxNLocator

from ..concordia import PB6U8, PB7PB6, PB7U5
from ..recognizer import BEST_AGE
from ..spectrum import AGE, YOUNGEST, best_bandwidth, density, grain_ages, peaks, youngest_age
from .concordia import _LONG, _STEPS
from .isotopes import _with_error
from .stats import group_colors

_MOST_PANELS = 20
_BINS = 72                     # at most, so that 3.6 Ga are cut every 50 Ma
_ROWS = 4                      # of dots under the curve: neighbours do not hide one another
_ALONE = 3                     # grains, below which a top is not an age component
_GRAY = "#B9B8B2"
_YOUNG = {"yc2s": "youngest 3 grains or more that overlap at 2σ", "yc1s": "youngest 2 grains or more that overlap at 1σ",
          "ysg": "youngest single grain", "mla": "maximum likelihood"}
assert set(_YOUNG) == set(YOUNGEST)


def _short(name) -> str:
    name = str(name)
    return name if len(name) <= _LONG + 12 else name[:_LONG + 12].rstrip() + "…"


def _written(age) -> str:
    return f"{age:.0f}" if age >= 100 else f"{age:.3g}"


def _grid(ages, errors, low, high, width):
    """Ages where the curve is computed: tight enough for its narrowest peak."""
    even = np.linspace(low, high, 2500)
    if errors is None:
        near = ages[:, None] + width * np.array([-2, -1, -0.5, 0, 0.5, 1, 2])
    else:
        near = ages[:, None] + errors[:, None] * np.array([-2, -1, 0, 1, 2])
    grid = np.unique(np.concatenate([even, near.ravel()]))
    grid = grid[(grid >= low) & (grid <= high)]
    return grid[np.append(True, np.diff(np.floor((grid - low) / (high - low) * 12000)) > 0)]


def _name_peaks(ax, grid, curve, ages, width, span) -> list[tuple]:
    """[(age, height)] of the tops that got their name."""
    named = []
    for age in peaks(grid, curve):
        reach, height = max(2 * width, 0.025 * age), np.interp(age, grid, curve)
        if np.sum(np.abs(ages - age) <= reach) < _ALONE or any(
                abs(age - other) < 0.02 * span or abs(age - other) < 0.035 * span and abs(height - its) < 0.15 * curve.max()
                for other, its in named):
            continue
        named.append((age, height))
        ax.annotate(_written(age), (age, height), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=8, zorder=7)
    return named


def age_spectrum(df: pd.DataFrame, group_col: str = None, by_group: bool = True, curve: str | None = "kde",
                 bandwidth: float | None = None, bin_width: float | None = None, cutoff: float = 1000.0,
                 discordance: float | None = 10.0, name_peaks: bool = True, youngest: str | None = None, figsize=None) -> plt.Figure:
    """
    Number of grains of each age. Ages of the table, else from its U-Pb ratios.

    by_group : one panel for each group of group_col, in the order of the table, on the same ages
    curve : "kde", kernel density estimate, narrower where the grains are many; "pdp", probability
            density plot, each age spread by its error; None, the histogram alone. The area under
            the curve is that of the bars.
    bandwidth : of the kde, in Ma, the same for all panels. Default: Botev et al. (2010), median of the groups
    bin_width : of the histogram, in Ma
    cutoff : ²⁰⁶Pb/²³⁸U age (Ma) from which the ²⁰⁷Pb/²⁰⁶Pb age is taken
    discordance : in %, beyond which a grain is left out; None keeps all of them
    name_peaks : write the age of the main tops that hold three grains or more
    youngest : maximum depositional age of each panel, "yc2s", "yc1s", "ysg" or "mla" (see
            youngest_age()); None, or a table without errors, draws none
    """
    if curve not in ("kde", "pdp", None):
        raise ValueError('curve is "kde", "pdp" or None')
    if youngest not in (*YOUNGEST, None):
        raise ValueError(f"youngest is one of {', '.join(YOUNGEST)}, or None")
    if df.attrs.get("other_dates"):
        raise ValueError("U-Pb ages are required")
    df = df.reset_index(drop=True)
    grains = grain_ages(df, cutoff, discordance)
    kept = grains[grains["kept"]]
    if kept.empty:
        raise ValueError("No grain has an age" if grains["age"].isna().all()
                         else f"All grains are discordant by more than {discordance:g} %")
    if curve == "pdp" and kept["error"].isna().all():
        raise ValueError("A probability density plot needs the errors of the ages")

    if kept["error"].isna().all():
        youngest = None

    grouped = bool(group_col and group_col in df.columns)
    colors = group_colors(df, group_col) if grouped else {}
    if grouped and by_group:
        order = [g for g in pd.unique(df.loc[kept.index, group_col].dropna())]
        if not order:
            raise ValueError("No grain with an age belongs to a group")
        sizes = kept.groupby(df[group_col]).size()
        chosen = set(sizes.sort_values(ascending=False, kind="stable").index[:_MOST_PANELS])
        panels = [(g, df.index[df[group_col] == g]) for g in order if g in chosen]
        hidden = len(order) - len(panels)
    else:
        panels, hidden = [(None, df.index)], 0

    ages = kept["age"]
    low, high = float(ages.min()), float(ages.max())
    room = 0.04 * (high - low) or 0.05 * high
    low, high = 0.0 if low < 0.3 * high else max(low - room, 0.0), high + room
    step = bin_width or next((s for s in _STEPS if (high - low) / s <= _BINS), _STEPS[-1])
    edges = np.arange(np.floor(low / step), np.ceil(high / step) + 1) * step
    if curve == "kde" and bandwidth is None:
        bandwidth = float(np.median([best_bandwidth(ages[ages.index.intersection(rows)]) for _, rows in panels]))

    n, written = len(panels), []
    fig, axes = plt.subplots(n, 1, figsize=figsize or (8, 5 if n == 1 else 1.5 + (1.45 if n <= 8 else 1.1) * n), sharex=True, squeeze=False)
    for ax, (group, rows) in zip(axes[:, 0], panels):
        own = grains.loc[rows]
        here = own.loc[own["kept"], "age"].to_numpy(float)
        color = _GRAY if group is None else colors[group]
        tag = {} if group is None else {"gid": f"group:{group}"}
        counts, _, bars = ax.hist(here, bins=edges, color=color, alpha=1 if group is None else 0.35, zorder=2, **tag)
        for bar in bars:
            bar.set_gid(tag.get("gid"))
        top = counts.max()
        if curve:
            errors = None
            if curve == "pdp":
                errors = own.loc[own["kept"], "error"]
                errors = errors.fillna(kept["error"].median()).to_numpy(float)
            grid = _grid(here, errors, max(low, 0.0), high, bandwidth)
            line = density(here, grid, bandwidth if errors is None else errors) * len(here) * step
            ax.plot(grid, line, color="black" if group is None else color, lw=1.6 if curve == "kde" else 1.1, zorder=4, **tag)
            top = max(top, line.max())
        _dots(ax, own, df, group, group_col if grouped else None, colors, top)
        named = []
        if curve and name_peaks:
            named = _name_peaks(ax, grid, line, here, bandwidth or float(np.median(errors)), high - low)
        ax.set_ylim(-0.17 * top, 1.22 * top)
        ax.axhline(0, color="black", lw=0.6, zorder=3, gid="reference")
        marks = MaxNLocator(3 if n > 1 else 6, integer=True).tick_values(0, top)
        ax.set_yticks([t for t in marks if 0 <= t <= 1.2 * top])
        dated = int(own["age"].notna().sum())
        said = f"n = {len(here)}" + (f" of {dated}" if dated > len(here) else "")
        words = [] if group is None else [(_short(group), {"fontweight": "bold"})]
        words.append((said, {}))
        crossed = [(grid, line)] if curve else [((edges[:-1] + edges[1:]) / 2, counts)]
        if youngest:
            more, bound = _bound(ax, own[own["kept"]], youngest, top, named, 0.03 * (high - low))
            words += more
            crossed += bound
        # the age of a peak takes the room of a word, above it
        crossed += [(age + np.array([-0.025, 0, 0.025]) * (high - low), np.full(3, height + 0.17 * top)) for age, height in named]
        written.append((ax, words, crossed))
    ax.set_xlim(low, high)
    first = "right" if (ages > (low + high) / 2).mean() < 0.5 else "left"
    _write(written, first, fig.get_figheight() * 72 * 0.82 / n)
    ax.set_xlabel("Age (Ma)")
    if n == 1:
        ax.set_ylabel("Number of grains")
    else:
        fig.supylabel("Number of grains", fontsize=plt.rcParams["axes.labelsize"])
    if grouped and not by_group:
        ax.legend(frameon=False, loc="upper center", ncols=min(4, len(colors)), fontsize=8, bbox_to_anchor=(0.5, -0.13))
    method = _method(df, curve, bandwidth, step, cutoff, discordance, hidden, youngest)
    axes[0, 0]._title_pad = 20 + 11 * method.count("\n")
    axes[0, 0].set_title("U-Pb Age Spectra", pad=axes[0, 0]._title_pad)
    axes[0, 0].annotate(method, (0.5, 1), xytext=(0, 5),
                        xycoords="axes fraction", textcoords="offset points", ha="center", va="bottom", fontsize=8, color="0.3")
    fig.tight_layout()
    if n > 1:
        fig.subplots_adjust(hspace=0.08)
    return fig


def _write(panels, first: str, tall: float) -> None:
    """
    The words of every panel, [(axes, words, what must not go through them)], where nothing crosses
    them: on one side of all the panels, else of each. tall : of a panel, in points.
    """
    def crossed(ax, words, lines, at, side):
        """How far the lines go up into the words, as a part of the panel."""
        (low, high), (down, up) = ax.get_xlim(), ax.get_ylim()
        wide = max(len(text) * look.get("fontsize", 9) for text, look in words) * 0.62 / 480
        start = low + (at - (wide if side == "right" else 0) - 0.01) * (high - low)
        end = start + (wide + 0.02) * (high - low)
        under = 1 - (8 + 13 * len(words)) / tall
        inside = [y[(x >= start) & (x <= end)] for x, y in lines]
        highest = max((y.max() for y in inside if len(y)), default=down)
        return max((highest - down) / (up - down) - under, 0)

    sides = [("right", 0.985), ("left", 0.015)]
    places = [(at, side) for side, at in (sides if first == "right" else sides[::-1])] + [(at / 100, "left") for at in range(4, 80, 2)]
    clashes = np.array([[crossed(ax, words, lines, *place) for ax, words, lines in panels] for place in places])
    together = clashes.max(axis=1)
    best = [int(together.argmin())] * len(panels) if together.min() == 0 else clashes.argmin(axis=0)
    for (ax, words, _), place in zip(panels, best):
        at, side = places[place]
        for i, (text, look) in enumerate(words):
            ax.annotate(text, (at, 1), xytext=(0, -6 - 13 * i), xycoords="axes fraction", textcoords="offset points",
                        ha=side, va="top", zorder=6, **{"fontsize": 9, **look})


def _bound(ax, grains, method, top, named, near) -> tuple[list, list]:
    """
    The maximum depositional age: a dashed line, that stops under the name of a peak. Its
    value, for _write(), and where the line goes.
    """
    found = youngest_age(grains["age"], grains["error"], method)
    if found is None:
        return [("no MDA: too few young grains", {"color": "0.3", "fontsize": 8})], []
    end = min((height for age, height in named if abs(age - found.age) < near), default=1.1 * top)
    ax.plot([found.age] * 2, [0, end], color="black", ls="--", lw=0.9, zorder=6, gid="reference")
    words = [(f"MDA = {_with_error(found.age, found.error)} Ma", {})]
    if found.mswd is not None:
        words.append((f"MSWD = {found.mswd:.2g}, n = {found.n}", {"color": "0.3", "fontsize": 8}))
    return words, [(np.array([found.age]), np.array([end]))]


def _dots(ax, own, df, group, group_col, colors, top):
    """A dot for each row of the table, under the curve: a click on it finds the grain. None for those left out."""
    place = own["age"].where(own["kept"])
    height = -(0.035 + 0.1 * (place.rank(method="first") % _ROWS) / (_ROWS - 1)) * top
    look = {"s": 14, "linewidths": 0, "alpha": 0.8, "zorder": 5, "plotnonfinite": True}
    if group is not None:
        ax.scatter(place, height, color=colors[group], label="_samples", gid=f"group:{group}", **look)
    elif group_col is None:
        ax.scatter(place, height, color="#0072B2", **look)
    else:
        for g, rows in df.groupby(group_col).groups.items():
            ax.scatter(place[rows], height[rows], color=colors[g], label=str(g), **look)


def _method(df, curve, bandwidth, step, cutoff, discordance, hidden, youngest) -> str:
    """What was done to the ages, in three lines at most."""
    said = [{"kde": f"adaptive kernel density, bandwidth {bandwidth or 0:.2g} Ma" if (bandwidth or 0) < 10
             else f"adaptive kernel density, bandwidth {bandwidth or 0:.0f} Ma",
             "pdp": "probability density", None: "histogram"}[curve], f"bins of {step:g} Ma"]
    several = {AGE[PB6U8], PB6U8, "238U/206Pb"} & set(df.columns)
    if several and {AGE[PB7PB6], PB7PB6, PB7U5} & set(df.columns):
        said.append(f"$^{{207}}$Pb/$^{{206}}$Pb ages from {cutoff:g} Ma")
        if discordance is not None:
            said.append(f"grains discordant by more than {discordance:g} % left out")
    elif BEST_AGE in df:
        said.append("best ages of the table")
    if hidden:
        said.append(f"{hidden} smaller groups not drawn")
    text = "; ".join(said[:2]) + ("\n" + "; ".join(said[2:]) if said[2:] else "")
    if youngest:
        text += f"\nDashed: maximum depositional age (MDA), {_YOUNG[youngest]}; error at 95 %"
    return text[0].upper() + text[1:]
