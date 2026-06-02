"""EasyBid - framework-agnostic data access over precomputed tables.

No Streamlit / no web framework here. Plain pandas + functools.lru_cache so the
Flask layer (or any caller) can reuse it.
"""
from pathlib import Path
from functools import lru_cache
import pandas as pd
import numpy as np

PRE = Path(__file__).resolve().parents[1] / "precomputed"   # EasyBid/precomputed


@lru_cache(maxsize=1)
def peer_index():
    return pd.read_csv(PRE / "peer_index.csv", encoding="utf-8-sig")


@lru_cache(maxsize=1)
def peer_strategy_stats():
    return pd.read_csv(PRE / "peer_strategy_stats.csv", encoding="utf-8-sig")


@lru_cache(maxsize=1)
def master_flagged():
    return pd.read_csv(PRE / "master_flagged.csv", encoding="utf-8-sig")


@lru_cache(maxsize=1)
def data_quality_summary():
    m = master_flagged()
    vc = m["RefQualityFlag"].value_counts()
    with_ref = int((m["RefQualityFlag"] != "no_ref").sum())
    broken = int(m["RefQualityFlag"].isin(["winner_zero", "extreme_high", "extreme_low"]).sum())
    return {
        "total": len(m),
        "usable": int(vc.get("ok", 0)),
        "no_ref": int(vc.get("no_ref", 0)),
        "with_ref": with_ref,
        "broken": broken,
        "winner_zero": int(vc.get("winner_zero", 0)),
        "extreme_high": int(vc.get("extreme_high", 0)),
        "extreme_low": int(vc.get("extreme_low", 0)),
    }


@lru_cache(maxsize=1)
def parent_savings_medians():
    """Category-level + global median usable savings per strategy (for shrinkage)."""
    m = master_flagged()
    ok = m[m["SavingsUsable"]]
    return {
        "by_cat": ok.groupby(["Kateg", "AucTypUpresnenie"])["SavingsVsRef_pct"].median().round(2).to_dict(),
        "by_strat": ok.groupby("AucTypUpresnenie")["SavingsVsRef_pct"].median().round(2).to_dict(),
        "overall": float(ok["SavingsVsRef_pct"].median()),
    }


def category_tree():
    """Nested list of categories -> subcategories for the UI selectors."""
    idx = peer_index()
    out = []
    for kateg in sorted(idx["Kateg"].dropna().unique()):
        sub = idx[idx["Kateg"] == kateg].sort_values("n_total", ascending=False)
        out.append({
            "kateg": kateg,
            "subs": [
                {"subkateg": r["Subkateg"], "n_total": int(r["n_total"]),
                 "peer_ok": bool(r["peer_ok"])}
                for _, r in sub.iterrows()
            ],
        })
    return out


@lru_cache(maxsize=1)
def peer_settings():
    return pd.read_csv(PRE / "peer_settings_stats.csv", encoding="utf-8-sig")


def settings_recommendation(kateg):
    """Curated live-auction settings the best ERMMA performers used.
    Picks the per-category grain when available, else the global ERMMA grain."""
    s = peer_settings()
    if s.empty:
        return None
    sel = s[(s["grain"] == "kateg") & (s["Kateg"] == kateg)]
    grain = "kateg"
    if sel.empty:
        sel = s[s["grain"] == "global"]
        grain = "global"
    if sel.empty:
        return None
    items = []
    for _, r in sel.iterrows():
        meta = _cfg.SETTINGS_LABELS.get(r["setting"])
        if not meta:
            continue
        # skip non-informative settings (≈never or ≈always used everywhere)
        if r["adopt_all"] <= 2 or r["adopt_all"] >= 99:
            continue
        items.append({
            "label": meta["label"], "hint": meta["hint"],
            "adopt_top": float(r["adopt_top"]), "adopt_rest": float(r["adopt_rest"]),
            "lift": float(r["lift"]),
        })
    items.sort(key=lambda x: x["lift"], reverse=True)
    n_top = int(sel.iloc[0]["n_top"]); n_rest = int(sel.iloc[0]["n_rest"])
    return {"grain": grain, "n_top": n_top, "n_rest": n_rest, "items": items}


