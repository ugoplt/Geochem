<img src="web/logo.svg" width="96" alt="">

# GeoChem

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25570552.svg)](https://doi.org/10.5281/zenodo.25570552)

`geochem-autoplotter` génère automatiquement des diagrammes géochimiques de qualité publication à partir
de n'importe quel tableur (CSV, Excel, LibreOffice), quels que soient les noms de colonnes.

**[Ouvrir le site](https://geochem-autoplotter.vercel.app)**, sans installation : pars
d'un exemple ou dépose ton tableau, choisis un diagramme dans la liste, règle la figure,
télécharge-la. Tout tourne dans le navigateur : le tableur reste sur ton ordinateur. Le
premier chargement pèse 24 Mo, soit une dizaine de secondes avec une bonne connexion.

Un clic sur un point ouvre sa fiche : nom, ligne dans le fichier, valeurs telles
qu'écrites. Le point y change de couleur, de forme, d'intérieur ou de taille, ou sort des
figures et des calculs (médianes, isochrones, ACP). Maj + clic en choisit plusieurs, et un
échantillon se cherche aussi par son nom ou son numéro de ligne.
La figure se zoome de 25 % à 800 %, à la molette, avec les boutons + et − ou à deux doigts ;
glisse-la pour la déplacer. Les fichiers téléchargés gardent toujours la vue entière.

Une colonne mal reconnue se corrige d'un clic sur le résumé du fichier : ce qu'elle
contient et son unité.

Le tableau, les corrections et les réglages restent dans le navigateur pendant 30 jours :
recharger la page ne perd rien, et « Oublier » les efface.

## Fonctionnalités

- **Reconnaissance automatique des colonnes** — oxydes, éléments et rapports
  isotopiques avec leurs variantes (FR/EN, abréviations, unités, appels de note).
  `Nickel`→Ni, `SiO2 (wt%)`→SiO2, `143Nd/144Nd(i)`→143Nd/144Nd… Une formule
  chimique n'est jamais devinée ; seules les fautes de frappe sur l'échantillon, la
  lithologie, les coordonnées ou la perte au feu sont corrigées.
- **Tableaux publiés lus tels quels** — titres, lignes d'unités, notes de bas de page,
  tableaux couchés, classeurs à plusieurs feuilles (la feuille se choisit). Lecture
  essayée sur 1 400 fichiers en libre accès (USGS, Zenodo, Mendeley Data).
- **Plusieurs fichiers ou plusieurs feuilles, un seul tableau** : un fichier par séance, une
  feuille par échantillon, avec les mêmes mesures, sont mis bout à bout, et la couleur dit
  d'où vient chaque point.
- **Unités converties** — oxydes en wt%, éléments en ppm, que le tableur soit en
  ppb, ppt, %, mg/kg, g/kg, µg/g ou g/t, aussi avec un exposant (`ng g⁻¹`, `mg kg-1`). L'unité est lue dans l'en-tête, sur la ligne
  d'unités ou dans la cellule. S, I, Hg, Re et les platinoïdes, publiés aussi bien en %
  qu'en ppm ou en ppb, ne sont lus que si leur unité est écrite ; sinon le rapport de
  lecture le dit, et l'unité se donne sur le site, dans l'application ou avec `read_as()`.
- **Fer total sans double compte** — `FeO`, `Fe2O3`, `FeOT` et `Fe2O3T` restent
  distincts ; le fer total mesuré passe avant la somme FeO + Fe2O3.
- **Format LA-ICP-MS / iolite** — colonnes type `Mg24_ppm_mean`, `Ce140_ppm_mean`
  reconnues (masse isotopique retirée → Mg, Ce). Les colonnes d'incertitude
  (`_2SE`, `_LOD`) et de rapports élémentaires sont écartées. Quand plusieurs colonnes désignent le même élément,
  la plus remplie est conservée.
- **Tous les diagrammes standards** générés selon les données disponibles.
- **Style publication** par défaut (300 DPI, PDF vectoriel, palette colorblind-safe).
- **Limites de champs vérifiées** sur les publications citées, et testées
  (voir [Sources des limites](#sources-des-limites)).
- **Personnalisation fine** de tous les éléments (axes, police, titre, légende…).

## Installation

```bash
pip install git+https://github.com/ugoplt/geochem-autoplotter
```

Cette commande installe la bibliothèque (`import geochem`) et la commande
`geochem-autoplotter`. Pour l'application Streamlit et les exemples, clone le dépôt
puis lance `pip install -r requirements.txt`.

## Application interactive (aperçu en direct)

```bash
streamlit run app.py
```

L'application locale offre les diagrammes et les réglages du site, sauf le zoom et le choix d'un
point sur la figure. Une colonne mal reconnue se corrige dans « Reconnaissance et correction des
colonnes » : ce qu'elle contient et son unité, et les figures suivent.
Upload d'un tableur → reconnaissance des colonnes → aperçu des diagrammes
disponibles, par catégorie (Classification des roches, Évolution du magma, Datation,
Contexte tectonique, Environnement, Statistiques…). Contrôles de mise en forme dans la barre latérale (titre, police,
axes, marqueurs, légende) appliqués en temps réel. Boutons de téléchargement
PDF / PNG / SVG / EPS pour chaque figure, ou toutes les figures dans un ZIP. Neuf
exemples sont intégrés, dont huit jeux de données publiés
([roches](examples/published/README.md), [zircons](examples/usgs_yukon_tanana/README.md)).

## Utilisation rapide (ligne de commande)

```bash
# Génère tous les diagrammes possibles
python main.py mon_tableau.xlsx

# Avec couleurs par lithologie, sortie PDF + PNG
# (--group accepte n'importe quelle colonne, sous son nom dans le tableur)
python main.py data.csv --group Lithologie --out figures/ --fmt pdf png

# Une feuille précise du classeur
python main.py classeur.xlsx --sheet "Table S2"

# Toutes celles qui ont les mêmes colonnes, ou plusieurs fichiers : un seul tableau
python main.py classeur.xlsx --sheet "*" --group Feuille
python main.py seance1.csv seance2.csv --group Fichier

# Rapports Sr-Nd initiaux : un âge en Ma, ou « Age » pour la colonne du tableau
python main.py granites.xlsx --age 320

# Juste voir la reconnaissance des colonnes
python main.py data.csv --summary
```

## Utilisation en script

```python
import geochem

ds = geochem.load("data.xlsx")
print(ds.summary())                      # rapport de reconnaissance

# Une colonne mal lue ? Dire ce qu'elle contient, et son unité si l'en-tête ne la donne pas
ds = ds.read_as({"Zirconio": "Zr", "Ba": ("Ba", "wt%"), "Total": None})   # None : pas lue

# Plusieurs fichiers en un seul tableau, d'où vient chaque ligne dans la colonne « Fichier »
seances = geochem.load_together(["seance1.csv", "seance2.csv"])

# Auto : tous les diagrammes
geochem.diagrams.auto_plot_all(ds, output_dir="figures", group_col="Lithologie")

# Ou un diagramme précis
df = ds.canonical_df()                   # la lithologie s'y appelle Rock_type
fig = geochem.diagrams.tas(df, group_col="Rock_type")

# Colorer par une colonne que la géochimie ne connaît pas
df = ds.canonical_df(keep=["Pluton"])
fig = geochem.diagrams.tas(df, group_col="Pluton")
```

## Diagrammes disponibles

Les figures sont rangées en neuf thèmes, puis par question. Chacune porte un nom qui dit à quoi elle sert ;
son nom usuel et ses axes sont écrits dessous, et la recherche trouve les deux (`TAS`, `spider`, `Pearce`…).
Le classement est dans `geochem/naming.py`.

| Thème | Question | Figures et fonctions |
|-------|----------|----------------------|
| **Roches magmatiques** | Nom de la roche | Nom des roches volcaniques `tas`, Nom des volcanites altérées `zr_ti`, Komatiites, tholéiites, calco-alcalins `jensen`, Type de basalte `norm_basalt`, Minéraux calculés de la roche `norm_minerals` |
| **Roches magmatiques** | Série magmatique | Tholéiitique ou calco-alcalin (AFM) `afm`, Tholéiitique ou calco-alcalin (FeO/MgO) `miyashiro`, Richesse en potassium `k2o_sio2`, Alcalin ou calcique `anorthite_alkali`, Ferreux ou magnésien `fe_number`, Saturation en alumine `shand` |
| **Roches magmatiques** | Évolution du magma | Oxydes selon la silice `harker`, Départ d’olivine et de pyroxène `cr_ni`, Rôle du plagioclase `eu_anomaly` |
| **Roches magmatiques** | Terres rares et traces | Spectre de terres rares `ree_pattern`, Spectre de terres rares (Boynton) `ree_pattern`, Spectre de terres rares, norme au choix `ree_normalized`, Spectre multi-éléments `spider_pm`, Spectre multi-éléments (N-MORB) `spider_morb`, Spectre multi-éléments, norme au choix `spider_normalized` |
| **Roches magmatiques** | Source du magma | Enrichissement de la source `la_yb_nb_yb`, Basalte de panache ou non `nb_y_zr_y`, Source et taux de fusion `zr_nb`, Fractionnement des terres rares `la_yb_yb` |
| **Roches magmatiques** | Contexte tectonique | Arc ou manteau `th_yb_nb_yb`, Contexte des basaltes `ti_v`, Contexte des granites `granite_rb_ynb`, Contexte des granites (Nb, Y) `granite_nb_y`, Contexte des granites (Rb, Yb + Ta) `granite_rb_ybta`, Contexte des granites (Ta, Yb) `granite_ta_yb` |
| **Roches magmatiques** | Température du magma | Température de saturation du zircon `zircon_saturation`, Température de saturation de l’apatite `apatite_saturation`, Pression et température de fusion `mantle_melting` |
| **Isotopes et âges** | Âge U-Pb | Concordia (Wetherill) `concordia_wetherill`, Concordia (Tera-Wasserburg) `concordia_tera_wasserburg`, Âges des zircons détritiques `age_spectrum`, Âge moyen pondéré `weighted_mean_age` |
| **Isotopes et âges** | Isochrones | Âge Rb-Sr `rb_sr_isochron`, Âge Sm-Nd `sm_nd_isochron`, Âge Lu-Hf `lu_hf_isochron`, Âge Re-Os `re_os_isochron`, Âge Re-Os de la molybdénite `molybdenite_isochron` |
| **Isotopes et âges** | Âge Ar-Ar | Âge plateau Ar-Ar `argon_spectrum`, Isochrone inverse Ar-Ar `argon_isochron` |
| **Isotopes et âges** | Refroidissement | Chemin de refroidissement `cooling_path`, Âges à travers un cristal `age_profile` |
| **Isotopes et âges** | Météorites | Âge Al-Mg des chondres et des CAI `al_mg_isochron`, Oxygène des météorites `oxygen_three`, Réservoirs de l’oxygène `oxygen_excess`, Hydrogène et eau `water_hydrogen` |
| **Isotopes et âges** | Origine de la matière | Manteau ou croûte (Sr, Nd) `sr_nd`, Réservoirs du plomb `pb_pb`, Manteau ou croûte recyclée (Hf) `hf_age` |
| **Isotopes et âges** | Isotopes stables | Origine des eaux `stable_water`, Origine des carbonates `carbon_oxygen`, Origine du soufre `sulfur`, Isotopes du mercure `mercury` |
| **Minéraux** | Nom et composition | Feldspaths `feldspar`, Pyroxènes `pyroxene`, Olivines `olivine`, Amphiboles calciques `amphibole`, Micas noirs `dark_mica`, Micas blancs `white_mica`, Grenats `garnet`, Spinelles `spinel_trivalent`, Spinelles, Cr# et Mg# `spinel_cr_mg`, Sulfures `sulfides` |
| **Minéraux** | Température et pression | Pression et température par l’amphibole `amphibole_pt`, Température par le clinopyroxène `clinopyroxene_t`, Température par le grenat et la biotite `garnet_biotite`, Pression et température par deux pyroxènes `two_pyroxene_pt` |
| **Minéraux** | Cristal et liquide | Pression et température, pyroxène-liquide `clinopyroxene_liquid_pt`, Température, olivine-liquide `olivine_liquid_t`, Température, plagioclase-liquide `plagioclase_liquid_t`, Eau du magma, plagioclase-liquide `plagioclase_water`, Cristal et liquide en équilibre `rhodes` |
| **Minéraux** | Cristaux zonés | Durée depuis la recharge, olivine zonée `olivine_diffusion` |
| **Gisements** | Magma fertile | Fertilité par Sr/Y `sr_y`, Fertilité par La/Yb `la_yb`, Fertilité par Sr/Y et La/Yb `fertility_crossplot`, Fertilité par le zircon `zircon_fertility`, Oxydation du magma par le zircon `zircon_redox` |
| **Gisements** | Type de gisement | Altération hydrothermale `alteration_box`, Roche ou gisement par l’apatite `apatite_source`, Type de gisement par l’apatite `apatite_deposit`, Porphyre ou skarn par l’apatite `apatite_porphyry`, Fluor et chlore de l’apatite `apatite_halogens` |
| **Roches sédimentaires** | Composition | Altération météorique `a_cn_k`, Nom des grès et argilites `herron`, Nom des grès `pettijohn` |
| **Roches sédimentaires** | Taille des grains | Texture des sédiments `folk_texture`, Courbes granulométriques `grain_curves`, Courbes cumulées `grain_cumulative`, Taille et tri des grains `grain_sorting` |
| **Roches sédimentaires** | Matière organique | Potentiel pétrolier `source_rock`, Type et maturité de la matière organique `hydrogen_tmax`, Type de matière organique `hydrogen_oxygen`, Origine de la matière organique `carbon_nitrogen`, Oxygénation du milieu de dépôt `carbon_sulfur` |
| **Environnement** | Sols et sédiments | Texture des sols `usda_texture`, Enrichissement en métaux `enrichment_factor`, Niveau de pollution par métal `geoaccumulation`, Pollution globale `contamination`, Risque pour les organismes `sediment_quality` |
| **Environnement** | Eaux | Type d’eau `piper`, Profil des ions `schoeller`, Pluie, roche ou évaporation `gibbs`, Eau potable ou non `drinking_water`, Contrôle de l’analyse d’eau `ionic_balance` |
| **Terrain** | Carte, coupe et carotte | Carte des échantillons `sample_map`, Log stratigraphique `strat_log`, Profil en profondeur `depth_profile` |
| **Graphiques libres et statistiques** | Axes au choix | Deux axes au choix `xy`, Triangle au choix `ternary` |
| **Graphiques libres et statistiques** | Comparer les groupes | Boîtes à moustaches `boxplot`, Violons `violin`, Histogrammes `histogram` |
| **Graphiques libres et statistiques** | Chercher des liens | Éléments qui varient ensemble `correlation_heatmap`, Tous les couples d’éléments `scatter_matrix`, Où les points se concentrent `density_scatter`, Tous les éléments en deux axes `pca_biplot`, Échantillons qui se ressemblent `dendrogram` |
| **Qualité des mesures** | Laser et étalons | Signal du laser `laser_signal`, Justesse sur les étalons `measured_vs_recommended`, Dérive de la séance `session_drift` |

**Graphique au choix** : chaque axe s'écrit comme sur le papier. `La/Yb`, `Na2O + K2O`,
`10000*Ga/Al`, `(La/Yb)N` (N : divisé par la chondrite de McDonough & Sun 1995), `log(Zr)`,
`Mg#`, `A/CNK`, `A/NK`, `Eu/Eu*`, `Ce/Ce*`, `FeOT`, et les minéraux de la norme CIPW (`Q_norm`, `Ab_norm`, `An_norm`…). Un élément se calcule depuis son oxyde s'il
n'est pas dans le tableau (`Ti` depuis `TiO2`), et l'inverse. `xy()` peut tracer une droite de
régression, pour tous les points ou par groupe :

```python
from geochem.diagrams import xy, ternary
xy(dataset.df, "Rock_type", x="SiO2", y="(La/Yb)N", log_y=True, fit="all")
ternary(dataset.df, "Rock_type", top="FeOT", left="Na2O+K2O", right="MgO")
```

**Valeurs calculées** : `calculated()` donne en un tableau le nom dans le TAS, Mg#, Fe*, A/CNK,
CIA, AI et CCPI, les rapports usuels, les minéraux de la norme CIPW, et pour des zircons la température (Ti) et ΔFMQ. Sur le site,
elles sont dans les réglages, sur la fiche de chaque point et dans le ZIP (`valeurs_calculees.csv`).

```python
from geochem.calculated import calculated
calculated(dataset.df).to_csv("valeurs_calculees.csv")
```

**Minéraux** : dans un tableau d'analyses à la microsonde (oxydes en %), `mineral_of()` reconnaît les
feldspaths, pyroxènes, olivines, spinelles, grenats, amphiboles, micas noirs et blancs et chlorites d'après leur formule structurale, et treize sulfures d'après leurs éléments. Chaque figure ne
montre que son minéral. Un tableau qui ne nomme pas ses minéraux reçoit sur la page une colonne « Minéral reconnu » pour les colorer. Le fer ferrique des spinelles et des grenats est calculé par bilan de charges
(Droop 1987), avec toutes les erreurs de l'analyse dedans.
Celui des amphiboles est le milieu entre le minimum et le maximum que la formule permet, comme le conseillent Leake et al. (1997) ;
`calculated()` donne aussi le nom de chaque amphibole calcique.

Les figures **Contexte des granites** placent une analyse parmi quatre contextes : arc
volcanique (VAG), syn-collision (syn-COLG), intraplaque (WPG) et dorsale (ORG), d'après
Pearce et al. (1984). Elles valent pour des granites (plus de 5 % de quartz) : un tableau dont
toutes les roches ont moins de 55 % de SiO₂ n'y a pas droit sur le site. Un granite
post-collision peut tomber dans plusieurs champs. Rb est mobile : pour une roche altérée,
préfère Nb-Y ou Ta-Yb.

![Granites d'Arizona dans le diagramme Rb vs Y + Nb](docs/granite_rb_ynb.png)

Les figures de fertilité (Sr/Y vs Y, (La/Yb)N vs Y, et leur cross-plot) servent
à discriminer les magmas hydratés/profonds « adakitiques » fertiles pour les
systèmes porphyriques. ⚠️ Les seuils par défaut (Sr/Y ≥ 20 et La/Yb ≥ 20, soit
(La/Yb)N ≥ 13,6 ; Richards & Kerrich 2007) valent pour la **roche totale** ; pour
l'apatite, aucun seuil n'est tracé, sauf si tu donnes le tien (`threshold=`). Pour le zircon,
`zircon_fertility` applique les critères de Lu et al. (2016).

Les figures **Statistiques** explorent la distribution et la structure des données :
box plots, **violons avec points individuels superposés** (densité dans la
distribution), histogrammes — ces trois passent en **échelle log automatique**
quand un élément couvre plusieurs ordres de grandeur (`log="auto"|True|False`) — **densité de points 2D** (hexbin, axes X/Y au choix
dans l'appli — idéal pour les gros jeux où les points se chevauchent), matrice de
corrélation (Pearson), matrice de nuages (sous la diagonale ; au-dessus, le r de Pearson et
le nombre d'analyses), **ACP biplot** (PC1/PC2 + loadings des
variables) et **dendrogramme** (classification hiérarchique de Ward).

`boxplot`, `violin`, `histogram` et `scatter_matrix` prennent les éléments de ton choix
(`elements=["Sr", "Y"]`). `pca_biplot(df, transform="clr")` travaille sur des
log-ratios centrés (Aitchison & Greenacre 2002) : le résultat ne dépend plus des unités
ni de la dilution, et la somme à 100 % ne crée plus de fausses corrélations.

### Rapports isotopiques initiaux

`sr_nd(df, age=320)` ramène ⁸⁷Sr/⁸⁶Sr et ¹⁴³Nd/¹⁴⁴Nd à l'âge de la roche et trace εNd(t) ;
`age="Age"` prend l'âge de chaque échantillon. `geochem.initial.initial_ratios` rend le tableau
corrigé. ⁸⁷Rb/⁸⁶Sr et ¹⁴⁷Sm/¹⁴⁴Nd viennent du tableau, sinon des teneurs en Rb, Sr, Sm et Nd.

- Un rapport déjà initial (`(87Sr/86Sr)i`, `εNd(t)`) n'est pas corrigé une seconde fois :
  passer `initial=dataset.initial`.
- Une analyse sans âge, Rb ou Sm n'est pas tracée : mesurée, elle se lirait comme initiale.
- Le site signale les ⁸⁷Sr/⁸⁶Sr initiaux sous 0,69897, impossibles pour une roche terrestre.

Le calcul est testé sur deux tableaux publiés, de 152 et 2807 Ma
([Wu 2023](https://doi.org/10.5281/zenodo.8163113), [Zhou 2025](https://doi.org/10.5281/zenodo.15029797)),
et comparé à [IsoplotR](https://github.com/pvermees/IsoplotR) 7.2 (Vermeesch 2018), qui utilise
les mêmes constantes de désintégration. Aucun code n'en est repris.

**Âges modèles Nd** : `calculated()` donne εNd(t), T_DM et T_DM2, avec le manteau appauvri de DePaolo (1981), εNd = 0,25 T² − 3 T + 8,5 (T en Ga).
T_DM suit le Sm/Nd de la roche, et n'est pas donné quand ¹⁴⁷Sm/¹⁴⁴Nd dépasse 0,165. T_DM2 suppose qu'avant l'âge de la roche sa source était une
croûte moyenne (¹⁴⁷Sm/¹⁴⁴Nd = 0,118).

### Isochrones Rb-Sr, Sm-Nd, Lu-Hf et Re-Os

`rb_sr_isochron(df)`, `sm_nd_isochron(df)`, `lu_hf_isochron(df)` (grenats, phosphates, roches) et
`re_os_isochron(df)` (schistes noirs, sulfures) donnent l'âge, le rapport initial et le MSWD, avec
des intervalles à 95 %. `group_col="Pluton", by_group=True` trace une isochrone par groupe.

- Régression de York et al. (2004), qui tient compte des erreurs sur les deux axes.
- Incertitudes lues dans la colonne à droite du rapport (`2SE`, `±2σ`, `1s`…), et leur corrélation
  (`ρ`) juste après. Sinon elles sont supposées : 1 % et 0,003 % à 2σ, réglables par `x_error` et
  `y_error`. L'âge et le MSWD en dépendent.
- Si les points se dispersent plus que leurs incertitudes (« excess scatter », test du χ² à 5 %),
  l'intervalle est élargi de √MSWD. L'erreur sur la constante de désintégration n'est pas comptée.
- Re-Os : ¹⁸⁷Re/¹⁸⁸Os est demandé, les teneurs en Re et Os ne suffisent pas ; 1 % supposé sur les deux
  rapports sans incertitude ; λ = 1,666 × 10⁻¹¹ an⁻¹ (Smoliar et al., 1996, valeur prise dans des sources
  secondaires).
- Molybdénite : `molybdenite_isochron(df)` trace ¹⁸⁷Os (ppb) selon ¹⁸⁷Re (ppm), ou selon Re × 0,6285. La droite doit passer par zéro. `calculated()`
  donne l'âge de chaque analyse, ln(1 + ¹⁸⁷Os/¹⁸⁷Re)/λ.
- Lu-Hf : refusé quand ¹⁷⁶Lu/¹⁷⁷Hf reste sous 0,01, celui des zircons.
- Une droite peut aussi être un mélange : le calcul ne fait pas la différence.

Le calcul est testé sur le cas de référence de York et al. (2004), sur les cinq âges publiés de
[Lamont (2024)](https://doi.org/10.5281/zenodo.13763104) et contre IsoplotR 7.2.

### Datation U-Pb : concordia et discordia

`concordia_wetherill(df)` et `concordia_tera_wasserburg(df)` dessinent la courbe des âges, une
ellipse à 95 % par analyse et l'âge calculé. `group_col="Sample", by_group=True` donne un âge par groupe.

- Colonnes lues : ²⁰⁶Pb/²³⁸U (ou ²³⁸U/²⁰⁶Pb) avec ²⁰⁷Pb/²³⁵U ou ²⁰⁷Pb/²⁰⁶Pb. Le troisième rapport se
  déduit des deux autres, donc les deux diagrammes s'ouvrent sur le même tableau.
- `fit="auto"` : un âge concordia si les points sont sur la courbe et ne diffèrent que de leurs
  erreurs, sinon une discordia si ses deux intercepts sont nets, sinon rien. `"discordia"`,
  `"concordia"` ou `None` l'imposent.
- Sur Tera-Wasserburg, une droite qui ne coupe la courbe qu'une fois donne aussi le ²⁰⁷Pb/²⁰⁶Pb
  du plomb commun.
- Incertitudes absolues ou en %, à 1σ ou 2σ, et corrélation `ρ` lues à côté des rapports. Sinon
  elles sont supposées : 2 % sur ²⁰⁶Pb/²³⁸U et 1 % sur ²⁰⁷Pb/²⁰⁶Pb à 2σ (`error_68`, `error_76`).
- Points trop dispersés (« excess scatter ») : l'intervalle est élargi de √MSWD. L'erreur des
  constantes de désintégration n'est pas comptée, et le plomb commun n'est pas corrigé.

Les âges, leurs erreurs et le MSWD sont testés contre IsoplotR 7.2, dont aucun code n'est repris.

### Hafnium des zircons : manteau ou croûte recyclée

`hf_age(df, group_col="Sample", initial=data.initial)` trace εHf(t) selon l'âge de chaque zircon.

- Il faut l'âge du grain, et soit ¹⁷⁶Hf/¹⁷⁷Hf avec ¹⁷⁶Lu/¹⁷⁷Hf, soit une colonne « εHf(t) ». L'εHf d'aujourd'hui seul ne suffit pas.
- Âge : celui que l'auteur a retenu (« Best age », « Preferred age »), sinon calculé depuis l'U-Pb.
- Le manteau appauvri, les chondrites (CHUR) et le chemin d'une croûte moyenne sortie du manteau tous les 500 Ma (`crust_lines=False` l'enlève).
- `calculated()` donne aussi les âges modèles T_DM et T_DM2.

| Constante | Valeur | Source |
|---|---|---|
| Désintégration de ¹⁷⁶Lu | 1,867 × 10⁻¹¹ /an | Söderlund et al. (2004) |
| Chondrites, ¹⁷⁶Hf/¹⁷⁷Hf et ¹⁷⁶Lu/¹⁷⁷Hf | 0,282785 et 0,0336 | Bouvier et al. (2008) |
| Manteau appauvri | 0,28325 et 0,0384 | Griffin et al. (2000) |
| Croûte moyenne, ¹⁷⁶Lu/¹⁷⁷Hf | 0,015 | Griffin et al. (2002) |

Ces valeurs sont prises dans des articles qui citent ces sources. Sur 2 357 zircons publiés par l'USGS avec leur εHf(t),
l'écart médian est de 0,01 unité, et de 0,2 au plus.

### Datation U-Pb : spectres d'âges de grains détritiques

`age_spectrum(df, group_col="Sample")` dessine l'histogramme et la courbe de densité des âges, un
panneau par groupe sur le même axe. Chaque point sous la courbe est un grain.

- Âge d'un grain : ²⁰⁶Pb/²³⁸U sous 1000 Ma, ²⁰⁷Pb/²⁰⁶Pb au-dessus (`cutoff`). Les âges du tableau passent avant
  ceux calculés depuis les rapports. Une seule colonne « Best age » ou « Age » suffit.
- Discordance : un grain est écarté au-delà de 10 % entre ²⁰⁶Pb/²³⁸U et ²⁰⁷Pb/²⁰⁶Pb, ou ²⁰⁷Pb/²³⁵U sous
  `cutoff`. `discordance=None` les garde tous. Le panneau dit combien il en reste (« n = 268 of 286 »).
- `curve="kde"` : densité par noyaux adaptative, la même largeur de bande pour tous les groupes (la médiane des leurs,
  ou `bandwidth`). `"pdp"` : chaque âge étalé par son erreur. L'aire sous la courbe est celle de l'histogramme.
- Les pics nommés réunissent au moins trois grains.
- `youngest` : âge maximal de dépôt de chaque panneau, en tireté, erreur analytique à 95 %. Le dépôt n'est pas plus vieux
  que ses plus jeunes grains. Il faut les erreurs des âges. Les méthodes ne donnent pas le même âge, cite celle que tu prends :

  | `youngest` | Âge |
  |------------|-----|
  | `"yc2s"` | Moyenne pondérée des plus jeunes grains, trois au moins, qui se recoupent à 2σ. Le choix de la page |
  | `"yc1s"` | Des plus jeunes grains, deux au moins, qui se recoupent à 1σ : souvent plus jeune, plus sensible à une perte de plomb |
  | `"ysg"` | Le grain le plus jeune, seul |
  | `"mla"` | Maximum de vraisemblance, avec tous les grains (Vermeesch 2021) |

- Tableaux lus : ceux du laboratoire d'Arizona (noms des rapports coupés sur deux lignes, échantillons en titres,
  « Rejected Analyses » laissées de côté), âges écrits sous le nom du rapport, « 6/8 Age (Ma) », sorties d'iolite, et de SQUID (SHRIMP) où l'âge existe pour chaque correction du plomb commun : le plus complet est pris, et c'est écrit.

La largeur de bande, les densités et l'âge par maximum de vraisemblance sont testés contre IsoplotR 7.2,
YC1σ et YC2σ comparés à detritalPy 1.4.16. Aucun code n'en est repris.

### Isotopes stables

```python
from geochem.diagrams import stable_water, carbon_oxygen, sulfur, mercury

df = dataset.df                          # les colonnes d'origine : δ18O, dD, d13C_VPDB, δ34S…
stable_water(df, "Roche", local_line=True)
carbon_oxygen(df, "Roche", scale="VSMOW")
```

- **Eaux** : ligne météorique de Craig (1961) et, si un échantillon dépasse 0 ‰, la boîte des eaux magmatiques
  (δ¹⁸O de 5 à 9 ‰, δD de −80 à −20 ‰, John et al. 2010). `local_line` ajoute la droite des échantillons, à partir de trois eaux.
- **Carbonates** : δ¹⁸O est lu sur VPDB ou VSMOW d'après l'en-tête, sinon d'après les valeurs (`given` l'impose), et converti par
  δ¹⁸O(VSMOW) = 1,03092 δ¹⁸O(VPDB) + 30,92 (Brand et al. 2014). La boîte des carbonatites va de 6 à 10 ‰ (VSMOW) et de −8 à −4 ‰ ;
  ses limites varient d'un auteur à l'autre.
- **Soufre** : une ligne par groupe et sa médiane, avec le soufre des basaltes de dorsale (0 ± 2 ‰) et le sulfate de l'océan actuel (21 ‰).
- **Mercure** : Δ¹⁹⁹Hg = δ¹⁹⁹Hg − 0,2520 δ²⁰²Hg et Δ²⁰¹Hg = δ²⁰¹Hg − 0,7520 δ²⁰²Hg (Blum & Bergquist 2007) quand le tableau ne les donne pas.
  Les pentes 1,00 et 1,36 sont celles de la photoréduction de Hg(II) et de la photodégradation du méthylmercure (Bergquist & Blum 2007).

Ces valeurs sont prises dans des articles et rapports qui citent ces sources, sauf la boîte magmatique, lue dans le rapport de l'USGS.

### Matière organique

```python
from geochem.diagrams import source_rock, hydrogen_tmax, hydrogen_oxygen, carbon_nitrogen, carbon_sulfur

df = dataset.canonical_df(keep=dataset.unknown)      # TOC, TN, S, S1, S2, S3, Tmax, HI, OI, C/N, δ13C org
source_rock(df)
```

- **Lecture** : `geochem.organic.organic(df)` rassemble ces colonnes. HI = 100 S2/TOC, OI = 100 S3/TOC et C/N (en atomes) sont calculés
  quand le tableau ne les donne pas. Dans un export de pyrolyse, un TOC sans unité est en %.
- **Classes** de Peters & Cassa (1994) : TOC à 0,5, 1, 2 et 4 %, S2 à 2,5, 5, 10 et 20 mg/g, HI à 50, 200, 300 et 600, Tmax à 435, 445 et 470 °C.
- **C/N** : algues sous 10, plantes terrestres au-dessus de 20 (Meyers 1994) ; δ¹³C des plantes C₃ (−32 à −21 ‰) et C₄ (−17 à −9 ‰), Lamb et al. (2006).
- **C/S** : 2,8 ± 0,8 sous une mer oxygénée de salinité normale (Berner & Raiswell 1983).

Ces limites sont prises dans des rapports de l'USGS et des articles qui citent ces sources
([SIR 2019-5123](https://pubs.usgs.gov/sir/2019/5123/sir20195123.pdf), [DDS-69-V](https://pubs.usgs.gov/dds/dds-069/dds-069-v/REPORTS/69_V_CH_4.pdf),
[OFR 00-304](https://pubs.usgs.gov/of/2000/of00-304/htmldocs/chap05/index.htm)).

### Températures et pressions

| Figure | Équation | Domaine |
|---|---|---|
| `zircon_saturation` | ln D(Zr) = 10108/T − 1,16 (M − 1) − 1,48, Boehnke et al. (2013). `method="watson1983"` : 12900/T − 0,85 (M − 1) − 3,80 | M de 0,88 à 2,1 (0,9 à 1,7 en 1983) |
| `apatite_saturation` | ln D(P) = (8400 + 26400 (SiO₂ − 0,5))/T − 3,1 − 12,4 (SiO₂ − 0,5), Harrison & Watson (1984) | 45 à 75 % de SiO₂, pas les roches hyperalumineuses |
| `amphibole_pt` | P = 0,5 + 0,331 Al + 0,995 Al² (kbar, ± 16 %), Mutch et al. (2016) ; T = 1781 − 132,74 Si + 116,6 Ti − 69,41 Fe + 101,62 Na (± 30 °C), Putirka (2016), équation 5 | granites presque solides, bord des cristaux |
| `clinopyroxene_t` | Putirka (2008), équation 32d, à la pression donnée (± 58 °C, ± 87 °C avec de l'eau) | clinopyroxène seul |
| `garnet_biotite` | 12454 − 4,662 T + 0,057 P + 3RT ln K = 0 (T en K, P en bars), Ferry & Spear (1978) | 550 à 800 °C, grenat pauvre en Ca et Mn |
| `clinopyroxene_liquid_pt` | Putirka (2008), équations 31 (± 2,9 kbar) et 33 (± 45 °C) résolues ensemble. `barometer="neave2017"` : Neave & Putirka (2017), ± 1,4 kbar | KD(Fe-Mg) à 0,08 près de celui attendu ; `strict=True` teste aussi Di-Hd, En-Fs et Ca-Ts ; 2017 : basaltes tholéiitiques |
| `two_pyroxene_pt` | Putirka (2008), équations 36 (± 56 °C) et 39 (± 3,2 kbar) | KD(Fe-Mg) de 1,09 ± 0,14 |
| `olivine_liquid_t` | Putirka (2008), équation 22, à la pression donnée (± 29 °C) | KD(Fe-Mg) de 0,30 ± 0,05 |
| `plagioclase_liquid_t` | Putirka (2008), équation 24a, à la pression donnée (± 36 °C) | KD(Ab-An) de 0,10 ± 0,05 sous 1050 °C, 0,27 ± 0,11 au-dessus |
| `plagioclase_water` | Waters & Lange (2015) à `celsius=` (± 0,35 % d'eau, 0,4 avec ± 10 °C) ; sans elle, résolue avec l'équation 24a de Putirka (2008), ± 1,3 % | le même KD(Ab-An) ; 750 à 1244 °C, 0 à 3,5 kbar, An 17 à 95, 45 à 80 % de SiO₂ |
| `rhodes` | KD(Fe-Mg) de 0,30 ± 0,05 pour l'olivine, 0,28 ± 0,08 pour le clinopyroxène ; Rhodes et al. (1979), Putirka (2008) | cristaux et liquide du même échantillon |
| `mantle_melting` | olivine en équilibre ajoutée au basalte jusqu'à Fo 90, KD(Fe-Mg) de Tamura et al. (2000) ou `exchange=0.30` ; Lee et al. (2009), équations 2 (± 0,2 GPa) et 3 (± 3 %), ou `method="plank2016"` : Plank & Forsyth (2016), ± 0,24 GPa et ± 39 °C ; solidus sec de Hirschmann (2000) | basaltes à 8,5 % de MgO au moins, qui n'ont perdu que de l'olivine |
| `olivine_diffusion` | diffusion à une dimension, coefficient de Dohmen & Chakraborty (2007) qui suit la composition, `angle=` à l'axe c (Costa & Chakraborty 2004), tampon FMQ de Frost (1991) | profil d'au moins 6 analyses jusqu'au cœur ; mesures de 700 à 1200 °C |

T en kelvins ; M = (Na + K + 2 Ca)/(Al × Si) en fractions de cations. Une roche hors du domaine n'est pas dessinée. Un grenat est
comparé à la moyenne des biotites du même échantillon (`sample="Lame"` dit la colonne). Un cristal est comparé à tous les verres
et roches de son échantillon, ou du tableau avec `sample="*"`, et la valeur est la moyenne de celles des liquides en équilibre
avec lui ; `water=4` donne l'eau du liquide en %. Sur 543 expériences d'arc, Wieser et al. (2023) trouvent des erreurs de 2 à
3,5 kbar par cristal, et 3,9 kbar pour Neave & Putirka (2017). `calculated()` donne ces valeurs en colonnes.

`mantle.primary(df)` donne la composition du magma primaire et le pourcentage d'olivine rajoutée. Le calcul retrouve l'exemple
publié par McNab & Ball (2023, échantillon UT-09 DV04 : 2,07 GPa et 1370 °C avec un KD de 0,30) et le premier échantillon du
tableau de Lee et al. (2,39 GPa et 1503 °C). Ce tableau garde le KD du départ : remis à jour à chaque pas, il donne 2,84 GPa et 1544 °C.

Les équations sont prises dans des programmes et articles qui les citent. Sur les expériences qui ont servi à les établir, l'écart type est
de 27 °C pour l'amphibole de Putirka et de 1,6 kbar pour la pression de Mutch.

### Durée de diffusion dans l'olivine

`olivine_diffusion` prend une colonne de distance (µm, mm ou nm), ou les coordonnées X et Y de la platine dans un export brut de
microsonde. Le bord est reconnu, et le départ est choisi entre un cristal homogène et un nouveau bord ajouté (test F, 99 %) ;
`crystals={"Ol 32": {"celsius": 1240, "angle": 90}}` donne ce qui est propre à un cristal. L'intervalle à 1σ compte l'ajustement,
la température et l'oxydation, pas l'erreur du coefficient lui-même (au plus 0,5 unité log d'après ses auteurs). Contrôle : trois
olivines du Kīlauea publiées par l'USGS (Lynn & DeSmither 2023) donnent 6, 246 et 147 jours avec les conditions des auteurs, qui
trouvent 7, 276 et 168 jours à 30 % près. L'écart vient du tampon d'oxygène.

### Argon, refroidissement, météorites

`argon_spectrum` et `argon_isochron` lisent l'export du laboratoire tel quel : une ligne par palier, avec l'âge, son erreur et le ³⁹Ar.
Un plateau est fait de 5 paliers consécutifs au moins, avec plus de 50 % du ³⁹Ar, d'âges égaux (χ² à 5 %) et sans pente (Schaen et al. 2021).
J et la constante de désintégration sont retrouvés à partir des âges du tableau : l'âge de l'isochrone est donc sur la même base que ceux du laboratoire.
Contrôle : les isochrones de huit micas et amphiboles de Butte publiées par l'USGS (Lund et al. 2018).

`cooling_path` calcule la température de fermeture de Dodson (1973) de chaque minéral daté, avec sa taille de grain et la vitesse de
refroidissement de sa roche, les deux recalculées jusqu'à ce qu'elles s'accordent. `closure.SYSTEMS` donne les 14 systèmes Ar-Ar et U-Pb.
Un échantillon chauffé par paliers compte pour l'âge de son plateau. Une colonne `Tc (°C)` ajoute les autres méthodes. Un sédiment, dont les grains viennent de plusieurs roches, ne s'ouvre pas sur cette figure.

`age_profile` ajuste deux modèles aux âges mesurés du bord au cœur : une diffusion en volume, et un front derrière lequel un fluide a remplacé
le cristal. `spot=20` compte la largeur du faisceau. Avec `system="Muscovite Ar-Ar"` et `celsius=400`, la longueur de diffusion devient une durée.

`al_mg_isochron` donne (²⁶Al/²⁷Al)₀ et l'âge après les CAI (5,25 × 10⁻⁵, Larsen et al. 2011 ; ²⁶Al : 0,705 Ma) ; δ²⁶Mg* est calculé avec δ²⁵Mg et δ²⁶Mg
quand il manque. `oxygen_three`, `oxygen_excess` et `water_hydrogen` calculent aussi δ¹⁷O, Δ¹⁷O ou le Mg# quand le tableau donne de quoi le faire.

### Dilution isotopique

Le site, « Préparer une dilution isotopique » sur l'accueil ou « Dilution isotopique » dans « Analyser », donne la masse de spike à ajouter,
l'erreur qui en résulte, puis la teneur de chaque échantillon. 29 éléments, avec le blanc et les échantillons radiogéniques.
Le rapport mesuré doit déjà être corrigé des interférences. Le biais de masse est corrigé si tu donnes le même rapport mesuré sur un
standard sans spike. La teneur du spike peut venir de mélanges avec une solution connue. Dans Python :

```python
from geochem import spike

own = spike.Spike("Sm", 149, 147, content=1.0, tracer_share=97, reference_share=0.3)   # µg de Sm par g de solution, % des atomes
spike.plan(own, ppm=4.2, sample=0.1)                       # la dose, le rapport du mélange, l'erreur multipliée par combien
spike.contents(own, [["GR-1", 0.1002, 0.3518, 2.8514, 0.02]])      # nom, g, g de spike, rapport mesuré, son erreur (%, 2σ)
spike.calibrate(own, 2.0, [["M1", 0.5012, 0.4023, 5.8721, 0.02]])   # la teneur du spike, d'après une solution à 2,0 µg/g
spike.bias(own, measured=0.9404)                           # par quoi multiplier les rapports, d'après un standard sans spike
```

**Double spike.** Avec deux isotopes ajoutés et quatre mesurés, le calcul sépare le fractionnement de l'échantillon de celui de
l'instrument (loi exponentielle, Rudge et al. 2009). Le site donne la part de spike à viser, δ contre ton standard, et les meilleures
paires d'isotopes pour qui n'a pas encore de spike. 17 éléments.

```python
from geochem import doublespike

own = doublespike.DoubleSpike("Fe", (56, 54, 57, 58), (2.5, 0.5, 52, 45))     # l'isotope sous la barre d'abord, % des atomes
doublespike.plan(own)                                      # la part de spike à viser, l'erreur
found = doublespike.invert(own, [0.06245, 0.49161, 0.42132])  # 54/56, 57/56, 58/56 mesurés
doublespike.delta(found.natural, "Fe")                     # δ56Fe (‰) ; retire la moyenne de tes standards
doublespike.best_pairs("Fe")                               # les meilleures paires d'isotopes purs
```

### Analyser tout le tableau

Sur la page, « Analyser » travaille sur toutes les analyses à la fois :

- **Noms des roches** : le nom de chaque roche dans 17 diagrammes (2 pour les grès), avec la part des tirages qui restent dans le même
  champ quand les valeurs varient selon leurs erreurs, et l'accord entre les diagrammes qui posent la même question.
- **Contrôle des valeurs** : chaque teneur est comparée à celles des roches publiées de même silice. Une colonne 1000 ou 10 000 fois trop
  forte ou trop faible est signalée comme une unité mal lue, et les totaux hors de 95 à 102 % sont listés.
- **Bilan de masse** : les minéraux à retirer d'une roche mère pour obtenir une roche fille, par moindres carrés sur les éléments majeurs,
  la recherche des meilleurs assemblages et les coefficients de partage que demandent les traces.
- **Formules des minéraux** : pour des analyses de microsonde, le minéral, les cations par formule, Fe²⁺ et Fe³⁺, les pôles, et ce qui est à vérifier.

« Roches publiées en fond » trace derrière les points les contours qui contiennent 50, 75 et 90 % des roches volcaniques, plutoniques ou
sédimentaires publiées. La fiche d'un point donne les six roches publiées les plus proches, avec le DOI de leur article.

```python
from geochem import balance, classified, published, structural

classified.classified(df)                       # un nom par roche et par diagramme
classified.certainty(df)                        # la part des tirages qui le gardent
published.review(df).units                      # {"Zr": 1000} : une colonne lue dans une autre unité
published.nearest(df.iloc[0])                   # les roches publiées les plus proches
balance.balance(df.iloc[0], df.iloc[5], {"olivine": 85, "clinopyroxene": 84, "plagioclase": None}).minerals
structural.formulas(minerals)                   # une formule par analyse de microsonde
```

Les 26 605 roches viennent de la compilation de Gard, Hasterok et Halpin (2019, [10.5194/essd-11-1553-2019](https://doi.org/10.5194/essd-11-1553-2019),
données [10.5281/zenodo.3359791](https://doi.org/10.5281/zenodo.3359791), CC BY 4.0), choisies par `tools/published_rocks.py`. Bilan de masse :
Bryan et al. (1969), [10.1126/science.163.3870.926](https://doi.org/10.1126/science.163.3870.926). Olivine à l'équilibre : Roeder et Emslie (1970),
[10.1007/BF00371276](https://doi.org/10.1007/BF00371276) ; pyroxènes : Putirka (2008), [10.2138/rmg.2008.69.3](https://doi.org/10.2138/rmg.2008.69.3).

### Légende et méthode

Sous chaque figure, « Légende et méthode » donne une légende (nombre d'analyses dessinées, groupes, articles), un paragraphe sur ce qui a été
fait au tableau (limites de détection, analyses retirées, normalisation, recalage…) et les références, en français ou en anglais.
L'archive les donne pour toutes les figures : `legendes_et_methode.txt` et `captions_and_methods.txt`. Le code est dans `geochem/captions.py`.

### Site en anglais

Un lien en haut de la page passe du français à l'anglais et le choix est gardé. Sans choix, le site
est en français pour un navigateur réglé en français, en anglais pour les autres. L'adresse
`https://geochem-autoplotter.vercel.app/?lang=en` ouvre directement l'anglais. Les tableaux et
l'archive à télécharger suivent la langue : en anglais, des virgules entre les colonnes et un point
pour les décimales.

Les textes sont écrits en français dans le code, et `web/english.json` donne leur traduction. Un
texte ajouté sans traduction fait échouer `tests/test_english.py`.

### Sources des limites

La page donne sous chaque figure les articles à citer, selon les réglages choisis (normalisation, fond géochimique,
norme d'eau potable) ; l'archive les réunit dans `a_citer.txt`. En Python :

```python
from geochem.citations import cited, written

print(written(cited("TAS")))
```

| Diagramme | Limites et valeurs |
|-----------|--------------------|
| TAS | Champs de Le Bas et al. (1986), Le Maitre et al. (2002) ; limite alcaline d'Irvine & Baragar (1971), coordonnées de Rickwood (1989) |
| AFM | Irvine & Baragar (1971), coordonnées de Rickwood (1989) ; fer total en FeO |
| K₂O-SiO₂ | Bandes de Rickwood (1989), qui résument les limites publiées |
| Shand | A/CNK corrigé du Ca de l'apatite (10/3 × P₂O₅ en moles) |
| MALI | Équations de Frost et al. (2001) |
| Norme CIPW | Éléments majeurs seuls, sans eau. FeO et Fe₂O₃ mesurés s'ils sont tous les deux dans le tableau, sinon partage du fer total selon Le Maitre (1976), [doi:10.1007/BF00399603](https://doi.org/10.1007/BF00399603). Contrôlée contre celle de [pyrolite](https://github.com/morganjwilliams/pyrolite) : moins de 0,05 % d'écart par minéral sur les roches du Grand Canyon et d'Arizona |
| Nb/Y-Zr/Y | Ligne ΔNb = 0 de Fitton et al. (1997), basaltes |
| Zr/TiO₂-Nb/Y | Winchester & Floyd (1977), numérisé par BIRDS |
| Th/Yb-Nb/Yb | Réseau MORB-OIB de Pearce (2008), numérisé par BIRDS |
| Contexte des granites | Pearce et al. (1984), [doi:10.1093/petrology/25.4.956](https://doi.org/10.1093/petrology/25.4.956) : coordonnées des légendes des figures 3 et 4, recoupées avec BIRDS et GeoplotR ; deux coquilles corrigées (0,55 et non 55 ; 200 et non 2000) |
| Sr-Nd | CHUR : Jacobsen & Wasserburg (1980) ; Terre globale : DePaolo & Wasserburg (1976) |
| Isochrones | York et al. (2004), [doi:10.1119/1.1632486](https://doi.org/10.1119/1.1632486) ; mêmes constantes que les rapports initiaux |
| Concordia, discordia | Wetherill (1956), Tera & Wasserburg (1972) ; âge concordia de Ludwig (1998) ; λ²³⁸U = 1,55125 × 10⁻¹⁰ et λ²³⁵U = 9,8485 × 10⁻¹⁰ par an (Jaffey et al. 1971) ; ²³⁸U/²³⁵U = 137,818 (Hiess et al. 2012) |
| Spectres d'âges | Densité par noyaux : Vermeesch (2012), [doi:10.1016/j.chemgeo.2012.04.021](https://doi.org/10.1016/j.chemgeo.2012.04.021) ; largeur de bande : Botev et al. (2010), [doi:10.1214/10-AOS799](https://doi.org/10.1214/10-AOS799) ; adaptation : Abramson (1982) ; âge maximal de dépôt : Dickinson & Gehrels (2009), [doi:10.1016/j.epsl.2009.09.013](https://doi.org/10.1016/j.epsl.2009.09.013), et Vermeesch (2021), [doi:10.1016/j.gsf.2020.08.008](https://doi.org/10.1016/j.gsf.2020.08.008) |
| Rapports initiaux | λ⁸⁷Rb = 1,3972 × 10⁻¹¹ (Villa et al. 2015), λ¹⁴⁷Sm = 6,524 × 10⁻¹² (Villa et al. 2020) ; CHUR : ¹⁴³Nd/¹⁴⁴Nd = 0,512638, ¹⁴⁷Sm/¹⁴⁴Nd = 0,1967 ; ⁸⁷Sr/⁸⁶Sr minimal : Papanastassiou & Wasserburg (1969) |
| Pb-Pb | NHRL : Hart (1984) |
| Fertilité | Richards & Kerrich (2007), seuils roche totale |
| Oxydation et température du zircon | Loucks et al. (2020), étalonné de FMQ-4,9 à FMQ+2,9 ; Ferry & Watson (2007) |
| Fertilité du zircon | Lu et al. (2016) : Eu/Eu* > 0,3 ; 10⁴(Eu/Eu*)/Y > 1 ; (Ce/Nd)/Y > 0,01 ; Dy/Yb < 0,3 |
| Apatite | Mao et al. (2016) : fonctions du tableau 5, ellipses des figures 7a, 8a, 8c, 10a et 10b |
| Normalisation | McDonough & Sun (1995), Boynton (1984), Sun & McDonough (1989), et 40 compositions au choix (ci-dessous) |

### Normaliser à une autre composition

« Terres rares, autre normalisation » et « Spider, autre normalisation » divisent les
analyses par la composition de ton choix : chondrites, manteau, basaltes océaniques,
croûte, schistes. En Python :

```python
from geochem.diagrams import ree_normalized, spider_normalized
ree_normalized(df, group_col="Rock_type", standard="PAAS_McLennan1989")
spider_normalized(df, group_col="Rock_type", standard="UCC_Rudnick2003")
```

<details>
<summary>Les 40 compositions et leurs sources</summary>

| Nom en Python | Composition | Diagrammes | Source |
|---|---|---|---|
| `CI_McDonough1995` | Chondrite CI, McDonough & Sun (1995) | spectre et spider | [10.1016/0009-2541(94)00140-4](https://doi.org/10.1016/0009-2541%2894%2900140-4) |
| `CI_Sun1989` | Chondrite CI, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `CI_Palme2014` | Chondrite CI, Palme & O'Neill (2014) | spectre et spider | [10.1016/B978-0-08-095975-7.00201-1](https://doi.org/10.1016/B978-0-08-095975-7.00201-1) |
| `CI_ONeill2016` | Chondrite CI, O'Neill (2016) | spectre | [10.1093/petrology/egw047](https://doi.org/10.1093/petrology/egw047) |
| `CI_Anders1989` | Chondrite CI, Anders & Grevesse (1989) | spectre | [10.1016/0016-7037(89)90286-X](https://doi.org/10.1016/0016-7037%2889%2990286-X) |
| `Chondrite_Boynton1984` | Chondrite, Boynton (1984) | spectre | Rare Earth Element Geochemistry, Elsevier, 63-114 |
| `Chondrite_Nakamura1974` | Chondrite, Nakamura (1974) | spectre | [10.1016/0016-7037(74)90149-5](https://doi.org/10.1016/0016-7037%2874%2990149-5) |
| `Chondrite_Thompson1982` | Chondrite, Thompson (1982) | spider | [10.1144/sjg18010049](https://doi.org/10.1144/sjg18010049) |
| `PM_Sun1989` | Manteau primitif, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `PM_McDonough1995` | Manteau primitif, McDonough & Sun (1995) | spectre et spider | [10.1016/0009-2541(94)00140-4](https://doi.org/10.1016/0009-2541%2894%2900140-4) |
| `PM_Palme2014` | Manteau primitif, Palme & O'Neill (2014) | spectre et spider | [10.1016/B978-0-08-095975-7.00201-1](https://doi.org/10.1016/B978-0-08-095975-7.00201-1) |
| `DMM_Workman2005` | Manteau appauvri (DMM), Workman & Hart (2005) | spectre et spider | [10.1016/j.epsl.2004.12.005](https://doi.org/10.1016/j.epsl.2004.12.005) |
| `DM_Salters2004` | Manteau appauvri, Salters & Stracke (2004) | spectre et spider | [10.1029/2003GC000597](https://doi.org/10.1029/2003GC000597) |
| `NMORB_Sun1989` | N-MORB, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `EMORB_Sun1989` | E-MORB, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `OIB_Sun1989` | OIB, Sun & McDonough (1989) | spectre et spider | [10.1144/GSL.SP.1989.042.01.19](https://doi.org/10.1144/GSL.SP.1989.042.01.19) |
| `MORB_Gale2013` | MORB moyen, Gale et al. (2013) | spectre et spider | [10.1029/2012GC004334](https://doi.org/10.1029/2012GC004334) |
| `NMORB_Gale2013` | N-MORB, Gale et al. (2013) | spectre et spider | [10.1029/2012GC004334](https://doi.org/10.1029/2012GC004334) |
| `DMORB_Gale2013` | D-MORB, Gale et al. (2013) | spectre et spider | [10.1029/2012GC004334](https://doi.org/10.1029/2012GC004334) |
| `MORB_Pearce1983` | MORB, Pearce (1983) | spider | Continental Basalts and Mantle Xenoliths, Shiva, 230-249 |
| `ORG_Pearce1984` | Granite de dorsale (ORG), Pearce et al. (1984) | spider | [10.1093/petrology/25.4.956](https://doi.org/10.1093/petrology/25.4.956) |
| `UCC_Rudnick2003` | Croûte supérieure, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `MCC_Rudnick2003` | Croûte moyenne, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `LCC_Rudnick2003` | Croûte inférieure, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `BCC_Rudnick2003` | Croûte totale, Rudnick & Gao (2003) | spectre et spider | [10.1016/B0-08-043751-6/03016-4](https://doi.org/10.1016/B0-08-043751-6/03016-4) |
| `UCC_McLennan2001` | Croûte supérieure, McLennan (2001) | spectre et spider | [10.1029/2000GC000109](https://doi.org/10.1029/2000GC000109) |
| `LCC_McLennan2001` | Croûte inférieure, McLennan (2001) | spectre et spider | [10.1029/2000GC000109](https://doi.org/10.1029/2000GC000109) |
| `BCC_McLennan2001` | Croûte totale, McLennan (2001) | spectre et spider | [10.1029/2000GC000109](https://doi.org/10.1029/2000GC000109) |
| `UCC_Taylor1995` | Croûte supérieure, Taylor & McLennan (1995) | spectre et spider | [10.1029/95RG00262](https://doi.org/10.1029/95RG00262) |
| `LCC_Taylor1995` | Croûte inférieure, Taylor & McLennan (1995) | spider | [10.1029/95RG00262](https://doi.org/10.1029/95RG00262) |
| `BCC_Taylor1995` | Croûte totale, Taylor & McLennan (1995) | spider | [10.1029/95RG00262](https://doi.org/10.1029/95RG00262) |
| `BCC_Weaver1984` | Croûte totale, Weaver & Tarney (1984) | spider | [10.1038/310575a0](https://doi.org/10.1038/310575a0) |
| `TTG_Moyen2012` | TTG archéenne, Moyen & Martin (2012) | spectre et spider | Lithos 148, 312-336 |
| `PAAS_McLennan1989` | PAAS, McLennan (1989) | spectre | Reviews in Mineralogy 21, 169-200 |
| `PAAS_Taylor1985` | PAAS, Taylor & McLennan (1985) | spectre et spider | The Continental Crust: Its Composition and Evolution, Blackwell |
| `PAAS_Pourmand2012` | PAAS, Pourmand et al. (2012) | spectre | [10.1016/j.chemgeo.2011.08.011](https://doi.org/10.1016/j.chemgeo.2011.08.011) |
| `NASC_Gromet1984` | NASC, Gromet et al. (1984) | spectre et spider | [10.1016/0016-7037(84)90298-9](https://doi.org/10.1016/0016-7037%2884%2990298-9) |
| `EUS_Bau2018` | Schiste européen (EUS), Bau et al. (2018) | spectre | [10.1016/j.apgeochem.2018.01.008](https://doi.org/10.1016/j.apgeochem.2018.01.008) |
| `MUQ_Kamber2005` | Alluvions du Queensland (MUQ), Kamber et al. (2005) | spectre et spider | [10.1016/j.gca.2004.08.020](https://doi.org/10.1016/j.gca.2004.08.020) |
| `GLOSS2_Plank2014` | Sédiment subduit (GLOSS-II), Plank (2014) | spectre et spider | Treatise on Geochemistry, 2e éd., vol. 4, chap. 17 |

</details>

Les valeurs viennent de trois compilations publiques (pyrolite, GCDkit 6.3, georunes),
pas d'une relecture de chaque article. Quand deux d'entre elles donnent la même
composition, elles concordent aux arrondis près, sauf pour Nb du manteau de McDonough &
Sun (0,658 ici, 0,685 dans georunes). Une vingtaine ne figurent que dans une seule :
vérifie l'article avant de publier. Les compositions avec une erreur visible ou un article
ambigu sont écartées. Dans Nakamura (1974), Pr, Tb, Ho et Tm n'ont pas été mesurés : ce
sont les valeurs de GCDkit.

Les pôles mantelliques (DMM, EM1, EM2, HIMU) ne sont pas tracés, faute d'une
publication précise à laquelle rattacher les valeurs en circulation.

### Géochimie de l'environnement

![Facteur d'enrichissement des métaux dans deux carottes de Stockholm](docs/enrichment_factor.png)

**Sols et sédiments.** Les métaux sont comparés à un fond naturel : la croûte supérieure de Rudnick &
Gao (2003) ou de McLennan (2001), le shale PAAS de Taylor & McLennan (1985), ou le niveau le plus
profond de chaque carotte (`background="deepest"`).

| Indice | Calcul | Limites des classes |
|--------|--------|---------------------|
| EF | (M/Al) mesuré / (M/Al) du fond ; Fe, Ti ou Sc à la place d'Al avec `reference` | 1, 3, 5, 10, 25, 50 |
| Igeo, Müller (1979) | log₂ (M / 1,5 × fond) | 0, 1, 2, 3, 4, 5 |
| CF, Hakanson (1980) | M / fond | 1, 3, 6 |
| PLI, Tomlinson et al. (1980) | moyenne géométrique des CF tracés | 1 |

Formules et limites relues dans [Kırat & Erdem (2024)](https://doi.org/10.5281/zenodo.13624736), qui
les réunissent. Les fonds sont lus dans pyrolite. ⚠️ Un enrichissement n'est pas toujours une pollution :
Mo, U, V et Cd s'accumulent aussi dans les sédiments déposés sans oxygène.

![Métaux de deux carottes de Stockholm face aux seuils TEC et PEC](docs/sediment_quality.png)

`sediment_quality` place les teneurs face aux seuils de MacDonald et al. (2000),
[10.1007/s002440010075](https://doi.org/10.1007/s002440010075), en ppm de sédiment sec. Sous le TEC, un effet
sur les animaux du fond est peu probable ; au-dessus du PEC, il est probable. Le pourcentage sous chaque métal
est la part d'échantillons au-dessus du PEC. ⚠️ Ces seuils valent pour l'eau douce ; celui du mercure (PEC) n'a
pas pu être vérifié par ses auteurs, faute d'échantillons.

| | As | Cd | Cr | Cu | Pb | Hg | Ni | Zn |
|---|---|---|---|---|---|---|---|---|
| TEC | 9,79 | 0,99 | 43,4 | 31,6 | 35,8 | 0,18 | 22,7 | 121 |
| PEC | 33,0 | 4,98 | 111 | 149 | 128 | 1,06 | 48,6 | 459 |

![Diagramme de Piper des eaux souterraines du Yucatán](docs/piper.png)

**Eaux.** Les ions se lisent en `mg/L`, `µg/L`, `ng/L`, `meq/L`, `mmol/L` ou `µmol/L`, sous toutes leurs
écritures (`HCO3-`, `SO₄²⁻`, `Calcium (Ca2+)`, `Chlorures`, `milligrams per liter`). Les nitrates donnés en
azote (`NO3-N`, `mg/L as N`) et l'alcalinité (`mg/L as CaCO3`) sont convertis. Dans le tableau, une eau est en mg/L, compté
comme des ppm. La géométrie du Piper est recalculée depuis sa définition. Gibbs (1970) n'a pas donné
d'équation pour les limites de ses trois domaines : ils sont nommés, pas tracés. Le bilan ionique
retrouve celui publié pour 1647 eaux du Yucatán, à 0,002 % près en médiane.

`drinking_water` divise chaque teneur par sa limite pour l'eau potable, lue dans le texte officiel :
[directive (UE) 2020/2184](https://eur-lex.europa.eu/eli/dir/2020/2184/oj) (`guideline="EU_2020"`) ou
[recommandations de l'OMS, édition 2026](https://iris.who.int/handle/10665/385570) (`guideline="WHO_2026"`).
Pour l'UE, plomb (10 µg/L) et chrome (50 µg/L) sont les limites en vigueur ; elles passent à 5 et 25 µg/L au plus
tard le 12 janvier 2036. Na, Cl, SO₄, NH₄, Al, Fe et Mn y sont des indicateurs, marqués d'une étoile, pas des
limites de santé. ⚠️ Une eau sous toutes ces limites n'est pas forcément potable : bactéries, pesticides et
solvants ne sont pas vus ici. L'azote des nitrates (`NO3-N`) n'est pas lu comme du nitrate.

### Granulométrie : courbes, D50, tri

Un export de granulomètre laser ou une colonne de tamis, avec une colonne par taille de grains :

| En-tête | Lecture |
|---|---|
| `0.297`, `0.326`… (nombres seuls, en µm, ou en mm si aucun ne dépasse 64) | milieu de la classe ; limite basse pour un Mastersizer 3000. Les `Dx (50)`, `d (0.5)` ou `D50` écrits à côté départagent |
| `63 µm`, `0.5 mm`, `4 phi`, `-1.00phi_2mm`, `#230` ou `230 mesh` (tamis ASTM) | limite basse de la classe, ce que garde un tamis |
| `63-125 µm`, `<63 µm`, `>2 mm` | les limites écrites |

Les valeurs sont des pourcentages, des parts de 1, des pourcentages cumulés (plus fins ou plus
grossiers) ou des masses, si l'en-tête le dit ou s'il y a le fond des tamis (`pan`). `grain_curves` trace les fréquences, `grain_cumulative`
les courbes cumulées, `grain_sorting` la taille moyenne et le tri de Folk et Ward (1957). Le tableau
à télécharger contient D10, D50, D90, la moyenne, le tri, l'asymétrie, l'acuité et leurs noms.
La texture se déduit des mêmes colonnes quand le sable, le silt et l'argile ne sont pas donnés.

Les tailles peuvent aussi être les unes sous les autres, avec une colonne par échantillon, comme Mastersizer les exporte
en colonnes : le tableau est remis dans le bon sens.

Sur un export Beckman Coulter publié par l'USGS, D10, D50 et D90 sont retrouvés à 0,2 % près. Sur 24 exports
publics de Mastersizer sur 25, l'écart médian avec les valeurs du logiciel est aussi de 0,2 % au plus. Une mesure dont
l'export ne contient pas les grains les plus gros s'en écarte davantage : c'est le cas de 6 des 10 mesures du dernier.

### Texture : sable, silt, argile

`folk_texture` nomme les sédiments selon Folk (1954) : 90, 50 et 10 % de sable, puis un rapport
silt/argile de 2:1 ou 1:2. `usda_texture` nomme les sols selon les douze classes de l'USDA.

Les colonnes sont reconnues en français et en anglais (`Sand (%)`, `Percent_Silt`, `% argile`,
`Limons fins`…), en %, en g/kg ou en parts de 1. Les graviers sont mis de côté et le reste est
ramené à 100 %. Une ligne dont la somme est loin de 100 % n'est pas tracée. Les deux noms sont
aussi dans le tableau à télécharger.

### Âge moyen pondéré

`weighted_mean_age(df, group_col="Sample")` dessine chaque âge avec son erreur à 2σ et la bande de
leur moyenne pondérée à 95 %, un cadre par groupe. Quand les âges se dispersent plus que leurs
erreurs ne le permettent (moins de 5 % de chances), l'erreur est multipliée par la racine du MSWD et
la figure écrit `excess scatter`. Les âges aberrants sont écartés par le critère de Chauvenet et
marqués d'une croix ; `reject=False` les garde tous. `order="table"` montre une dérive de l'appareil.

L'erreur est celle des mesures seules : ajoute celles de l'étalon et de la constante de
désintégration avant de comparer deux méthodes. Les âges peuvent venir de l'U-Pb, ou d'une colonne
`Re-Os age`, `40Ar/39Ar age`, `K-Ar age`, `(U-Th)/He age`.

### Carte des échantillons

`sample_map(df, group_col="Site")` place les échantillons d'après leur latitude et leur longitude, en
degrés décimaux ou écrites `48°44'56"N`, ou d'après les mètres d'une grille (`Easting`, `Northing`).
`color="Cu"` ou `color="Ni/Cu"` remplace les groupes par une échelle de couleurs, en log quand les
valeurs s'étalent. `scale="linear"` ou `"log"` impose l'échelle.

### Couleur selon une valeur

Les points et les courbes de presque toutes les figures peuvent prendre la couleur d'une teneur, d'un
rapport ou d'un âge, avec l'échelle à côté. Les groupes gardent leur forme, et un échantillon sans
valeur est gris. Sur la page : « Ou selon une valeur ». En Python :

```python
from geochem.by_value import ValueColors, by_group
from geochem.customize import customize
from geochem.diagrams import tas

values = ValueColors(by_group(df, "Unit", df["MgO"]), "MgO (wt%)", cmap="plasma")
customize(tas(df, group_col="Unit"), values=values)
```

`scale="log"` ou `"linear"` impose l'échelle ; sinon elle suit l'étalement des valeurs. Les profils,
les logs et les figures dont un point n'est pas un échantillon gardent leurs couleurs.

Les côtes et les frontières viennent de [Natural Earth](https://www.naturalearthdata.com) (domaine
public, 1:50 000 000). Elles sont tracées quand la carte fait au moins un degré.

### Le long d'une coupe ou d'une carotte

![Plomb, cadmium, cuivre et zinc dans une carotte de Stockholm](docs/depth_profile.png)

Une colonne par élément, sur la même échelle de profondeur (`Profondeur (cm)`, `Depth`) ou de
hauteur (`Côte (m)`, `Height`). Un intervalle comme `0-2` est placé à son milieu. Les minéraux
(`Illite (%)`) et les autres colonnes de nombres (`d13C (‰)`) se tracent aussi.

Des groupes superposés sont les unités de la coupe, nommées sur le côté. Des groupes qui se
recouvrent sont plusieurs carottes, une courbe chacune, ou une seule avec `only` :

```python
from geochem.diagrams import depth_profile
depth_profile(df, group_col="Site", only="Skurusundet (St. 7)", unit="cm",
              elements=["Pb", "Cd", "Cu", "Zn"], marks="12-20 : A\n30 : B")
```

`units` choisit l'unité affichée ; les valeurs sont converties. Sans lui, les éléments sont en ppm :

```python
depth_profile(df, units="mg/kg")                       # tous les éléments
depth_profile(df, units={"Hg": "ppb", "Fe": "wt%"})    # colonne par colonne
depth_profile(df, units=dataset.shown_units)           # celles du fichier, écrites comme dans le fichier
```

Sur la page, le profil garde l'unité du fichier. « Unité des éléments » la change partout, « Chaque colonne » pour une seule.

### Log stratigraphique

![Log : étages, formations, lithologie, δ¹³C, Hg, Hg/COT, COT et Δ¹⁹⁹Hg, données inventées](docs/strat_log.png)

`strat_log` met à côté des courbes les subdivisions et la colonne lithologique. Le tableau donne les
mesures ; le reste se tape, une chose par ligne (les données de cette image sont inventées) :

```python
from geochem.diagrams import strat_log
strat_log(df, unit="m",
          layers="Stage\n10 - 16 : Stage 2 #CFE3B4\n16 - 19 : Stage 1",
          beds="10 - 12 : sable, glauconie\n12 - 12.5 : lignite\n12.5 - 15 : argile, racines, 80 %",
          curves="d13C bulk + d13C n-C27\nHg : 30\nHg/TOC si TOC > 0.5\nTOC log",
          marks="11.5 - 13.5 : A\nHg | 13 : Peak 2\nd13C bulk | 13.4 - 12 : Shift?")
```

| Courbes | |
|---|---|
| `A + B` | deux courbes sur le même axe |
| `A/B` | un rapport |
| `A : 30`, `A : 0 à 1 nom` | une ligne, une bande grise |
| `A log` | une échelle logarithmique |
| `A si B > 0.5` | seulement les échantillons où B dépasse 0,5 |
| `A #C4302B tirets` | la couleur et le trait (`tirets`, `pointillés`) |
| `A [0 - 60]` | les bornes de l'axe ; `[60 - 0]` l'inverse |
| `A "Mercure (ppb)"` | un autre nom |

Une couleur peut finir n'importe quelle ligne : une subdivision, un banc, un repère.

Pour les repères, un intervalle fait un bandeau (gris sans nom), un niveau une ligne ;
`Courbe | niveau : nom` écrit sur la courbe et `Courbe | de - à : nom` trace une flèche, en tirets si le nom
finit par `?`. Les bancs se collent aussi depuis Excel (haut, bas, roche). Les roches et leur contenu
se tapent en français ou en anglais ; la liste est dans `geochem/diagrams/lithology.py` et `pictos.py`. Les motifs sont
simplifiés, ce ne sont pas les figurés normalisés du FGDC. Une `lacune` coupe les courbes.

#### Choisir les colonnes

`shown=["period"]` ne montre que le système, `shown=["age", "facies"]` que l'étage et les faciès. Les colonnes possibles :
`eon`, `era`, `period`, `epoch`, `age`, `layers` (colonnes de gauche), `environment` (milieu), `facies`, `beds` (lithologie) et `pictos`.
Sans `shown`, tout ce qui est tapé est montré. Sur la page, ce sont les cases de « Colonnes à montrer », dans l'onglet Couches.

#### Dessiner le log à la main

Sur la page, un clic sur le log, ou « + Couche », ouvre une petite fenêtre : roche, faciès, âge, autre colonne ou
repère. La couche part de la fin de la précédente ; ses deux limites se tirent à la souris ou au doigt, et le contact avec la
voisine suit. « Couche suivante » continue la coupe. Un clic sur une couche, dans la figure ou dans la liste du panneau, la
modifie ou l'efface. L'onglet Courbes allume et éteint chaque courbe d'un clic.

#### Âges géologiques

![Log avec système, série et étage aux couleurs de la charte ICS, données inventées](docs/ages.png)

```python
strat_log(df, unit="m", ages="""0 - 8 : Hettangien
8 - 20 : Rhétien
20 - 30 : Norien""", language="fr")
```

Un étage suffit : la série et le système qui le contiennent s'ajoutent, avec leurs noms et leurs couleurs officielles.
Les 178 unités de la charte sont reconnues en français et en anglais, de l'éonothème à l'étage, ainsi qu'une partie
d'unité (`Albien supérieur`) et un doute (`Albien ?`). Un nom hors de la charte est gardé sans couleur ; `#F4C27A` en fin de ligne
en donne une. Un nom de la charte écrit dans
`layers` prend aussi sa couleur.

Noms, ordre et couleurs : Commission internationale de stratigraphie, [données de la charte](https://github.com/i-c-stratigraphy/chart),
licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). À citer : Cohen, Harper, Gibbard & Car 2025, *Episodes* 48:105-115,
[doi:10.18814/epiiugs/2025/025001](https://doi.org/10.18814/epiiugs/2025/025001). Quatre noms français y sont corrigés ;
le détail est dans `geochem/diagrams/ages.py`.

#### Faciès et milieux de dépôt

![Log avec milieux, faciès et pictos, données inventées](docs/facies.png)

Une ligne par faciès : l'intervalle, le faciès, puis les pictos à dessiner à côté du log.

```python
strat_log(df, unit="m", facies="""0 - 3 : plaine d'inondation, racines, fentes de dessiccation
3 - 7 : barre de méandre, base érosive, stratifications en auge
7 - 9 : St, fluviatile
9 - 12 : mon faciès (X1) #CFE3B4, terriers""")
```

La bibliothèque range 111 faciès dans 18 milieux : cône alluvial, fluviatile, sols et marais, lacustre, éolien, glaciaire,
volcanique, deltaïque, estuarien, plaine de marée, lagune et cordon littoral, plage et plate-forme, plate-forme
carbonatée, récif, évaporitique, talus, éventail sous-marin, pélagique. Chacun a sa couleur, et la légende se groupe
par milieu. Un mot commun à plusieurs milieux suit celui qui est tapé (`chenal, deltaïque`), sinon celui de la ligne du dessus.
Un nom qui n'est pas dans la bibliothèque est gardé tel quel.

Les pictos rangés avec un faciès sont ceux qu'on y trouve souvent, pas un diagnostic : la figure ne montre que ceux que tu tapes.
Les noms sont ceux des manuels de sédimentologie. Les codes publiés décrivent un banc sans dire son milieu :
`Gmm` à `Fr` (Miall 1978, 1996, sans ses codes C et P), `Dmm` à `Dcg` (Eyles, Eyles & Miall 1983,
[doi:10.1111/j.1365-3091.1983.tb00679.x](https://doi.org/10.1111/j.1365-3091.1983.tb00679.x)), `Ta` à `Te` (Bouma 1962).
Ces listes ont été recoupées avec des articles qui les reproduisent, pas avec les originaux.

![Les 90 pictos](docs/pictos.png)

`facies_text` (`auto`, `name`, `code`), `facies_width` et `picto_size` règlent ces colonnes ;
`language="fr"` écrit le log en français. La liste complète est dans `geochem/diagrams/facies.py` et `geochem/diagrams/pictos.py`.

Le reste se règle par arguments : `window="12 - 14"` pour une partie de la coupe, `key="coquilles : Unio shells #1F6FB2"`
pour renommer, recolorer ou retirer un motif de la légende, `key_place` (`bottom`, `right`, `none`), les dimensions en
pouces (`height`, `curve_width`, `log_width`, `layer_width`), l'échelle (`scale`, `step`), les tailles de texte,
l'épaisseur des courbes, les couleurs des repères et les noms des échantillons.

Les bandeaux et les cadres épais existent pour toutes les figures :
`customize(fig, band_color="#FBBA95", font_family="Carlito")`. Carlito, de mêmes largeurs que
Calibri, est fournie avec l'outil (licence [SIL OFL](geochem/fonts/OFL.txt)).

### Matériaux de référence

Les analyses de verres, de minéraux et de poudres de référence sont reconnues à leur nom dans ton
tableau (`NIST612_5`, `BHVO-2G`, `AGV-2`, `DUR_286`, `GJ-1`…). « Matériaux de référence » trace
mesuré / recommandé, élément par élément, et le tableau des écarts (moyenne, dispersion,
écart en %) se télécharge. Une case les retire des autres figures. Rien n'est retiré sans
que tu le demandes. En Python :

```python
from geochem.diagrams import measured_vs_recommended
from geochem.reference_materials import accuracy_table, materials_of
measured_vs_recommended(df)
accuracy_table(df)                       # une ligne par matériau et par élément
rocks = df[materials_of(df).isna()]      # sans les matériaux de référence
```

« Dérive de la séance » suit ces analyses dans l'ordre du tableau : une ligne et son pourcentage
apparaissent quand la dérive dépasse la dispersion (95 %). « Recaler les concentrations sur » un
matériau multiplie chaque élément par valeur recommandée / valeur mesurée, avec la moyenne de ses
analyses ou une droite qui suit la dérive. Un élément sans valeur recommandée, ou dont les
analyses se dispersent de plus de 30 %, reste comme mesuré : la page et `recalage.txt` le disent.

```python
from geochem.diagrams import session_drift
from geochem.session import correction, recalibrated
session_drift(df)
correction(df, "AGV-2").factors             # le facteur de chaque élément, ligne par ligne
df = recalibrated(df, "AGV-2", drift=True)
```

« Résumé par groupe » donne le nombre d'analyses, la moyenne, l'écart-type, la médiane, le minimum
et le maximum de chaque valeur : `geochem.summary.summary(df, "Rock_type")` en Python.

<details>
<summary>Les 57 matériaux et leurs sources</summary>

| Matériau | Famille | Valeurs | Source |
|---|---|---|---|
| Durango apatite | Apatites | 25 | [Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) ; [Apen (2022)](https://doi.org/10.25349/D94K79) ; [Chappell et al. (2022)](https://doi.org/10.2138/am-2022-8589) ; [Dremel et al. (2026)](https://doi.org/10.5281/zenodo.18661110) |
| Madagascar apatite | Apatites | 22 | [Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) ; [Apen (2022)](https://doi.org/10.25349/D94K79) |
| McClure Mountain apatite | Apatites | 18 | [Apen (2022)](https://doi.org/10.25349/D94K79) |
| OD306 | Apatites | 18 | [Apen (2022)](https://doi.org/10.25349/D94K79) |
| CTA-AC-1 | Apatites | 16 | [Dybczynski et al. (1991), in Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) |
| 91500 | Zircons | 16 | [iolite, d'après Wiedenbeck et al. (1995) et GeoReM](https://doi.org/10.1111/j.1751-908X.1995.tb00147.x) ; [Apen (2022)](https://doi.org/10.25349/D94K79) |
| GJ-1 | Zircons | 18 | [iolite, d'après Liu et al. (2010)](https://doi.org/10.1007/s11434-010-3052-4) ; [Apen (2022)](https://doi.org/10.25349/D94K79) |
| Plešovice | Zircons | 17 | [Apen (2022)](https://doi.org/10.25349/D94K79) ; [iolite, d'après Sláma et al. (2008)](https://doi.org/10.1016/j.chemgeo.2007.11.005) |
| NIST SRM 610 | Verres NIST | 69 | [Jochum et al. (2011)](https://doi.org/10.1111/j.1751-908X.2011.00120.x) |
| NIST SRM 612 | Verres NIST | 68 | [Jochum et al. (2011)](https://doi.org/10.1111/j.1751-908X.2011.00120.x) |
| NIST SRM 614 | Verres NIST | 68 | [Jochum et al. (2011)](https://doi.org/10.1111/j.1751-908X.2011.00120.x) |
| NIST SRM 616 | Verres NIST | 60 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BCR-2G | Verres USGS | 68 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BHVO-2G | Verres USGS | 65 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BIR-1G | Verres USGS | 62 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSA-1G | Verres USGS | 67 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSC-1G | Verres USGS | 67 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSD-1G | Verres USGS | 68 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GSE-1G | Verres USGS | 69 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| ATHO-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| BM90/21-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GOR128-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| GOR132-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| KL2-G | Verres MPI-DING | 73 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| ML3B-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| StHs6/80-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| T1-G | Verres MPI-DING | 75 | [GeoReM, Jochum et al. (2005)](https://doi.org/10.1111/j.1751-908X.2005.tb00904.x) |
| MKED1 | Titanites | 24 | [Droubi et al. (2023)](https://doi.org/10.1111/ggr.12488) |
| BLR-1 | Titanites | 24 | [Droubi et al. (2023)](https://doi.org/10.1111/ggr.12488) |
| R632 | Rutiles | 11 | [Axelsson et al. (2018)](https://doi.org/10.1111/ggr.12213) |
| KNW | Rutiles | 6 | [Meng et al. (2024)](https://doi.org/10.1039/D4JA00190G) |
| BHVO-1 | Poudres de roches (USGS) | 34 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| BHVO-2 | Poudres de roches (USGS) | 33 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| BCR-1 | Poudres de roches (USGS) | 34 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| BCR-2 | Poudres de roches (USGS) | 39 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| BIR-1 | Poudres de roches (USGS) | 31 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) ; [USGS Bulletin 1623](https://doi.org/10.3133/b1623) ; [USGS Open-File Report 86-220](https://doi.org/10.3133/ofr86220) |
| DNC-1 | Poudres de roches (USGS) | 37 | [USGS Bulletin 1623](https://doi.org/10.3133/b1623) ; [USGS Open-File Report 86-220](https://doi.org/10.3133/ofr86220) |
| W-2 | Poudres de roches (USGS) | 41 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) ; [USGS Bulletin 1623](https://doi.org/10.3133/b1623) ; [USGS Open-File Report 86-220](https://doi.org/10.3133/ofr86220) |
| AGV-1 | Poudres de roches (USGS) | 47 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| AGV-2 | Poudres de roches (USGS) | 43 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| GSP-1 | Poudres de roches (USGS) | 30 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| GSP-2 | Poudres de roches (USGS) | 37 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| G-2 | Poudres de roches (USGS) | 12 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| RGM-1 | Poudres de roches (USGS) | 6 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| SY-3 | Autres poudres de roches | 12 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| JA-2 | Autres poudres de roches | 10 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| NIST SRM 2704 | Sols et sédiments | 34 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| NIST SRM 2709 | Sols et sédiments | 26 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| NIST SRM 2710 | Sols et sédiments | 30 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| NIST SRM 2711 | Sols et sédiments | 40 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| TILL-4 | Sols et sédiments | 39 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| LKSD-3 | Sols et sédiments | 34 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| STSD-2 | Sols et sédiments | 41 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| GSD-3 | Sols et sédiments | 32 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| GSD-5 | Sols et sédiments | 31 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| GSD-6 | Sols et sédiments | 42 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |
| GSD-12 | Sols et sédiments | 10 | [USGS Open-File Report 02-223](https://doi.org/10.3133/ofr02223) |

</details>

Un minéral naturel varie d'un cristal à l'autre : pour les apatites et les zircons, la
valeur est la moyenne des sources citées, et la bande grise de la figure montre l'étendue
des analyses publiées. Ce n'est pas une valeur certifiée. Plešovice est zoné, prends ses
écarts avec prudence.

Les poudres (BHVO-2, BCR-2, AGV-2, NIST 2710…) sont distinguées des verres faits avec elles
(BHVO-2G, BCR-2G…). Leurs valeurs sont celles du Service géologique des États-Unis : les
« proposed values » du rapport 02-223, complétées pour W-2, DNC-1 et BIR-1 par le Bulletin 1623
et ses corrections. Elles datent de 1984 à 2002 : pour publier, compare au certificat
d'aujourd'hui ou à GeoReM. Un nom court (`W-2`, `G-2`, `GSD-3`…) n'est pris pour un matériau
que si l'analyse lui ressemble. NIST 2709a, 2710a et 2711a sont d'autres poudres, et ne sont
pas comparées.

Les valeurs des verres viennent de bibliothèques publiques (latools, lasertram, iolite) qui
reprennent GeoReM : NIST 610, 612, 614 et 616, BCR-2G, BHVO-2G et GSD-1G y concordent,
les autres verres ne sont que dans une seule. Vérifie GeoReM avant de publier.

## Apatites : roche, gisement, halogènes

![Apatites du porphyre de Taurus dans le diagramme des types de gisement](docs/apatite_deposit.png)

`apatite_source`, `apatite_deposit` et `apatite_porphyry` appliquent les fonctions
discriminantes de [Mao et al. (2016)](https://doi.org/10.2113/econgeo.111.5.1187) : d'abord roche,
carbonatite ou gisement, puis le type de gisement, puis les porphyres et les skarns. Chaque
ellipse contient environ 95 % des grains d'un groupe de l'article, et elles se recouvrent.

- **Une ellipse n'est pas une preuve.** Sur le porphyre connu de Taurus, en Alaska
  ([Kelley et al. 2022](https://doi.org/10.5066/P99KTPHU)), 28 des 94 grains de forage seulement
  tombent dans le champ des porphyres (valeurs sous la limite de détection comptées à la moitié).
  Les auteurs conseillent de croiser avec la géologie.
- **Éléments demandés.** `apatite_source` : Mn, Sr, Y, La, Ce, Eu, Dy, Yb, Pb, Th, U.
  `apatite_deposit` : les mêmes sans La ni Pb ; avec Mg et Pb, un second diagramme
  s'ajoute. `apatite_porphyry` : Mg, Mn, Sr, Y, Ce, Eu, Yb, Pb, Th, U. MgO et MnO de la
  microsonde conviennent.
- **`apatite_halogens`** place F, Cl et OH dans leur site du minéral. OH n'est pas mesuré :
  c'est ce que laissent F (3,77 % dans une fluorapatite pure) et Cl (6,81 % dans une chlorapatite).
- **L'oxybaromètre au manganèse** de Miles et al. (2014) n'est pas proposé : des expériences
  ([Stokes et al.](https://figshare.le.ac.uk/articles/journal_contribution/12181929))
  montrent que Mn suit la composition du magma, pas son oxydation.

Une table est lue comme de l'apatite quand P₂O₅ dépasse 30 % ou, sans oxydes, quand Zr est bien
plus bas que Y.

## Exemple : fertilité de zircons publiés

```bash
python examples/zircon_alaska.py
```

![Fertilité du zircon, est de l'Alaska](docs/zircon_fertility.png)

852 grains de zircon de 54 échantillons de l'est de l'Alaska, dont le district à
Cu-Mo de Taurus ([Kreiner & Vazquez 2022](https://doi.org/10.5066/P9Q6GYMH), USGS,
CC0). Les tables sont lues telles quelles ; les grains à inclusions écartés par les
auteurs le sont aussi ici.

| Période | Grains | Eu/Eu* > 0,3 | 10⁴(Eu/Eu*)/Y > 1 | (Ce/Nd)/Y > 0,01 | Dy/Yb < 0,3 |
|---|---|---|---|---|---|
| 55-57 Ma | 28 | 0 % | 32 % | 0 % | 4 % |
| 66-74 Ma | 423 | 93 % | 96 % | 74 % | 90 % |
| 95-112 Ma | 256 | 43 % | 81 % | 26 % | 77 % |
| 116-133 Ma | 89 | 100 % | 100 % | 67 % | 99 % |
| 181-199 Ma | 56 | 98 % | 100 % | 79 % | 100 % |

Ces critères décrivent le magma. Ils ne prouvent pas la présence d'un gisement, et les
groupes les plus petits reposent sur 2 à 6 échantillons.

![Oxydation et température des mêmes zircons](docs/zircon_redox.png)

Le même script trace l'oxydation du magma en fonction de la température. Les
intrusions de 116-133 Ma ressortent comme les plus oxydées (médiane FMQ+2,4), celles
de 55-57 Ma comme les plus réduites (FMQ-0,8).

- **Température** : le calcul redonne les 1021 valeurs publiées par l'USGS, à moins de
  2 °C près (aTiO₂ = 0,7, aSiO₂ = 1).
- **Oxydation** : à lire par population, pas grain par grain. L'erreur type est de
  0,6 unité log, et des mesures directes de la valence de l'uranium
  ([Houchin, thèse Caltech](https://thesis.caltech.edu/18771/)) trouvent cette méthode
  moins juste et moins précise sur certains zircons. Les bandes grises sont hors du
  domaine d'étalonnage.

## Personnalisation

Toute figure retournée peut être affinée avec `customize()`.

### Méthode A — raccourcis clavier (rapide)

```python
from geochem.customize import customize

fig = geochem.diagrams.tas(df, group_col="Rock_type")
customize(fig,
    title="Suite volcanique — TAS", title_fontsize=14, title_weight="bold",
    xlabel=r"SiO$_2$ (wt%)", ylabel=r"Na$_2$O + K$_2$O (wt%)",
    xlim=(40, 80), ylim=(0, 14),
    legend_loc="upper left", legend_title="Lithologie",
    font_family="serif",
    marker_size=80, marker_edgecolor="black", marker_edgewidth=0.8,
)
geochem.save_figure(fig, "tas_final", formats=("pdf", "png"))
```

Raccourcis disponibles : `title`, `title_fontsize`, `title_color`, `title_weight`,
`title_loc`, `xlabel`/`ylabel`, `xlim`/`ylim`, `xscale`/`yscale`,
`xticks`/`yticks`, `xticklabels`/`yticklabels`, `xlabel_fontsize`/`ylabel_fontsize`,
`xtick_fontsize`/`ytick_fontsize`, `xtick_rotation`, `invert_x`/`invert_y`,
`legend_loc`, `legend_fontsize`, `legend_title`, `legend_ncol`, `show_legend`,
`font_family`, `font_size`, `figsize`, `facecolor`, `dpi`, `marker_size`,
`marker_shape`, `marker_fill`, `marker_color`, `marker_edgecolor`, `marker_edgewidth`,
`marker_alpha`, `line_width`, `band_color`, `group_styles`, `point_styles`, `point_names`.

### Style par groupe (forme · intérieur · couleur · taille · opacité)

![Les 145 symboles](docs/symbols.png)

20 formes en 7 remplissages, et 5 croix. Chaque groupe a son propre style :

```python
styles = {
    "Basalt":   {"color": "#d62728", "marker": "^", "size": 90},                  # plein
    "Andesite": {"color": "#2ca02c", "marker": "s", "fill": "open"},              # vide
    "Dacite":   {"color": "#1f77b4", "marker": "o", "fill": "ring", "size": 70},  # anneau
    "Rhyolite": {"color": "#9467bd", "marker": "star4", "fill": "light", "alpha": 0.7},
}
fig = geochem.diagrams.tas(df, group_col="Rock_type")
customize(fig, group_styles=styles, marker_edgecolor="black")
```

Les clés sont les valeurs du `group_col`. Clés de style : `color`, `marker`, `fill`,
`size`, `alpha`, `edgecolor`. Remplissages : `full`, `open`, `ring`, `dot`, `half`,
`light` (pastel), `white` (fond blanc). `geochem.markers.symbol_chart()` dessine la
planche ci-dessus, et `geochem.style.palette_colors("viridis", 5)` donne les couleurs
d'une des 13 palettes, dont 5 lisibles par les daltoniens. La légende est
automatiquement mise à jour pour refléter ces styles. Dans l'application,
ces contrôles apparaissent automatiquement par catégorie dès qu'un
regroupement est actif.

Pour écrire le nom des échantillons à côté des points, dans l'ordre du tableau
(`None` : pas de nom) :

```python
names = {g: list(s) for g, s in df.groupby("Rock_type")["Sample"]}
customize(fig, point_names=names)
```

Les noms des champs d'un diagramme (en italique) s'écartent des points sans changer de champ. Dans un
champ plein, le nom reste, écrit par-dessus les points avec un bord blanc.

Pour changer un seul échantillon, donne son rang dans son groupe, à partir de 0 (groupe
`""` pour une figure sans groupes). Ce qui n'est pas précisé vient du groupe :

```python
customize(fig, point_styles={"Basalt": {2: {"color": "#e00000", "marker": "*", "size": 150}}})
```

`geochem.load()` garde la ligne de chaque analyse dans le fichier, telle qu'un tableur la
numérote : `dataset.lines`, dans l'ordre de `dataset.df`.

Dans l'application, « Enregistrer mes réglages » garde le style dans un fichier
`reglages.json`, à reprendre plus tard ou sur un autre tableau.

### Méthode B — objet `PlotConfig` (contrôle maximal, réutilisable)

```python
from geochem.customize import customize, PlotConfig, AxisConfig, TitleConfig, LegendConfig

cfg = PlotConfig(
    figsize=(10, 6), dpi=300,
    title=TitleConfig(text="REE", fontsize=15, fontweight="bold", loc="left", pad=12),
    x=AxisConfig(label="REE", label_fontweight="bold", grid=True, grid_linestyle=":"),
    y=AxisConfig(label="Sample / Chondrite", scale="log", lim=(1, 300), minor_ticks=True),
    legend=LegendConfig(loc="upper right", title="Rock type", ncol=2, frameon=True),
    line_width=2.0,
    annotations=[dict(text="Eu anomaly", xy=(5, 12), xytext=(6, 40),
                      arrowprops=dict(arrowstyle="->"))],
)

fig = geochem.diagrams.ree_pattern(df, group_col="Rock_type")
customize(fig, cfg)
```

Un même `PlotConfig` peut être réutilisé sur toutes les figures pour un rendu
homogène (charte graphique). Voir `examples/customization_demo.py`.

### Zones surlignées

Une partie d'une figure peut être mise en évidence, après `customize()` :

```python
geochem.highlight(fig, x=(50, 57), y=(2, 6), name="Zone A")           # un rectangle
geochem.highlight(fig, y=(2.5, 3), color="#7CFC5B")                   # une bande : sans x, toute la largeur
geochem.highlight(fig, x=(50, 57), y=(2, 6), shape="oval", edge=True)
geochem.highlight(fig, points=[(50, 2), (57, 3), (52, 6)], shape="free")
```

- Une zone est tenue par les valeurs des axes, pas par l'image : elle reste au même endroit des données si la taille ou
  l'échelle change. Elle passe sous les points et les noms de champs.
- `panel` choisit un des diagrammes d'une planche, par son nom : `from geochem.highlight import frames`, puis `frames(fig)`.
- Sur un profil ou un log, `y` est un niveau et `columns=("Zn", "Pb")` limite la zone à ces colonnes.

Sur la page : bouton « Surligner », puis glisser sur la figure (rectangle, ovale, bande, main levée).

### Barres d'erreur et mesures répétées

Les colonnes d'erreur écrites à côté des éléments sont lues : `Zn Err`, `Zn.Error`, `Mg Error1s`, `Sr88_ppm_2SE`,
`Si(Error%)`, `RSD`, `±`, et le bloc « 1 sigma error » de GLITTER. Deux colonnes pour une valeur
(`Age_Unc_Minus`, `Age_Unc_Plus`) donnent leur moyenne. `errors()` les donne à 1σ, dans les unités et sur les
lignes de `canonical_df()` :

```python
data = geochem.load("mesures.csv")
df, errors = data.canonical_df(), data.errors()      # data.errors(unsaid=2) si l'appareil les donne à 2σ sans le dire
draw = geochem.diagrams.tas
fig = draw(df)
geochem.error_bars(fig, draw, df, errors, times=2)   # barres à 2σ, avant customize()

moyenne, ecart_type, lignes = geochem.average(df, df["Sample"], errors)   # un point par échantillon
```

- Une somme ou un rapport prend l'erreur de chacun de ses éléments, supposées indépendantes.
- Pas d'erreur pour une valeur sous la limite de détection, ni de barres sur les triangles, les spectres, les statistiques
  ou au-delà de 1000 analyses. Les isochrones gardent leurs propres erreurs.
- La barre d'une moyenne est l'écart-type des mesures (pas l'erreur sur la moyenne). Un échantillon mesuré une seule
  fois garde l'erreur du fichier.

Sur la page : « Erreurs et mesures répétées ».

### Tous les points d'une colonne, et l'aire sous sa courbe

Dans un profil ou un log, `column_styles` change tous les points d'une colonne, quel que soit leur groupe :

```python
geochem.customize(fig, column_styles={"Hg": {"color": "#d7263d", "marker": "D", "size": 90, "alpha": 0.8}})
```

`areas` donne la couleur et l'opacité de l'aire, sur `depth_profile` comme sur `strat_log` (qui n'en remplit aucune
sans cela) :

```python
geochem.depth_profile(df, areas={"Hg": {"color": "#d7263d", "alpha": 0.4}})
```

Sur la page : clique un point, puis « Modifier : Toute la colonne Hg ». Ou bien « Chaque colonne : unité, points, aire »
(profil) ou « Points et aire de chaque colonne » (log) dans les réglages.

## Exports bruts des appareils

Les fichiers s'ouvrent comme le logiciel les écrit, sans rien retoucher :

| Appareil | Ce qui est lu | Essayé sur |
|---|---|---|
| Ablation laser, GLITTER | bloc des teneurs, limites de détection comprises ; numéros d'ordre ôtés des noms | un export réel (GLITTER 4.4.4) |
| Laboratoire ALS, base de données | en-têtes `SiO2_%_ME_XRF26`, `Ba_ppm_ME_MS81` ; plusieurs méthodes pour un élément : la plus complète, ses trous comblés par les autres | tableaux publiés par l'USGS |
| Eaux et sédiments, bases de l'USGS | en-têtes `Ca_mgL`, `As_T_mgL`, `Al_by_fusion` ; -9999 pour une valeur absente, -0.1 pour « <0.1 » | tableaux publiés par l'USGS |
| Datation U-Pb, bases de l'USGS | en-têtes `207Pb_235U_Ratio_Unc_1sig_abs`, `Pb206U238Unc`, `RHOWetherill`, `204Pbcorr_…` | tableaux publiés par l'USGS |
| Ablation laser, tableaux d'iolite ou de LADR | en-têtes `Fe_ppm_m57`, `57Fe`, colonnes `_LOD` | tableaux publiés qui gardent ces en-têtes |
| Microsonde CAMECA | en-têtes `Weight% SiO2`, `W%(Si)` ou `Ox%(Si)`, noms pris dans « Comment », atomes % et limites de détection laissés de côté | en-têtes imités |
| ICP-MS Agilent, MassHunter | élément au-dessus de plusieurs colonnes (`Conc.`, `CPS`, `RSD`), modes de gaz, étalons internes laissés de côté, blancs, étalons et analyses rejetées (`Rjct`) retirés | exports réels |
| ICP-OES PerkinElmer, Syngistix | une ligne par raie (`Analyte Name`, `Reported Conc (Samp)`) réunie en une ligne par échantillon | un export réel |
| Chromatographie ionique, Chromeleon | une feuille par ion, réunies avec leur colonne « Amount » ; ou le résumé, avec le nom et l'unité des ions sous l'en-tête | exports réels |
| ICP-MS Thermo Element 2 et XR | cinq lignes par solution (`Intensity AVG`, `Concentration AVG`…) réunies en une, isotopes `Li7(LR)`, unité à droite de chaque valeur | exports réels |
| ICP-OES Thermo iCAP 6000 | « Horizontal Table Report » : `Al3961` est la raie à 396.1 nm, l'unité est demandée | exports réels |
| ICP-OES Agilent | noms pris dans « Solution Label », en-têtes `Ag (328.068 nm) ppm` | exports réels |
| Analyseur élémentaire et IRMS | `δ¹³CVPDB (‰)`, `δ¹⁵NAir (‰)`, `%C`, `%N`, colonnes de référence laissées de côté | un tableau réel |
| Contrôles de laboratoire | `ICV`, `CCB`, `ICSAB`, `QC Std`, `Rinse`… retirés, même après le nom de leur série | exports réels |
| Microsonde JEOL, rapport complet | trois tableaux par analyse réunis en une ligne, avec l'erreur de comptage et la limite de détection de chaque élément | exports réels, comparés au tableau récapitulatif |
| Microsonde JEOL | tableau récapitulatif en mass %, noms pris dans « Comment », lignes Minimum, Maximum, Average et Sigma retirées | exports réels |
| pXRF Olympus Vanta | en-têtes en français ou en anglais, première ligne `sep = ","` | exports réels |
| pXRF Niton | colonne « Units » | un export réel |
| pXRF Bruker | tout en % sans que le fichier le dise : reconnu à ses valeurs, et signalé | exports réels |
| Scanner de carottes (Itrax) | position, coups en profil et en log seulement, mesures non valides retirées | exports réels |
| Tableau en éléments (pXRF, EDS, ICP) | les oxydes d'un silicate calculés d'après `Si`, `Al`, `K`… avec leurs erreurs, tout le fer en FeO ; ni les zircons, ni les apatites, ni les attaques acides sans Si | un export pXRF réel, tableaux imités |
| Fichiers `.xls` qui n'en sont pas | page web, XML d'Excel 2003 ou simple texte : lus d'après leur contenu | fichiers imités |
| Erreur dans la cellule | `12,3 ± 0,4`, `12 +/- 5%` : la valeur et son erreur | tableaux d'enquête |
| Moyennes et répétitions | `Mean Zr (ppm)`, `m_Zr_ppm`, `Zr Conc. Mean (ppb)`, `Teneur en Zr (ppm)`, avec leur `SD` ; la mesure passe avant sa moyenne quand les deux y sont | tableaux de l'USGS, un export pXRF réel, en-têtes imités |
| ICP-MS MassHunter | en-têtes sur deux lignes, blancs et étalons retirés | fichier imité, pas d'export réel trouvé |
| ICP-OES, ICP-MS, une ligne par élément | longueurs d'onde, gaz de cellule, tableau remis en colonnes | fichiers imités |
| Ablation laser, signal brut | une figure du signal, blanc de gaz et ablation repérés | exports réels d'Agilent et de Qtegra |
| Granulomètre laser Malvern, Mastersizer | export en lignes ou en colonnes (`Ordering`) : les mesures en colonnes sont remises en lignes, les répétitions gardent le même nom | exports réels, dans les deux sens |
| Bases de données, un résultat par ligne | une ligne par prélèvement, unités réunies, `<` et codes de remarque suivis, dissous et total séparés | exports réels de l'USGS et d'EGRET ; Water Quality Portal et Naïades imités |
| Zircons, sonde ionique (SHRIMP) | noms de rapports coupés sur deux lignes, âges, erreurs et corrélation | tableaux publiés réels |
| WD-XRF, une feuille par échantillon | feuilles réunies | classeurs réels |

### De la solution à la roche

Un ICP-MS ou un ICP-OES donne la teneur de la solution, et non celle de la roche. Quand un export garde ses blancs, la page
propose « Calculer celles des roches » :

    teneur = (solution × dilution − moyenne des blancs) × volume ÷ masse

- la masse, le volume et la dilution sont les mêmes pour tous, ou propres à chaque échantillon (colle les colonnes de ton tableur)
- les blancs de chimie sont reconnus à leur nom, et tu peux en choisir d'autres
- à partir de trois blancs, la limite de détection vaut 3σ : ce qui est dessous s'écrit `<0,03`
- l'erreur ajoute celle de la mesure à la dispersion des blancs
- la colonne « Total Dil. » de MassHunter est déjà dans ses teneurs, elle n'est pas appliquée une deuxième fois ; pour une autre
  colonne de dilution, la question est posée
- les éléments dont le blanc fait au moins 10 % de la mesure sont signalés

```python
import geochem
from geochem.solution import Settings, dilute, opened

data = geochem.load("run.csv")                                # ppb, µg/L, mg/L… dans la solution
found = dilute(data, Settings(mass=0.1, volume=50))           # g, mL
found.table.to_csv("roches.csv", index=False)                 # ppm, 1σ, « < » la limite de détection
rocks = opened(data, found).canonical_df()                    # pour les figures
```

Le signal brut du laser (coups par seconde au cours du temps, un fichier par analyse) s'ouvre sur sa propre figure :

```python
from geochem.diagrams import laser_signal
from geochem.laser import parts

data = geochem.load("GRT-1.csv")                   # Agilent, Thermo : "Al27", "Lu175 -> 257"
laser_signal(data.canonical_df(keep=data.unknown)).savefig("signal.png")
parts(time, counts)                                # ((début, fin) du blanc de gaz, (début, fin) de l'ablation)
```

Le blanc de gaz et l'ablation sont trouvés d'après les isotopes qui montent le plus : un signal est en ablation quand il
dépasse la moitié de sa montée, sur une échelle log. Les secondes de montée et de descente sont laissées de côté. Les
dix isotopes qui montent le plus sont tracés, ou ceux que tu choisis. Plusieurs fichiers ouverts ensemble donnent un
cadre chacun, 12 au plus. L'outil ne calcule pas de teneurs à partir du signal : c'est le travail d'iolite, LADR ou
GLITTER. Essayé sur 13 fichiers réels, des dépôts publics [KJ.jl](https://github.com/pvermees/KJ.jl) et
[DRUID](https://github.com/chengkaide/DRUID).

Refusés, avec la marche à suivre : les conditions de mesure de la microsonde, et ses tableaux en mole %, atom %, K-ratio
ou cations.

Tout ce que l'outil a déduit ou retiré est écrit à la lecture. Sur la page, « Voir » permet de corriger. Quand le fichier
ne dit pas l'unité de ses éléments (`As [75]`, `Cd`), la page la demande, et un clic la donne à toutes ces colonnes.

Fichiers qui ont servi à ces essais, tous en accès libre sur Zenodo (numéro de dépôt) : 11452155 (Vanta), 17183951 (Niton),
15471723 et 23919092 (Bruker), 21415547 et 17414107 (scanners), 6349264 (microsonde JEOL), 7516492 et 4593408 (microsonde et ablation laser),
17122783 (zircons), 8290569 (WD-XRF), 6479186, 6479200, 13276138, 4951518 et 7076157 (granulométrie laser). Aucune de leurs valeurs n'est copiée ici : les tests utilisent des fichiers inventés.

### Du signal aux teneurs

Une séance entière (un fichier par analyse, ou un seul tableau avec le nom de chaque analyse) donne les teneurs :
le blanc de gaz est retiré, chaque isotope est rapporté à un étalon interne, puis à un verre de référence passé
dans la même séance ([Longerich et al., 1996](https://doi.org/10.1039/JA9961100899)).

```python
from geochem.reduction import CONTENTS, Settings, from_table, reduced

data = geochem.load_together(paths)
found = reduced(data.df, Settings(glass="NIST612", internal="Si29", oxide="SiO2", content=CONTENTS["zircon"]["SiO2"]))
found.table                                     # ppm, 1σ, et « < » la limite de détection
df = from_table(found.table).canonical_df()     # pour toutes les autres figures
```

* Le verre est reconnu à son nom (`NIST612-3`, `BCR-2G_1`…) ; sinon `glass_runs` dit quelles analyses le sont.
* `contents={"GRT-1": 38.2}` donne une teneur propre à un échantillon. Les matériaux de référence gardent la leur.
* `internal="100"` se passe d'étalon interne : les oxydes font 100 % ([Liu et al., 2008](https://doi.org/10.1016/j.chemgeo.2008.08.004)). Il faut tous les majeurs, et un échantillon sans eau.
* La dérive est suivie d'après l'heure écrite dans les fichiers : `drift="line"` (une droite, quand elle se distingue de la dispersion), `"between"` (entre deux verres) ou `"mean"`.
* `skip`, `keep` et `windows` choisissent les secondes à intégrer ; `spikes=True` écarte les pics isolés.
* L'erreur (1σ) réunit la dispersion de l'ablation, du blanc et du verre. Celle de la teneur de l'étalon interne n'y est pas.

Contrôle : sur la séance publique de [LaserTRAM](https://github.com/jlubbersgeo/laserTRAM-DB) (USGS, domaine public), les médianes de
BHVO-2G, ATHO-G et NIST 612 pour 13 éléments s'écartent de 5 % au plus des teneurs calculées par ce logiciel, à part Fe dans NIST 612 (8 %, 50 ppm).

### Courbes de modèle : mélange, cristallisation, assimilation, fusion

Sur « Deux axes au choix », une courbe montre ce que donnerait un processus, avec un repère
par étape :

| Modèle | Calcul | À donner |
|---|---|---|
| Mélange de deux compositions | `C = (1 − f) Ca + f Cb` ; un rapport isotopique est pondéré par la teneur de son élément | les deux compositions |
| Cristallisation fractionnée (Rayleigh) | `C = C0 F^(D − 1)`, F : liquide restant | la composition de départ et D de chaque élément des axes |
| Assimilation et cristallisation ([DePaolo, 1981](https://doi.org/10.1016/0012-821X(81)90153-9)) | `C = C0 F^−z + r/(r − 1) Ca/z (1 − F^−z)`, `z = (r + D − 1)/(r − 1)`, rapports isotopiques compris | le magma, la roche encaissante, r (assimilé sur cristallisé) et D |
| Fusion partielle à l'équilibre | `C = C0 / (D + F (1 − D))`, F : part fondue | la source et D de chaque élément |

Une composition est un échantillon, la moyenne d'un groupe ou une composition publiée
(croûtes, manteaux, MORB…). La composition entière change, puis les axes la lisent comme un
échantillon : une somme, un rapport ou un indice (Mg#, Eu/Eu*) suit donc aussi. D reste le
même tout au long. Une courbe qui passe par les points ne prouve pas le processus.

```python
from geochem.diagrams.free import xy
from geochem.models import Model

xy(df, x="Sr", y="87Sr/86Sr", model=Model("mix", df.iloc[0], df.iloc[7], names=("basalte", "granite")))
xy(df, x="Rb", y="Sr", model=Model("crystals", df.iloc[0], d={"Rb": 0.1, "Sr": 1.8}, until=0.6))
xy(df, x="Sr", y="87Sr/86Sr", model=Model("afc", df.iloc[0], df.iloc[7], d={"Sr": 1.8}, r=0.3))
```

### Planche : plusieurs figures sur une page

Sur la page, « Planche » range les figures choisies sur une seule page, avec a, b, c,
en PDF, PNG ou SVG (le PDF et le SVG restent vectoriels). Les figures d'une ligne ont la
même hauteur et remplissent la largeur : 90, 140 ou 190 mm, les largeurs courantes des
revues. La page dit la taille des textes une fois imprimés, qu'un réglage grossit sans
toucher aux figures seules. « Tout télécharger » l'ajoute au ZIP.

```python
from geochem.plate import save_plate

save_plate([fig1, fig2, fig3], "planche.pdf", columns=2, width=190, letters="a")
```

## Filtrage qualité (enlever les valeurs bizarres)

Trois contrôles indépendants, dans l'appli (« 2b · Nettoyage qualité ») ou en code :

```python
from geochem import quality

clean_df, report = quality.clean(
    df,
    remove_impossible=True,            # négatifs, oxyde > 100 %, isotope hors plage
    check_totals=True, total_range=(95, 105),   # somme des oxydes ~100 %
    outlier_method="mad",              # "mad" (robuste) | "iqr" | None
    outlier_threshold=3.5,
    outlier_by="Rock_type",            # stats par groupe (optionnel)
    action="nan",                      # "nan" (vide la cellule) | "drop" (ôte l'échantillon)
)
print(report.summary())
```

- **Valeurs impossibles** : bornes physiques par élément (`PLAUSIBLE_RANGES`)
- **Fermeture des oxydes** : total des majeurs hors `total_range` → échantillon retiré
- **Outliers** : z-score robuste (MAD) ou IQR, global ou par groupe
- `action="nan"` neutralise juste la cellule fautive (garde le reste de l'analyse),
  `action="drop"` retire tout l'échantillon
- Le rapport liste chaque anomalie (ligne, colonne, valeur, raison)

Fichier d'exemple corrompu pour tester : `examples/messy_data.csv`.

## Robustesse / nettoyage des données

Le **loader** (`geochem.load`) gère automatiquement les fichiers du monde réel :

- **Délimiteur auto** : virgule, point-virgule, tabulation, pipe, **espaces** (`.txt`/`.dat`)
- **Tableau transposé** : éléments ou tailles de grains en lignes / échantillons en colonnes → **remis dans le bon sens**
- **Préambule** : lignes de commentaires/titres avant l'en-tête → ignorées (CSV et Excel)
- **Lignes ajoutées par les labos** : limites de détection, méthodes, moyennes, écarts-types → retirées, elles ne sont pas tracées comme des échantillons
- **En-tête détecté** : la bonne ligne d'en-tête est trouvée même précédée de texte
- **Un résultat par ligne** : les bases de données d'eaux (Water Quality Portal, Naïades, Hub'Eau, EGRET) et de laboratoires sont remises en une ligne par prélèvement et une colonne par paramètre, dans une seule unité. Les valeurs sous la limite le restent, la part dissoute n'est jamais mêlée au total, et une lixiviation ne passe pas pour la teneur
- **Une erreur sous chaque valeur** : « Mean » puis « StdErr » dans une colonne, ou « ± » et « AB-1 2σ » à la place du nom → une seule ligne par analyse, avec l'erreur dans une colonne à côté
- **En-têtes de sonde ionique (SHRIMP, SQUID)** : « 206Pb/ » au-dessus de « 238U » redevient un seul nom, sous « Age (Ma) » c'est un âge, et le rapport corrigé passe avant le total
- **Unités dans une colonne** : à côté du nom de chaque élément, sur chaque ligne, ou après chaque valeur (« As, Unit, Pb, Unit »)
- **Excel multi-feuilles** : majeurs et traces sur deux feuilles → réunis par nom d'échantillon ; une feuille qui porte sur d'autres échantillons n'est pas mélangée
- **Une feuille par échantillon ou par séance** : mises bout à bout si elles ont les mêmes colonnes et des échantillons différents ; dans le doute (noms répétés, colonnes en plus), la réunion est seulement proposée. Les feuilles d'étalons restent à part, et un classeur de comptages s'ouvre sur ses échantillons plutôt que sur les solutions d'étalonnage
- **Plusieurs fichiers** : mis bout à bout quand au moins la moitié des mesures sont communes, même avec un autre ordre de colonnes, d'autres en-têtes, unités ou décimales ; côte à côte quand ils portent sur les mêmes échantillons. Une erreur donnée autrement est convertie, ou laissée de côté si son niveau (1σ, 2σ) n'est pas dit. Un fichier donné deux fois compte une fois
- **Noms des échantillons** : sans colonne reconnue, la première colonne de texte est prise si chaque nom est unique
- **Encodage** : UTF-8, UTF-16 (« Texte Unicode » d'Excel), accents, indices unicode (`SiO₂`→SiO2), repli latin-1
- **Fins de ligne** : Unix (`\n`) ou Windows (`\r\n`)
- **Champs entre guillemets**, **lignes vides / inégales**, **ordre de colonnes quelconque** : tolérés
- **Colonnes vides / sans nom** : supprimées
- Fichier sans donnée numérique → échoue proprement (jamais de crash)

`dataset.notes` dit ce qui a été retiré, réuni ou laissé de côté ; l'application l'affiche
au-dessus des figures.

Puis les colonnes reconnues sont nettoyées (`canonical_df()`) :

- **Limites de détection** : `<0.5` → 0.25 (moitié), `>100` → 100
- **Valeurs manquantes** : `n.d.`, `b.d.l.`, `n/a`, `-`, `?`, vide… → NaN
- **Unités dans les cellules** : `49.2 wt%`, `12 ppm`, `800 ppb` → valeur convertie
- **Virgule** : `49,2` → 49.2, `12,345.6` → 12345.6 ; un cas ambigu comme `0,123` est
  tranché d'après le reste de la colonne, puis du fichier
- **Notation scientifique** : `3.06e-01` → 0.306
- **Doublons** : deux colonnes pour le même élément → la plus remplie est gardée
- **Ligne d'unités** sous l'en-tête / lignes vides → supprimées

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest                 # lecture des colonnes, unités, limites, application
python tests/stress_test.py      # banc de robustesse, quelques minutes
```

Le banc passe **plus de 5000 exécutions**, chaque diagramme sur une cinquantaine de tableurs (en-têtes sales,
données trouées, limites de détection, zéros/négatifs, échantillon unique, Excel
multi-feuilles, préambule, décimale européenne, unités dans les cellules, tableau
transposé, fichier de 5000 lignes…). Chaque figure est exportée en PDF et en PNG, et
l'en-tête des fichiers est vérifié. Un diagramme sans données suffisantes est
compté à part (`skip`), ni réussi ni en échec.

## Citer

> Pillault, U. (2026). geochem-autoplotter: automatic geochemical diagrams from any
> spreadsheet (v1.1.0). Zenodo. https://doi.org/10.5281/zenodo.25570552

Ce DOI mène toujours à la dernière version ; chaque version a aussi le sien sur la page
Zenodo. Formats APA et BibTeX : bouton « Cite this
repository » sur GitHub.

## Structure

```
geochem/
  aliases.py        dictionnaire d'alias + reconnaissance
  units.py          unités et conversions
  iron.py           fer total
  recognizer.py     chargement tableur + classement des colonnes
  instruments.py    exports bruts des logiciels d'appareils
  laser.py          signal brut du laser : isotopes, blanc de gaz, ablation
  solution.py       de la solution à la roche : blanc, masse, volume, dilution, limite de détection
  reduction.py      teneurs d'une séance de laser depuis son signal brut
  uncertainty.py    colonnes d'erreur, barres d'erreur, moyenne des mesures répétées
  highlight.py      zones surlignées
  stable.py         isotopes stables : colonnes, échelles, Δ du mercure
  neodymium.py      âges modèles Nd
  molybdenite.py    Re-Os de la molybdénite
  thermometers.py   températures et pressions des roches et des minéraux
  equilibrium.py    un cristal et son liquide : pression, température, équilibre
  hygrometer.py     l'eau d'un magma, d'après un plagioclase et son liquide
  diffusion.py      une olivine zonée : combien de temps le fer et le magnésium ont diffusé
  argon.py          Ar-Ar par paliers : plateau, isochrone inverse
  closure.py        températures de fermeture, refroidissement, âges à travers un cristal
  meteorites.py     Al-Mg, trois isotopes de l'oxygène, hydrogène et eau
  spike.py          dilution isotopique : dose de spike, erreur, teneurs, étalonnage
  doublespike.py    double spike : dose, erreur, fractionnement
  mantle.py         un basalte et son manteau : olivine perdue, pression et température de fusion
  style.py          style publication
  customize.py      couche de personnalisation fine
  markers.py        les 145 symboles (formes et remplissages)
  catalog.py        liste des diagrammes et noms français des options
  cli.py            commande geochem-autoplotter
  diagrams/         tous les diagrammes
tests/              tests automatiques et banc de robustesse
examples/           données et scripts de démonstration
app.py              application Streamlit
web/                le site : la page, et studio.py qui tourne dans le navigateur (Pyodide)
main.py             ligne de commande, sans installation
pyproject.toml      paquet installable avec pip
```
