"""
EasyBid - Phase 2: supplier (dodavatel) guidance features from T4 bids.

Answers "how far to go" for a bidder. T4 holds UNIT prices per item over time, so
everything is computed per (UniqueID, IDItem, IDParticipant) then aggregated.

Outputs (in EasyBid/precomputed):
  supplier_trajectory_stats.csv   per (strategy, Kateg, Subkateg) + coarser fallback
                                  grains (strategy, Kateg) and (strategy)
  supplier_curve.csv              normalized price-drop curve (entry=100 -> final)
                                  per (strategy, Kateg) + (strategy) fallback

Only auction types with real bid data are useful: ERMMA (full), poptavka (basic,
mostly single-shot). nipon (n=7) too small; holland / zapecetene have NO bids.
"""
import pandas as pd
import numpy as np
from pathlib import Path

HERE = Path(__file__).resolve().parent          # EasyBid/pipeline
APP_ROOT = HERE.parent                            # EasyBid
DATA_ROOT = APP_ROOT.parent                       # EO (raw T4, master.csv)
PRE = APP_ROOT / "precomputed"
PRE.mkdir(exist_ok=True)

DECILES = np.linspace(0, 1, 11)                   # 0.0, 0.1, ... 1.0


def conf(n):
    return "high" if n >= 30 else ("medium" if n >= 10 else "low")


# ---------------------------------------------------------------- load
t4 = pd.read_csv(DATA_ROOT / "T4_bidyHI simul2_2024.csv", sep=";",
                 encoding="cp1250", low_memory=False)
meta = pd.read_csv(PRE / "master_flagged.csv")[["UniqueID", "AucTypUpresnenie", "Kateg", "Subkateg"]]

t4["price"] = pd.to_numeric(
    t4["NovaHodnota"].astype(str).str.replace(" ", "", regex=False).str.replace(",", ".", regex=False),
    errors="coerce")
t4["ts"] = pd.to_datetime(t4["Datum"].astype(str) + " " + t4["CasZmeny"].astype(str),
                          format="%d.%m.%Y %H:%M:%S", errors="coerce")
t4 = t4.dropna(subset=["price", "ts"])
t4 = t4.merge(meta, on="UniqueID", how="left")
t4 = t4[t4["AucTypUpresnenie"].isin(["ERMMA", "poptavka", "nipon"])].copy()
t4 = t4.sort_values(["UniqueID", "IDItem", "IDParticipant", "ts"])

# ---------------------------------------------------------------- per participant-item
pi = t4.groupby(["UniqueID", "IDItem", "IDParticipant"]).agg(
    entry=("price", "first"),          # first (chronological) bid
    final=("price", "last"),           # last bid
    nbids=("price", "size"),
    t0=("ts", "min"), t1=("ts", "max"),
).reset_index()
pi = pi.merge(meta, on="UniqueID", how="left")
pi = pi[pi["entry"] > 0]
pi["drop_pct"] = (pi["entry"] - pi["final"]) / pi["entry"] * 100.0
pi["active"] = pi["nbids"] >= 2

# winner per item = lowest final price; mean entry across competitors
item = pi.groupby(["UniqueID", "IDItem"])
win_final = item["final"].transform("min")
pi["is_winner"] = pi["final"] <= win_final + 1e-9
mean_entry = item["entry"].transform("mean")
pi["winner_level_pct"] = np.where(pi["is_winner"] & (mean_entry > 0),
                                  pi["final"] / mean_entry * 100.0, np.nan)

# auction duration per tender (minutes)
dur = t4.groupby("UniqueID")["ts"].agg(lambda s: (s.max() - s.min()).total_seconds() / 60.0)
dur = dur.rename("auction_minutes").reset_index()


# ---------------------------------------------------------------- aggregate stats
def agg_group(g):
    act = g[g["active"]]
    win = g[g["is_winner"]]
    return pd.Series({
        "n_auctions": g["UniqueID"].nunique(),
        "n_items": g.groupby(["UniqueID", "IDItem"]).ngroups,
        "drop_median": round(act["drop_pct"].median(), 1) if len(act) else np.nan,
        "drop_q25": round(act["drop_pct"].quantile(.25), 1) if len(act) else np.nan,
        "drop_q75": round(act["drop_pct"].quantile(.75), 1) if len(act) else np.nan,
        "winner_drop_median": round(win["drop_pct"].median(), 1) if len(win) else np.nan,
        "winner_level_pct": round(win["winner_level_pct"].median(), 1) if win["winner_level_pct"].notna().any() else np.nan,
        "bids_per_participant_median": round(g["nbids"].median(), 1),
        "pct_active": round(g["active"].mean() * 100, 0),
    })


