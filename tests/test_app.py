"""L'application s'affiche, catégorie par catégorie."""
import json

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

import geochem
from geochem.naming import NAMES

# figures que permet examples/sample_data.csv (pas de rapports Pb-Pb)
FIGURES = {"Classification des roches": 11, "Graphique au choix": 2, "Évolution du magma": 3, "Terres rares et multi-éléments": 6,
           "Source du magma": 5, "Contexte tectonique": 3, "Datation": 2, "Fertilité et gisements": 4, "Altération et roches sédimentaires": 3,
           "Statistiques": 8}


@pytest.fixture(scope="module")
def app():
    return AppTest.from_file("../app.py", default_timeout=60).run()


def color_by(app):
    return next(s for s in app.sidebar.selectbox if s.label == "Colorer par")


@pytest.mark.parametrize("category, figures", FIGURES.items())
def test_each_category_draws_the_example(app, category, figures):
    app.radio[0].set_value(category).run()
    assert not app.exception
    # "imgs" jusqu'à Streamlit 1.5x, "image" ensuite
    assert len([*app.get("image"), *app.get("imgs")]) == figures


def test_default_colors_match_the_diagrams(app):
    app.radio[0].set_value("Classification des roches").run()
    colors = {p.key: p.value for p in app.sidebar.color_picker}
    # ordre alphabétique des groupes, comme dans les figures
    assert colors["s_col_Andesite"] == "#000000"
    assert colors["s_col_Basalt"] == "#E69F00"


def test_app_works_without_groups(app):
    color_by(app).set_value("(aucun)").run()
    assert not app.exception
    assert app.subheader


def test_download_names_survive_the_browser(app):
    app.radio[0].set_value("Évolution du magma").run()
    # un indice (₂) dans l'en-tête HTTP, et le fichier s'appelle « download »
    urls = [b.proto.id for b in app.get("download_button")]
    assert any("dl_Harker_oxydes_vs_SiO2_pdf" in u for u in urls)
    assert all(u.isascii() for u in urls)


def test_zircon_example_opens_on_the_zircon_diagrams():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.sidebar.selectbox(key="example").set_value("Zircons d'Alaska (USGS)").run()
    assert not app.exception
    assert app.radio[0].value == "Fertilité et gisements"
    assert color_by(app).value == "Période"
    drawn = {h.value for h in app.subheader}
    assert {NAMES["Fertilité du magma (zircon, Lu et al. 2016)"].name, NAMES["Oxybarométrie et température (zircon)"].name} <= drawn


@pytest.mark.parametrize("name, group", [
    ("Grand Canyon", "Group"), ("Arizona", "Rock_type"), ("Ophiolite d'Oman", "Rock_type")])
def test_published_examples(name, group):
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.sidebar.selectbox(key="example").set_value(name).run()
    assert not app.exception and color_by(app).value == group
    assert any("doi.org" in c.value for c in app.sidebar.caption)


def test_unavailable_diagrams_are_listed_once(app):
    app.radio[0].set_value("Fertilité et gisements").run()
    assert NAMES["Fertilité du magma (zircon, Lu et al. 2016)"].name not in {h.value for h in app.subheader}
    assert any("Fertilité du magma (zircon, Lu et al. 2016)" in c.value for c in app.caption)


def test_all_figures_in_one_zip():
    app = AppTest.from_file("../app.py", default_timeout=180).run()
    app.button(key="make_zip").click().run()
    assert not app.exception
    [z] = [b for b in app.get("download_button") if "ZIP" in b.proto.label]
    assert z.proto.url and not z.proto.deferred_file_id
    # les roches totales donnent tout sauf les figures du zircon
    assert any("53 figures" in s.value for s in app.success)


def widget(app, kind, label):
    return next(w for w in app.sidebar.get(kind) if w.label == label)


def test_palette_fill_and_shape_for_all_groups():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    widget(app, "selectbox", "Palette").set_value("Tol bright")
    widget(app, "selectbox", "Remplissage").set_value("○ Vide")
    widget(app, "selectbox", "Formes").set_value("■ Carré").run()
    assert not app.exception
    assert "#4477AA" in {c.value for c in app.sidebar.color_picker}
    shapes = [s.value for s in app.sidebar.selectbox if s.label == "Forme"]
    fills = [s.value for s in app.sidebar.selectbox if s.label == "Intérieur"]
    assert len(shapes) == 4 and set(shapes) == {"■ Carré"} and set(fills) == {"○ Vide"}


