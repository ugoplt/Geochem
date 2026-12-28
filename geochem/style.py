"""
Publication-quality matplotlib style settings.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.patheffects import withStroke
from matplotlib.ticker import LogFormatterSciNotation
from matplotlib.font_manager import fontManager

# Same widths as Calibri, under the SIL Open Font License (fonts/OFL.txt)
for _file in sorted((Path(__file__).parent / "fonts").glob("*.ttf")):
    fontManager.addfont(_file)

PUBLICATION_RC = {
    # whole fonts in the files: journals often refuse Type 3, and Illustrator keeps the text as text
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    # Figure
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.format": "pdf",
    # Font
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size": 10,
    "mathtext.fontset": "dejavusans",
    "mathtext.default": "it",
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 9,
    # Axes
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    # Ticks
    "xtick.direction": "in",
    "ytick.direction": "in",
    "xtick.major.width": 0.8,
    "ytick.major.width": 0.8,
    "xtick.minor.visible": True,
    "ytick.minor.visible": True,
    # Lines & markers
    "lines.linewidth": 1.0,
    "lines.markersize": 5,
    "errorbar.capsize": 3,
    # Legend
    "legend.frameon": False,
}

# Colorblind-safe palette (Wong 2011)
PALETTE = [
    "#000000",  # black
    "#E69F00",  # orange
    "#56B4E9",  # sky blue
    "#009E73",  # green
    "#F0E442",  # yellow
    "#0072B2",  # blue
    "#D55E00",  # vermillion
    "#CC79A7",  # pink
]

# Ready-made palettes. The first five stay readable with color blindness; the names of
# matplotlib colormaps stand for a gradient, for groups that have an order (age, depth).
PALETTES = {
    "Okabe-Ito": PALETTE,
    # the usual colors of drawn logs: carbon, clays, water, oxides
    "Log": ["#1C1D1A", "#38B44A", "#26ABE2", "#BF202F", "#F7941D", "#662D91", "#2E3192", "#A7A9AC"],
    # Paul Tol, https://sronpersonalpages.nl/~pault/
    "Tol bright": ["#4477AA", "#EE6677", "#228833", "#CCBB44", "#66CCEE", "#AA3377", "#BBBBBB"],
    "Tol vibrant": ["#EE7733", "#0077BB", "#33BBEE", "#EE3377", "#CC3311", "#009988", "#BBBBBB"],
    "Tol muted": ["#CC6677", "#332288", "#DDCC77", "#117733", "#88CCEE", "#882255",
                  "#44AA99", "#999933", "#AA4499"],
    "cividis": "cividis",
    "viridis": "viridis",
    "plasma": "plasma",
    "coolwarm": "coolwarm",
    "tab10": "tab10",
    "Set1": "Set1",
    "Dark2": "Dark2",
    "Greys": "Greys",
}


def palette_colors(name: str, n: int) -> list[str]:
    """`n` colors of a palette: spread over a gradient, or repeated once used up."""
    colors = PALETTES[name]
    if isinstance(colors, str):
        cmap = mpl.colormaps[colors]
        if cmap.N > 20:
            # the ends of a gradient are too pale or too dark to print
            low, high = (0.3, 1.0) if name == "Greys" else (0.0, 0.92)
            return [mpl.colors.to_hex(cmap(x)) for x in np.linspace(low, high, n)]
        colors = [mpl.colors.to_hex(c) for c in cmap.colors]
    return [colors[i % len(colors)] for i in range(n)]


def apply_publication_style():
    """Apply publication-ready rcParams globally."""
    mpl.rcParams.update(PUBLICATION_RC)
    plt.rcParams["axes.prop_cycle"] = mpl.cycler(color=PALETTE)


def save_figure(fig, path: str, formats=("pdf", "png"), dpi=300):
    """Save figure in multiple formats for publication and presentation."""
    from pathlib import Path
    base = Path(path).with_suffix("")
    if not hasattr(fig, "_settle"):              # its cells have fixed places
        for ax in fig.axes:
            clear_field_names(ax)
    for fmt in formats:
        fig.savefig(f"{base}.{fmt}", dpi=dpi, bbox_inches="tight")
        print(f"Saved: {base}.{fmt}")


def _borders(ax) -> tuple[np.ndarray, np.ndarray]:
    """
    The lines of reference and the edges of the fields, as segments (n, 2, 2) on the page; then
    what goes on past the ends of the open ones, which part two fields too.
    """
    lines = [(line.get_transform(), line.get_path()) for line in ax.lines
             if line.get_gid() == "reference" and line.get_linestyle() != "None" and not hasattr(line, "_over_fields")]
    patches = [(patch.get_transform(), patch.get_path()) for patch in ax.patches if patch.get_visible()]
    bands = [(band.get_transform(), path) for band in ax.collections
             if band.get_gid() == "reference" and isinstance(band, PolyCollection) for path in band.get_paths()]
    far, found, beyond = 3 * max(ax.figure.bbox.size), [], []

    def go_on(end, before):
        step = end - before
        if np.isfinite(step).all() and (length := np.hypot(*step)) > 0:
            beyond.append([end, end + step * far / length])

    for kind, paths in enumerate((lines, patches, bands)):
        for transform, path in paths:
            for corners in path.to_polygons(transform, closed_only=False):
                corners = corners[np.isfinite(corners).all(axis=1)]
                if len(corners) < 2:
                    continue
                found.append(np.stack([corners[:-1], corners[1:]], axis=1))
                if kind == 0 and not np.allclose(corners[0], corners[-1]):
                    go_on(corners[0], corners[1])
                    go_on(corners[-1], corners[-2])
                elif kind == 2:                  # a band goes on the way it goes from end to end
                    left, right = corners[corners[:, 0].argmin()], corners[corners[:, 0].argmax()]
                    go_on(left, right)
                    go_on(right, left)
    return np.concatenate(found) if found else np.empty((0, 2, 2)), np.array(beyond).reshape(-1, 2, 2)


def _crossed(starts, ends, borders) -> np.ndarray:
    """How many borders each segment from starts to ends crosses."""
    def side(a, b, c):
        return np.sign((b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0]))
    p, q, a, b = starts[:, None], ends[:, None], borders[None, :, 0], borders[None, :, 1]
    return ((side(p, q, a) != side(p, q, b)) & (side(a, b, p) != side(a, b, q))).sum(axis=1)


def clear_field_names(ax):
    """
    Move the name of a field, in italics, off the samples: to the nearest free place that no
    border separates from its own. It stays where it is when it hides nothing, and in a full
    field it takes the least crowded place, written over the points with a white edge. Call it last: the places depend on the layout.
    """
    names = [t for t in ax.texts if t.get_style() == "italic" and t.get_ha() == "center" and not t.get_rotation()
             and t.get_va() in ("center", "baseline") and t.get_transform() is ax.transData and t.get_visible()]
    clouds = [c for c in ax.collections if c.get_gid() != "reference" and len(c.get_offsets()) and hasattr(c, "get_sizes")]
    if not names or not clouds:
        return
    borders, beyond = _borders(ax)
    if not len(borders):
        return                                   # nothing says where the field ends
    renderer, frame = ax.figure.canvas.get_renderer(), ax.get_window_extent()
    points = np.vstack([ax.transData.transform(np.ma.filled(c.get_offsets().astype(float), np.nan)) for c in clouds])
    margin = max(c.get_sizes().max(initial=0) for c in clouds) ** 0.5 / 2 * ax.figure.dpi / 72 + 2
    others = [t.get_window_extent(renderer) for t in ax.texts if t not in names and t.get_text()]
    if ax.get_legend():
        others.append(ax.get_legend().get_window_extent(renderer))
    steps = np.arange(-12, 13) / 40
    shifts = np.array([(dx * frame.width, dy * frame.height) for dx in steps for dy in steps])
    shifts = shifts[np.argsort(np.hypot(*shifts.T), kind="stable")]          # the place it has comes first
    boxes = {t: t.get_window_extent(renderer) for t in names}
    for text in names:
        box = boxes[text]
        center = (box.min + box.max) / 2
        if not frame.contains(*center):
            continue                             # out of a zoomed view
        half = np.array([box.width, box.height]) / 2
        places = center + shifts
        inside = np.all(np.abs(points[None] - places[:, None]) < half + margin, axis=2).sum(axis=1)
        if not inside[0]:
            continue
        reached = _crossed(np.broadcast_to(center, places.shape), places, np.concatenate([borders, beyond])) == 0
        corner = half + 2
        touching = sum(_crossed(places + corner * a, places + corner * b, borders)
                       for a, b in (((-1, -1), (1, 1)), ((-1, 1), (1, -1)), ((-1, -1), (1, -1)), ((-1, 1), (1, 1))))
        taken = sum(np.all(np.abs(places - (o.min + o.max) / 2) < half + (o.max - o.min) / 2, axis=1).astype(int)
                    for o in [*others, *(b for t, b in boxes.items() if t is not text)])
        out = np.any((places - corner < frame.min) | (places + corner > frame.max), axis=1)
        cost = inside + 50 * (touching > 0) + 50 * np.asarray(taken) + 500 * out + 5000 * ~reached
        best = int(np.argmin(cost))              # the nearest of the equals
        if inside[best]:
            text.set(zorder=8, color="0.1", path_effects=[withStroke(linewidth=1.8, foreground="white")])
        if cost[best] < cost[0]:
            x, y = ax.transData.transform(text.get_position()) + shifts[best]
            text.set_position(ax.transData.inverted().transform((x, y)))
            boxes[text] = text.get_window_extent(renderer)


def legend_entries(axes) -> dict:
    """{name: what is drawn beside it}. A group can be drawn in several places; `_in_legend` stands for an artist, None leaves it out."""
    entries = {}
    for ax in axes:
        for handle, label in zip(*ax.get_legend_handles_labels()):
            if (shown := getattr(handle, "_in_legend", handle)) is not None:
                entries.setdefault(label, shown)
    return entries


def shared_legend(fig, **style):
    """One legend for all panels, below them. A group may be missing from some."""
    entries = legend_entries(fig.axes)
    for ncols in range(min(len(entries), 6), 0, -1):
        legend = fig.legend(entries.values(), entries.keys(), loc="upper center", bbox_to_anchor=(0.5, 0),
                            **{"ncols": ncols, "frameon": False, **style})
        if "ncols" in style or ncols == 1 or legend.get_window_extent().width <= fig.bbox.width:
            return
        legend.remove()


def spans_orders(values, factor=100) -> bool:
    """True if all-positive data spans > ~2 orders of magnitude (log-worthy)."""
    v = values[np.isfinite(values)]
    v = v[v > 0]
    if len(v) < 3:
        return False
    return bool(v.max() / v.min() > factor)


class PlainLog(LogFormatterSciNotation):
    """0.1, 2, 50 rather than 10^-1, 2×10^0, 5×10^1, unless the axis is very wide."""

    def __call__(self, x, pos=None):
        text = super().__call__(x, pos)
        low, high = sorted(self.axis.get_view_interval())
        return f"{x:g}" if text and low >= 1e-3 and high <= 1e4 else text


def log_scale(ax, axes="xy"):
    """Log axes with readable tick labels."""
    for name in axes:
        getattr(ax, f"set_{name}scale")("log")
        axis = getattr(ax, f"{name}axis")
        axis.set_major_formatter(PlainLog())
        axis.set_minor_formatter(PlainLog(minor_thresholds=(1, 0.4)))


def mark_reference(ax):
    """
    Tag what is drawn so far (field boundaries, reference points) as reference, so
    that customize() restyles the samples only. Call it before plotting the data.
    """
    for artist in (*ax.lines, *ax.collections):
        artist.set_gid("reference")


# Decorator for small multiples and category axes: minor ticks clutter the former,
# mean nothing on the latter, and take 40 % of the drawing time.
no_minor_ticks = mpl.rc_context({"xtick.minor.visible": False,
                                 "ytick.minor.visible": False})