pi_dur = pi.merge(dur, on="UniqueID", how="left")


def build_stats(keys):
    s = pi.groupby(keys).apply(agg_group, include_groups=False).reset_index()
    # add median auction duration per group
    dgrp = pi_dur.drop_duplicates("UniqueID").groupby(keys)["auction_minutes"].median().round(1)
    s = s.merge(dgrp.rename("auction_minutes_median").reset_index(), on=keys, how="left")
    s["ConfidenceLevel"] = s["n_auctions"].apply(conf)
    for k in ["Kateg", "Subkateg"]:
        if k not in s.columns:
            s[k] = "__ALL__"
    s["grain"] = "+".join(keys)
    return s


g_sub = build_stats(["AucTypUpresnenie", "Kateg", "Subkateg"])
g_cat = build_stats(["AucTypUpresnenie", "Kateg"])
g_str = build_stats(["AucTypUpresnenie"])
stats = pd.concat([g_sub, g_cat, g_str], ignore_index=True)
cols = ["AucTypUpresnenie", "Kateg", "Subkateg", "grain", "n_auctions", "n_items",
        "drop_median", "drop_q25", "drop_q75", "winner_drop_median", "winner_level_pct",
        "bids_per_participant_median", "auction_minutes_median", "pct_active", "ConfidenceLevel"]
stats = stats[cols]
stats.to_csv(PRE / "supplier_trajectory_stats.csv", index=False, encoding="utf-8-sig")


# ---------------------------------------------------------------- drop curve
def trajectory_points(group):
    """For each active participant-item: normalize time 0..1, rebase price to entry=100,
    interpolate to the 11 decile points. Return median curve across the group."""
    curves = []
    for (_, _, _), g in group.groupby(["UniqueID", "IDItem", "IDParticipant"]):
        if len(g) < 2 or g["price"].iloc[0] <= 0:
            continue
        t = g["ts"].astype("int64").to_numpy(dtype="float64")
        span = t[-1] - t[0]
        tn = (t - t[0]) / span if span > 0 else np.linspace(0, 1, len(t))
        rebased = g["price"].to_numpy() / g["price"].iloc[0] * 100.0
        # ensure strictly increasing tn for interp
        tn, idx = np.unique(tn, return_index=True)
        rebased = rebased[idx]
        if len(tn) < 2:
            continue
        curves.append(np.interp(DECILES, tn, rebased))
    if not curves:
        return None
    return np.median(np.vstack(curves), axis=0)


def build_curve(keys):
    rows = []
    for key, g in t4.groupby(keys):
        med = trajectory_points(g)
        if med is None:
            continue
        keyvals = key if isinstance(key, tuple) else (key,)
        rec = dict(zip(keys, keyvals))
        rec.setdefault("Kateg", "__ALL__")
        rec["grain"] = "+".join(keys)
        rec["n_curves"] = g.groupby(["UniqueID", "IDItem", "IDParticipant"]).ngroups
        for i, v in enumerate(med):
            rec[f"p{i}"] = round(float(v), 1)
        rows.append(rec)
    return pd.DataFrame(rows)


curve = pd.concat([build_curve(["AucTypUpresnenie", "Kateg"]),
                   build_curve(["AucTypUpresnenie"])], ignore_index=True)
curve.to_csv(PRE / "supplier_curve.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- report
print("=== supplier_trajectory_stats ===  rows:", len(stats))
print(g_str[["AucTypUpresnenie", "n_auctions", "n_items", "drop_median",
             "winner_drop_median", "winner_level_pct", "bids_per_participant_median",
             "auction_minutes_median", "ConfidenceLevel"]].to_string(index=False))
print("\n=== supplier_curve (strategy-level) ===")
cs = curve[curve["grain"] == "AucTypUpresnenie"]
print(cs[["AucTypUpresnenie", "n_curves"] + [f"p{i}" for i in range(0, 11, 2)]].to_string(index=False))
print("\nWrote supplier_trajectory_stats.csv & supplier_curve.csv")
