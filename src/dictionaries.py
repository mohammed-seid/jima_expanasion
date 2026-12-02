"""Questionnaire dictionaries, OAF brand palette, and KoboToolbox defaults."""

from datetime import date

DEFAULT_KOBO_URL = "https://surveys.oneacrefund.org"
DEFAULT_SURVEY_UID = "a5BTXiSR2pttojviPCHSfo"
DEFAULT_ANALYSIS_START_DATE = date(2026, 12, 2)

# One Acre Fund brand palette
OAF_DARK_GREEN = "#1B5E20"
OAF_PRI_GREEN = "#2E7D32"
OAF_MID_GREEN = "#43A047"
OAF_LGT_GREEN = "#E8F5E9"
OAF_ZEBRA = "#F9FAF9"
OAF_DARK_TXT = "#212121"
OAF_ACCENT_AMBER = "#F9A825"
OAF_ACCENT_TEAL = "#00796B"
OAF_CHART_PALETTE = [
    "#1B5E20",
    "#2E7D32",
    "#43A047",
    "#66BB6A",
    "#00796B",
    "#F9A825",
    "#EF6C00",
    "#546E7A",
]

WOREDA_LABELS = {
    "w040417": "Agaro",
    "w040418": "Boter Tolay",
    "w040415": "Cora Botar",
    "w040410": "Dedo",
    "w040408": "Gera",
    "w040407": "Gomma",
    "w040416": "Gumay",
    "w040405": "Kersa",
    "w040402": "Limu Kosa",
    "w040401": "Limu Seka",
    "w040406": "Mana",
    "w040421": "Mencho",
    "w040419": "Nono Benja",
    "w040420": "Omo Beyam",
    "w040411": "Omo Nada",
    "w040409": "Seka Chekorsa",
    "w040413": "Setema",
    "w040414": "Shebe Sonbo",
    "w040412": "Sigimo",
    "w040403": "Sokoru",
    "w040404": "Tiroafeta",
    "other": "Other Woreda",
}

SPECIES_16_LABELS = {
    "albizia": "Albizia gummifera (Albizia)",
    "wanza": "Cordia africana (Wanza)",
    "croton": "Croton macrostachyus (Bisana)",
    "sesbania": "Sesbania sesban (Sesbania)",
    "grevillea": "Grevillea robusta (Silky Oak)",
    "cypress": "Cupressus lusitanica (Cypress)",
    "eucalyptus": "Eucalyptus spp. (Bargamo)",
    "moringa": "Moringa stenopetala (Moringa)",
    "avocado": "Persea americana (Avocado)",
    "mango": "Mangifera indica (Mango)",
    "orange": "Citrus sinensis (Sweet Orange)",
    "papaya": "Carica papaya (Papaya)",
    "lemon": "Citrus limon (Lemon)",
    "guava": "Psidium guajava (Guava)",
    "coffee": "Coffea arabica (Arabica Coffee)",
    "other": "Other Species",
}

SPECIES_16_SHORT = {
    "albizia": "Albizia",
    "wanza": "Wanza (Cordia)",
    "croton": "Croton (Bisana)",
    "sesbania": "Sesbania",
    "grevillea": "Grevillea",
    "cypress": "Cypress",
    "eucalyptus": "Eucalyptus",
    "moringa": "Moringa",
    "avocado": "Avocado",
    "mango": "Mango",
    "orange": "Sweet Orange",
    "papaya": "Papaya",
    "lemon": "Lemon",
    "guava": "Guava",
    "coffee": "Arabica Coffee",
    "other": "Other Species",
}

SPECIES_16_CODES = list(SPECIES_16_LABELS.keys())
FRUIT_COFFEE_CODES = ["avocado", "mango", "orange", "papaya", "lemon", "guava", "coffee"]

SPECIES_BASE_PRICES = {
    "albizia": 10,
    "wanza": 10,
    "croton": 10,
    "sesbania": 10,
    "grevillea": 10,
    "cypress": 10,
    "eucalyptus": 10,
    "moringa": 10,
    "avocado": 50,
    "mango": 50,
    "orange": 50,
    "papaya": 15,
    "lemon": 20,
    "guava": 20,
    "coffee": 10,
    "other1": 10,
    "other2": 10,
}

RANK_SPECIES_LABELS = {
    "decurrens": "Acacia decurrens (Green Wattle)",
    "albizia": "Albizia gummifera (Albizia)",
    "neem": "Azadirachta indica (Neem)",
    "papaya": "Carica papaya (Papaya)",
    "arzelibanos": "Casuarina equisetifolia (Arzelibanos)",
    "lemon": "Citrus limon (Lemon)",
    "coffee": "Coffea arabica (Arabica Coffee)",
    "wanza": "Cordia africana (Wanza)",
    "cypress": "Cupressus lusitanica (Cypress)",
    "faidherbia": "Faidherbia albida (Apple-ring Acacia)",
    "grevillea": "Grevillea robusta (Silky Oak)",
    "moringa": "Moringa stenopetala (Moringa)",
    "guava": "Psidium guajava (Guava)",
    "gesho": "Rhamnus prinoides (Gesho)",
    "other1": "Other Popular Species 1",
    "other2": "Other Popular Species 2",
}
RANK_SPECIES_CODES = list(RANK_SPECIES_LABELS.keys())

