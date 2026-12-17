"""Transparent 0-100 scoring with hard filters, scam flags and a reason for every point."""
from __future__ import annotations

import datetime as dt
import re
import statistics


def _lin(x: float, best: float, worst: float) -> float:
    """1.0 at `best`, 0.0 at `worst`, linear and clamped in between."""
    if best == worst:
        return 1.0
    t = (x - worst) / (best - worst)
    return max(0.0, min(1.0, t))


def warm_rent(it: dict) -> tuple[float | None, bool]:
    """Warm rent and whether it is an estimate."""
    rent = it.get("rent")
    if rent is None:
        return None, True
    basis = it.get("rent_basis")
    if basis == "warm":
        return rent, False
    if it.get("extra_costs"):
        return rent + it["extra_costs"], False
    size = it.get("size_m2") or 0
    return rent + (3.0 * size if size else rent * 0.2), True


def text_of(it: dict) -> str:
    return " ".join(str(it.get(k) or "") for k in ("title", "snippet", "description", "details", "wanted")).lower()


FURNISHED_PLATFORMS = ("wunderflats", "mrlodge", "housinganywhere")


def medians(items: list[dict]) -> dict:
    """Typical warm rent per m2 by kind, from the normal rental market only: furnished
    platforms charge about double and would make every ordinary flat look suspiciously cheap."""
    per: dict[str, list[float]] = {}
    for it in items:
        if it.get("source") in FURNISHED_PLATFORMS:
            continue
        w, _ = warm_rent(it)
        if w and it.get("size_m2") and it["size_m2"] >= 8:
            per.setdefault(it.get("kind", "unknown"), []).append(w / it["size_m2"])
    return {k: statistics.median(v) for k, v in per.items() if len(v) >= 5}


def online_hours(it: dict) -> float | None:
    if it.get("posted_at"):
        try:
            ts = dt.datetime.fromisoformat(it["posted_at"].replace("Z", "+00:00"))
            return (dt.datetime.now(dt.timezone.utc) - ts).total_seconds() / 3600
        except ValueError:
            pass
    t = (it.get("online") or "").lower()
    m = re.search(r"(\d+)\s*(min|std|stund|tag|sek)", t)
    if not m:
        return None
    n, unit = int(m.group(1)), m.group(2)
    return {"sek": n / 3600, "min": n / 60, "std": n, "stund": n, "tag": n * 24}[unit]


def area_points(it: dict, cfg: dict) -> tuple[float, str]:
    areas = cfg["areas"]
    hay = " ".join(str(it.get(k) or "") for k in ("postcode", "district", "city", "street")).lower()
    best, label = None, "other"
    for key, val in areas["scores"].items():
        if str(key).lower() in hay and (best is None or val > best):
            best, label = val, str(key)
    return (best if best is not None else areas["default"]), label


