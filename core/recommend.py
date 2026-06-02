"""EasyBid - buyer (vyhlasovatel) strategy ranking logic.

Pure functions over peer_strategy_stats rows. Fair ranking within ONE peer group:
  - savings basis when usable reference prices exist; otherwise competition-intensity basis
  - shrinkage toward parent (category / global) median so thin cells don't win on noise
  - a traffic-light verdict (green/amber/red) gated on confidence + margin
"""
import numpy as np

MIN_N = 5          # minimum tenders to rank a strategy at all
MIN_SAV_N = 5      # minimum usable-savings tenders to rank on savings
SHRINK_K = 10      # shrinkage strength
GREEN_MARGIN = 3.0 # pp lead over runner-up for a firm (green) recommendation


def _parent_median(parents, kateg, strat):
    by_cat = parents["by_cat"].get((kateg, strat))
    if by_cat is not None and not np.isnan(by_cat):
        return by_cat
    by_strat = parents["by_strat"].get(strat)
    if by_strat is not None and not np.isnan(by_strat):
        return by_strat
    return parents["overall"]


def rank_strategies(rows, kateg, parents):
    """rows: peer_strategy_stats subset for one peer group (one volume grain).
    Returns (ranked_list, basis, verdict_dict)."""
    items = []
    for _, r in rows.iterrows():
        n = int(r["n_tenders"])
        n_us = int(r["n_usable_savings"])
        has_sav = n_us >= MIN_SAV_N and not np.isnan(r["sav_median"])
        adj = np.nan
        if has_sav:
            parent = _parent_median(parents, kateg, r["AucTypUpresnenie"])
            w = n_us / (n_us + SHRINK_K)
            adj = round(w * r["sav_median"] + (1 - w) * parent, 1)
        items.append({
            "strategy": r["AucTypUpresnenie"],
            "n": n, "n_usable": n_us,
            "sav_median": None if np.isnan(r["sav_median"]) else r["sav_median"],
            "sav_q25": None if np.isnan(r["sav_q25"]) else r["sav_q25"],
            "sav_q75": None if np.isnan(r["sav_q75"]) else r["sav_q75"],
            "adj_savings": None if np.isnan(adj) else adj,
            "participants_median": None if np.isnan(r["participants_median"]) else r["participants_median"],
            "participants_q25": None if np.isnan(r["participants_q25"]) else r["participants_q25"],
            "participants_q75": None if np.isnan(r["participants_q75"]) else r["participants_q75"],
            "auceff_median": None if np.isnan(r["auceff_median"]) else r["auceff_median"],
            "confidence": r["ConfidenceLevel"],
            "rankable": n >= MIN_N,
            "has_savings": has_sav,
        })

    rankable = [it for it in items if it["rankable"]]
    savers = [it for it in rankable if it["has_savings"]]

    if savers:
        basis = "savings"
        ranked = sorted(savers, key=lambda x: x["adj_savings"], reverse=True)
        others = [it for it in rankable if not it["has_savings"]]
        ranked = ranked + sorted(others, key=lambda x: (x["participants_median"] or 0), reverse=True)
    else:
        basis = "intensity"
        ranked = sorted(rankable,
                        key=lambda x: ((x["participants_median"] or 0), (x["auceff_median"] or 0)),
                        reverse=True)

    # strategies present but too few to rank
    too_few = [it for it in items if not it["rankable"]]
    verdict = _verdict(ranked, basis)
    return ranked, basis, verdict, too_few


def _verdict(ranked, basis):
    if not ranked:
        return {"level": "red", "reason": "Žiadna stratégia nemá dosť porovnateľných aukcií."}
    top = ranked[0]
    if basis == "intensity":
        return {"level": "amber", "top": top["strategy"],
                "reason": "V tejto skupine chýbajú spoľahlivé referenčné ceny – "
                          "poradie je podľa intenzity súťaže, nie podľa úspory."}
    # savings basis
    if len(ranked) == 1 or not ranked[1]["has_savings"]:
        margin = None
    else:
        margin = top["adj_savings"] - ranked[1]["adj_savings"]
    if top["confidence"] == "high" and (margin is None or margin >= GREEN_MARGIN):
        return {"level": "green", "top": top["strategy"],
                "reason": "Dostatok porovnateľných aukcií a jasný náskok."}
    if top["confidence"] in ("high", "medium"):
        return {"level": "amber", "top": top["strategy"],
                "reason": "Náskok je malý alebo vzorka stredná – ber ako orientačné."}
    return {"level": "red", "top": top["strategy"],
            "reason": "Málo použiteľných dát – odporúčanie je len orientačné."}
