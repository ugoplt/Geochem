"""
Fine-grained plot customization layer.

Two ways to use:
  1. Build a PlotConfig and pass it to customize(fig, config)
  2. Pass keyword overrides directly: customize(fig, title="My title", xlabel="...")

Works on any Figure returned by the diagram functions.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from typing import Any
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import to_hex, to_rgba
from matplotlib.collections import QuadMesh
from matplotlib.figure import Figure
from matplotlib.font_manager import fontManager
from matplotlib.patches import Rectangle
from matplotlib.text import Text

from .by_value import ValueColors, color_of
from .markers import SHAPES, marker_colors, marker_path
from .style import clear_field_names, legend_entries, log_scale, shared_legend
from matplotlib.axes import Axes


# ── Configuration dataclass ─────────────────────────────────────────────────────

@dataclass
class AxisConfig:
    """Per-axis (x or y) configuration."""
    label: str | None = None
    label_fontsize: float | None = None
    label_fontweight: str | None = None       # 'normal','bold','light'
    label_color: str | None = None
    label_fontstyle: str | None = None         # 'normal','italic'
    lim: tuple[float, float] | None = None     # (min, max)
    scale: str | None = None                   # 'linear','log','symlog'
    invert: bool = False
    ticks: list[float] | None = None           # explicit major tick positions
    ticklabels: list[str] | None = None        # explicit tick labels
    tick_fontsize: float | None = None
    tick_color: str | None = None
    tick_rotation: float | None = None
    tick_direction: str | None = None          # 'in','out','inout'
    minor_ticks: bool | None = None
    grid: bool | None = None
    grid_which: str = "major"                  # 'major','minor','both'
    grid_color: str | None = None
    grid_alpha: float | None = None
    grid_linestyle: str | None = None


@dataclass
class TitleConfig:
    text: str | None = None
    fontsize: float | None = None
    fontweight: str | None = None
    color: str | None = None
    fontstyle: str | None = None
    loc: str | None = None                     # 'left','center','right'
    pad: float | None = None


@dataclass
class LegendConfig:
    show: bool | None = None
    title: str | None = None
    loc: str | None = None                     # 'best', 'upper right'…, 'outside' for beside the figure; 'best' goes there too rather than on the points
    fontsize: float | None = None
    title_fontsize: float | None = None
    frameon: bool | None = None
    ncol: int | None = None
    bbox_to_anchor: tuple | None = None
    markerscale: float | None = None
    labelspacing: float | None = None


@dataclass
class SpinesConfig:
    top: bool | None = None
    right: bool | None = None
    left: bool | None = None
    bottom: bool | None = None
    linewidth: float | None = None
    color: str | None = None


@dataclass
class FontConfig:
    family: str | None = None                  # 'serif','sans-serif','Arial'...
    base_size: float | None = None             # scales everything if set


@dataclass
class PlotConfig:
    """Master configuration object. All fields optional — only set ones apply."""
    title: TitleConfig = field(default_factory=TitleConfig)
    x: AxisConfig = field(default_factory=AxisConfig)
    y: AxisConfig = field(default_factory=AxisConfig)
    legend: LegendConfig = field(default_factory=LegendConfig)
    spines: SpinesConfig = field(default_factory=SpinesConfig)
    font: FontConfig = field(default_factory=FontConfig)

    # figure-level
    figsize: tuple[float, float] | None = None
    facecolor: str | None = None
    dpi: int | None = None

    # marker/line styling applied to all data artists
    marker_size: float | None = None
    marker_shape: str | None = None           # a key of markers.SHAPES: 'o','s','^','star4'...
    marker_fill: str | None = None            # one of markers.FILLS: 'full','open','ring'...
    marker_color: str | None = None           # single color (no grouping)
    marker_edgecolor: str | None = None
    marker_edgewidth: float | None = None
    marker_alpha: float | None = None
    error_width: float | None = None          # of the bars that error_bars() added
    line_width: float | None = None

    # titles in a band of this color, thick frames and dashed grid, as on a poster
    band_color: str | None = None

    # per-group overrides: {group_label: {"color","marker","fill","size",
    #                                             "alpha","edgecolor"}}
    group_styles: dict[str, dict] = field(default_factory=dict)

    # points of one column of a profile or a log: {column: {the same}}. It wins over the group
    column_styles: dict[str, dict] = field(default_factory=dict)

    # samples drawn their own way: {group_label: {place in the group: {"color","marker",
    # "fill","size","alpha"}}}; "" as below
    point_styles: dict[str, dict[int, dict]] = field(default_factory=dict)

    # names written next to the points: {group_label: [name or None, ...]}, in the order
    # of the table; "" stands for the points of a figure without groups
    point_names: dict[str, list] = field(default_factory=dict)
    point_names_fontsize: float = 7

    # the samples in the color of a value, with its scale: see by_value
    values: ValueColors | None = None

    # annotations to add: list of dicts {text,xy,xytext,...}
    annotations: list[dict] = field(default_factory=list)

    # arbitrary extra text labels: list of dicts {x,y,s,...}
    texts: list[dict] = field(default_factory=list)


# ── Application logic ───────────────────────────────────────────────────────────

def _apply_axis(ax: Axes, axis: str, cfg: AxisConfig):
    is_x = axis == "x"
    set_label = ax.set_xlabel if is_x else ax.set_ylabel
    axis_obj = ax.xaxis if is_x else ax.yaxis

    label_kw = {}
    if cfg.label_fontsize is not None: label_kw["fontsize"] = cfg.label_fontsize
    if cfg.label_fontweight is not None: label_kw["fontweight"] = cfg.label_fontweight
    if cfg.label_color is not None: label_kw["color"] = cfg.label_color
    if cfg.label_fontstyle is not None: label_kw["fontstyle"] = cfg.label_fontstyle
    if cfg.label is not None or label_kw:
        text = cfg.label if cfg.label is not None else axis_obj.get_label().get_text()
        set_label(text, **label_kw)

    if cfg.scale is not None:
        if cfg.scale == "log":
            log_scale(ax, axis)
        else:
            ax.set_xscale(cfg.scale) if is_x else ax.set_yscale(cfg.scale)
    if cfg.lim is not None:
        ax.set_xlim(cfg.lim) if is_x else ax.set_ylim(cfg.lim)
    if cfg.invert:
        ax.invert_xaxis() if is_x else ax.invert_yaxis()
    if cfg.ticks is not None:
        ax.set_xticks(cfg.ticks) if is_x else ax.set_yticks(cfg.ticks)
    if cfg.ticklabels is not None:
        ax.set_xticklabels(cfg.ticklabels) if is_x else ax.set_yticklabels(cfg.ticklabels)

    tick_kw = {"axis": axis}
    if cfg.tick_fontsize is not None: tick_kw["labelsize"] = cfg.tick_fontsize
    if cfg.tick_color is not None: tick_kw["colors"] = cfg.tick_color
    if cfg.tick_rotation is not None: tick_kw["labelrotation"] = cfg.tick_rotation
    if cfg.tick_direction is not None: tick_kw["direction"] = cfg.tick_direction
    if len(tick_kw) > 1:
        ax.tick_params(**tick_kw)

    if cfg.minor_ticks is not None:
        if cfg.minor_ticks:
            ax.minorticks_on()
        else:
            ax.minorticks_off()

    if cfg.grid is not None:
        grid_kw = {"which": cfg.grid_which, "axis": axis}
        if cfg.grid_color is not None: grid_kw["color"] = cfg.grid_color
        if cfg.grid_alpha is not None: grid_kw["alpha"] = cfg.grid_alpha
        if cfg.grid_linestyle is not None: grid_kw["linestyle"] = cfg.grid_linestyle
        ax.grid(cfg.grid, **grid_kw)


def _apply_title(ax: Axes, cfg: TitleConfig):
    kw = {}
    if cfg.fontsize is not None: kw["fontsize"] = cfg.fontsize
    if cfg.fontweight is not None: kw["fontweight"] = cfg.fontweight
    if cfg.color is not None: kw["color"] = cfg.color
    if cfg.fontstyle is not None: kw["fontstyle"] = cfg.fontstyle
    if cfg.loc is not None: kw["loc"] = cfg.loc
    if cfg.pad is not None: kw["pad"] = cfg.pad
    if cfg.text is not None or kw:
        # If relocating the title, clear the existing (default-centered) one
        # so the new title doesn't overlap with it.
        if cfg.loc is not None and cfg.loc != "center":
            ax.set_title("", loc="center")
        text = cfg.text if cfg.text is not None else ax.get_title(loc=cfg.loc or "center")
        if "pad" not in kw and hasattr(ax, "_title_pad"):                     # something is written under it
            kw["pad"] = ax._title_pad
        ax.set_title(text, **kw)


def _legend_style(cfg: LegendConfig) -> dict:
    kw = {}
    if cfg.fontsize is not None: kw["fontsize"] = cfg.fontsize
    if cfg.title is not None: kw["title"] = cfg.title
    if cfg.title_fontsize is not None: kw["title_fontsize"] = cfg.title_fontsize
    if cfg.frameon is not None: kw["frameon"] = cfg.frameon
    if cfg.ncol is not None: kw["ncol"] = cfg.ncol
    if cfg.markerscale is not None: kw["markerscale"] = cfg.markerscale
    if cfg.labelspacing is not None: kw["labelspacing"] = cfg.labelspacing
    return kw


def _apply_legend(ax: Axes, cfg: LegendConfig):
    if cfg.show is False:
        leg = ax.get_legend()
        if leg:
            leg.remove()
        return
    entries = legend_entries([ax])
    if not entries:
        if ax.get_legend() and ax.get_legend_handles_labels()[0]:           # all of them left out
            ax.get_legend().remove()
        return
    kw = _legend_style(cfg)
    if cfg.loc is not None: kw["loc"] = "best" if cfg.loc == "outside" else cfg.loc
    if cfg.bbox_to_anchor is not None: kw["bbox_to_anchor"] = cfg.bbox_to_anchor
    ax.legend(entries.values(), entries.keys(), **kw)


_MOST_INSIDE = 12                     # groups, for a legend among the points


def _written(ax: Axes) -> list:
    """The places of the texts of a figure."""
    texts = [t for t in ax.texts if t.get_visible() and t.get_text().strip()]
    return [box for box in (t.get_window_extent() for t in texts) if box.width and box.height]


def _hides(ax: Axes, legend) -> bool:
    """Whether a point of the samples, or something written in the figure, is under the legend."""
    from matplotlib.collections import PathCollection

    box = legend.get_window_extent()
    if any(there.overlaps(box) for there in _written(ax)):
        return True
    for points in ax.collections:
        if not isinstance(points, PathCollection) or points.get_gid() == "reference":
            continue
        places = all_offsets(points)
        places = places[np.isfinite(places).all(axis=1)]
        if len(places):
            x, y = points.get_offset_transform().transform(places).T
            if ((x > box.x0) & (x < box.x1) & (y > box.y0) & (y < box.y1)).any():
                return True
    return False


def _free_the_points(fig: Figure, cfg: LegendConfig):
    """The legend beside the figure, or below when there are several panels, if it is asked or if it would hide points."""
    axes = [ax for ax in fig.axes if ax.get_visible()]
    having = [(ax, ax.get_legend()) for ax in axes if ax.get_legend()]
    if cfg.loc not in ("best", "outside") or not having or cfg.bbox_to_anchor is not None:
        return
    if cfg.loc == "best" and not getattr(fig, "_legend_beside", False) and not any(len(legend.get_texts()) > _MOST_INSIDE or _hides(ax, legend) for ax, legend in having):
        return
    style = _legend_style(cfg)
    if len(axes) > 1:
        for _, legend in having:
            legend.remove()
        if "ncol" in style:
            style["ncols"] = style.pop("ncol")
        shared_legend(fig, **style)
        return
    ax, legend = having[0]
    entries = legend_entries([ax])
    if getattr(fig, "_legend_under", False) and cfg.loc == "best" and len(entries) <= _MOST_INSIDE and not getattr(fig, "_legend_beside", False):
        # beside, it would take the width that the texts are to be larger in
        style.setdefault("frameon", legend.get_frame_on())
        columns = [style.pop("ncol")] if "ncol" in style else range(min(len(entries), 6), 0, -1)
        drawn = [box for box in (artist.get_window_extent() for artist in (*ax.get_xticklabels(), ax.xaxis.label, *ax.texts) if artist.get_visible() and artist.get_text()) if box.height]
        low = min([box.y0 for box in drawn] + [ax.bbox.y0])
        for n in columns:
            legend = ax.legend(entries.values(), entries.keys(), loc="upper center", ncol=n, borderaxespad=0,
                               bbox_to_anchor=(0.5, (low - ax.bbox.y0) / ax.bbox.height - 0.03), **style)
            if legend.get_window_extent().width <= 1.1 * ax.bbox.width:
                break
        return
    style.setdefault("ncol", max(1, int(np.ceil(legend.get_window_extent().height / ax.bbox.height))))
    style.setdefault("frameon", legend.get_frame_on())
    # further when something is written out of the frame, at the end of a curve
    end = max((box.x1 for box in _written(ax) if box.x0 >= ax.bbox.x1 - 1 and box.y1 > ax.bbox.y0), default=ax.bbox.x1)
    ax.legend(entries.values(), entries.keys(), loc="upper left", bbox_to_anchor=((end - ax.bbox.x0) / ax.bbox.width + 0.02, 1), borderaxespad=0, **style)


def _apply_figure_legend(fig: Figure, cfg: LegendConfig):
    """Legend shared by all panels: restyled in place, whatever `loc` says."""
    fig.legends[0].remove()
    if cfg.show is False:
        return
    kw = _legend_style(cfg)
    if "ncol" in kw:
        kw["ncols"] = kw.pop("ncol")
    shared_legend(fig, **kw)


def _apply_spines(ax: Axes, cfg: SpinesConfig):
    for side in ("top", "right", "left", "bottom"):
        visible = getattr(cfg, side)
        if visible is not None:
            ax.spines[side].set_visible(visible)
        if cfg.linewidth is not None:
            ax.spines[side].set_linewidth(cfg.linewidth)
        if cfg.color is not None:
            ax.spines[side].set_color(cfg.color)


def _is_data_label(label: str) -> bool:
    """True if an artist label looks like real data (not an internal/_nolegend_)."""
    return bool(label) and not label.startswith("_")


# Points of small panels (scatter matrix, violins) are this much smaller than the others
_SMALL = 0.4


def _group(artist) -> str:
    """The group an artist draws: small multiples carry it as gid "group:<name>"."""
    gid = artist.get_gid() or ""
    return gid.removeprefix("group:") if gid.startswith("group:") else str(artist.get_label())


def all_offsets(points) -> np.ndarray:
    """One place per sample of the group, those drawn apart by point_styles included."""
    return getattr(points, "_all_offsets", np.ma.filled(points.get_offsets(), np.nan))


def _point_apart(ax: Axes, group, i: int, style: dict, cfg: PlotConfig, looks: dict):
    """Take one point out of its group and draw it with its own style."""
    from matplotlib.collections import PathCollection
    from matplotlib.transforms import IdentityTransform

    place = group._all_offsets[i]
    if not np.isfinite(place).all():
        return
    looks = {**looks, **style}
    shape, fill = looks["marker"], looks["fill"]
    if shape or fill:
        path = marker_path(shape or "o", fill or "full")
    else:
        path = group.get_paths()[0]
    color = looks["color"] or (tuple(group.to_rgba(group.get_array())[i]) if getattr(group, "_by_value", False)
                               else getattr(group, "_group_color", group.get_facecolor()[0]))
    inside, line, width = marker_colors(color, shape or "o", fill or "full",
                                        looks["edgecolor"], cfg.marker_edgewidth)
    size = style["size"] * looks["small"] if "size" in style else group.get_sizes()[0]
    point = PathCollection([path], [size], offsets=[place], offset_transform=ax.transData,
                           facecolors=[inside], edgecolors=[line], alpha=looks["alpha"],
                           linewidths=group.get_linewidths() if width is None else [width],
                           zorder=group.get_zorder() + 0.05, gid="point", label="_point")
    point._color = color
    group._apart = {**getattr(group, "_apart", {}), i: point}
    point.set_transform(IdentityTransform())
    ax.add_collection(point, autolim=False)
    hidden = np.ma.getmaskarray(group.get_offsets()).copy()
    hidden[i] = True
    group.set_offsets(np.ma.array(group._all_offsets, mask=hidden))


# Beyond this many places along a curve, their markers would hide it
_MARKED = 40


def _curve_apart(ax: Axes, line, i: int, style: dict):
    """One of the curves that a group draws as a single line, broken between two samples."""
    x, y = (np.asarray(v, float) for v in line.get_data())
    ends = np.flatnonzero(np.isnan(x))
    if i >= len(ends):
        return
    curve = slice(ends[i - 1] + 1 if i else 0, ends[i])
    color = style.get("color") or line.get_color()
    size = style.get("size", 25) ** 0.5
    shape = "o" if style.get("marker") is None else style["marker"]
    inside, edge, width = marker_colors(color, shape, style.get("fill") or "full", color, None)
    places = curve.stop - curve.start
    ax.plot(x[curve], y[curve], color=color, lw=2.2, alpha=style.get("alpha"), zorder=6, gid="point",
            label="_point", marker=marker_path(shape, style.get("fill") or "full") if places <= _MARKED else "", ms=size, mfc=inside,
            mec=edge, **({} if width is None else {"mew": width}), scalex=False, scaley=False)


def _apply_markers(ax: Axes, cfg: PlotConfig):
    from matplotlib.collections import PathCollection

    def pick(artist, key, default):
        """Per-group value, else the one for all."""
        label = _group(artist)
        own = cfg.group_styles.get(label, {}) if _is_data_label(label) else {}
        own = {**own, **cfg.column_styles.get(getattr(artist, "_column", None), {})}
        return own.get(key, default)

    # ── Scatter points ──────────────────────────────────────────────────────────
    for coll in list(ax.collections):
        if not isinstance(coll, PathCollection) or coll.get_gid() == "reference":
            continue
        size = pick(coll, "size", cfg.marker_size)
        small = _SMALL if (coll.get_gid() or "").startswith("group:") and not getattr(coll, "_own_axes", False) else 1
        if size is not None:
            coll.set_sizes([size * small])

        shape = pick(coll, "marker", cfg.marker_shape)
        fill = pick(coll, "fill", cfg.marker_fill)
        color = pick(coll, "color", cfg.marker_color)
        edge = pick(coll, "edgecolor", cfg.marker_edgecolor)
        by_value = getattr(coll, "_by_value", False)           # full, in the colors of its scale
        if by_value:
            fill, color = "full" if shape or fill else None, None
        if shape or fill:
            coll.set_paths([marker_path(shape or "o", fill or "full")])
        if by_value:
            without = "none" if coll.get_cmap().get_bad()[3] == 0 else "0.6"
            coll.set_edgecolor([without if none else edge or "black" for none in np.ma.getmaskarray(np.ma.masked_invalid(coll.get_array()))])
            coll.set_linewidth(0.8 if cfg.marker_edgewidth is None else cfg.marker_edgewidth)
        elif shape or fill or color is not None or edge is not None:
            if color is None:       # an open symbol no longer holds its color inside
                color = getattr(coll, "_group_color", None)
            own = color if color is not None else coll.get_facecolor()[0]
            coll._group_color = own
            inside, line, width = marker_colors(own, shape or "o", fill or "full",
                                                edge, cfg.marker_edgewidth)
            coll.set_facecolor(inside)
            coll.set_edgecolor(line)
            if width is not None:
                coll.set_linewidth(width)
        elif cfg.marker_edgewidth is not None:
            coll.set_linewidth(cfg.marker_edgewidth)

        alpha = pick(coll, "alpha", cfg.marker_alpha)
        if alpha is not None:
            coll.set_alpha(alpha)
        if hasattr(coll, "_column"):
            coll._look = {"color": to_hex(coll._group_color if hasattr(coll, "_group_color") else coll.get_facecolor()[0]), "shape": shape or "o",
                          "fill": fill or "full", "size": float(coll.get_sizes()[0] / small), "alpha": 1 if alpha is None else alpha}

        label = _group(coll)
        for i, style in cfg.point_styles.get(label if _is_data_label(label) else "", {}).items():
            if not hasattr(coll, "_all_offsets"):
                coll._all_offsets = all_offsets(coll)
            if i < len(coll._all_offsets):
                _point_apart(ax, coll, i, style, cfg, {"marker": shape, "fill": fill, "color": color,
                                                       "edgecolor": edge, "alpha": alpha, "small": small})

    # ── Bars of error_bars(): the color of their point ──────────────────────────
    for bars in ax.collections:
        if (dots := getattr(bars, "_bars_of", None)) is None:
            continue
        apart = getattr(dots, "_apart", {})
        own = getattr(dots, "_group_color", dots.get_facecolor()[0] if len(dots.get_facecolor()) else "0.3")
        if hasattr(dots, "_column"):                    # over the area of a curve, only black is seen on every color
            bars.set_color("#1C1D1A")
            bars.set_zorder(dots.get_zorder() + 0.1)
        else:
            bars.set_color([to_rgba(apart[i]._color, apart[i].get_alpha()) if i in apart else to_rgba(color_of(dots, i) or own, dots.get_alpha())
                            for i in bars._samples])
        if cfg.error_width is not None:
            bars.set_linewidth(cfg.error_width)

    # ── Error ellipses: the color of their point ────────────────────────────────
    for ellipses in ax.collections:
        if (dots := getattr(ellipses, "_ellipses_of", None)) is None:
            continue
        apart = getattr(dots, "_apart", {})
        own = getattr(dots, "_group_color", dots.get_facecolor()[0] if len(dots.get_facecolor()) else "0.3")
        colors = [apart[i]._color if i in apart else color_of(dots, i) or own for i in ellipses._samples]
        ellipses.set_facecolor([to_rgba(color, 0.2) for color in colors])
        ellipses.set_edgecolor([to_rgba(color, 1) for color in colors])
        if cfg.error_width is not None:
            ellipses.set_linewidth(cfg.error_width)

    # ── Boxes, violins, bars: the group color only ──────────────────────────────
    for artist in (*ax.patches, *ax.collections):
        if (isinstance(artist, PathCollection)
                or not (artist.get_gid() or "").startswith("group:")):
            continue
        color = pick(artist, "color", None)
        if color is not None:
            artist.set_facecolor(color)

    # ── Line-based series (REE / spider patterns) ───────────────────────────────
    curves = {gid.removeprefix("group:"): line for line in ax.lines
              if (gid := line.get_gid() or "").startswith("group:")}
    for line in ax.lines:
        if line.get_gid() == "reference":
            continue
        if cfg.line_width is not None:
            line.set_linewidth(cfg.line_width)
        color = pick(line, "color", cfg.marker_color)
        if color is not None:
            line.set_color(color)

        if line.get_marker() in (None, "None", ""):
            continue
        size = pick(line, "size", cfg.marker_size)
        if size is not None:
            # scatter 'size' is area (pts²); line markersize is diameter (pts)
            line.set_markersize(size ** 0.5 if size > 20 else size)
        shape = pick(line, "marker", cfg.marker_shape)
        fill = pick(line, "fill", cfg.marker_fill)
        alpha = pick(line, "alpha", cfg.marker_alpha)
        if not (shape or fill or color is not None or alpha is not None):
            continue
        inside, edge, width = marker_colors(line.get_color(), shape or "o", fill or "full",
                                            None, cfg.marker_edgewidth)
        if fill in ("ring", "dot", "half"):
            line.set_marker(marker_path(shape or "o", fill))
        elif shape:
            line.set_marker(SHAPES.get(shape, shape) or marker_path(shape))
        if alpha is not None and line.get_alpha() is None:
            inside, edge = to_rgba(inside, alpha), to_rgba(edge, alpha)
        line.set_markerfacecolor(inside)
        line.set_markeredgecolor(edge)
        if width is not None:
            line.set_markeredgewidth(width)

    alone = set(curves) == {"All samples"}
    for label, line in curves.items():
        for i, style in cfg.point_styles.get("" if alone else label, {}).items():
            _curve_apart(ax, line, i, style)


def _name_points(ax: Axes, cfg: PlotConfig):
    """Each name goes to the freest place around its point."""
    from matplotlib.collections import PathCollection

    renderer = ax.figure.canvas.get_renderer()
    samples = [c for c in ax.collections if isinstance(c, PathCollection)
               and c.get_gid() != "reference" and len(c.get_offsets())]
    if not samples:
        return
    on_screen = np.vstack([ax.transData.transform(np.ma.filled(c.get_offsets(), np.nan))
                           for c in samples])
    radius = max(c.get_sizes()[0] for c in samples) ** 0.5 / 2 * ax.figure.dpi / 72
    frame, taken = ax.get_window_extent(renderer), []

    def crowding(box):
        near = box.padded(radius)
        inside = np.all((on_screen > near.min) & (on_screen < near.max), axis=1).sum()
        out = box.x0 < frame.x0 or box.x1 > frame.x1 or box.y0 < frame.y0 or box.y1 > frame.y1
        return inside + 3 * sum(box.overlaps(b) for b in taken) + out

    for coll in ax.collections:
        if not isinstance(coll, PathCollection) or coll.get_gid():
            continue                         # reference points, panels too small for names
        label = coll.get_label()
        names = cfg.point_names.get(label if _is_data_label(label) else "", [])
        points = all_offsets(coll)
        if len(names) != len(points):
            continue                         # rows were left out: who is who is lost
        for name, (x, y) in zip(names, points):
            if name is not None and np.isfinite(x) and np.isfinite(y):
                text = ax.annotate(str(name), (x, y), xytext=(0, 0), textcoords="offset points",
                                   fontsize=cfg.point_names_fontsize, color="0.15", zorder=7,
                                   annotation_clip=True)
                gap = 1 + coll.get_sizes()[0] ** 0.5 / 2          # clear of the symbol

                def place(side):
                    dx, dy = side
                    text.set(ha={1: "left", 0: "center", -1: "right"}[dx],
                             va={1: "bottom", 0: "center", -1: "top"}[dy],
                             position=(gap * dx, gap * dy))
                    return text.get_window_extent(renderer)

                sides = [(1, 1), (-1, 1), (1, -1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1)]
                taken.append(place(min(sides, key=lambda side: crowding(place(side)))))


_FRAME = 1.6         # thickness, in points
_BAND_PAD = 6        # above and under a title in its band, in points


def _poster_frames(axes):
    """Thick frames and a dashed grid behind the data."""
    for ax in axes:
        title = ax.title
        ax.set_title(title.get_text(), pad=_BAND_PAD + 1, fontsize=title.get_fontsize(),
                     fontweight=title.get_fontweight(), color=title.get_color())
        if not ax.axison:
            continue
        for spine in ax.spines.values():
            spine.set(visible=True, linewidth=_FRAME)
        if ax.images or any(isinstance(c, QuadMesh) for c in ax.collections):
            continue
        ax.set_axisbelow(True)
        ax.grid(True, which="major", color="0.65", lw=0.7, ls=(0, (9, 6)))
        ax.grid(True, which="minor", color="0.9", lw=0.5, ls=(0, (6, 6)))
        if legend := ax.get_legend():
            legend.set_frame_on(True)
            legend.get_frame().set(facecolor="white", edgecolor="black", linewidth=1, alpha=1, boxstyle="square")


def _bands(fig: Figure, axes, color: str):
    """The titles on colored bands as wide as their axes, smaller if they do not fit."""
    renderer = fig.canvas.get_renderer()
    pad = _BAND_PAD * fig.dpi / 72

    def fit(text, width):
        box = text.get_window_extent(renderer)
        if box.width > 0.96 * width:
            text.set_fontsize(text.get_fontsize() * 0.96 * width / box.width)
        return text.get_window_extent(renderer)

    for ax in axes:
        if not ax.get_title():
            continue
        frame = ax.get_window_extent(renderer)
        title = fit(ax.title, frame.width)
        top = (title.y1 + pad - frame.y0) / frame.height
        ax.add_patch(Rectangle((0, 1), 1, top - 1, transform=ax.transAxes, facecolor=color, edgecolor="black",
                               lw=_FRAME, clip_on=False, zorder=2.5, gid="band"))
        ax.title.set_zorder(3)
    if fig._suptitle is not None and fig._suptitle.get_text():
        boxes = [ax.get_window_extent(renderer) for ax in axes]
        left, right = min(b.x0 for b in boxes), max(b.x1 for b in boxes)
        title = fit(fig._suptitle, right - left)
        width, height = fig.bbox.width, fig.bbox.height
        fig.add_artist(Rectangle((left / width, (title.y0 - pad) / height), (right - left) / width,
                                 (title.height + 2 * pad) / height, transform=fig.transFigure, facecolor=color,
                                 edgecolor="black", lw=_FRAME, zorder=0.5, gid="band"))


def customize(fig: Figure, config: PlotConfig | None = None,
              ax_index: int | None = None, **overrides) -> Figure:
    """
    Apply a PlotConfig (and/or keyword overrides) to a figure.

    Parameters
    ----------
    fig       : the Figure to modify (returned by any diagram function)
    config    : a PlotConfig object (optional)
    ax_index  : if the figure has multiple subplots, restrict to this axis
                (None = apply to all axes)
    **overrides : quick shortcuts, e.g.
                  title="...", xlabel="...", ylabel="...",
                  xlim=(0,10), ylim=(0,5), xscale="log",
                  title_fontsize=14, font_family="serif", legend_loc="upper left"

    Returns the same Figure (modified in place).
    """
    if config is None:
        config = PlotConfig()

    # merge quick overrides into config
    _merge_overrides(config, overrides)

    if getattr(fig, "_own_colors", False):       # its colors tell curves apart, not groups
        config = replace(config, marker_color=None, group_styles={
            g: {k: v for k, v in style.items() if k in ("size", "alpha")} for g, style in config.group_styles.items()})

    # figure-level
    if config.figsize is not None:
        fig.set_size_inches(*config.figsize)
    if config.facecolor is not None:
        fig.set_facecolor(config.facecolor)
    if config.dpi is not None:
        fig.set_dpi(config.dpi)
    if config.font.family is not None:
        plt.rcParams["font.family"] = config.font.family
        if config.font.family in fontManager.get_font_names():       # not "serif", a family of them
            name = config.font.family
            plt.rcParams.update({"mathtext.fontset": "custom", "mathtext.rm": name, "mathtext.default": "rm",
                                 "mathtext.it": name, "mathtext.bf": f"{name}:bold"})
        for text in fig.findobj(Text):
            text.set_fontfamily(config.font.family)
    for text in fig.texts:
        if text.get_gid() == "header" and config.x.label_fontsize is not None:
            text.set_fontsize(config.x.label_fontsize)

    axes = fig.axes
    if ax_index is not None:
        axes = [fig.axes[ax_index]]

    for ax in axes:
        if not hasattr(fig, "_settle"):
            _apply_title(ax, config.title)
        _apply_axis(ax, "x", config.x)
        _apply_axis(ax, "y", config.y)
        _apply_spines(ax, config.spines)
        if config.values and not hasattr(fig, "_settle"):
            config.values.points(ax)
        _apply_markers(ax, config)
        if config.values and not hasattr(fig, "_settle"):
            config.values.curves(ax)
            config.values.legend([ax])
        if not fig.legends and not getattr(fig, "_groups_on_axis", False):
            _apply_legend(ax, config.legend)   # after markers, so swatches match new styles

        for ann in config.annotations:
            ax.annotate(**ann)
        for txt in config.texts:
            ax.text(**txt)

    if config.values:
        config.values.legend(axes)               # a group can be in some panels only
    if fig.legends:
        _apply_figure_legend(fig, config.legend)
    if hasattr(fig, "_settle"):              # its cells have fixed places
        fig._settle(fig)
        if config.title.text:
            fig.suptitle(config.title.text, y=1.02, va="bottom", fontsize=config.title.fontsize,
                         fontweight=config.title.fontweight)
    else:
        if config.band_color:
            _poster_frames(axes)
        legends = [ax.get_legend() for ax in axes if ax.get_legend()]
        for legend in legends:                                      # a long one would flatten the figure
            legend.set_in_layout(False)
        fig.tight_layout()
        for legend in legends:
            legend.set_in_layout(True)
        if config.band_color:
            _bands(fig, axes, config.band_color)
    if not hasattr(fig, "_settle"):
        for ax in axes:
            clear_field_names(ax)
        if not fig.legends:
            _free_the_points(fig, config.legend)
    if config.point_names:
        for ax in axes:
            _name_points(ax, config)         # last: the places depend on the final layout
    if config.values:
        config.values.bar(fig, config.y.label_fontsize, config.y.tick_fontsize)
    return fig


def _merge_overrides(config: PlotConfig, ov: dict[str, Any]):
    """Map flat keyword shortcuts onto the nested config structure."""
    mapping = {
        # title
        "title": ("title", "text"),
        "title_fontsize": ("title", "fontsize"),
        "title_color": ("title", "color"),
        "title_weight": ("title", "fontweight"),
        "title_loc": ("title", "loc"),
        # x axis
        "xlabel": ("x", "label"),
        "xlim": ("x", "lim"),
        "xscale": ("x", "scale"),
        "xticks": ("x", "ticks"),
        "xticklabels": ("x", "ticklabels"),
        "xlabel_fontsize": ("x", "label_fontsize"),
        "xtick_fontsize": ("x", "tick_fontsize"),
        "xtick_rotation": ("x", "tick_rotation"),
        "invert_x": ("x", "invert"),
        # y axis
        "ylabel": ("y", "label"),
        "ylim": ("y", "lim"),
        "yscale": ("y", "scale"),
        "yticks": ("y", "ticks"),
        "yticklabels": ("y", "ticklabels"),
        "ylabel_fontsize": ("y", "label_fontsize"),
        "ytick_fontsize": ("y", "tick_fontsize"),
        "invert_y": ("y", "invert"),
        # legend
        "legend_loc": ("legend", "loc"),
        "legend_fontsize": ("legend", "fontsize"),
        "legend_title": ("legend", "title"),
        "legend_ncol": ("legend", "ncol"),
        "show_legend": ("legend", "show"),
        # font
        "font_family": ("font", "family"),
        "font_size": ("font", "base_size"),
    }
    direct = {"figsize", "facecolor", "dpi", "marker_size", "marker_shape", "marker_fill",
              "marker_color", "marker_edgecolor", "marker_edgewidth",
              "marker_alpha", "line_width", "band_color", "group_styles", "column_styles",
              "point_styles", "point_names", "point_names_fontsize", "values"}

    for key, val in ov.items():
        if key in mapping:
            section, attr = mapping[key]
            setattr(getattr(config, section), attr, val)
        elif key in direct:
            setattr(config, key, val)
        else:
            raise KeyError(f"Unknown customization override: '{key}'")
