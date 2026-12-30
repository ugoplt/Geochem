"""
What both interfaces (app.py and web/) offer: the diagrams, and the French names of the options.
"""
import re
import unicodedata

import pandas as pd

from .aliases import ALIASES
from .diagrams import (
    harker, tas, afm, k2o_sio2, anorthite_alkali, shand,
    ree_pattern, ree_normalized, la_yb_yb, eu_anomaly,
    spider_pm, spider_morb, spider_normalized,
    nb_y_zr_y, zr_ti, th_yb_nb_yb, la_yb_nb_yb, cr_ni, zr_nb,
    granite_rb_ynb, granite_nb_y, granite_rb_ybta, granite_ta_yb,
    sr_nd, pb_pb, rb_sr_isochron, sm_nd_isochron, lu_hf_isochron, re_os_isochron, molybdenite_isochron, concordia_wetherill, concordia_tera_wasserburg, age_spectrum, hf_age,
    sr_y, la_yb, fertility_crossplot, zircon_fertility, zircon_redox,
    apatite_source, apatite_deposit, apatite_porphyry, apatite_halogens,
    stable_water, carbon_oxygen, sulfur, mercury,
    argon_spectrum, argon_isochron, al_mg_isochron, cooling_path, age_profile, oxygen_three, oxygen_excess, water_hydrogen,
    source_rock, hydrogen_tmax, hydrogen_oxygen, carbon_nitrogen, carbon_sulfur,
    zircon_saturation, apatite_saturation, amphibole_pt, clinopyroxene_t, garnet_biotite,
    clinopyroxene_liquid_pt, two_pyroxene_pt, olivine_liquid_t, plagioclase_liquid_t, plagioclase_water, rhodes, mantle_melting, olivine_diffusion,
    boxplot, violin, histogram, correlation_heatmap,
    scatter_matrix, pca_biplot, dendrogram, density_scatter,
    measured_vs_recommended, session_drift, depth_profile, strat_log, xy, ternary,
    feldspar, pyroxene, olivine, spinel_trivalent, spinel_cr_mg, garnet, amphibole, dark_mica, white_mica, sulfides,
    a_cn_k, alteration_box, herron, pettijohn, folk_texture, usda_texture, grain_curves, grain_cumulative, grain_sorting, sample_map, weighted_mean_age, laser_signal, miyashiro, fe_number, ti_v, jensen, norm_basalt, norm_minerals,
    enrichment_factor, geoaccumulation, contamination, sediment_quality, piper, schoeller, gibbs, ionic_balance, drinking_water,
)
from .recognizer import ISOTOPES, MAJOR_OXIDES, METADATA, REE, TRACES

