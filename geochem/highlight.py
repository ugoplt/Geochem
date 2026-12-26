"""
Zones set off on a figure, as with a highlighter.

A zone is held by the values of the axes, not by the paper: it stays on the same samples when
the figure changes its size or its limits. On a depth profile or a log it is held by the
levels, and by the columns it covers.
"""
from __future__ import annotations

import re

import numpy as np
from matplotlib.collections import PathCollection
from matplotlib.patches import Polygon

YELLOW = "#FFE100"
SHAPES = ("box", "oval", "free")
PLACES = {"top": 1.0, "middle": 0.5, "bottom": 0.0}


def _name(text: str) -> str:
    """The name of an axis, without what follows the data: 'PC1 (40.7 %)' → 'PC1'."""
    return re.sub(r"\s*\([\d.,]+ %\)", "", text).strip()


def _panel_axes(fig) -> list:
    return [ax for ax in fig.axes if ax.get_label() != "<colorbar>" and ax.get_visible()]


def _columns(fig) -> list[tuple[str, float, float]]:
    """(name, left, right) of the columns of a profile or a log, as shares of the figure."""
    inside = fig.transFigure.inverted()
    found = []
    for ax in fig.axes:
        if ax.get_label() == "page":
            for kind, left, right in fig._zones["columns"]:
                if kind != "curves" and right > left:
                    ends = inside.transform(ax.transData.transform([(left, 0), (right, 0)]))[:, 0]
                    found.append((kind, *ends))
        elif ax.get_label() != "scale":
            box = ax.get_position()
            found.append((getattr(ax, "_holds", ax.get_label()), box.x0, box.x1))
    return [(name, float(a), float(b)) for name, a, b in _apart(sorted(found, key=lambda c: c[1]))]


def _apart(found: list) -> list:
    """The same, a second 'Zn' being called 'Zn 2'."""
    seen, out = {}, []
    for name, *rest in found:
        seen[name] = seen.get(name, 0) + 1
        out.append((name if seen[name] == 1 else f"{name} {seen[name]}", *rest))
    return out


def frames(fig) -> list[dict]:
    """
    Where zones can be put: name of the panel, box = [left, bottom, right, top] in shares of the
    figure, x and y = [value at the left, at the right] and [at the bottom, at the top],
    log = [x, y] on a log scale or not. A profile or a log is a single one, with its columns
    [[name, left, right]] in place of x.
    """
    if hasattr(fig, "_settle"):
        scale = next(ax for ax in fig.axes if ax.get_label() == "scale")
        columns, box = _columns(fig), scale.get_position()
        return [{"name": "", "box": [min(c[1] for c in columns), box.y0, max(c[2] for c in columns), box.y1],
                 "x": [0.0, 1.0], "y": [float(v) for v in scale.get_ylim()], "log": [False, False],
                 "columns": [list(c) for c in columns]}]
    axes = _panel_axes(fig)
    names = [" / ".join(filter(None, (_name(ax.get_xlabel()), _name(ax.get_ylabel())))) or _name(ax.get_title()) for ax in axes]
    if len(axes) == 1:
        names = [names[0] if axes[0].axison else ""]
    elif len(set(names)) < len(names):                       # small multiples: axes named at the edge, or in the titles
        names = [f"{n} | {t}" if (t := _name(ax.get_title())) and t != n else n for n, ax in zip(names, axes)]
    return [{"name": name, "box": [ax.get_position().x0, ax.get_position().y0, ax.get_position().x1, ax.get_position().y1],
             "x": [float(v) for v in ax.get_xlim()], "y": [float(v) for v in ax.get_ylim()],
             "log": [ax.get_xscale() == "log", ax.get_yscale() == "log"]}
            for (name, ax) in _apart(list(zip(names, axes)))]


def _outline(shape: str, x, y, points, log) -> np.ndarray | None:
    """The corners of a zone, in the values of the axes."""
    if shape == "free":
        corners = np.asarray(points if points is not None else [], float)
        if corners.ndim != 2 or corners.shape[1:] != (2,) or len(corners) < 3:
            return None
    elif shape == "box":
        corners = np.array([(x[0], y[0]), (x[1], y[0]), (x[1], y[1]), (x[0], y[1])], float)
    else:                                                    # round on the paper, on a log scale too
        ends = np.array([x, y], float)
        with np.errstate(all="ignore"):
            ends = np.where(np.array(log)[:, None], np.log10(ends), ends)
        turn = np.linspace(0, 2 * np.pi, 121)[:-1]
        middle, half = ends.mean(axis=1), np.diff(ends, axis=1)[:, 0] / 2
        corners = middle + half * np.c_[np.cos(turn), np.sin(turn)]
        corners = np.where(np.array(log), 10.0 ** corners, corners)
    lowest = np.where(np.array(log), 0.0, -np.inf)
    return corners if np.isfinite(corners).all() and (corners > lowest).all() else None


