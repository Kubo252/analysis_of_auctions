"""EasyBid - Flask backend. Serves HTML pages + JSON API.

Run from the EasyBid folder:
    python -m server.app
or:
    flask --app server.app run
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]      # EasyBid
sys.path.insert(0, str(ROOT))                    # make `core` importable

from flask import Flask, render_template, jsonify, request, abort
from core import dataio, recommend, text, config

app = Flask(
    __name__,
    template_folder=str(ROOT / "templates"),
    static_folder=str(ROOT / "static"),
)
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0      # no static caching (dev-friendly)


def _f(v):
    """numpy/NaN -> JSON-safe float or None."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else round(f, 2)      # NaN check


def _clean(it):
    return {
        "strategy": it["strategy"],
        "label": config.strat_label(it["strategy"]),
        "short": config.strat_label(it["strategy"], short=True),
        "n": int(it["n"]),
        "n_usable": int(it["n_usable"]),
        "sav_median": _f(it["sav_median"]),
        "sav_q25": _f(it["sav_q25"]),
        "sav_q75": _f(it["sav_q75"]),
        "adj_savings": _f(it["adj_savings"]),
        "participants_median": _f(it["participants_median"]),
        "participants_q25": _f(it.get("participants_q25")),
        "participants_q75": _f(it.get("participants_q75")),
        "auceff_median": _f(it["auceff_median"]),
        "confidence": str(it["confidence"]),
        "has_savings": bool(it["has_savings"]),
    }


def build_recommendation(kateg, subkateg, vol, country="ALL"):
    if country and country != "ALL":
        rows = dataio.peer_stats_country(kateg, subkateg, country)
        vol = "ALL"          # country filter ignores volume tier (too sparse combined)
    else:
        rows = dataio.peer_stats_for(kateg, subkateg, vol)
    if rows is None or rows.empty:
        return None
    parents = dataio.parent_savings_medians()
    ranked, basis, verdict, too_few = recommend.rank_strategies(rows, kateg, parents)
    top = ranked[0] if ranked else None

    idx = dataio.peer_index()
    pr = idx[(idx["Kateg"] == kateg) & (idx["Subkateg"] == subkateg)]
    payload = {
        "kateg": kateg, "subkateg": subkateg, "vol": vol, "country": country,
        "peer_ok": bool(pr.iloc[0]["peer_ok"]) if not pr.empty else False,
        "n_total": int(pr.iloc[0]["n_total"]) if not pr.empty else 0,
        "basis": basis,
        "verdict": {**verdict, "head": text.VERDICT_HEAD[verdict["level"]]},
        "recommendation": text.recommendation_sentence(ranked, basis, verdict, kateg, subkateg, vol),
        "expectation": text.expectation_sentence(top, basis) if top else "",
        "ranked": [_clean(it) for it in ranked],
        "too_few": [{"short": config.strat_label(it["strategy"], short=True), "n": int(it["n"])}
                    for it in too_few],
        "top": _clean(top) if top else None,
        "histogram": None,
    }
    if top and basis == "savings":
        payload["histogram"] = dataio.savings_histogram(kateg, subkateg, top["strategy"])
    return payload


# ---------------------------------------------------------------- HTML pages
@app.route("/")
def home():
    return render_template("home.html", q=dataio.data_quality_summary(),
                           app_name=config.APP_NAME, tagline=config.APP_TAGLINE)


@app.route("/vyhlasovatel")
def vyhlasovatel():
    return render_template("vyhlasovatel.html", app_name=config.APP_NAME)


@app.route("/dodavatel")
def dodavatel():
    return render_template("dodavatel.html", app_name=config.APP_NAME)


# ---------------------------------------------------------------- JSON API
@app.route("/api/tree")
def api_tree():
    return jsonify(dataio.category_tree())


@app.route("/api/quality")
def api_quality():
    return jsonify(dataio.data_quality_summary())


@app.route("/api/recommend")
def api_recommend():
    kateg = request.args.get("kateg")
    subkateg = request.args.get("subkateg")
    vol = request.args.get("vol", "ALL")
    country = request.args.get("country", "ALL")
    if not kateg or not subkateg:
        abort(400, "kateg a subkateg sú povinné")
    payload = build_recommendation(kateg, subkateg, vol, country)
    if payload is None:
        abort(404, "pre túto kombináciu nemáme dáta")
    return jsonify(payload)


@app.route("/api/countries")
def api_countries():
    return jsonify(dataio.countries())


@app.route("/api/settings")
def api_settings():
    kateg = request.args.get("kateg", "")
    s = dataio.settings_recommendation(kateg)
    return jsonify(s or {"items": []})


@app.route("/api/supplier_types")
def api_supplier_types():
    return jsonify(dataio.supplier_types())


@app.route("/api/supplier")
def api_supplier():
    strategy = request.args.get("strategy")
    kateg = request.args.get("kateg")
    subkateg = request.args.get("subkateg")
    if not strategy or not kateg or not subkateg:
        abort(400, "strategy, kateg a subkateg sú povinné")
    g = dataio.supplier_guidance(strategy, kateg, subkateg)
    if g is None:
        return jsonify({"supported": False,
                        "message": "Pre tento typ aukcie nie sú k dispozícii bid dáta."})
    g["supported"] = True
    g["strategy"] = strategy
    g["label"] = config.strat_label(strategy)
    g["headline"] = text.supplier_headline(strategy, kateg, g)
    g["advice"] = text.supplier_advice(strategy, g)
    g["one_shot"] = (strategy == "poptavka")
    return jsonify(g)


if __name__ == "__main__":
    import os
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 8000)),
            debug=False, use_reloader=False)
