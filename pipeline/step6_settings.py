"""
EasyBid - Phase 3: live-auction (ERMMA) settings benchmark.

Which settings did the BEST-performing ERMMA auctions use? Splits ERMMA tenders
with usable savings into the top savings-tercile vs the rest and compares the
adoption rate of each curated setting. Settings only matter for live auctions
(ERMMA) – for envelope/sealed there is no live round, so they are passé.

Output: precomputed/peer_settings_stats.csv  (grains: global ERMMA + per Kateg)
"""
import pandas as pd
import numpy as np
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
APP_ROOT = HERE.parent
PRE = APP_ROOT / "precomputed"
sys.path.insert(0, str(APP_ROOT))
from core.config import SETTINGS_LABELS

SETTINGS = list(SETTINGS_LABELS.keys())
MIN_SPLIT = 15          # need at least this many usable-savings ERMMA tenders to split

m = pd.read_csv(PRE / "master_flagged.csv")
erm = m[(m["AucTypUpresnenie"] == "ERMMA") & (m["SavingsUsable"])].copy()


def used_flag(col):
    """Binary -> 0/1; threshold -> 1 if >0."""
    s = pd.to_numeric(erm[col], errors="coerce")
    return (s > 0).astype(float)


for col in SETTINGS:
    erm[col + "_u"] = used_flag(col)


def settings_for(df, grain, kateg):
    if len(df) < MIN_SPLIT:
        return []
    thr = df["SavingsVsRef_pct"].quantile(2 / 3)
    top = df[df["SavingsVsRef_pct"] >= thr]
    rest = df[df["SavingsVsRef_pct"] < thr]
    if len(top) < 3 or len(rest) < 3:
        return []
    rows = []
    for col in SETTINGS:
        a_top = top[col + "_u"].mean()
        a_rest = rest[col + "_u"].mean()
        a_all = df[col + "_u"].mean()
        rows.append({
            "grain": grain, "Kateg": kateg, "setting": col,
            "adopt_top": round(a_top * 100, 0),
            "adopt_rest": round(a_rest * 100, 0),
            "adopt_all": round(a_all * 100, 0),
            "lift": round((a_top - a_rest) * 100, 0),
            "n_top": len(top), "n_rest": len(rest),
        })
    return rows


out = []
out += settings_for(erm, "global", "__ALL__")
for kateg, g in erm.groupby("Kateg"):
    out += settings_for(g, "kateg", kateg)

res = pd.DataFrame(out)
res.to_csv(PRE / "peer_settings_stats.csv", index=False, encoding="utf-8-sig")

print("=== peer_settings_stats ===")
print(f"rows: {len(res)} | grains: {res['grain'].value_counts().to_dict() if len(res) else {}}")
if len(res):
    print("\nGlobal ERMMA – adoption among top-savings vs rest:")
    gl = res[res["grain"] == "global"].sort_values("lift", ascending=False)
    for _, r in gl.iterrows():
        lab = SETTINGS_LABELS[r["setting"]]["label"]
        print(f"  {lab:<38} top {r['adopt_top']:>3.0f}%  rest {r['adopt_rest']:>3.0f}%  lift {r['lift']:+.0f}")
    print(f"(split: top n={int(gl.iloc[0]['n_top'])}, rest n={int(gl.iloc[0]['n_rest'])})")
print("\nWrote peer_settings_stats.csv")
