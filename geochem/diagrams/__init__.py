from .major import harker, tas, afm, k2o_sio2, anorthite_alkali, shand
from .ree import ree_pattern, ree_normalized, la_yb_yb, eu_anomaly
from .spider import spider_pm, spider_morb, spider_normalized
from .reference import measured_vs_recommended
from .drift import session_drift
from .trace import nb_y_zr_y, zr_ti, th_yb_nb_yb, la_yb_nb_yb, cr_ni, zr_nb
from .granite import granite_rb_ynb, granite_nb_y, granite_rb_ybta, granite_ta_yb
from .isotopes import sr_nd, pb_pb, rb_sr_isochron, sm_nd_isochron, lu_hf_isochron, re_os_isochron, molybdenite_isochron, sr_nd_mantle_array
from .concordia import concordia_wetherill, concordia_tera_wasserburg
from .spectrum import age_spectrum
from .weighted_mean import weighted_mean_age
from .hafnium import hf_age
from .stable import stable_water, carbon_oxygen, sulfur, mercury
from .argon import argon_isochron, argon_spectrum
from .closure import age_profile, cooling_path
from .meteorites import al_mg_isochron, oxygen_excess, oxygen_three, water_hydrogen
from .organic import source_rock, hydrogen_tmax, hydrogen_oxygen, carbon_nitrogen, carbon_sulfur
from .thermometers import zircon_saturation, apatite_saturation, amphibole_pt, clinopyroxene_t, garnet_biotite
from .equilibrium import clinopyroxene_liquid_pt, two_pyroxene_pt, olivine_liquid_t, plagioclase_liquid_t, plagioclase_water, rhodes
from .mantle import mantle_melting
from .diffusion import olivine_diffusion
from .texture import folk_texture, usda_texture
from .laser import laser_signal
from .map import sample_map
from .grain_size import grain_curves, grain_cumulative, grain_sorting
from .fertility import sr_y, la_yb, fertility_crossplot, zircon_fertility
from .zircon import zircon_redox
from .apatite import apatite_source, apatite_deposit, apatite_porphyry, apatite_halogens
from .stats import (
    boxplot, violin, histogram, correlation_heatmap,
    scatter_matrix, pca_biplot, dendrogram, density_scatter,
)
from .free import xy, ternary
from .sediments import a_cn_k, alteration_box, herron, pettijohn
from .series import miyashiro, fe_number, ti_v, jensen
from .normative import norm_basalt, norm_minerals
from .profile import depth_profile
from .strat import strat_log
from .environment import enrichment_factor, geoaccumulation, contamination
from .water import piper, schoeller, gibbs, ionic_balance
from .thresholds import sediment_quality, drinking_water
from .minerals import amphibole, dark_mica, feldspar, garnet, olivine, pyroxene, spinel_cr_mg, spinel_trivalent, sulfides, white_mica
from .auto import auto_plot_all
