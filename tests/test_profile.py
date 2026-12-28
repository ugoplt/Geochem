"""Values along a section or a core, and the look that goes with it."""
import numpy as np
import pandas as pd
import pytest
from matplotlib import pyplot as plt
from matplotlib.collections import PathCollection
from matplotlib.colors import to_hex

from geochem import customize
from geochem.aliases import recognize
from geochem.diagrams import depth_profile
from geochem.diagrams.profile import read_marks
from geochem.recognizer import load


@pytest.fixture
def core():
    depth = np.arange(0, 20, 1.0)
    return pd.DataFrame({
        "Depth": depth, "Pb": 20 + 100 * np.exp(-((depth - 8) / 3) ** 2), "Zn": 90 + 5 * depth,
        "SiO2": np.linspace(50, 60, 20), "eNd": np.linspace(-12, 2, 20),
        "Unit": ["Mud"] * 8 + ["Sand"] * 12})


def write(tmp_path, text):
    path = tmp_path / "core.csv"
    path.write_text(text, encoding="utf-8")
    return load(path)


def texts(fig):
    return [t.get_text() for t in fig.texts]


def panel(fig, element):
    return next(ax for ax in fig.axes if ax.get_label() == element)


# ── Reading ──

@pytest.mark.parametrize("header, name", [
    ("Depth", "Depth"), ("Depth (cm)", "Depth"), ("Sediment depth (cm)", "Depth"), ("depth_m", "Depth"),
    ("Profondeur (m)", "Depth"), ("Profondeur [cm]", "Depth"), ("Mid depth (cm)", "Depth"), ("mbsf", "Depth"),
    ("Top depth (cm)", "Depth"),
    ("Côte (m)", "Height"), ("Cote (m)", "Height"), ("Height (m)", "Height"), ("Hauteur (m)", "Height"),
    ("Stratigraphic height (m)", "Height"),
    ("Water depth (m)", None), ("Bottom depth (cm)", None), ("Depth error", None),
    ("Altitude", "Altitude"), ("Elevation (m)", "Altitude")])
def test_levels_are_recognized(header, name):
    assert recognize(header) == name


@pytest.mark.parametrize("header, row, unit", [
    ("Depth (cm)", "", "cm"), ("Côte (m)", "", "m"), ("Depth", "", ""), ("mbsf", "", "mbsf"), ("Depth", "cm,ppm\n", "cm")])
def test_the_unit_of_the_levels_is_the_one_of_the_file(tmp_path, header, row, unit):
    data = write(tmp_path, f"{header},Pb\n{row}1.5,20\n2.5,30\n3.5,50\n")
    assert data.level_unit == unit
    assert data.canonical_df()["Height" if "te" in header else "Depth"].tolist() == [1.5, 2.5, 3.5]


def test_an_interval_is_at_its_middle(tmp_path):
    data = write(tmp_path, "Depth (cm);Pb\n0-2;20\n2 – 4;30\n4 à 6;40\n10,5-11,5;50\n")
    assert data.canonical_df()["Depth"].tolist() == [1, 3, 5, 11]


def test_a_level_is_not_chemistry(core):
    from geochem.diagrams.stats import _chemistry_cols
    assert _chemistry_cols(core) == ["Pb", "Zn", "SiO2", "eNd"]


def test_events_are_read_as_typed():
    assert read_marks("2,5 - 3,25 : F\n0: E ; 4.75 = G\n\n-3 à -1 PETM\nrien") == [
        (2.5, 3.25, "F"), (0, None, "E"), (4.75, None, "G"), (-3, -1, "PETM")]


# ── Drawing ──

def test_one_column_per_element_under_its_name(core):
    fig = depth_profile(core, unit="cm")
    assert [ax.get_label() for ax in fig.axes if ax.get_label() in core] == ["SiO2", "Pb", "Zn", "eNd"]
    assert {"SiO₂", "Pb", "Zn", "Oxides (wt%)", "Elements (ppm)", "Depth (cm)"} <= {t.replace("\n", " ") for t in texts(fig)}


def test_depth_goes_down_and_height_goes_up(core):
    low, high = panel(depth_profile(core), "Pb").get_ylim()
    assert low > high
    fig = depth_profile(core.rename(columns={"Depth": "Height"}), unit="m")
    low, high = panel(fig, "Pb").get_ylim()
    assert low < high and "Height (m)" in texts(fig)