USES_LABELS = {
    "income": "Income / Cash",
    "shade": "Shade / Coffee Shade",
    "food": "Food / Nutrition",
    "firewood": "Firewood / Charcoal",
    "timber": "Timber, Poles / Construction",
    "fencing": "Fencing / Boundary",
    "soil": "Soil Fertility / Conservation",
    "fodder": "Livestock Fodder",
    "medicine": "Medicine",
    "beeforage": "Bee Forage",
    "windbreak": "Windbreak / Shelterbelt",
    "other": "Other Uses",
}

WHY_HELPFUL_LABELS = {
    "income": "Income / Cash",
    "shade": "Shade",
    "food": "Food / Nutrition",
    "firewood": "Firewood / Charcoal",
    "timber": "Timber / Poles",
    "soil": "Soil Fertility / Conservation",
    "fodder": "Livestock Fodder",
    "medicine": "Medicine",
    "beeforage": "Bee Forage",
    "boundary": "Live Fence / Boundary",
    "windbreak": "Windbreak / Shelterbelt",
    "other": "Other",
}

EDU_LABELS = {
    "no_formal_edu": "No formal education",
    "some_primary": "Some primary",
    "complete_primary": "Completed primary",
    "some_secondary": "Some secondary",
    "complete_secondary": "Completed secondary",
    "college_univ": "College / University",
}

MARITAL_LABELS = {
    "married": "Married",
    "single": "Single",
    "widow": "Widow",
    "separated": "Separated",
}

INCOME_LABELS = {
    "crop": "Crop farming",
    "livestock": "Livestock / dairy",
    "offfarm": "Off-farm wage labour",
    "trade": "Petty trade / business",
    "remittance": "Remittance",
    "treesales": "Tree / seedling / firewood sales",
    "other": "Other",
}

CROP_LABELS = {
    "teff": "Teff",
    "wheat": "Wheat",
    "barley": "Barley",
    "maize": "Maize",
    "sorghum": "Sorghum",
    "pulses": "Pulses (beans, peas)",
    "oilseeds": "Oilseeds",
    "vegetables": "Vegetables / horticulture",
    "coffee": "Coffee",
    "chat": "Chat / khat",
    "fruits": "Fruits",
    "enset": "Enset (Warqe / False banana)",
    "root_crops": "Root & tuber crops",
    "spices": "Spices (korerima, ginger, turmeric)",
    "other": "Other",
}

LAND_UNIT_LABELS = {
    "hectare": "Hectare (ha)",
    "timad": "Timad / Qarxi / Qadda (0.25 ha)",
    "facasa": "Facasa / Fechasa (0.125 ha)",
}

PREF_VARIETY_LABELS = {
    "grafted_improved": "Grafted / improved high-yielding variety",
    "local_seedling": "Local / non-grafted seedling",
    "either": "Either / no strict preference",
}

PLANTING_LOC_LABELS = {
    "homestead": "Homestead / garden",
    "boundary": "Farm boundary",
    "intercrop": "Intercropped in crop field",
    "woodlot": "Woodlot / block planting",
    "grazing": "Grazing land",
    "roadside": "Roadside",
    "waterpoint": "Around water points",
    "other": "Other",
}

SPACE_AVAIL_LABELS = {
    "open_land": "Yes, substantial open/unplanted land",
    "niches_only": "Yes, boundaries / homestead / coffee shade",
    "replace_old": "Yes, replacing old trees / converting Eucalyptus",
    "no_space": "No, farm is full / no space",
}

SEED_SOURCE_LABELS = {
    "gov_kebele": "Government nursery within kebele",
    "gov_outside": "Government nursery outside kebele",
    "private_nursery": "Private nursery / commercial vendor",
    "ngo_project": "NGO / development project",
    "own_wildling": "Own seedlings / wildlings",
    "market": "Open market / local traders",
    "neighbors": "Neighbors / friends / relatives",
    "forest": "Gathered from natural forest",
    "other": "Other",
}

MORTALITY_LABELS = {
    "poor_quality": "Poor seedling quality / weak roots",
    "bare_root": "Bare-root seedlings (not potted)",
    "late_planting": "Planted too late in rainy season",
    "drought": "Drought / dry-season moisture stress",
    "grazing": "Livestock / free-grazing damage",
    "wildlife": "Wildlife damage (baboons, porcupines, etc.)",
    "pests_disease": "Pests (termites) or disease",
    "weed_shade": "Weed competition / heavy shade / lack of tending",
    "other": "Other",
}