def test_size_and_opacity_by_group_and_symbol_panel():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    before = len([s for s in app.sidebar.slider if s.label.startswith("Taille ")])
    widget(app, "checkbox", "Taille et opacité par groupe").check()
    widget(app, "toggle", "Voir tous les symboles").set_value(True).run()
    assert not app.exception
    after = [s for s in app.sidebar.slider if s.label.startswith("Taille ")]
    assert len(after) == before + 4


def test_ungrouped_points_can_be_open():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    color_by(app).set_value("(aucun)").run()
    widget(app, "selectbox", "Remplissage").set_value("◎ Anneau")
    widget(app, "selectbox", "Forme").set_value("★ Étoile").run()
    assert not app.exception and app.subheader


def settings(app):
    return {k: v for k, v in app.session_state._state.filtered_state.items() if k.startswith("s_")}


def test_settings_come_back_in_another_session():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    widget(app, "selectbox", "Palette").set_value("Tol bright")
    widget(app, "slider", "Taille").set_value(90).run()
    app.sidebar.color_picker[0].set_value("#123456").run()
    saved = json.loads(json.dumps(settings(app)))

    other = AppTest.from_file("../app.py", default_timeout=120)
    other.session_state["_restore"] = saved
    other.run()
    assert not other.exception and not other.warning
    assert widget(other, "slider", "Taille").value == 90
    assert widget(other, "selectbox", "Palette").value == "Tol bright"
    assert other.sidebar.color_picker[0].value == "#123456"
    assert settings(other) == saved


def test_a_damaged_settings_file_changes_nothing():
    app = AppTest.from_file("../app.py", default_timeout=120)
    app.session_state["_restore"] = {"s_size": "grand", "s_palette": "inconnue", "s_col_Basalt": "rouge",
                                     "s_alpha": 12, "s_group": "Colonne absente", "make_zip": True}
    app.run()
    assert not app.exception
    assert widget(app, "slider", "Taille").value == 50
    assert widget(app, "selectbox", "Palette").value == "Okabe-Ito"
    assert color_by(app).value == "Rock_type"


def test_elements_of_the_statistics():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.radio[0].set_value("Statistiques").run()
    app.multiselect(key="s_elements").set_value(["Sr", "Y", "La"]).run()
    assert not app.exception
    assert len([*app.get("image"), *app.get("imgs")]) == FIGURES["Statistiques"]


def test_naming_the_points():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    widget(app, "checkbox", "Nommer les points").check().run()
    assert not app.exception
    names = widget(app, "multiselect", "Lesquels (vide : tous)")
    assert "GE-01" in names.options
    names.set_value(["GE-01"]).run()
    assert not app.exception


@pytest.mark.skipif(not hasattr(AppTest, "file_uploader"), reason="needs a newer streamlit")
def test_the_app_says_what_was_left_out_of_the_file():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    table = ("Analyte Symbol,SiO2,Na2O,K2O\nUnit Symbol,%,%,%\nDetection Limit,0.01,0.01,0.01\n"
             "R1,55.1,3.2,<0.01\nR2,61.3,3.5,2.1\n")
    app.file_uploader[0].upload("labo.csv", table.encode(), "text/csv").run()
    assert not app.exception
    shown = " ".join(i.value for i in app.info)
    assert "Detection Limit" in shown and "limite de détection" in shown


def test_initial_ratios_in_the_app():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.selectbox(key="example").set_value("Grand Canyon").run()
    way = app.selectbox(key="age_way")
    assert way.options == ["Tels quels", "À un âge donné"]          # no Age column
    way.set_value("À un âge donné").run()
    app.number_input(key="age_ma").set_value(1750.0).run()
    app.radio[0].set_value("Source du magma").run()
    assert not app.exception and NAMES["Sr-Nd"].name in [h.value for h in app.subheader]


def test_another_normalization_in_the_app():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    box = app.selectbox(key="norm_ree_normalized")
    assert "NASC, Gromet et al. (1984)" in box.options
    box.set_value("NASC_Gromet1984").run()
    app.radio[0].set_value("Terres rares et multi-éléments").run()
    assert not app.exception and NAMES["Terres rares, autre normalisation"].name in [h.value for h in app.subheader]