@lru_cache(maxsize=1)
def countries():
    """Countries present in the data, with counts (for the optional filter)."""
    m = master_flagged()
    vc = m["Country"].value_counts()
    return [{"code": c, "label": _cfg.COUNTRY_LABELS.get(c, c), "n": int(n)}
            for c, n in vc.items() if c in _cfg.COUNTRY_LABELS]


def _confidence(n):
    return "high" if n >= 30 else ("medium" if n >= 10 else "low")


def _group_stats_from_master(df):
    """Recompute per-strategy stats from a master_flagged subset (same columns as
    peer_strategy_stats), used for the on-the-fly country filter."""
    rows = []
    for strat, g in df.groupby("AucTypUpresnenie"):
        usable = g[g["SavingsUsable"]]
        sav = usable["SavingsVsRef_pct"].dropna()
        part = g["ActiveParticipants"].dropna()
        auceff = g["AuctionEffect_pct"].dropna()
        avgbids = g["AvgBidsPerParticipant"].dropna()
        q = lambda s, p: round(s.quantile(p), 1) if len(s) else np.nan
        rows.append({
            "AucTypUpresnenie": strat, "Kateg": None, "Subkateg": None, "VolumeTier": "ALL",
            "n_tenders": len(g), "n_usable_savings": len(sav),
            "sav_median": round(sav.median(), 1) if len(sav) else np.nan,
            "sav_q25": q(sav, .25), "sav_q75": q(sav, .75),
            "participants_median": round(part.median(), 1) if len(part) else np.nan,
            "participants_q25": q(part, .25), "participants_q75": q(part, .75),
            "auceff_median": round(auceff.median(), 1) if len(auceff) else np.nan,
            "avgbids_median": round(avgbids.median(), 1) if len(avgbids) else np.nan,
            "pct_with_ref": round((g["RefQualityFlag"] != "no_ref").mean() * 100, 0),
            "pct_multicriteria": round(g["IsMultiCriteria"].mean() * 100, 1),
            "ConfidenceLevel": _confidence(len(sav)),
        })
    return pd.DataFrame(rows)


def peer_stats_country(kateg, subkateg, country):
    """Per-strategy stats for one peer group, filtered to a country (volume ignored)."""
    m = master_flagged()
    sub = m[(m["Kateg"] == kateg) & (m["Subkateg"] == subkateg) & (m["Country"] == country)]
    if sub.empty:
        return sub  # empty df
    return _group_stats_from_master(sub)


def peer_stats_for(kateg, subkateg, volume_tier="ALL"):
    """Rows of peer_strategy_stats for one peer group at the chosen volume grain,
    falling back to the ALL row for strategies missing at that tier."""
    s = peer_strategy_stats()
    sel = s[(s["Kateg"] == kateg) & (s["Subkateg"] == subkateg)]
    rows = sel[sel["VolumeTier"] == volume_tier]
    if volume_tier != "ALL":
        have = set(rows["AucTypUpresnenie"])
        fallback = sel[(sel["VolumeTier"] == "ALL") & (~sel["AucTypUpresnenie"].isin(have))]
        rows = pd.concat([rows, fallback], ignore_index=True)
    return rows


@lru_cache(maxsize=1)
def supplier_traj():
    return pd.read_csv(PRE / "supplier_trajectory_stats.csv", encoding="utf-8-sig")


@lru_cache(maxsize=1)
def supplier_curve():
    return pd.read_csv(PRE / "supplier_curve.csv", encoding="utf-8-sig")


# auction types that actually have usable bid-level data
from . import config as _cfg