def test_the_area_follows_the_values(core):
    fig = depth_profile(core.sample(frac=1, random_state=1), elements=["Pb"])
    ax = panel(fig, "Pb")
    area = next(c for c in ax.collections if not isinstance(c, PathCollection))
    corners = area.get_paths()[0].vertices
    at = dict(zip(corners[:, 1], corners[:, 0]))
    assert corners[:, 0].max() == pytest.approx(core["Pb"].max()) and corners[:, 0].min() == 0
    assert set(core["Depth"]) <= set(at)


def test_values_that_can_be_negative_are_a_line(core):
    ax = panel(depth_profile(core), "eNd")
    assert all(isinstance(c, PathCollection) for c in ax.collections if len(c.get_paths()) and c.get_gid() != "reference")
    assert any(line.get_label() == "_curve" for line in ax.lines)


def test_groups_one_above_the_other_are_named_on_the_side(core):
    fig = depth_profile(core, group_col="Unit")
    assert {"Mud", "Sand"} <= set(texts(fig))
    assert any(not isinstance(c, PathCollection) for c in panel(fig, "Pb").collections)


def test_cores_that_overlap_are_one_curve_each(core):
    both = pd.concat([core.assign(Site="A"), core.assign(Site="B", Pb=core["Pb"] * 2)], ignore_index=True)
    fig = depth_profile(both, group_col="Site")
    curves = {line.get_gid(): line for line in panel(fig, "Pb").lines if (line.get_gid() or "").startswith("group:")}
    assert set(curves) == {"group:A", "group:B"}
    assert "A" not in texts(fig) and [t.get_text() for t in fig.legends[0].get_texts()] == ["A", "B"]


def test_one_core_among_several(core):
    both = pd.concat([core.assign(Site="A"), core.assign(Site="B")], ignore_index=True)
    fig = depth_profile(both, group_col="Site", only="B")
    dots = [c for c in panel(fig, "Pb").collections if isinstance(c, PathCollection)]
    assert [len(c.get_offsets()) for c in dots] == [20] and "B" in texts(fig)


def test_events_cross_every_column(core):
    fig = depth_profile(core, marks="5-9 : F\n12 : G\n400 : far")
    assert {"F", "G"} <= set(texts(fig)) | {t.get_text() for ax in fig.axes for t in ax.texts}
    for element in ("Pb", "Zn"):
        at = {float(line.get_ydata()[0]) for line in panel(fig, element).lines
              if line.get_gid() == "reference" and line.get_ydata()[0] == line.get_ydata()[-1]}
        assert {5, 9, 12} <= at and 400 not in at


@pytest.mark.parametrize("change", [lambda d: d.drop(columns="Depth"), lambda d: d.head(1), lambda d: d[["Depth", "Unit"]],
                                    lambda d: d.assign(Depth=3.0)])
def test_what_it_needs_is_said(core, change):
    with pytest.raises(ValueError, match="required|need"):
        depth_profile(change(core))


def test_missing_values_leave_the_others(core):
    core.loc[3, "Pb"] = np.nan
    core.loc[5, "Depth"] = np.nan
    core["Zn"] = np.nan
    fig = depth_profile(core)
    assert "Zn" not in [ax.get_label() for ax in fig.axes]
    fig.canvas.draw()


# ── Look ──

def cells(fig):
    """(left, right, bottom, top) of the colored bands, in the figure."""
    fig.canvas.draw()
    boxes = [p.get_window_extent() for p in [*fig.patches, *(p for ax in fig.axes for p in ax.patches)]
             if to_hex(p.get_facecolor()) == "#fbba95"]
    return [(b.x0, b.x1, b.y0, b.y1) for b in boxes]


def test_the_names_stay_in_their_cells(core):
    fig = depth_profile(core.rename(columns={"Unit": "Formation"}).replace(
        "Mud", "Alternance de sables fins et d'argiles grises supérieures"), group_col="Formation")
    customize(fig, xlabel_fontsize=20, font_family="Carlito")
    fig.canvas.draw()
    height = fig.bbox.height
    for text in fig.texts:
        box = text.get_window_extent()
        assert box.height < height and box.x0 >= -1 and box.x1 <= fig.bbox.width + 1, text.get_text()


