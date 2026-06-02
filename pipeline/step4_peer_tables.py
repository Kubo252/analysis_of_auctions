"""
EasyBid - Phase 1: buyer (vyhlasovatel) benchmark reference tables.

Consumes precomputed/master_flagged.csv, writes:
  precomputed/peer_index.csv          one row per (Kateg, Subkateg) peer group
  precomputed/peer_strategy_stats.csv per (Kateg, Subkateg, strategy) and
                                      per (Kateg, Subkateg, strategy, VolumeTier)

Peer group = (Kateg, Subkateg). VolumeTier = tertiles of VitaznaPonuka computed
WITHIN each peer group (small/med/large). Savings stats use SavingsUsable rows
only and raw (un-clipped) medians, per the plan.
"""
import pandas as pd
import numpy as np
from pathlib import Path

PRE = Path(__file__).resolve().parent.parent / "precomputed"   # EasyBid/precomputed
MIN_PEER = 30  # n_total threshold for a "firm" peer group

m = pd.read_csv(PRE / "master_flagged.csv")
m = m[m["Kateg"].notna() & m["Subkateg"].notna()].copy()


# ---------------------------------------------------------------- volume tiers
def assign_volume_tier(df):
    """Tertiles of VitaznaPonuka within each (Kateg, Subkateg)."""
    df = df.copy()
    df["VolumeTier"] = "ALL"
    for keys, idx in df.groupby(["Kateg", "Subkateg"]).groups.items():
        sub = df.loc[idx, "VitaznaPonuka"]
        if sub.notna().sum() < 9:          # too few to split meaningfully
            continue
        try:
            tiers = pd.qcut(sub, 3, labels=["small", "med", "large"], duplicates="drop")
        except ValueError:
            continue
        if tiers.nunique(dropna=True) < 3:  # qcut collapsed -> keep ALL
            continue
        df.loc[idx, "VolumeTier"] = tiers.astype(str)
    return df


m = assign_volume_tier(m)


# ---------------------------------------------------------------- stats helper
def confidence(n_usable):
    if n_usable >= 30:
        return "high"
    if n_usable >= 10:
        return "medium"
    return "low"


def group_stats(g):
    usable = g[g["SavingsUsable"]]
    sav = usable["SavingsVsRef_pct"]
    part = g["ActiveParticipants"].dropna()
    auceff = g["AuctionEffect_pct"].dropna()
    avgbids = g["AvgBidsPerParticipant"].dropna()
    return pd.Series({
        "n_tenders": len(g),
        "n_usable_savings": len(sav),
        "sav_median": round(sav.median(), 1) if len(sav) else np.nan,
        "sav_q25": round(sav.quantile(.25), 1) if len(sav) else np.nan,
        "sav_q75": round(sav.quantile(.75), 1) if len(sav) else np.nan,
        "participants_median": round(part.median(), 1) if len(part) else np.nan,
        "participants_q25": round(part.quantile(.25), 1) if len(part) else np.nan,
        "participants_q75": round(part.quantile(.75), 1) if len(part) else np.nan,
        "auceff_median": round(auceff.median(), 1) if len(auceff) else np.nan,
        "avgbids_median": round(avgbids.median(), 1) if len(avgbids) else np.nan,
        "pct_with_ref": round((g["RefQualityFlag"] != "no_ref").mean() * 100, 0),
        "pct_multicriteria": round(g["IsMultiCriteria"].mean() * 100, 1),
        "ConfidenceLevel": confidence(len(sav)),
    })


# ---------------------------------------------------------------- peer_index
idx = m.groupby(["Kateg", "Subkateg"]).agg(
    n_total=("UniqueID", "size"),
    n_strategies=("AucTypUpresnenie", "nunique"),
    n_usable_savings=("SavingsUsable", "sum"),
).reset_index()
idx["peer_ok"] = idx["n_total"] >= MIN_PEER
idx.to_csv(PRE / "peer_index.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- peer_strategy_stats
# grain A: (Kateg, Subkateg, strategy) across all volumes
a = m.groupby(["Kateg", "Subkateg", "AucTypUpresnenie"]).apply(
    group_stats, include_groups=False).reset_index()
a["VolumeTier"] = "ALL"

# grain B: (Kateg, Subkateg, strategy, VolumeTier) for split groups only
b = m[m["VolumeTier"] != "ALL"].groupby(
    ["Kateg", "Subkateg", "AucTypUpresnenie", "VolumeTier"]).apply(
    group_stats, include_groups=False).reset_index()

stats = pd.concat([a, b], ignore_index=True)
cols = ["Kateg", "Subkateg", "AucTypUpresnenie", "VolumeTier",
        "n_tenders", "n_usable_savings", "sav_median", "sav_q25", "sav_q75",
        "participants_median", "participants_q25", "participants_q75",
        "auceff_median", "avgbids_median", "pct_with_ref", "pct_multicriteria",
        "ConfidenceLevel"]
stats = stats[cols]
stats.to_csv(PRE / "peer_strategy_stats.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- report
print("=== peer_index ===")
print(f"peer groups (Kateg,Subkateg): {len(idx)}")
print(f"peer_ok (n>=30)             : {idx['peer_ok'].sum()}  "
      f"covering {idx.loc[idx['peer_ok'],'n_total'].sum()} tenders "
      f"({idx.loc[idx['peer_ok'],'n_total'].sum()/idx['n_total'].sum()*100:.1f}%)")
print("\n=== peer_strategy_stats ===")
print(f"rows total           : {len(stats)}")
print(f"  grain ALL          : {(stats['VolumeTier']=='ALL').sum()}")
print(f"  grain volume-split : {(stats['VolumeTier']!='ALL').sum()}")
print(f"confidence high/med/low: "
      f"{(stats['ConfidenceLevel']=='high').sum()}/"
      f"{(stats['ConfidenceLevel']=='medium').sum()}/"
      f"{(stats['ConfidenceLevel']=='low').sum()}")
print("\nSample (a big peer group, ALL volumes):")
big = idx.sort_values("n_total", ascending=False).iloc[0]
samp = stats[(stats["Kateg"] == big["Kateg"]) & (stats["Subkateg"] == big["Subkateg"])
             & (stats["VolumeTier"] == "ALL")]
print(f"Peer: {big['Kateg']} / {big['Subkateg']}  (n_total={big['n_total']})")
print(samp[["AucTypUpresnenie", "n_tenders", "n_usable_savings", "sav_median",
            "sav_q25", "sav_q75", "participants_median", "ConfidenceLevel"]].to_string(index=False))
