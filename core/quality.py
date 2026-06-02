"""EasyBid - confidence badges and data-honesty helpers."""

CONF = {
    "high":   {"emoji": "🟢", "label": "vysoká spoľahlivosť", "color": "#2E7D32"},
    "medium": {"emoji": "🟡", "label": "stredná spoľahlivosť", "color": "#F9A825"},
    "low":    {"emoji": "🔴", "label": "nízka spoľahlivosť", "color": "#C62828"},
}


def confidence_from_n(n):
    if n >= 30:
        return "high"
    if n >= 10:
        return "medium"
    return "low"


def badge(level, n=None):
    c = CONF.get(level, CONF["low"])
    txt = f"{c['emoji']} {c['label']}"
    if n is not None:
        txt += f" (n={n})"
    return txt


def badge_html(level, n=None):
    c = CONF.get(level, CONF["low"])
    txt = c["label"] + (f" · n={n}" if n is not None else "")
    return (f"<span style='background:{c['color']}22;color:{c['color']};"
            f"padding:2px 8px;border-radius:10px;font-size:0.8em;font-weight:600'>"
            f"{c['emoji']} {txt}</span>")