def test_a_title_can_be_in_a_band(core):
    from geochem.diagrams import tas
    df = core.assign(Na2O=3.0, K2O=2.0)
    plain = customize(tas(df))
    assert not cells(plain)
    fig = customize(tas(df), band_color="#FBBA95")
    (left, right, bottom, top), = cells(fig)
    ax = fig.axes[0]
    frame, title = ax.get_window_extent(), ax.title.get_window_extent()
    assert left == pytest.approx(frame.x0, abs=1) and right == pytest.approx(frame.x1, abs=1)
    assert bottom == pytest.approx(frame.y1, abs=1) and bottom < title.y0 and title.y1 < top
    assert all(s.get_visible() for s in ax.spines.values())


def test_a_long_title_shrinks_to_its_band(core):
    from geochem.diagrams import tas
    fig = customize(tas(core.assign(Na2O=3.0, K2O=2.0)), title="Une phrase vraiment très longue " * 5, band_color="#FBBA95")
    (left, right, *_), = cells(fig)
    title = fig.axes[0].title.get_window_extent()
    assert left <= title.x0 and title.x1 <= right


def test_the_font_of_the_posters_comes_with_the_package():
    from matplotlib.font_manager import findfont
    assert "Carlito" in findfont("Carlito", fallback_to_default=False)


def test_formulas_take_the_font_of_the_rest(core):
    from geochem.diagrams import tas
    import geochem
    geochem.apply_publication_style()
    customize(tas(core.assign(Na2O=3.0, K2O=2.0)), font_family="Carlito")
    assert plt.rcParams["mathtext.rm"] == "Carlito"
    geochem.apply_publication_style()
    assert plt.rcParams["mathtext.fontset"] == "dejavusans"


# ── Minerals, isotopes and whatever else was measured ──

@pytest.fixture
def clays(tmp_path):
    return write(tmp_path, "Côte (m);Membre;Chlorite (%);Illite (%);Smectite (%);d13C (‰)\n" + "\n".join(
        f"{i / 10:.1f};{'SAOM' if i < 6 else 'Craquelins'};{3 + i % 3};{8 + i % 4},5;{85 - i % 5};{-26 + i % 4}"
        for i in range(12)).replace(".", ","))


def test_minerals_are_drawn_too(clays):
    df = clays.canonical_df(keep=clays.unknown)
    fig = depth_profile(df, group_col="Membre", unit=clays.level_unit)
    assert {"Chlorite", "Illite", "Smectite", "δ¹³C", "Minerals (%)", "Isotopes (‰)", "Height (m)", "SAOM",
            "Craquelins"} <= set(texts(fig))
    corners = panel(fig, "Illite (%)").collections[0].get_paths()[0].vertices
    assert corners[:, 0].max() == 11.5


def test_only_columns_of_numbers_are_offered(clays):
    from geochem.diagrams.profile import profile_columns
    df = clays.canonical_df(keep=clays.unknown)
    assert profile_columns(df) == ["Chlorite (%)", "Illite (%)", "Smectite (%)", "d13C (‰)"]
    assert profile_columns(df.assign(La=3.0))[0] == "La"


def test_the_numbers_of_two_columns_do_not_touch(core):
    fig = depth_profile(core, elements=["Pb", "Zn", "SiO2"])
    fig.canvas.draw()
    for ax in fig.axes:
        frame = ax.get_window_extent()
        for tick in ax.xaxis.get_major_ticks():
            for label in (tick.label1, tick.label2):
                box = label.get_window_extent()
                assert box.x0 > frame.x0 and box.x1 < frame.x1


@pytest.mark.parametrize("header, title, family", [
    ("Illite (%)", "Illite", "Minerals (%)"), ("Quartz", "Quartz", "Minerals"), ("IS R0 [%]", "IS R0", "Other data (%)"),
    ("d13C (‰ VPDB)", "δ¹³C", "Isotopes (‰ VPDB)"), ("δ18O (‰)", "δ¹⁸O", "Isotopes (‰)"), ("delta15N", "δ¹⁵N", "Isotopes"),
    ("d13Corg (‰)", "δ¹³Corg", "Isotopes (‰)"), ("TOC (wt%)", "TOC", "Other data (wt%)"), ("SiO2", "SiO₂", "Oxides (wt%)")])
def test_headers_are_written_as_in_print(header, title, family):
    from geochem.diagrams.profile import _family, _title
    assert (_title(header), _family(header)) == (title, family)