# By what each figure is for, not by what it is drawn with. The order is that of the list.
# name: (function, family, arguments)
DIAGRAMS = {
    "TAS":                                         (tas, "Classification des roches", {}),
    "K₂O vs SiO₂":                                 (k2o_sio2, "Classification des roches", {}),
    "Zr/TiO₂ vs Nb/Y":                             (zr_ti, "Classification des roches", {}),
    "AFM":                                         (afm, "Classification des roches", {}),
    "Indice de Shand":                             (shand, "Classification des roches", {}),
    "MALI (Frost 2001)":                           (anorthite_alkali, "Classification des roches", {}),

    "Tholéiitique ou calco-alcalin (Miyashiro)":   (miyashiro, "Classification des roches", {}),
    "Ferreux ou magnésien (Frost)":                (fe_number, "Classification des roches", {}),
    "Volcanites, cations (Jensen)":                (jensen, "Classification des roches", {}),
    "Basaltes normatifs (Ne-Ol-Di-Hy-Q)":          (norm_basalt, "Classification des roches", {}),
    "Minéraux normatifs (CIPW)":                   (norm_minerals, "Classification des roches", {}),

    "Deux axes au choix":                          (xy, "Graphique au choix", {}),
    "Triangle au choix":                           (ternary, "Graphique au choix", {}),

    "Harker (oxydes vs SiO₂)":                     (harker, "Évolution du magma", {}),
    "Cr vs Ni":                                    (cr_ni, "Évolution du magma", {}),
    "Anomalie en Eu":                              (eu_anomaly, "Évolution du magma", {}),

    "Terres rares, chondrite (McDonough & Sun)":   (ree_pattern, "Terres rares et multi-éléments", {"normalization": "mcdonough1995"}),
    "Terres rares, chondrite (Boynton)":           (ree_pattern, "Terres rares et multi-éléments", {"normalization": "boynton1984"}),
    "Terres rares, autre normalisation":           (ree_normalized, "Terres rares et multi-éléments", {}),
    "Spider, manteau primitif":                    (spider_pm, "Terres rares et multi-éléments", {}),
    "Spider, N-MORB":                              (spider_morb, "Terres rares et multi-éléments", {}),
    "Spider, autre normalisation":                 (spider_normalized, "Terres rares et multi-éléments", {}),

    "Sr-Nd":                                       (sr_nd, "Source du magma", {}),
    "Pb-Pb":                                       (pb_pb, "Source du magma", {}),
    "Manteau ou croûte recyclée (εHf, âge)":       (hf_age, "Source du magma", {}),
    "La/Yb vs Nb/Yb":                              (la_yb_nb_yb, "Source du magma", {}),
    "Nb/Y vs Zr/Y":                                (nb_y_zr_y, "Source du magma", {}),
    "Zr vs Nb":                                    (zr_nb, "Source du magma", {}),
    "(La/Yb)N vs YbN":                             (la_yb_yb, "Source du magma", {}),

    "Th/Yb vs Nb/Yb (Pearce)":                     (th_yb_nb_yb, "Contexte tectonique", {}),
    "Contexte des basaltes (Ti, V)":               (ti_v, "Contexte tectonique", {}),
    "Contexte des granites (Rb, Y + Nb)":          (granite_rb_ynb, "Contexte tectonique", {}),
    "Contexte des granites (Nb, Y)":               (granite_nb_y, "Contexte tectonique", {}),
    "Contexte des granites (Rb, Yb + Ta)":         (granite_rb_ybta, "Contexte tectonique", {}),
    "Contexte des granites (Ta, Yb)":              (granite_ta_yb, "Contexte tectonique", {}),

    "Concordia U-Pb (Wetherill)":                  (concordia_wetherill, "Datation", {}),
    "Concordia U-Pb (Tera-Wasserburg)":            (concordia_tera_wasserburg, "Datation", {}),
    "Spectre d'âges U-Pb (zircons détritiques)":   (age_spectrum, "Datation", {}),
    "Âge moyen pondéré":                           (weighted_mean_age, "Datation", {}),
    "Isochrone Rb-Sr":                             (rb_sr_isochron, "Datation", {}),
    "Isochrone Sm-Nd":                             (sm_nd_isochron, "Datation", {}),
    "Isochrone Lu-Hf":                             (lu_hf_isochron, "Datation", {}),
    "Isochrone Re-Os":                             (re_os_isochron, "Datation", {}),
    "Isochrone Re-Os (molybdénite)":               (molybdenite_isochron, "Datation", {}),
    "Ar-Ar, spectre par paliers":                  (argon_spectrum, "Datation", {}),
    "Ar-Ar, isochrone inverse":                    (argon_isochron, "Datation", {}),
    "Al-Mg, isochrone (chondres, CAI)":            (al_mg_isochron, "Datation", {}),

    "Eaux (δ¹⁸O, δD)":                             (stable_water, "Isotopes stables", {}),
    "Carbonates (δ¹³C, δ¹⁸O)":                     (carbon_oxygen, "Isotopes stables", {}),
    "Soufre (δ³⁴S)":                               (sulfur, "Isotopes stables", {}),
    "Mercure (Δ¹⁹⁹Hg, δ²⁰²Hg)":                    (mercury, "Isotopes stables", {}),
    "Oxygène triple (δ¹⁷O, δ¹⁸O)":                 (oxygen_three, "Isotopes stables", {}),
    "Oxygène triple (Δ¹⁷O, Mg#)":                  (oxygen_excess, "Isotopes stables", {}),
    "Hydrogène et eau (δD, H₂O)":                  (water_hydrogen, "Isotopes stables", {}),

    "Saturation en zircon (Zr, M)":                (zircon_saturation, "Températures et pressions", {}),
    "Saturation en apatite (P₂O₅, SiO₂)":          (apatite_saturation, "Températures et pressions", {}),
    "Pression et température (amphibole)":         (amphibole_pt, "Températures et pressions", {}),
    "Température (clinopyroxène)":                 (clinopyroxene_t, "Températures et pressions", {}),
    "Température (grenat et biotite)":             (garnet_biotite, "Températures et pressions", {}),
    "Pression et température (deux pyroxènes)":     (two_pyroxene_pt, "Températures et pressions", {}),
    "Pression et température (clinopyroxène et liquide)": (clinopyroxene_liquid_pt, "Températures et pressions", {}),
    "Température (olivine et liquide)":            (olivine_liquid_t, "Températures et pressions", {}),
    "Température (plagioclase et liquide)":        (plagioclase_liquid_t, "Températures et pressions", {}),
    "Eau du magma (plagioclase et liquide)":       (plagioclase_water, "Températures et pressions", {}),
    "Équilibre du cristal et du liquide (Rhodes)": (rhodes, "Températures et pressions", {}),
    "Fusion du manteau (Lee, Plank et Forsyth)":   (mantle_melting, "Températures et pressions", {}),
    "Durée de diffusion (olivine)":                (olivine_diffusion, "Températures et pressions", {}),
    "Refroidissement (âges, fermeture)":           (cooling_path, "Températures et pressions", {}),
    "Profil d'âge dans un cristal":                (age_profile, "Températures et pressions", {}),

    "Sr/Y vs Y":                                   (sr_y, "Fertilité et gisements", {}),
    "(La/Yb)N vs Y":                               (la_yb, "Fertilité et gisements", {}),
    "Sr/Y vs (La/Yb)N":                            (fertility_crossplot, "Fertilité et gisements", {}),
    "Altération hydrothermale (AI, CCPI)":         (alteration_box, "Fertilité et gisements", {}),
    "Fertilité du magma (zircon, Lu et al. 2016)": (zircon_fertility, "Fertilité et gisements", {}),
    "Oxybarométrie et température (zircon)":       (zircon_redox, "Fertilité et gisements", {}),
    "Roche ou gisement (apatite)":                 (apatite_source, "Fertilité et gisements", {}),
    "Type de gisement (apatite)":                  (apatite_deposit, "Fertilité et gisements", {}),
    "Porphyre ou skarn (apatite)":                 (apatite_porphyry, "Fertilité et gisements", {}),
    "Halogènes F-Cl-OH (apatite)":                 (apatite_halogens, "Fertilité et gisements", {}),

    "Nom des feldspaths (An-Ab-Or)":               (feldspar, "Minéraux (microsonde)", {}),
    "Nom des pyroxènes (En-Fs-Wo)":                (pyroxene, "Minéraux (microsonde)", {}),
    "Olivines (NiO, forstérite)":                  (olivine, "Minéraux (microsonde)", {}),
    "Nom des spinelles (Cr-Al-Fe³⁺)":              (spinel_trivalent, "Minéraux (microsonde)", {}),
    "Spinelles (Cr#, Mg#)":                        (spinel_cr_mg, "Minéraux (microsonde)", {}),
    "Grenats (pyrope, almandin, grossulaire)":     (garnet, "Minéraux (microsonde)", {}),
    "Nom des amphiboles calciques (Si, Mg#)":      (amphibole, "Minéraux (microsonde)", {}),
    "Micas noirs (phlogopite, annite)":            (dark_mica, "Minéraux (microsonde)", {}),
    "Micas blancs (phengite, paragonite)":         (white_mica, "Minéraux (microsonde)", {}),
    "Sulfures (Cu-Fe-S)":                          (sulfides, "Minéraux (microsonde)", {}),

    "Altération météorique (A-CN-K, CIA)":         (a_cn_k, "Altération et roches sédimentaires", {}),
    "Grès et argilites (Herron)":                  (herron, "Altération et roches sédimentaires", {}),
    "Grès (Pettijohn)":                            (pettijohn, "Altération et roches sédimentaires", {}),
    "Courbes granulométriques":                    (grain_curves, "Altération et roches sédimentaires", {}),
    "Granulométrie cumulée":                       (grain_cumulative, "Altération et roches sédimentaires", {}),
    "Taille et tri des grains (Folk et Ward)":     (grain_sorting, "Altération et roches sédimentaires", {}),
    "Texture des sédiments (Folk)":                (folk_texture, "Altération et roches sédimentaires", {}),

    "Potentiel pétrolier (S2, COT)":                         (source_rock, "Matière organique", {}),
    "Type et maturité de la matière organique (HI, Tmax)":   (hydrogen_tmax, "Matière organique", {}),
    "Type de matière organique (HI, OI)":                    (hydrogen_oxygen, "Matière organique", {}),
    "Source de la matière organique (C/N, δ¹³C)":            (carbon_nitrogen, "Matière organique", {}),
    "Soufre et carbone organique (S, COT)":                  (carbon_sulfur, "Matière organique", {}),

    "Carte des échantillons":                      (sample_map, "Carte", {}),

    "Profil en profondeur":                        (depth_profile, "Coupes et carottes", {}),
    "Log stratigraphique":                         (strat_log, "Coupes et carottes", {}),

    "Texture des sols (USDA)":                     (usda_texture, "Environnement : sols et sédiments", {}),
    "Facteur d'enrichissement":                    (enrichment_factor, "Environnement : sols et sédiments", {}),
    "Géoaccumulation (Igeo)":                      (geoaccumulation, "Environnement : sols et sédiments", {}),
    "Contamination (CF, PLI)":                     (contamination, "Environnement : sols et sédiments", {}),
    "Seuils écologiques (TEC, PEC)":               (sediment_quality, "Environnement : sols et sédiments", {}),

    "Piper":                                       (piper, "Environnement : eaux", {}),
    "Schoeller":                                   (schoeller, "Environnement : eaux", {}),
    "Gibbs":                                       (gibbs, "Environnement : eaux", {}),
    "Balance ionique":                             (ionic_balance, "Environnement : eaux", {}),
    "Eau potable (UE, OMS)":                       (drinking_water, "Environnement : eaux", {}),

    "Boîtes à moustaches":                         (boxplot, "Statistiques", {}),
    "Violons":                                     (violin, "Statistiques", {}),
    "Histogrammes":                                (histogram, "Statistiques", {}),
    "Matrice de corrélation":                      (correlation_heatmap, "Statistiques", {}),
    "Matrice de nuages":                           (scatter_matrix, "Statistiques", {}),
    "Densité de points (2D)":                      (density_scatter, "Statistiques", {}),
    "ACP (biplot)":                                (pca_biplot, "Statistiques", {}),
    "Dendrogramme":                                (dendrogram, "Statistiques", {}),

    "Signal du laser (temps)":                     (laser_signal, "Qualité des mesures", {}),
    "Matériaux de référence":                      (measured_vs_recommended, "Qualité des mesures", {}),
    "Dérive de la séance":                         (session_drift, "Qualité des mesures", {}),
}

