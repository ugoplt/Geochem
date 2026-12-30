"""
What each figure is called on screen, and where it stands: a theme, a section, a name that says what the figure is for, and under it
the usual name of the diagram with its axes. The keys are those of catalog.DIAGRAMS, that settings and files keep.
"""
from __future__ import annotations

from typing import NamedTuple

THEMES = {
    "Roches magmatiques": {
        "Nom de la roche": {
            "TAS": ("Nom des roches volcaniques", "TAS : Na₂O + K₂O, SiO₂"),
            "Zr/TiO₂ vs Nb/Y": ("Nom des volcanites altérées", "Éléments immobiles : Zr/TiO₂, Nb/Y"),
            "Volcanites, cations (Jensen)": ("Komatiites, tholéiites, calco-alcalins", "Jensen : Al, Fe + Ti, Mg"),
            "Basaltes normatifs (Ne-Ol-Di-Hy-Q)": ("Type de basalte", "Norme : Ne, Ol, Di, Hy, Q"),
            "Minéraux normatifs (CIPW)": ("Minéraux calculés de la roche", "Norme CIPW"),
        },
        "Série magmatique": {
            "AFM": ("Tholéiitique ou calco-alcalin (AFM)", "Na₂O + K₂O, FeO, MgO"),
            "Tholéiitique ou calco-alcalin (Miyashiro)": ("Tholéiitique ou calco-alcalin (FeO/MgO)", "Miyashiro : FeO/MgO, SiO₂"),
            "K₂O vs SiO₂": ("Richesse en potassium", "K₂O, SiO₂"),
            "MALI (Frost 2001)": ("Alcalin ou calcique", "MALI : Na₂O + K₂O − CaO, SiO₂"),
            "Ferreux ou magnésien (Frost)": ("Ferreux ou magnésien", "Frost : FeO/(FeO + MgO), SiO₂"),
            "Indice de Shand": ("Saturation en alumine", "Shand : A/NK, A/CNK"),
        },
        "Évolution du magma": {
            "Harker (oxydes vs SiO₂)": ("Oxydes selon la silice", "Harker : chaque oxyde, SiO₂"),
            "Cr vs Ni": ("Départ d’olivine et de pyroxène", "Cr, Ni"),
            "Anomalie en Eu": ("Rôle du plagioclase", "Anomalie en europium : Eu/Eu*, SiO₂"),
        },
        "Terres rares et traces": {
            "Terres rares, chondrite (McDonough & Sun)": ("Spectre de terres rares", "Chondrite de McDonough et Sun"),
            "Terres rares, chondrite (Boynton)": ("Spectre de terres rares (Boynton)", "Chondrite de Boynton"),
            "Terres rares, autre normalisation": ("Spectre de terres rares, norme au choix", "Chondrites, manteaux, croûtes, schistes"),
            "Spider, manteau primitif": ("Spectre multi-éléments", "Spider, manteau primitif"),
            "Spider, N-MORB": ("Spectre multi-éléments (N-MORB)", "Spider, basalte de dorsale"),
            "Spider, autre normalisation": ("Spectre multi-éléments, norme au choix", "Spider, chondrites, manteaux, croûtes"),
        },
        "Source du magma": {
            "La/Yb vs Nb/Yb": ("Enrichissement de la source", "La/Yb, Nb/Yb"),
            "Nb/Y vs Zr/Y": ("Basalte de panache ou non", "Fitton : Nb/Y, Zr/Y"),
            "Zr vs Nb": ("Source et taux de fusion", "Nb, Zr"),
            "(La/Yb)N vs YbN": ("Fractionnement des terres rares", "(La/Yb)N, YbN"),
        },
        "Contexte tectonique": {
            "Th/Yb vs Nb/Yb (Pearce)": ("Arc ou manteau", "Pearce 2008 : Th/Yb, Nb/Yb"),
            "Contexte des basaltes (Ti, V)": ("Contexte des basaltes", "Shervais : V, Ti"),
            "Contexte des granites (Rb, Y + Nb)": ("Contexte des granites", "Pearce 1984 : Rb, Y + Nb"),
            "Contexte des granites (Nb, Y)": ("Contexte des granites (Nb, Y)", "Pearce 1984, sans Rb"),
            "Contexte des granites (Rb, Yb + Ta)": ("Contexte des granites (Rb, Yb + Ta)", "Pearce 1984, avec Ta"),
            "Contexte des granites (Ta, Yb)": ("Contexte des granites (Ta, Yb)", "Pearce 1984, sans Rb, avec Ta"),
        },
        "Température du magma": {
            "Saturation en zircon (Zr, M)": ("Température de saturation du zircon", "Roche totale : Zr, M"),
            "Saturation en apatite (P₂O₅, SiO₂)": ("Température de saturation de l’apatite", "Roche totale : P₂O₅, SiO₂"),
            "Fusion du manteau (Lee, Plank et Forsyth)": ("Pression et température de fusion", "Basaltes : magma primaire, fusion du manteau"),
        },
    },
    "Isotopes et âges": {
        "Âge U-Pb": {
            "Concordia U-Pb (Wetherill)": ("Concordia (Wetherill)", "²⁰⁶Pb/²³⁸U, ²⁰⁷Pb/²³⁵U"),
            "Concordia U-Pb (Tera-Wasserburg)": ("Concordia (Tera-Wasserburg)", "²⁰⁷Pb/²⁰⁶Pb, ²³⁸U/²⁰⁶Pb"),
            "Spectre d'âges U-Pb (zircons détritiques)": ("Âges des zircons détritiques", "Spectre d’âges U-Pb"),
            "Âge moyen pondéré": ("Âge moyen pondéré", "Âges et erreurs, MSWD"),
        },
        "Isochrones": {
            "Isochrone Rb-Sr": ("Âge Rb-Sr", "Isochrone : ⁸⁷Sr/⁸⁶Sr, ⁸⁷Rb/⁸⁶Sr"),
            "Isochrone Sm-Nd": ("Âge Sm-Nd", "Isochrone : ¹⁴³Nd/¹⁴⁴Nd, ¹⁴⁷Sm/¹⁴⁴Nd"),
            "Isochrone Lu-Hf": ("Âge Lu-Hf", "Isochrone : ¹⁷⁶Hf/¹⁷⁷Hf, ¹⁷⁶Lu/¹⁷⁷Hf"),
            "Isochrone Re-Os": ("Âge Re-Os", "Isochrone : ¹⁸⁷Os/¹⁸⁸Os, ¹⁸⁷Re/¹⁸⁸Os"),
            "Isochrone Re-Os (molybdénite)": ("Âge Re-Os de la molybdénite", "Isochrone : ¹⁸⁷Os, ¹⁸⁷Re"),
        },
        "Âge Ar-Ar": {
            "Ar-Ar, spectre par paliers": ("Âge plateau Ar-Ar", "Spectre d’âges par paliers"),
            "Ar-Ar, isochrone inverse": ("Isochrone inverse Ar-Ar", "³⁶Ar/⁴⁰Ar, ³⁹Ar/⁴⁰Ar"),
        },
        "Refroidissement": {
            "Refroidissement (âges, fermeture)": ("Chemin de refroidissement", "Températures de fermeture, âges"),
            "Profil d'âge dans un cristal": ("Âges à travers un cristal", "Diffusion ou front de fluide"),
        },
        "Météorites": {
            "Al-Mg, isochrone (chondres, CAI)": ("Âge Al-Mg des chondres et des CAI", "Isochrone : δ²⁶Mg*, ²⁷Al/²⁴Mg"),
            "Oxygène triple (δ¹⁷O, δ¹⁸O)": ("Oxygène des météorites", "δ¹⁷O, δ¹⁸O"),
            "Oxygène triple (Δ¹⁷O, Mg#)": ("Réservoirs de l’oxygène", "Δ¹⁷O, Mg#"),
            "Hydrogène et eau (δD, H₂O)": ("Hydrogène et eau", "δD, H₂O"),
        },
        "Origine de la matière": {
            "Sr-Nd": ("Manteau ou croûte (Sr, Nd)", "εNd, ⁸⁷Sr/⁸⁶Sr"),
            "Pb-Pb": ("Réservoirs du plomb", "²⁰⁷Pb/²⁰⁴Pb et ²⁰⁸Pb/²⁰⁴Pb, ²⁰⁶Pb/²⁰⁴Pb"),
            "Manteau ou croûte recyclée (εHf, âge)": ("Manteau ou croûte recyclée (Hf)", "Zircons : εHf, âge"),
        },
        "Isotopes stables": {
            "Eaux (δ¹⁸O, δD)": ("Origine des eaux", "δD, δ¹⁸O"),
            "Carbonates (δ¹³C, δ¹⁸O)": ("Origine des carbonates", "δ¹³C, δ¹⁸O"),
            "Soufre (δ³⁴S)": ("Origine du soufre", "δ³⁴S"),
            "Mercure (Δ¹⁹⁹Hg, δ²⁰²Hg)": ("Isotopes du mercure", "Δ¹⁹⁹Hg, δ²⁰²Hg"),
        },
    },
    "Minéraux": {
        "Nom et composition": {
            "Nom des feldspaths (An-Ab-Or)": ("Feldspaths", "An, Ab, Or"),
            "Nom des pyroxènes (En-Fs-Wo)": ("Pyroxènes", "En, Fs, Wo"),
            "Olivines (NiO, forstérite)": ("Olivines", "NiO, forstérite"),
            "Nom des amphiboles calciques (Si, Mg#)": ("Amphiboles calciques", "Mg#, Si"),
            "Micas noirs (phlogopite, annite)": ("Micas noirs", "Phlogopite, annite, eastonite, sidérophyllite"),
            "Micas blancs (phengite, paragonite)": ("Micas blancs", "Muscovite, phengite, paragonite"),
            "Grenats (pyrope, almandin, grossulaire)": ("Grenats", "Pyrope, almandin, grossulaire"),
            "Nom des spinelles (Cr-Al-Fe³⁺)": ("Spinelles", "Cr, Al, Fe³⁺"),
            "Spinelles (Cr#, Mg#)": ("Spinelles, Cr# et Mg#", "Cr/(Cr + Al), Mg/(Mg + Fe²⁺)"),
            "Sulfures (Cu-Fe-S)": ("Sulfures", "Cu, Fe, S"),
        },
        "Température et pression": {
            "Pression et température (amphibole)": ("Pression et température par l’amphibole", "Amphiboles calciques"),
            "Température (clinopyroxène)": ("Température par le clinopyroxène", "Clinopyroxène seul"),
            "Température (grenat et biotite)": ("Température par le grenat et la biotite", "Échange Fe-Mg"),
            "Pression et température (deux pyroxènes)": ("Pression et température par deux pyroxènes", "Clinopyroxène et orthopyroxène"),
        },
        "Cristal et liquide": {
            "Pression et température (clinopyroxène et liquide)": ("Pression et température, pyroxène-liquide", "Clinopyroxène et son liquide"),
            "Température (olivine et liquide)": ("Température, olivine-liquide", "Olivine et son liquide"),
            "Température (plagioclase et liquide)": ("Température, plagioclase-liquide", "Plagioclase et son liquide"),
            "Eau du magma (plagioclase et liquide)": ("Eau du magma, plagioclase-liquide", "Hygromètre : H₂O, An"),
            "Équilibre du cristal et du liquide (Rhodes)": ("Cristal et liquide en équilibre", "Diagramme de Rhodes, KD Fe-Mg"),
        },
        "Cristaux zonés": {
            "Durée de diffusion (olivine)": ("Durée depuis la recharge, olivine zonée", "Chronométrie par diffusion Fe-Mg"),
        },
    },
    "Gisements": {
        "Magma fertile": {
            "Sr/Y vs Y": ("Fertilité par Sr/Y", "Adakites : Sr/Y, Y"),
            "(La/Yb)N vs Y": ("Fertilité par La/Yb", "(La/Yb)N, Y"),
            "Sr/Y vs (La/Yb)N": ("Fertilité par Sr/Y et La/Yb", "Sr/Y, (La/Yb)N"),
            "Fertilité du magma (zircon, Lu et al. 2016)": ("Fertilité par le zircon", "Eu/Eu*, Ce/Nd, Dy/Yb"),
            "Oxybarométrie et température (zircon)": ("Oxydation du magma par le zircon", "Fugacité d’oxygène, température"),
        },
        "Type de gisement": {
            "Altération hydrothermale (AI, CCPI)": ("Altération hydrothermale", "Box plot : CCPI, AI"),
            "Roche ou gisement (apatite)": ("Roche ou gisement par l’apatite", "Mao : roche, carbonatite, gisement"),
            "Type de gisement (apatite)": ("Type de gisement par l’apatite", "Mao : porphyre, skarn, IOCG…"),
            "Porphyre ou skarn (apatite)": ("Porphyre ou skarn par l’apatite", "Mao : porphyres et skarns"),
            "Halogènes F-Cl-OH (apatite)": ("Fluor et chlore de l’apatite", "F, Cl, OH"),
        },
    },
    "Roches sédimentaires": {
        "Composition": {
            "Altération météorique (A-CN-K, CIA)": ("Altération météorique", "A-CN-K et CIA"),
            "Grès et argilites (Herron)": ("Nom des grès et argilites", "Herron : Fe₂O₃/K₂O, SiO₂/Al₂O₃"),
            "Grès (Pettijohn)": ("Nom des grès", "Pettijohn : Na₂O/K₂O, SiO₂/Al₂O₃"),
        },
        "Taille des grains": {
            "Texture des sédiments (Folk)": ("Texture des sédiments", "Folk : sable, silt, argile"),
            "Courbes granulométriques": ("Courbes granulométriques", "Part de chaque taille"),
            "Granulométrie cumulée": ("Courbes cumulées", "Part plus fine que chaque taille"),
            "Taille et tri des grains (Folk et Ward)": ("Taille et tri des grains", "Folk et Ward"),
        },
        "Matière organique": {
            "Potentiel pétrolier (S2, COT)": ("Potentiel pétrolier", "S2, COT"),
            "Type et maturité de la matière organique (HI, Tmax)": ("Type et maturité de la matière organique", "HI, Tmax"),
            "Type de matière organique (HI, OI)": ("Type de matière organique", "Van Krevelen : HI, OI"),
            "Source de la matière organique (C/N, δ¹³C)": ("Origine de la matière organique", "C/N, δ¹³C"),
            "Soufre et carbone organique (S, COT)": ("Oxygénation du milieu de dépôt", "Soufre, COT"),
        },
    },
    "Environnement": {
        "Sols et sédiments": {
            "Texture des sols (USDA)": ("Texture des sols", "USDA : sable, limon, argile"),
            "Facteur d'enrichissement": ("Enrichissement en métaux", "Facteur d’enrichissement EF"),
            "Géoaccumulation (Igeo)": ("Niveau de pollution par métal", "Géoaccumulation Igeo"),
            "Contamination (CF, PLI)": ("Pollution globale", "CF et PLI"),
            "Seuils écologiques (TEC, PEC)": ("Risque pour les organismes", "Seuils TEC et PEC"),
        },
        "Eaux": {
            "Piper": ("Type d’eau", "Piper : ions majeurs"),
            "Schoeller": ("Profil des ions", "Schoeller"),
            "Gibbs": ("Pluie, roche ou évaporation", "Gibbs : TDS, Na/(Na + Ca)"),
            "Eau potable (UE, OMS)": ("Eau potable ou non", "Limites UE et OMS"),
            "Balance ionique": ("Contrôle de l’analyse d’eau", "Balance ionique : anions, cations"),
        },
    },
    "Terrain": {
        "Carte, coupe et carotte": {
            "Carte des échantillons": ("Carte des échantillons", "Latitude, longitude"),
            "Log stratigraphique": ("Log stratigraphique", "Lithologie, faciès, âges, courbes"),
            "Profil en profondeur": ("Profil en profondeur", "Teneurs le long d’une carotte"),
        },
    },
    "Graphiques libres et statistiques": {
        "Axes au choix": {
            "Deux axes au choix": ("Deux axes au choix", "Tout élément, rapport ou somme"),
            "Triangle au choix": ("Triangle au choix", "Trois éléments ou sommes"),
        },
        "Comparer les groupes": {
            "Boîtes à moustaches": ("Boîtes à moustaches", "Médiane, quartiles, extrêmes"),
            "Violons": ("Violons", "Répartition par groupe"),
            "Histogrammes": ("Histogrammes", "Nombre d’analyses par valeur"),
        },
        "Chercher des liens": {
            "Matrice de corrélation": ("Éléments qui varient ensemble", "Matrice de corrélation"),
            "Matrice de nuages": ("Tous les couples d’éléments", "Matrice de nuages de points"),
            "Densité de points (2D)": ("Où les points se concentrent", "Densité de points"),
            "ACP (biplot)": ("Tous les éléments en deux axes", "ACP, biplot"),
            "Dendrogramme": ("Échantillons qui se ressemblent", "Dendrogramme"),
        },
    },
    "Qualité des mesures": {
        "Laser et étalons": {
            "Signal du laser (temps)": ("Signal du laser", "Coups par seconde, temps"),
            "Matériaux de référence": ("Justesse sur les étalons", "Matériaux de référence : mesuré, recommandé"),
            "Dérive de la séance": ("Dérive de la séance", "Étalons au fil du temps"),
        },
    },
}


class Name(NamedTuple):
    theme: str
    section: str
    name: str          # what it is for
    usual: str         # what it is called in the articles, and its axes


NAMES = {key: Name(theme, section, *said) for theme, sections in THEMES.items() for section, figures in sections.items() for key, said in figures.items()}
