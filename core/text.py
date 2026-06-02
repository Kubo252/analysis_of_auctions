"""EasyBid - plain-language sentence builders for recommendations."""
from .config import strat_label, VOLUME_LABELS

VERDICT_HEAD = {
    "green": "✅ Odporúčaná stratégia",
    "amber": "🟡 Skôr odporúčame (orientačne)",
    "red": "🔴 Dáta nestačia na pevné odporúčanie",
}


def recommendation_sentence(ranked, basis, verdict, kateg, subkateg, volume_tier):
    if not ranked:
        return "Pre túto skupinu nemáme dosť porovnateľných aukcií."
    top = ranked[0]
    name = strat_label(top["strategy"])
    vol = VOLUME_LABELS.get(volume_tier, "")
    where = f"v kategórii „{subkateg}“" + (f", {vol.lower()}" if volume_tier != "ALL" else "")
    if basis == "savings":
        sav = top["sav_median"]            # display the real median; shrinkage only orders
        runner = ""
        if len(ranked) > 1 and ranked[1]["has_savings"]:
            r = ranked[1]
            runner = (f" – viac než {strat_label(r['strategy'], short=True)} "
                      f"({r['sav_median']:.1f}%)")
        return (f"{name} dosiahla {where} medián úspory **{sav:.1f}%** "
                f"naprieč {top['n']} porovnateľnými aukciami{runner}.")
    else:
        p = top.get("participants_median")
        comp = f" (medián {p:.0f} účastníkov)" if p is not None else ""
        return (f"{name} vychádza {where} ako najsilnejšia voľba{comp}. "
                f"Referenčné ceny tu chýbajú, preto hodnotíme podľa intenzity "
                f"súťaže, nie podľa úspory.")


def expectation_sentence(top, basis):
    """The 'if you choose X, expect Y' line."""
    if basis == "savings" and top.get("sav_median") is not None:
        lo = top.get("sav_q25"); hi = top.get("sav_q75")
        rng = f" (zvyčajne {lo:.0f}–{hi:.0f}%)" if lo is not None and hi is not None else ""
        return f"Ak zvolíš túto stratégiu, očakávaj úsporu okolo {top['sav_median']:.1f}%{rng}."
    if top.get("participants_median") is not None:
        return f"Očakávaj približne {top['participants_median']:.0f} aktívnych účastníkov."
    return ""


def supplier_headline(strategy, kateg, g):
    """Plain-language 'how far to go' summary for a bidder."""
    below = None
    if g.get("winner_level_pct") is not None:
        below = round(100 - g["winner_level_pct"], 1)
    if strategy == "poptavka":
        s = ("Obálková aukcia je <strong>jednorazová</strong> – pošli rovno svoju "
             "najlepšiu cenu, náprava nie je možná. ")
        if below is not None:
            s += f"Víťazi končia typicky <strong>~{below:.0f} %</strong> pod typickou otváracou cenou."
        return s
    # ERMMA / live auction
    parts = []
    if below is not None:
        parts.append(f"Víťazná ponuka v „{kateg}“ končí typicky <strong>~{below:.0f} %</strong> "
                     f"pod typickou otváracou cenou.")
    if g.get("drop_median") is not None:
        rng = ""
        if g.get("drop_q25") is not None and g.get("drop_q75") is not None:
            rng = f" (zvyčajne {g['drop_q25']:.0f}–{g['drop_q75']:.0f} %)"
        parts.append(f"Aktívni dodávatelia znížia svoju ponuku o <strong>~{g['drop_median']:.0f} %</strong>"
                     f"{rng} počas aukcie.")
    return " ".join(parts) if parts else "Pre tento výber nemáme dosť bidov."


def supplier_advice(strategy, g):
    """One actionable recommendation line."""
    below = round(100 - g["winner_level_pct"], 1) if g.get("winner_level_pct") is not None else None
    if strategy == "poptavka":
        return ("➡️ Keďže ide o jeden pokus, počítaj s tým, že na výhru bude treba ísť "
                + (f"aspoň ~{below:.0f} % pod bežnú otváraciu cenu." if below is not None
                   else "výrazne pod bežnú cenu.") + " Hneskoršia úprava nie je možná.")
    drop = g.get("drop_median")
    return ("➡️ Naplánuj si priestor ísť dole "
            + (f"aspoň o ~{drop:.0f} %" if drop is not None else "výrazne")
            + (f" a počítaj, že víťaz skončí ~{below:.0f} % pod typickou otváracou cenou."
               if below is not None else "."))
