"""
The samples in the color of a value (SiO2, La/Yb, an age) on any figure, with the scale of the
colors beside it: customize(fig, values=ValueColors(by_group(df, "Unit", df["SiO2"]), "SiO2 (wt%)")).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.colors import LogNorm, Normalize
from matplotlib.lines import Line2D

from .style import PlainLog, spans_orders

NONE = "0.85"                    # samples without a value
SCALES = ("viridis", "plasma", "cividis", "magma", "turbo", "coolwarm", "YlOrRd", "Blues")


def by_group(df, group_col, values) -> dict[str, list]:
    """One value per row of df, for each group in the order of its rows; {"": …} without groups."""
    values = np.asarray(values, float)
    if not group_col:
        return {"": list(values)}
    return {str(name): list(values[where]) for name, where in df.groupby(group_col).indices.items()}


def norm_of(values, scale: str = None):
    """From the lowest to the highest value; "linear", "log", or the one that suits them. None when there is no value."""
    values = np.asarray(values, float)
    values = values[np.isfinite(values)]
    above = values[values > 0]
    log = len(above) and (scale == "log" or (scale is None and len(above) == len(values) and spans_orders(above)))
    shown = above if log else values
    if not len(shown):
        return None
    low, high = shown.min(), shown.max()
    return (LogNorm if log else Normalize)(low, high if high > low else low + abs(low) * 0.01 + 1e-9)


@dataclass
class ValueColors:
    by_group: dict[str, list]    # as by_group() gives them
    label: str                   # of the scale
    scale: str | None = None     # "linear", "log"; None: the one that suits the values
    cmap: str = "viridis"
    painted: bool = field(default=False, init=False)

    def norm(self):
        return norm_of([v for values in self.by_group.values() for v in values], self.scale)

    def _of(self, label: str, count: int):
        """The values of an artist, None when who is who is not known."""
        values = self.by_group.get("" if "" in self.by_group else label, ())
        return np.asarray(values, float) if len(values) == count else None

    def _colors(self):
        return plt.get_cmap(self.cmap).with_extremes(bad=NONE, under=NONE)

    def points(self, ax):
        """Before the look of the points is applied: it leaves these colors."""
        norm = self.norm()
        for dots in ax.collections:
            if norm is None or not isinstance(dots, PathCollection) or dots.get_gid() in ("reference", "point") \
                    or hasattr(dots, "_column") or getattr(dots, "_by_value", False):
                continue
            label = str(dots.get_label())
            if label == "_samples":
                label = (dots.get_gid() or "").removeprefix("group:")
            values = self._of(label, len(dots.get_offsets()))
            if values is None:
                continue
            dots.set(array=np.ma.masked_invalid(values), cmap=self._colors(), norm=norm)
            dots._by_value = self.painted = True

    def curves(self, ax):
        """Once the look of the curves is applied. The line of a group stays, unseen, to say where its samples are."""
        norm = self.norm()
        for line in list(ax.lines):
            gid = line.get_gid() or ""
            if norm is None or not gid.startswith("group:"):
                continue
            places = np.asarray(line.get_xydata(), float)
            ends = np.flatnonzero(np.isnan(places[:, 0]))
            values = self._of(gid.removeprefix("group:"), len(ends))
            if values is None:
                continue
            look = {"array": np.ma.masked_invalid(values), "cmap": self._colors(), "norm": norm, "zorder": line.get_zorder(), "gid": "values"}
            each = [places[start:end] for start, end in zip(np.r_[0, ends[:-1] + 1], ends)]
            ax.add_collection(LineCollection(each, linewidths=line.get_linewidth(), alpha=line.get_alpha(), **look), autolim=False)
            if line.get_marker() not in (None, "None", "", " "):
                spots = np.concatenate(each)
                limits = ax.get_xlim(), ax.get_ylim()
                dots = ax.scatter(*spots.T, s=line.get_markersize() ** 2, marker=line.get_marker(), c=np.repeat(values, [len(e) for e in each]),
                                  cmap=self._colors(), norm=norm, plotnonfinite=True, linewidths=0, alpha=line.get_alpha(), zorder=line.get_zorder() + 0.01, gid="point")
                dots.set_label("_point")
                ax.set(xlim=limits[0], ylim=limits[1])
            line.set_visible(False)
            for own in ax.lines:                 # the median of the group, in a color that says something else
                if own is line or own.get_label() == gid.removeprefix("group:"):
                    own.set_visible(False)
                    own._in_legend = None
                    own._by_value = own is not line and own.get_marker() not in (None, "None", "", " ")
            self.painted = True

    def legend(self, axes):
        """The legend tells the groups by their shapes, in grey. Nothing to say when they have the same one."""
        dots = [d for ax in axes for d in ax.collections if getattr(d, "_by_value", False) and not str(d.get_label()).startswith("_")]
        shapes = {d.get_paths()[0].vertices.round(3).tobytes() for d in dots}
        curves = [line for ax in axes for line in ax.lines if getattr(line, "_by_value", False) and not str(line.get_label()).startswith("_")]
        for line in curves:
            line._in_legend = Line2D([], [], ls="", marker=line.get_marker(), ms=line.get_markersize(), mfc="0.65", mec="black", mew=0.8) \
                if len({str(c.get_marker()) for c in curves}) > 1 else None
        for d in dots:
            size = d.get_sizes()[0] ** 0.5
            d._in_legend = Line2D([], [], ls="", marker=d.get_paths()[0], ms=size, mfc="0.65", mec="black", mew=0.8) if len(shapes) > 1 else None

    def bar(self, fig, label_size=None, tick_size=None):
        """The scale of the colors on the right of all that is drawn. Last: its place depends on the layout."""
        if not self.painted:
            return
        wide, high = fig.get_size_inches()
        panels = [ax.get_window_extent() for ax in fig.axes if ax.get_visible()]
        low, top = min(b.y0 for b in panels) / fig.bbox.height, max(b.y1 for b in panels) / fig.bbox.height
        cax = fig.add_axes([fig.get_tightbbox().x1 / wide + 0.18 / wide, low, 0.16 / wide, top - low], label="<colorbar>")
        norm = self.norm()
        plain = {"format": PlainLog()} if isinstance(norm, LogNorm) else {}
        drawn = fig.colorbar(ScalarMappable(norm, self._colors()), cax=cax, **plain)
        drawn.set_label(self.label, fontsize=label_size)
        cax.tick_params(labelsize=tick_size)


def color_of(dots, i):
    """The color of one of these samples when they have that of a value, else None."""
    return tuple(dots.to_rgba(dots.get_array())[i]) if getattr(dots, "_by_value", False) else None