# Names that settings already saved may still hold
RENAMED = {
    "Spectre, chondrite (McDonough & Sun)": "Terres rares, chondrite (McDonough & Sun)",
    "Spectre, chondrite (Boynton)": "Terres rares, chondrite (Boynton)",
    "Spectre, autre normalisation": "Terres rares, autre normalisation",
    "Datation U-Pb : concordia de Wetherill": "Concordia U-Pb (Wetherill)",
    "Datation U-Pb : concordia de Tera-Wasserburg": "Concordia U-Pb (Tera-Wasserburg)",
    "Datation U-Pb : spectre d'âges (zircons détritiques)": "Spectre d'âges U-Pb (zircons détritiques)",
    "Zircon : fertilité (Lu et al. 2016)": "Fertilité du magma (zircon, Lu et al. 2016)",
    "Zircon : oxydation et température": "Oxybarométrie et température (zircon)",
    "Apatite : roche ou gisement": "Roche ou gisement (apatite)",
    "Apatite : type de gisement": "Type de gisement (apatite)",
    "Apatite : porphyres et skarns": "Porphyre ou skarn (apatite)",
    "Apatite : F, Cl, OH": "Halogènes F-Cl-OH (apatite)",
}

FAMILIES = list(dict.fromkeys(family for _, family, _ in DIAGRAMS.values()))

