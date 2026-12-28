"""Sand, silt and clay: names of Folk and of the USDA. The values are invented."""
import matplotlib
matplotlib.use("Agg")
from matplotlib.path import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from geochem.calculated import calculated
from geochem.diagrams import folk_texture, usda_texture
from geochem.diagrams.auto import auto_plot_all
import geochem
from geochem.texture import FOLK, USDA, folk_name, grain_shares, usda_name


@pytest.fixture(autouse=True)
def close():
    yield
    plt.close("all")


@pytest.mark.parametrize("shares, folk, usda", [          # sand, silt, clay
    ((95, 3, 2), "Sand", "Sand"), ((60, 35, 5), "Silty sand", "Sandy loam"), ((60, 20, 20), "Muddy sand", "Sandy clay loam"),
    ((55, 5, 40), "Clayey sand", "Sandy clay"), ((30, 60, 10), "Sandy silt", "Silt loam"), ((40, 40, 20), "Sandy mud", "Loam"),
    ((30, 10, 60), "Sandy clay", "Clay"), ((5, 90, 5), "Silt", "Silt"), ((5, 50, 45), "Mud", "Silty clay"), ((2, 8, 90), "Clay", "Clay"),
    ((82, 12, 6), "Muddy sand", "Loamy sand"), ((30, 40, 30), "Sandy mud", "Clay loam"), ((10, 60, 30), "Sandy mud", "Silty clay loam"),
])
def test_names(shares, folk, usda):
    one = [pd.Series([float(v)]) for v in shares]
    assert folk_name(*one)[0] == folk and usda_name(*one)[0] == usda


@pytest.mark.parametrize("fields, name", [(FOLK, folk_name), (USDA, usda_name)])
def test_each_name_is_the_field_where_the_point_falls(fields, name):
    sand, silt, clay = np.random.default_rng(3).dirichlet([1, 1, 1], 4000).T * 100
    names = name(*map(pd.Series, (sand, silt, clay)))
    assert names.notna().all() and set(names) == set(fields)
    for field, corners in fields.items():
        inside = Path([c[:2] for c in corners] + [corners[0][:2]]).contains_points(np.column_stack([sand, silt]))
        assert (inside == (names == field)).mean() > 0.999, field


@pytest.mark.parametrize("columns, times", [
    (["Sand (%)", "Silt (%)", "Clay (%)"], 1), (["Percent_Sand", "Percent_Silt", "Percent_Clay"], 1), (["% sable", "% limon", "% argile"], 1),
    (["Sables", "Limons", "Argiles"], 10), (["sand", "silt", "clay"], 0.01), (["Sand (2-0.05 mm)", "Silt_pct", "Clay (<2 µm) %"], 1),
])
def test_columns(columns, times):
    df = pd.DataFrame(np.array([[60, 30, 10], [20, 50, 30]]) * times, columns=columns)
    assert np.allclose(np.column_stack(grain_shares(df)), [[60, 30, 10], [20, 50, 30]])


def test_fractions_of_a_french_soil_laboratory():
    df = pd.DataFrame({"Argile (g/kg)": [200], "Limons fins": [150], "Limons grossiers": [250], "Sables fins": [300], "Sables grossiers": [100]})
    assert [v[0] for v in grain_shares(df)] == [40, 40, 20]


def test_gravel_is_left_out_and_bad_rows_are_not_drawn():
    df = pd.DataFrame({"Gravel": [20, 0, 0, 0.], "Sand": [40, 1, 30, 50], "Silt": [30, 1, 30, None], "Clay": [10, 1, 40, 50]})
    sand, silt, clay = grain_shares(df)
    assert sand[0] == 50 and silt[0] == 37.5 and sand.isna().tolist() == [False, True, False, True]


@pytest.mark.parametrize("df", [pd.DataFrame({"Sand (%)": [50], "Clay (%)": [50]}), pd.DataFrame({"Sand": [3], "Silt": [4], "Clay": [5]}),
                                pd.DataFrame({"Sand": ["yes"], "Silt": ["no"], "Clay": ["no"]})])
def test_what_is_no_grain_size(df):
    with pytest.raises(ValueError):
        grain_shares(df)
    assert calculated(df).empty


@pytest.mark.parametrize("draw, title", [(folk_texture, "Folk"), (usda_texture, "USDA")])
def test_figures(draw, title):
    df = pd.DataFrame({"Sand": [60, 20, 5.], "Silt": [30, 50, 90.], "Clay": [10, 30, 5.], "Site": ["a", "b", "a"]})
    ax = draw(df, group_col="Site").axes[0]
    assert title in ax.get_title() and [t.get_text() for t in ax.get_legend().get_texts()] == ["a", "b"]
    assert {t.get_text().replace("\n", " ") for t in ax.texts} >= set(FOLK if title == "Folk" else USDA)


def test_names_in_the_calculated_table():
    df = pd.DataFrame({"Sand": [60.], "Silt": [30.], "Clay": [10.]})
    assert calculated(df).iloc[0].to_dict() == {"Texture (Folk)": "Silty sand", "Texture (USDA)": "Sandy loam"}


def test_the_automatic_report_draws_them(tmp_path):
    path = tmp_path / "grains.csv"
    path.write_text("Sample,Site,Sand (%),Silt (%),Clay (%),Zr ppm\na,x,60,30,10,100\nb,y,20,50,30,200\n")
    saved = auto_plot_all(geochem.load(path), tmp_path / "out", group_col="Site", formats=("png",))
    assert {"folk_texture", "usda_texture"} <= {p.name for p in saved}