@pytest.mark.parametrize("low, high", [(-27.2, -24.6), (0, 1), (3, 5.5), (12, 1394), (81, 90), (1e-4, 3e-3)])
def test_two_or_three_numbers_over_a_column(low, high):
    ax = panel(depth_profile(pd.DataFrame({"Depth": [1, 2, 3], "Pb": [low, high, low]})), "Pb")
    assert 2 <= len(ax.get_xticks()) <= 3
    assert ax.get_xticks()[0] <= low and ax.get_xticks()[-1] >= high


@pytest.mark.parametrize("value", [0, 5])
def test_an_element_that_does_not_vary(value):
    depth_profile(pd.DataFrame({"Depth": [1, 2, 3], "Pb": value})).canvas.draw()


def test_one_group_needs_no_legend(core):
    fig = customize(depth_profile(core.assign(Site="A"), group_col="Site"))
    assert not fig.legends and not any(ax.get_legend() for ax in fig.axes)


def test_the_title_in_a_band_keeps_its_style(core):
    from geochem.diagrams import tas
    fig = customize(tas(core.assign(Na2O=3.0, K2O=2.0)), title_fontsize=9, title_weight="bold", title_color="#123456",
                    band_color="#FBBA95")
    title = fig.axes[0].title
    assert (title.get_fontsize(), title.get_fontweight(), title.get_color()) == (9, "bold", "#123456")


def test_long_numbers_do_not_touch_on_the_scale():
    df = pd.DataFrame({"Depth": range(8), "Cu": [.020, .021, .022, .023, .024, .025, .026, .027]})
    fig = depth_profile(df)
    fig.draw_without_rendering()
    ax = next(a for a in fig.axes if a.get_label() == "Cu")
    boxes = sorted((t.get_window_extent() for t in ax.get_xticklabels() if t.get_text()), key=lambda b: b.x0)
    places = {round(b.y0): [] for b in boxes}
    for b in boxes:
        places[round(b.y0)].append(b)
    assert all(a.x1 < b.x0 for row in places.values() for a, b in zip(row, row[1:]))


# ── Units of the columns ──

def drawn_values(fig, element):
    dots, = [c for c in panel(fig, element).collections if isinstance(c, PathCollection)]
    return dots.get_offsets()[:, 0].tolist()


def test_elements_are_in_ppm_unless_told(core):
    fig = depth_profile(core, elements=["Pb", "Zn", "SiO2"])
    assert {"Oxides (wt%)", "Elements (ppm)"} <= set(texts(fig)) and fig._units == {"SiO2": "wt%", "Pb": "ppm", "Zn": "ppm"}


@pytest.mark.parametrize("unit, times", [
    ("ppb", 1000), ("µg/kg", 1000), ("mg/kg", 1), ("µg/g", 1), ("ug/g", 1), ("wt%", 1e-4), ("ppt", 1e6), ("mg/L", 1)])
def test_one_unit_for_every_element(core, unit, times):
    fig = depth_profile(core, elements=["Pb", "Zn", "SiO2", "eNd"], units=unit)
    assert f"Elements ({unit.replace('ug', 'µg')})" in texts(fig)
    assert {"Oxides (wt%)", "Isotopes"} <= set(texts(fig))              # these keep theirs
    assert drawn_values(fig, "Pb") == pytest.approx(list(core["Pb"] * times))
    assert drawn_values(fig, "SiO2") == pytest.approx(list(core["SiO2"]))
    low, high = panel(fig, "Pb").get_xlim()
    assert low < min(drawn_values(fig, "Pb")) and max(drawn_values(fig, "Pb")) < high


def test_columns_of_the_same_unit_are_side_by_side(core):
    df = core.assign(Hg=core["Pb"] / 1000, Cu=core["Zn"], MnO=0.1 + core["Depth"] / 100)
    fig = depth_profile(df, elements=["Hg", "Pb", "Cu", "MnO", "SiO2"], units={"Hg": "ppb", "MnO": "ppm"})
    names = [ax.get_label() for ax in fig.axes if ax.get_label() not in ("scale", "events")]
    headers = [t for t in texts(fig) if t.startswith(("Oxides", "Elements"))]
    assert sorted(headers) == ["Elements (ppb)", "Elements (ppm)", "Oxides (ppm)", "Oxides (wt%)"]
    assert set(names[:2]) == {"MnO", "SiO2"} and names[2:] in (["Hg", "Pb", "Cu"], ["Pb", "Cu", "Hg"], ["Hg", "Cu", "Pb"], ["Cu", "Pb", "Hg"])
    assert drawn_values(fig, "MnO") == pytest.approx(list(df["MnO"] * 1e4))