# Friendly marker name → matplotlib code
# In dealing order: the first ones are the easiest to tell apart
SHAPE_LABELS = {
    "● Cercle": "o", "■ Carré": "s", "▲ Triangle": "^", "◆ Losange": "D",
    "▼ Triangle bas": "v", "★ Étoile": "*", "✚ Plus épais": "P", "✖ Croix épaisse": "X",
    "⬟ Pentagone": "p", "⬢ Hexagone": "h", "◀ Triangle gauche": "<", "▶ Triangle droit": ">",
    "♦ Losange fin": "d", "⬣ Hexagone couché": "H", "⯃ Octogone": "8",
    "✦ Étoile à 4 branches": "star4", "✶ Étoile à 6 branches": "star6",
    "✷ Étoile à 8 branches": "star8", "◓ Dôme": "dome", "◒ Coupe": "bowl",
    "× Croix": "x", "+ Plus": "+", "✳ Astérisque": "asterisk",
    "Y Trépied bas": "1", "⅄ Trépied haut": "2",
}
FILL_LABELS = {
    "● Plein": "full", "○ Vide": "open", "◎ Anneau": "ring", "⊙ Point au centre": "dot",
    "◐ Demi-plein": "half", "◍ Pastel": "light", "◯ Fond blanc": "white",
}
OUTLINES = {"Noir": "black", "Blanc": "white", "Gris": "#666666", "Couleur du groupe": None}

