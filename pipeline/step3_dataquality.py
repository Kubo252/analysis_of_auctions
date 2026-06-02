"""
EasyBid - Phase 0: data-quality flagging.

Consumes master.csv, adds explicit per-tender quality flags instead of silently
dropping records, and writes precomputed/master_flagged.csv.

Rules (from the approved plan, grounded in the data investigation):
  - winner_zero  : VitaznaPonuka == 0  -> savings computes to exactly 100% (impossible in reality)
  - extreme_high : SavingsVsRef_pct >= 99   (winning ~0 vs large ref -> artifact)
  - extreme_low  : SavingsVsRef_pct <= -100 (winner paid 2x+ ref -> unit-vs-total price confusion)
  - no_ref       : HasRefPrice == False (ref price 0/missing -> savings undefined)
  - ok           : usable for savings benchmarks
SavingsUsable == True only when RefQualityFlag == "ok".

Expected reconciliation: ~28 winner_zero, ~69 extreme_high, ~104 extreme_low,
~173 broken total, ~4,381 usable out of 4,554 with a reference price.
"""
import pandas as pd
import numpy as np
from pathlib import Path

HERE = Path(__file__).resolve().parent     # EasyBid/pipeline
APP_ROOT = HERE.parent                      # EasyBid
DATA_ROOT = APP_ROOT.parent                 # EO (source data: master.csv, T1-T4)
PRE = APP_ROOT / "precomputed"
PRE.mkdir(exist_ok=True)

m = pd.read_csv(DATA_ROOT / "master.csv")

# negative prices are always corruption (handled inside the buckets below)
neg_price = (m["VitaznaPonuka"] < 0) | (m["PorovnavaciaCena"] < 0)


def classify(row):
    if not row["HasRefPrice"]:
        return "no_ref"
    if pd.isna(row["VitaznaPonuka"]) or row["VitaznaPonuka"] <= 0:
        return "winner_zero"
    s = row["SavingsVsRef_pct"]
    if pd.isna(s):
        return "no_ref"
    if s >= 99:
        return "extreme_high"
    if s <= -100:
        return "extreme_low"
    return "ok"


m["RefQualityFlag"] = m.apply(classify, axis=1)
m["SavingsUsable"] = m["RefQualityFlag"] == "ok"
m["PriceCorrupt"] = neg_price  # extra transparency flag

m.to_csv(PRE / "master_flagged.csv", index=False, encoding="utf-8-sig")

# ---------------------------------------------------------------- reconciliation
print("=== Data-quality reconciliation ===")
print(f"total tenders            : {len(m)}")
counts = m["RefQualityFlag"].value_counts()
for k in ["ok", "no_ref", "winner_zero", "extreme_high", "extreme_low"]:
    print(f"  {k:<13}: {counts.get(k, 0)}")
with_ref = (m["RefQualityFlag"] != "no_ref").sum()
broken = m["RefQualityFlag"].isin(["winner_zero", "extreme_high", "extreme_low"]).sum()
print(f"with reference price     : {with_ref}")
print(f"broken (excluded)        : {broken}  ({broken/with_ref*100:.1f}% of with-ref)")
print(f"SavingsUsable (ok)       : {m['SavingsUsable'].sum()}")
print(f"negative price records   : {neg_price.sum()}")

print("\n=== Broken records by strategy ===")
brk = m[m["RefQualityFlag"].isin(["winner_zero", "extreme_high", "extreme_low"])]
print(pd.crosstab(brk["AucTypUpresnenie"], brk["RefQualityFlag"]).to_string())

print("\nWrote precomputed/master_flagged.csv", m.shape)