def _under(ax) -> float:
    """Over the fields of a diagram, under their names and its samples; over everything when it has none."""
    data = [c.get_zorder() for c in ax.collections if isinstance(c, PathCollection) and c.get_gid() != "reference"]
    data += [line.get_zorder() for line in ax.lines if (line.get_gid() or "").startswith("group:")]
    data += [text.get_zorder() for text in ax.texts if text.get_gid() != "zone"]
    return min(data) - 0.2 if data else 10


def _hold_legend(ax):
    """A legend put 'at best' would move away from the zone."""
    legend = ax.get_legend()
    if legend is None or hasattr(legend, "_held"):
        return
    ax.get_figure().draw_without_rendering()
    box, anchor = legend.get_window_extent(), legend.get_bbox_to_anchor()
    if anchor.width and anchor.height:
        legend.set_loc(((box.x0 - anchor.x0) / anchor.width, (box.y0 - anchor.y0) / anchor.height))
    legend._held = True


def highlight(fig, x=None, y=None, points=None, shape: str = "box", color: str = YELLOW, alpha: float = 0.35,
              name: str = "", place: str = "top", edge: bool = False, panel: str | None = None, columns=None,
              fontsize: float | None = None) -> bool:
    """
    Set off a zone of `fig`, after customize().

    x, y     : (from, to) in the values of the axes; without one of them, a band across the figure
    shape    : 'box', 'oval', or 'free' with `points` = [(x, y), ...]
    name     : written inside, at its `place`: 'top', 'middle' or 'bottom'
    edge     : a line around it
    panel    : which one, by its name in frames(fig); the first one by default
    columns  : (first, last) columns covered on a profile or a log, x going from 0 (left of the first) to
               1 (right of the last); all of them by default

    Returns False when this figure has no such place: nothing is drawn.
    """
    known = frames(fig)
    frame = next((f for f in known if panel is None or f["name"] == panel), None)
    if frame is None:
        return False
    corners = _outline(shape, x if x is not None else frame["x"], y if y is not None else frame["y"], points, frame["log"])
    if corners is None:
        return False
    if "columns" in frame:
        where = {c[0]: c[1:] for c in frame["columns"]}
        first, last = columns or (frame["columns"][0][0], frame["columns"][-1][0])
        if first not in where or last not in where:
            return False
        (left, bottom, right, top), (low, high) = frame["box"], frame["y"]
        corners = np.c_[where[first][0] + corners[:, 0] * (where[last][1] - where[first][0]),
                        bottom + (corners[:, 1] - low) / (high - low) * (top - bottom)].clip((left, bottom), (right, top))
        host, transform, zorder, clip = fig, fig.transFigure, 10, None
    else:
        host = _panel_axes(fig)[known.index(frame)]
        transform, zorder, clip = host.transData, _under(host), host.patch if host.axison else None
    if host is not fig:
        _hold_legend(host)
    zone = Polygon(corners, closed=True, facecolor=(color, alpha), edgecolor=color if edge else "none", lw=1.6 if edge else 0,
                   transform=transform, zorder=zorder, gid="zone")
    host.add_artist(zone)
    if clip is not None:
        zone.set_clip_path(clip)
    zone.set_in_layout(False)
    if name:
        _write(host, transform, corners, clip, name, place, fontsize, zorder)
    return True


def _write(host, transform, corners, clip, name, place, fontsize, zorder):
    """The name of a zone, inside what is seen of it."""
    seen = transform.transform(corners)
    if clip is not None:
        box = host.bbox
        seen = seen.clip((box.x0, box.y0), (box.x1, box.y1))
    (x0, y0), (x1, y1) = seen.min(axis=0), seen.max(axis=0)
    margin = 3 * host.get_figure().dpi / 72 if place != "middle" else 0
    share = PLACES[place]
    at = transform.inverted().transform(((x0 + x1) / 2, y0 + margin + share * (y1 - y0 - 2 * margin)))
    text = host.text(*at, name, transform=transform, ha="center", va={"top": "top", "middle": "center", "bottom": "bottom"}[place],
                     fontsize=fontsize, fontweight="bold", color="#1C1D1A", zorder=max(zorder, 4), gid="zone")
    text.set_in_layout(False)