PALETTE_LABELS = {
    "Okabe-Ito": "Okabe-Ito (daltoniens)", "Tol bright": "Tol vif (daltoniens)",
    "Tol vibrant": "Tol contrasté (daltoniens)", "Tol muted": "Tol doux (daltoniens)",
    "Log": "Coupe géologique (noir, vert, bleu, rouge)",
    "cividis": "Dégradé cividis (daltoniens)", "viridis": "Dégradé viridis",
    "plasma": "Dégradé plasma", "coolwarm": "Dégradé bleu-rouge", "tab10": "Tableau 10",
    "Set1": "Set1", "Dark2": "Dark2", "Greys": "Niveaux de gris",
}

# Beyond this many values a column is not offered for grouping (unreadable legend)
MAX_GROUPS = 30


def group_columns(df) -> list:
    """
    Columns that can color the points: a few distinct texts, or whole numbers that come
    back (a year, a unit). Errors and concentrations are not categories.
    """
    def is_category(values):
        values = values.dropna()
        if not 0 < values.nunique() <= MAX_GROUPS:
            return False
        numbers = pd.to_numeric(values.astype(str).str.lstrip("<> "), errors="coerce")
        if numbers.notna().mean() <= 0.5:
            return True
        return bool((numbers.dropna() % 1 == 0).all()) and 2 * values.nunique() <= len(values)
    return [c for c in df.columns if is_category(df[c])]


# Beyond this many points, only chosen samples are named
MAX_NAMES = 60

# Beyond this many rows the points start smaller and see-through
CROWDED = 300

EXPORT_FORMATS = ["pdf", "png", "svg", "eps"]


def file_name(name) -> str:
    """Plain ASCII: with a "₂" in it, the browser saves the file as "download"."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"\W+", "_", ascii_name).strip("_")


def name_choices() -> list:
    """[[family, [[label, canonical name], …]], …] : what a column can be read as."""
    labels = {"Sample": "Nom de l'échantillon", "Rock_type": "Lithologie", "Age": "Âge (Ma)", "LOI": "Perte au feu",
              "pH": "pH", "HCO3": "Bicarbonate (HCO₃⁻)", "CO3": "Carbonate (CO₃²⁻)", "SO4": "Sulfate (SO₄²⁻)", "NO3": "Nitrate (NO₃⁻)", "NO2": "Nitrite (NO₂⁻)", "NH4": "Ammonium (NH₄⁺)", "EC": "Conductivité", "TDS": "Solides dissous (TDS)", "Depth": "Profondeur", "Height": "Côte (hauteur dans la coupe)",
              "FeOT": "FeO total", "Fe2O3T": "Fe2O3 total", "eNd": "εNd", "eSr": "εSr", "eHf": "εHf"}
    families = {"Échantillon": METADATA, "Majeurs": MAJOR_OXIDES, "Terres rares": REE, "Traces": TRACES,
                "Rapports isotopiques": ISOTOPES}
    return [[family, [[labels.get(name, name), name] for name in (ALIASES if family != "Traces" else sorted(names))
                      if name in names]] for family, names in families.items()]