def supplier_types():
    """List strategies with their bid-data support level (full/basic/none) + n."""
    t = supplier_traj()
    out = []
    for code in _cfg.STRATEGY_ORDER:
        row = t[(t["AucTypUpresnenie"] == code) & (t["grain"] == "AucTypUpresnenie")]
        n = int(row.iloc[0]["n_auctions"]) if not row.empty else 0
        support = _cfg.STRATEGIES.get(code, {}).get("bids", "none")
        if n < 10:                       # too few bids -> treat as unsupported
            support = "none"
        out.append({"code": code, "label": _cfg.strat_label(code),
                    "short": _cfg.strat_label(code, short=True),
                    "support": support, "n": n,
                    "desc": _cfg.STRATEGIES.get(code, {}).get("desc", ""),
                    "mechanics": _cfg.STRATEGIES.get(code, {}).get("mechanics", "")})
    return out


def supplier_guidance(strategy, kateg, subkateg):
    """Finest-grain trajectory stats (n>=10) + drop curve for one bidder context."""
    t = supplier_traj()

    def pick(mask):
        r = t[mask]
        if not r.empty and r.iloc[0]["n_auctions"] >= 10:
            return r.iloc[0]
        return None

    grain = "subkateg"
    row = pick((t["AucTypUpresnenie"] == strategy) & (t["Kateg"] == kateg)
               & (t["Subkateg"] == subkateg) & (t["grain"] == "AucTypUpresnenie+Kateg+Subkateg"))
    if row is None:
        grain = "kateg"
        row = pick((t["AucTypUpresnenie"] == strategy) & (t["Kateg"] == kateg)
                   & (t["grain"] == "AucTypUpresnenie+Kateg"))
    if row is None:
        grain = "strategy"
        r = t[(t["AucTypUpresnenie"] == strategy) & (t["grain"] == "AucTypUpresnenie")]
        row = r.iloc[0] if not r.empty else None
    if row is None:
        return None

    # drop curve: prefer (strategy, kateg) else (strategy)
    c = supplier_curve()
    cr = c[(c["AucTypUpresnenie"] == strategy) & (c["Kateg"] == kateg)
           & (c["grain"] == "AucTypUpresnenie+Kateg")]
    if cr.empty:
        cr = c[(c["AucTypUpresnenie"] == strategy) & (c["grain"] == "AucTypUpresnenie")]
    curve_pts = None
    if not cr.empty:
        cr0 = cr.iloc[0]
        curve_pts = [float(cr0[f"p{i}"]) for i in range(11)]

    def g(k):
        v = row[k]
        return None if pd.isna(v) else float(v)

    return {
        "grain": grain,
        "n_auctions": int(row["n_auctions"]),
        "n_items": int(row["n_items"]),
        "drop_median": g("drop_median"),
        "drop_q25": g("drop_q25"),
        "drop_q75": g("drop_q75"),
        "winner_drop_median": g("winner_drop_median"),
        "winner_level_pct": g("winner_level_pct"),
        "bids_per_participant_median": g("bids_per_participant_median"),
        "auction_minutes_median": g("auction_minutes_median"),
        "pct_active": g("pct_active"),
        "confidence": str(row["ConfidenceLevel"]),
        "curve": curve_pts,
    }


def savings_histogram(kateg, subkateg, strategy, bins=20):
    """Binned distribution of usable savings for one peer-group strategy.
    Returns {edges, counts, n} so the frontend just draws bars."""
    m = master_flagged()
    vals = m[(m["Kateg"] == kateg) & (m["Subkateg"] == subkateg)
             & (m["AucTypUpresnenie"] == strategy) & (m["SavingsUsable"])]["SavingsVsRef_pct"]
    vals = vals.dropna()
    if len(vals) < 5:
        return None
    import numpy as np
    lo, hi = float(vals.min()), float(vals.max())
    if lo == hi:
        lo, hi = lo - 1, hi + 1
    counts, edges = np.histogram(vals, bins=bins, range=(lo, hi))
    return {"edges": [round(e, 1) for e in edges.tolist()],
            "counts": counts.tolist(), "n": int(len(vals)),
            "median": round(float(vals.median()), 1)}