def test_isochrons_in_the_app():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.selectbox(key="example").set_value("Isochrones d'Arizona").run()
    assert not app.exception and NAMES["Isochrone Rb-Sr"].name in [h.value for h in app.subheader]
    box = next(b for b in app.checkbox if b.label == "Une isochrone par groupe")
    assert box.value is True
    box.uncheck().run()
    assert not app.exception and NAMES["Isochrone Rb-Sr"].name in [h.value for h in app.subheader]



def test_the_reference_materials_can_leave_the_figures_of_the_app(tmp_path, monkeypatch):
    import streamlit
    lab = tmp_path / "lab.csv"
    lab.write_text("Sample,Rock_type,SiO2,La,Ce,Nd,Sr\nNIST612_1,,72,36,38,35,78\nA,Granite,70,30,60,25,300\n"
                   "B,Granite,71,31,62,26,310\nC,Granite,72,32,64,27,320\n")
    load = geochem.load
    monkeypatch.setattr(geochem, "load", lambda *args: load(lab))
    streamlit.cache_data.clear()
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    box = next(c for c in app.checkbox if "matériaux de référence" in c.label)
    assert "NIST SRM 612 (1)" in box.help and box.value is False
    box.check().run()
    app.radio[0].set_value("Qualité des mesures").run()
    assert not app.exception and [h.value for h in app.subheader] == [NAMES["Matériaux de référence"].name]
    streamlit.cache_data.clear()


def test_axes_are_typed(app):
    app.radio[0].set_value("Graphique au choix").run()
    next(t for t in app.text_input if t.label == "Axe Y").set_value("(La/Yb)N").run()
    assert not app.exception and not app.warning
    next(t for t in app.text_input if t.label == "Axe Y").set_value("La/Zz").run()
    assert not app.exception and "Zz" in " ".join(str(m.value) for m in (*app.warning, *app.info, *app.markdown, *app.caption))


# ── Correction des colonnes ──

newer = pytest.mark.skipif(not hasattr(AppTest, "file_uploader"), reason="needs a newer streamlit")
SPANISH = "Sample,Zircono,SiO2,MgO,Sodio,Potasio\nA,90,50,5,2,1\nB,80,60,3,3,2\nC,70,70,2,4,3\n"


def opened(text, name="labo.csv"):
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.file_uploader[0].upload(name, text.encode(), "text/csv").run()
    assert not app.exception
    return app


def correct(app, changes):
    """{en-tête: {"Lue comme": nom, "Changer l'unité": unité}}, comme si on modifiait les cases du tableau.

    À faire en dernier : avant Streamlit 1.69, AppTest oublie ces cases au run() suivant (un navigateur les renvoie).
    """
    [editor] = [d for d in app.dataframe if "Lue comme" in d.value]
    headers = list(editor.value["Colonne du fichier"])
    app.session_state[editor.key] = {"edited_rows": {headers.index(raw): cells for raw, cells in changes.items()},
                                     "added_rows": [], "deleted_rows": []}
    return app.run()


def shown_figures(app):
    assert not app.exception
    keys = {said.name: key for key, said in NAMES.items()}
    return {keys[h.value] for h in app.subheader}


def figures(app, category):
    return shown_figures(app.radio[0].set_value(category).run())


@newer
def test_a_corrected_column_reaches_the_figures():
    app = opened(SPANISH)
    assert "TAS" not in figures(app, "Classification des roches")
    correct(app, {"Sodio": {"Lue comme": "Na2O"}, "Potasio": {"Lue comme": "K2O"}})
    assert "TAS" in shown_figures(app)
    assert any("5/6 colonnes reconnues" in c.value for c in app.caption)


@newer
def test_a_corrected_unit_reaches_the_figures(monkeypatch):
    app = opened("Sample,SiO2,MgO,Sr (ppm)\nA,50,5,1000\nB,60,3,2000\nC,70,2,3000\n")
    seen = []
    clean = geochem.quality.clean
    monkeypatch.setattr(geochem.quality, "clean", lambda df, **kw: seen.append(df["Sr"].tolist()) or clean(df, **kw))
    widget(app, "checkbox", "Activer le filtrage des valeurs bizarres").check().run()
    correct(app, {"Sr (ppm)": {"Changer l'unité": "ppb"}})
    assert not app.exception and seen[0] == [1000, 2000, 3000] and seen[-1] == [1, 2, 3]