LIMITATIONS_LABELS = {
    "nursery_stockout": "Nurseries ran out of seedlings (stockout)",
    "species_unavailable": "Desired species were not available",
    "price_high": "Seedling price too high / lack of cash",
    "nursery_far": "Nursery too far / transport difficulty",
    "poor_quality": "Seedlings were poor quality / unhealthy",
    "late_dist": "Seedlings distributed too late in season",
    "nursery_quota": "Nursery had quota / rationed seedlings",
    "land_shortage": "Limited land / space to plant more",
    "labor_constraint": "Lack of labor for digging & planting",
    "water_shortage": "Water shortage / dry season risk",
    "grazing_damage": "Threat of free grazing / livestock",
    "other": "Other",
}

NGO_LABELS = {
    "world_bank": "World Bank project (SLMP / CALM)",
    "gov_boa": "Government Agriculture Office (BoA)",
    "local_ngo": "Local NGO",
    "intl_ngo": "International NGO",
    "coop": "Cooperative / Union",
    "green_legacy": "Green Legacy Campaign",
    "jarc_research": "Jimma Agricultural Research Center (JARC)",
    "coffee_tea_auth": "Coffee and Tea Authority",
    "other": "Other",
}

CONSTRAINTS_LABELS = {
    "water": "Water shortage",
    "pests": "Pests / disease",
    "land": "Land shortage",
    "seedlings": "Lack of quality seedlings",
    "labour": "Labour shortage",
    "money": "Money / affordability",
    "grazing": "Free grazing / livestock damage",
    "knowledge": "Lack of knowledge / skills",
    "wildlife": "Wildlife damage (baboons, monkeys, birds)",
    "poor_varieties": "Lack of grafted / improved varieties",
    "other": "Other",
}

SUPPORT_NEED_LABELS = {
    "seedlings": "Quality seedlings",
    "training": "Training / technical advice",
    "water": "Watering support",
    "fencing": "Fencing / protection",
    "tools": "Tools / equipment",
    "market": "Market linkages",
    "other": "Other",
}

DA_FREQ_LABELS = {
    "weekly": "Weekly",
    "biweekly": "Every 2 weeks",
    "monthly": "Monthly",
    "rarely": "Rarely",
    "never": "Never",
}

KNOWLEDGE_SRC_LABELS = {
    "ngo": "NGO",
    "extension": "Extension agent / DA",
    "neighbours": "Neighbours / other farmers",
    "experience": "Own experience",
    "radio": "Radio / TV",
    "digital": "Mobile / internet",
    "other": "Other",
}

WTP_LABELS = {
    "yes_pay": "Yes, would pay cash for seedlings",
    "only_free": "Only if given for free",
    "no": "No, would not buy",
}

WTP_NO_REASON_LABELS = {
    "expect_free": "Expect free seedlings from Gov / NGO",
    "no_cash": "Cannot afford / lack of cash",
    "own_wildlings": "Produce own seedlings / collect wildlings",
    "no_land": "No available land to plant more",
    "poor_survival": "Concerned about seedling survival / quality",
    "other": "Other",
}

INCREMENTAL_LABELS = {
    "all_additional": "All additional new trees (100% additionality)",
    "mostly_additional": "Mostly additional, some replacing (75%)",
    "mix": "About half additional, half replacing (50%)",
    "mostly_replacing": "Mostly replacing existing sources (25%)",
    "all_replacing": "All replacing existing sources (0% net increase)",
}

REPLACED_SOURCE_LABELS = {
    "free_gov_low_surv": "Free gov/campaign bare-root (low survival)",
    "wildlings": "Unimproved wildlings from forest/farm",
    "old_trees": "Old/diseased/unproductive coffee/fruit/shade",
    "eucalyptus_conv": "Eucalyptus plots converted to agroforestry",
    "distant_market": "Commercial seedlings from distant markets",
    "other": "Other",
}

FUTURE_PLAN_LABELS = {
    "yes_both_years": "Yes, in both years (2028 & 2029)",
    "yes_one_year": "Yes, in one of those two years",
    "only_free": "No, would only plant if given for free",
    "no": "No, next season is enough / not planning",
}

IMPACT_PATHWAY_LABELS = {
    "expand_qty": "Plant MORE total trees than otherwise",
    "higher_survival": "Achieve much higher seedling survival rate",
    "better_varieties": "Adopt grafted / improved fruit & coffee varieties",
    "timely_planting": "Plant on time at onset of rains",
    "diversify_species": "Diversify farm species (fruit, shade, soil)",
    "convert_eucalyptus": "Convert Eucalyptus / degraded spots",
    "no_change": "No major change from current practice",
}