def test_the_area_and_the_curves_of_cores_are_in_the_unit(core):
    fig = depth_profile(core, elements=["Pb"], units="ppb")
    area, = [c for c in panel(fig, "Pb").collections if not isinstance(c, PathCollection)]
    assert area.get_paths()[0].vertices[:, 0].max() == pytest.approx(core["Pb"].max() * 1000)
    both = pd.concat([core.assign(Core="A"), core.assign(Core="B")])
    fig = depth_profile(both, group_col="Core", elements=["Pb"], units="ppb")
    curves = [li for li in panel(fig, "Pb").lines if li.get_label() == "_curve"]
    assert len(curves) == 2 and max(curves[0].get_xdata()) == pytest.approx(core["Pb"].max() * 1000)


def test_other_columns_keep_their_unit(core):
    df = core.assign(**{"Illite (%)": core["Pb"] / 10})
    fig = depth_profile(df, elements=["Pb", "Illite (%)"], units={"Illite (%)": "ppb", "Pb": "ppb", "Absent": "ppm"})
    assert {"Minerals (%)", "Elements (ppb)"} <= set(texts(fig))
    assert drawn_values(fig, "Illite (%)") == pytest.approx(list(df["Illite (%)"]))


@pytest.mark.parametrize("units", ["cm", {"Pb": "meters"}, "meq/L"])
def test_a_unit_that_is_none_is_said(core, units):
    with pytest.raises(ValueError, match="unit"):
        depth_profile(core, elements=["Pb"], units=units)


@pytest.mark.parametrize("header, row, unit", [
    ("Pb (mg/kg)", "", "mg/kg"), ("Pb [µg/g]", "", "µg/g"), ("Pb (ug/g)", "", "µg/g"), ("Pb_mg_per_kg", "", "mg/kg"),
    ("Pb ppb", "", "ppb"), ("Pb (ng g-1)", "", "ng/g"), ("Pb (mg·kg⁻¹)", "", "mg/kg"), ("Pb [g kg−1]", "", "g/kg"), ("Pb", "", "ppm"), ("Pb (%)", "", "wt%"), ("Pb (µg/L)", "", "µg/L"),
    ("Pb", ",mg/kg\n", "mg/kg"), ("Pb", ",ppb\n", "ppb"), ("Pb", ",µg g⁻¹\n", "µg/g"), ("PbO (%)", "", None)])
def test_the_unit_of_the_file_as_it_writes_it(tmp_path, header, row, unit):
    data = write(tmp_path, f"Depth (cm),{header}\n{row}1.5,20\n2.5,30\n3.5,50\n")
    assert data.shown_units.get("Pb") == unit


def test_the_unit_of_a_column_read_otherwise(tmp_path):
    data = write(tmp_path, "Depth (cm),Pb (mg/kg),Zn,SiO2\n1.5,20,1,50\n2.5,30,2,51\n3.5,50,3,52\n")
    assert data.shown_units == {"Pb": "mg/kg", "Zn": "ppm", "SiO2": "wt%"}
    assert data.read_as({"Pb (mg/kg)": ("Pb", "ppb"), "Zn": ("Zn", "ppb")}).shown_units == {"Pb": "ppb", "Zn": "ppb", "SiO2": "wt%"}


def test_the_values_of_the_file_are_found_again(tmp_path):
    data = write(tmp_path, "Depth (cm),Hg (ng/g),Fe (%),Ca (mmol/L)\n1,20,2,1\n2,30,2.5,2\n3,50,3,3\n")
    fig = depth_profile(data.canonical_df(), elements=["Hg", "Fe", "Ca"], units=data.shown_units)
    assert drawn_values(fig, "Hg") == pytest.approx([20, 30, 50]) and drawn_values(fig, "Fe") == pytest.approx([2, 2.5, 3])
    assert drawn_values(fig, "Ca") == pytest.approx([1, 2, 3])
    assert {"Elements (ng/g)", "Elements (wt%)", "Elements (mmol/L)"} <= set(texts(fig))