def test_a_column_left_out_and_the_automatic_reading_back():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    assert "TAS" in figures(app, "Classification des roches")
    correct(app, {"K2O": {"Lue comme": "Pas lue"}})
    assert "TAS" not in shown_figures(app)
    app.button(key="automatic_reading").click().run()
    assert "TAS" in shown_figures(app)
    assert not [b for b in app.button if b.key == "automatic_reading"]


def test_the_corrections_of_a_table_stay_on_it():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    correct(app, {"K2O": {"Lue comme": "Pas lue"}})
    app.selectbox(key="example").set_value("Grand Canyon").run()
    assert "TAS" in figures(app, "Classification des roches")


def test_a_correction_that_an_example_cannot_take_is_refused():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    app.selectbox(key="example").set_value("Zircons d'Alaska (USGS)").run()
    before = figures(app, "Fertilité et gisements")
    correct(app, {"Excluded_median": {"Lue comme": "Zr"}})
    assert any("Excluded_median" in e.value for e in app.error)
    assert shown_figures(app) == before


def test_every_column_can_be_left_out():
    app = AppTest.from_file("../app.py", default_timeout=120).run()
    [editor] = [d for d in app.dataframe if "Lue comme" in d.value]
    correct(app, {raw: {"Lue comme": "Pas lue"} for raw in editor.value["Colonne du fichier"]})
    assert not app.exception and app.button(key="automatic_reading")


@newer
def test_a_correction_without_effect_is_said():
    app = correct(opened(SPANISH), {"Sample": {"Changer l'unité": "ppm"}, "Sodio": {"Lue comme": "Na2O"}})
    [said] = [c.value for c in app.caption if "Sans effet" in c.value]
    assert "Sample" in said and "Sodio" not in said


@newer
def test_one_unit_for_all_the_columns_that_have_none():
    text = "Sample,As [75],Cd [111],Pb [208]\nsoil 1,2.5,0.3,14\nsoil 2,3.5,0.4,16\nsoil 3,1.5,0.2,12\n"
    app = opened(text)
    assert "ACP (biplot)" not in figures(app, "Statistiques")
    unit = lambda: next(s for s in app.selectbox if s.label == "Unité des 3 colonnes qui n'en ont pas")
    unit().set_value("ppb").run()
    assert "ACP (biplot)" in figures(app, "Statistiques")
    assert any("lue comme As, en ppb" in s.value for s in app.success)
    # une ligne modifiée passe avant
    correct(app, {"As [75]": {"Lue comme": "As", "Changer l'unité": "ppm"}})
    assert any("lue comme As, en ppm" in s.value and "lue comme Pb, en ppb" in s.value for s in app.success)


@newer
def test_the_unit_shown_can_be_chosen_for_another_name():
    app = opened("Sample,Ba,MgO\nA,500000,5\nB,600000,3\nC,700000,2\n")
    correct(app, {"Ba": {"Lue comme": "SiO2"}})
    assert any("lue comme SiO2, en wt%" in s.value for s in app.success)
    correct(app, {"Ba": {"Lue comme": "SiO2", "Changer l'unité": "ppm"}})
    assert any("lue comme SiO2, en ppm" in s.value for s in app.success)


@newer
def test_the_table_says_what_is_read_before_any_change():
    app = opened("Sample,Zircono,SiO2\nA,90,50\nB,80,60\nC,70,70\n")
    [shown] = [d.value for d in app.dataframe if "Lue comme" in d.value]
    assert shown["Lue comme"].tolist() == ["Sample", "Pas lue", "SiO2"]
    assert shown["Unité lue"].tolist() == ["", "", "wt%"]
    # l'unité déjà lue reste un vrai choix : une case ne change que si sa valeur change
    assert set(shown["Changer l'unité"]) == {"Automatique"}


@newer
def test_a_unit_is_enough_for_an_element_that_had_none():
    app = opened("Sample,As [75],Cd [111],Pb [208]\nsoil 1,2.5,0.3,14\nsoil 2,3.5,0.4,16\nsoil 3,1.5,0.2,12\n")
    correct(app, {"As [75]": {"Changer l'unité": "ppb"}})
    assert any(s.value == "« As [75] » : lue comme As, en ppb" for s in app.success)


@newer
def test_a_table_of_waters_opens_on_the_figures_of_waters():
    app = opened("Sample,Cr (µg/L),Ni (µg/L),As (µg/L)\nw1,1.5,3,12\nw2,2,4,8\nw3,1,2,5\n")
    assert next(r for r in app.radio if r.label == "Catégorie").value == "Environnement : eaux"