def score(it: dict, cfg: dict, med: dict) -> dict:
    s, w, p = cfg["search"], cfg["weights"], cfg["prefs"]
    me = cfg.get("me") or {}
    kind = it.get("kind") if it.get("kind") in ("wg", "studio", "flat") else ("studio" if it.get("kind") == "unknown" else it.get("kind"))
    rejects, flags, plus, parts = [], [], [], {}
    txt = text_of(it)

    # hard filters
    if kind not in s["types"]:
        rejects.append(f"type {it.get('kind')}")
    if it.get("is_wanted_ad"):
        rejects.append("wanted ad")
    if it.get("swap"):
        rejects.append("swap offer")
    if it.get("for_sale"):
        rejects.append("for sale or commercial")
    if it.get("short_weeks") and it["short_weeks"] < 4.3 * s["min_months"]:
        rejects.append(f"only {it['short_weeks']} weeks")
    if it.get("elsewhere"):
        rejects.append("not in the Munich area")
    if it.get("women_only"):
        rejects.append("women only")
    age = me.get("age")
    if age and it.get("age_max") and it["age_max"] < age - 2:
        rejects.append(f"flatmates wanted aged {it.get('age_min')}-{it['age_max']}")
    if age and it.get("age_min") and it["age_min"] > age + 2:
        rejects.append(f"flatmates wanted aged {it['age_min']}-{it.get('age_max')}")
    for rule in cfg["text_rules"]["reject"]:
        if rule.get("needs") and not s.get(rule["needs"]):
            continue
        hay = (it.get("title") or "").lower() if rule.get("title_only") else txt
        if re.search(rule["pattern"], hay):
            rejects.append(rule["reason"])

    if it.get("students_only") and "students only" not in rejects:
        rejects.append("students only")
    if it.get("anmeldung") == "no" and s.get("require_anmeldung") and "no Anmeldung" not in rejects:
        rejects.append("no Anmeldung")

    warm, est = warm_rent(it)
    it["rent_warm"] = round(warm) if warm else None
    it["rent_estimated"] = est
    cap = s["max_rent"].get(kind, s["max_rent"]["studio"]) if kind in s["max_rent"] else None
    if warm is None:
        rejects.append("no price")
    elif cap and warm > cap * (1.06 if est else 1.0):
        rejects.append(f"rent {round(warm)} > {cap}")
    size = it.get("size_m2")
    if size and kind in s["min_size_m2"] and size < s["min_size_m2"][kind]:
        rejects.append(f"{size:g} m2 too small")

    move_in = dt.date.fromisoformat(it["avail_from"]) if it.get("avail_from") else None
    move_out = dt.date.fromisoformat(it["avail_to"]) if it.get("avail_to") else None
    if move_in and move_in > s["latest_move_in"]:
        rejects.append(f"free from {move_in}")
    if move_out:
        start = max(move_in or s["earliest_move_in"], s["earliest_move_in"])
        months = (move_out - start).days / 30.4
        if months < s["min_months"]:
            rejects.append(f"only {months:.1f} months")
        elif months < 12:
            flags.append(f"temporary, {months:.0f} months")

    cm = it.get("commute_min")
    rough = it.get("geo_precision") in ("postcode", "district")
    if cm is not None and cm > s["max_commute_min"] + (6 if rough else 0):
        rejects.append(f"commute {cm} min")
    if rough and cm is not None:
        flags.append("commute ±6 min (no street given)")
    if it.get("commute_note") == "too far to route":
        rejects.append(f"{it.get('crow_km')} km from work")

    # points
    if cm is not None:
        parts["commute"] = w["commute"] * _lin(cm, s["target_commute_min"], s["max_commute_min"])
    else:
        parts["commute"] = w["commute"] * 0.3
        flags.append("commute unknown")
    if w.get("airport") and s.get("airports"):
        got = it.get("airports") or {}
        pts = [_lin(got[a["code"]], a["target_min"], a["max_min"]) if got.get(a["code"]) is not None else 0.4 for a in s["airports"]]
        parts["airport"] = w["airport"] * sum(pts) / len(pts)
    eur = p.get("price_eur")  # one euro scale for every type: cheap beats "cheap for a studio"
    if warm and eur:
        parts["price"] = w["price"] * _lin(warm, eur["best"], eur["worst"])
    else:
        parts["price"] = w["price"] * _lin(warm / cap, 0.65, 1.0) if warm and cap else 0
    a_pts, a_label = area_points(it, cfg)
    it["area_label"] = a_label
    parts["area"] = w["area"] * a_pts / 10

    walk = it.get("walk_to_stop")
    walk_pts = 0.0 if walk is None else (6 if walk <= 5 else 4 if walk <= 10 else 2 if walk <= 15 else 0)
    sm = it.get("supermarkets_600m")
    near = it.get("nearest_supermarket_m")
    shop_pts = 4 if (sm or 0) >= 2 else 3 if sm == 1 else 1 if (near and near <= 900) else 0
    parts["daily_life"] = w["daily_life"] * (walk_pts + shop_pts) / 10

    if w.get("sbahn"):
        m = it.get("sbahn_m")
        sb = 0.0 if m is None else 1.0 if m <= 500 else 0.6 if m <= 800 else 0.3
        if rough:
            sb = min(sb, 0.5)  # no street: the postcode centre says little about the walk
        parts["sbahn"] = w["sbahn"] * sb
        if m is not None and m <= 800:
            plus.append(f"S-Bahn {it.get('sbahn_station')} ~{round(m * 1.25 / 80)} min walk")

    fit = p["type_points"].get(kind, 6)
    if kind == "wg" and it.get("wg_size") and it["wg_size"] <= 3:
        fit += p["wg_small_bonus"]
    if it.get("furnished"):
        fit += p["furnished_bonus"]
        plus.append("furnished")
    if kind == "studio" and size and size >= 30:
        fit += 1
    parts["fit"] = min(w["fit"], fit * w["fit"] / p.get("fit_max", 15))

    if move_in is None:
        timing = 0.5
    elif s["earliest_move_in"] <= move_in <= s.get("ideal_move_in_by", s["latest_move_in"]):
        timing = 1.0
    elif move_in <= s["latest_move_in"]:
        timing = 0.5
        flags.append(f"free from {move_in}")
    elif move_in < s["earliest_move_in"]:
        timing = 0.7
        flags.append(f"free from {move_in}: ask for 1 Jan")
    else:
        timing = 0.0
    parts["timing"] = w["timing"] * timing

    bonus = 0
    for rule in cfg["text_rules"]["positive"]:
        if re.search(rule["pattern"], txt):
            if rule["points"]:
                bonus += rule["points"]
            if rule["label"] not in plus:
                plus.append(rule["label"])

    if it.get("anmeldung") == "yes" and "Anmeldung OK" not in plus:
        bonus += 3
        plus.append("Anmeldung OK")

    # scam signals
    penalty = 0
    for sig in it.get("llm_scam") or []:
        flags.append(f"SCAM? {sig}")
        penalty = max(penalty, (cfg.get("llm") or {}).get("scam_penalty", 15))
    for phrase in cfg["scam"]["phrases"]:
        if phrase in txt:
            flags.append(f"SCAM? '{phrase}'")
            penalty = cfg["scam"]["penalty"]
    m = med.get(it.get("kind"))
    if m and warm and size and (warm / size) < cfg["scam"]["too_cheap_ratio"] * m:
        flags.append(f"SCAM? {warm / size:.0f} EUR/m2 vs median {m:.0f}")
        penalty = cfg["scam"]["penalty"]
    if it.get("poster_since"):
        since = dt.date.fromisoformat(it["poster_since"])
        if (dt.date.today() - since).days < 30 and it.get("provider") == "private":
            flags.append("account under 30 days old")

    total = sum(parts.values()) + bonus - penalty
    hrs = online_hours(it)
    return {
        "score": round(max(0.0, min(100.0, total)), 1),
        "parts": {k: round(v, 1) for k, v in parts.items()},
        "rejects": rejects,
        "flags": flags,
        "plus": plus,
        "online_hours": hrs,
    }
