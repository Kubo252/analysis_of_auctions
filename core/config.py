"""EasyBid - static metadata: strategy labels, descriptions, supported-metric matrix."""

APP_NAME = "EasyBid"
APP_TAGLINE = "Podpora rozhodovania v aukciách"

# strategy display metadata. `bids`: live bid-level data exists & intensity metrics valid.
STRATEGIES = {
    "ERMMA": {
        "label": "Anglická reverzná (ERMMA)",
        "short": "ERMMA",
        "desc": "Živá klesajúca aukcia – dodávatelia opakovane znižujú cenu, vidia svoje poradie.",
        "bids": "full",      # full intensity metrics
        "mechanics": "iteratívna (viackolová)",
    },
    "poptavka": {
        "label": "Obálková (poptávka / RFQ)",
        "short": "Obálková",
        "desc": "Jednorazové zaslanie ponuky bez živej aukcie. Treba poslať rovno najlepšiu cenu.",
        "bids": "basic",     # mostly single-shot
        "mechanics": "jednorazová (one-shot)",
    },
    "nipon": {
        "label": "Japonská (Nippon)",
        "short": "Japonská",
        "desc": "Cena klesá po krokoch, dodávateľ potvrdzuje účasť na danej úrovni.",
        "bids": "none",
        "mechanics": "krokovaná",
    },
    "holland": {
        "label": "Holandská (Dutch)",
        "short": "Holandská",
        "desc": "Cena klesá, prvý kto akceptuje vyhráva. Žiadne živé bidy sa nezaznamenávajú.",
        "bids": "none",
        "mechanics": "klesajúca, prvý berie",
    },
    "zapecetene": {
        "label": "Zapečatená",
        "short": "Zapečatená",
        "desc": "Zalepené ponuky otvorené naraz. Jeden pokus, bez možnosti nápravy.",
        "bids": "none",
        "mechanics": "jednorazová (sealed)",
    },
}

STRATEGY_ORDER = ["poptavka", "ERMMA", "nipon", "zapecetene", "holland"]

VOLUME_LABELS = {
    "ALL": "Všetky objemy",
    "small": "Malý objem",
    "med": "Stredný objem",
    "large": "Veľký objem",
}

# Curated live-auction (ERMMA) settings with manager-friendly labels.
# kind: "binary" (0/1) or "threshold" (numeric, >0 means the feature is used).
SETTINGS_LABELS = {
    "ZobrazPoradie":      {"label": "Zobraziť poradie dodávateľom", "kind": "binary",
                            "hint": "dodávateľ vidí, na ktorom mieste je"},
    "PredlzitMin":        {"label": "Automatické predĺženie aukcie", "kind": "threshold",
                           "hint": "predĺži sa pri ponuke na konci (proti sniping-u)"},
    "MoznDorovnPonuku":   {"label": "Možnosť dorovnať ponuku", "kind": "binary",
                           "hint": "dodávateľ môže dorovnať najlepšiu cenu"},
    "UpozorZmenaCeny":    {"label": "Upozornenie na zmenu ceny", "kind": "binary",
                           "hint": "dodávateľ dostane notifikáciu pri zmene"},
    "ZobrazVyvolCenu":    {"label": "Zobraziť vyvolávaciu cenu", "kind": "binary",
                           "hint": "úvodná cena je viditeľná"},
    "ZobrazCelkCenu":     {"label": "Zobraziť celkovú cenu", "kind": "binary",
                           "hint": "zobrazená celková cena, nie len jednotková"},
    "ZobrazMinCenu":      {"label": "Zobraziť najnižšiu cenu", "kind": "binary",
                           "hint": "aktuálne najlepšia cena je viditeľná"},
}

COUNTRY_LABELS = {"ALL": "Všetky krajiny", "CZ": "Česko", "SK": "Slovensko",
                  "PL": "Poľsko", "DE": "Nemecko"}


def strat_label(code, short=False):
    s = STRATEGIES.get(code)
    if not s:
        return code
    return s["short"] if short else s["label"]
