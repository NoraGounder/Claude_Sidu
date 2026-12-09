"""Markdown digest of ranked listings."""
from __future__ import annotations

import datetime as dt
import re

KIND = {"wg": "WG room", "studio": "1-1.5 rm", "flat": "2+ rm", "unknown": "?"}


def _row(it: dict, i: int) -> str:
    rent = f"{it.get('rent_warm') or '?'}{'*' if it.get('rent_estimated') else ''}"
    size = f"{it['size_m2']:g}" if it.get("size_m2") else "?"
    cm = it.get("commute_min")
    commute = f"{cm}" if cm is not None else "?"
    if it.get("commute_pt") and it.get("commute_bike") and it["commute_bike"] < it["commute_pt"]:
        commute += f" (bike; {it['commute_pt']} by bus/walk)"
    where = (it.get("district") or it.get("area_label") or "")[:28]
    airport = " / ".join(str(v) for v in (it.get("airports") or {}).values()) or "?"
    avail = it.get("avail_from") or "?"
    if it.get("avail_to"):
        avail += f" to {it['avail_to']}"
    hot = " HOT" if (it.get("online_hours") is not None and it["online_hours"] <= 6) else ""
    notes = ", ".join((it.get("plus") or []) + (it.get("highlights") or []) + (it.get("flags") or []))
    return (f"| {i} | **{it['score']:.0f}**{hot} | {KIND.get(it.get('kind'), '?')} | {rent} | {size} | {where} | "
            f"{commute} | {airport} | {avail} | [{(it.get('title') or '')[:48]}]({it['url']}) | {notes} |")


def digest(ranked: list[dict], rejected: list[dict], new_ids: set[str], drafts: dict[str, str], stats: dict) -> str:
    ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# Flat hunt: {ts}",
        "",
        f"Scanned {stats['scanned']} listings ({stats['new']} new). {len(ranked)} pass the filters, {len(rejected)} rejected.",
        "",
        "Score out of 100: commute 30, airport 10, price 20, area 5, daily life 10, fit 15, timing 10. "
        "`*` = warm rent estimated from cold rent. HOT = online for 6 hours or less (reply first).",
        "",
        "## New since last run",
        "",
    ]
    head = "| # | Score | Type | Warm EUR | m2 | Area | To work min | From airports min (MUC / FMM) | Free | Listing | Notes |\n|---|---|---|---|---|---|---|---|---|---|---|"
    new = [it for it in ranked if it["id"] in new_ids]
    lines += [head] + [_row(it, i + 1) for i, it in enumerate(new[:25])] if new else ["Nothing new passed the filters."]
    lines += ["", "## Best open listings", "", head] + [_row(it, i + 1) for i, it in enumerate(ranked[:20])]
    if drafts:
        lines += ["", "## Drafted replies (review, then send yourself)", ""]
        for lid, text in drafts.items():
            it = next(x for x in ranked if x["id"] == lid)
            lines += [f"### {it['score']:.0f}: {it.get('title')}", f"{it['url']}", "", "```text", text.strip(), "```", ""]
    import re as _re
    groups = [(r"^rent ", "over budget"), (r"^commute ", "commute over the limit"), (r"km from work", "too far from work"),
              (r"m2 too small", "too small"), (r"^free from", "free too late"), (r"^only ", "sublet too short"),
              (r"aged", "flatmate age range")]
    reasons: dict[str, int] = {}
    for it in rejected:
        for r in (it.get("rejects") or ["filtered before scoring"])[:1]:
            key = next((label for pat, label in groups if _re.search(pat, r)), r)
            reasons[key] = reasons.get(key, 0) + 1
    lines += ["", "## Why listings were rejected", ""] + [f"- {k}: {v}" for k, v in sorted(reasons.items(), key=lambda kv: -kv[1])]
    return "\n".join(lines) + "\n"


SENT = ("contacted", "replied", "viewing", "applied")
SOURCE_NAMES = {"wg-gesucht": "WG-Gesucht", "kleinanzeigen": "Kleinanzeigen", "ohne-makler": "Ohne-Makler",
                "wunderflats": "Wunderflats", "housinganywhere": "HousingAnywhere", "mrlodge": "Mr. Lodge",
                "facebook": "Facebook", "immoscout": "ImmoScout24"}


def _contact_url(it: dict) -> str | None:
    """WG-Gesucht has a separate message page; Kleinanzeigen messages are sent from the listing page."""
    url = it.get("url") or ""
    if "wg-gesucht.de/" in url and "/nachricht-senden/" not in url:
        return url.replace("wg-gesucht.de/", "wg-gesucht.de/nachricht-senden/", 1)
    return None


def _facts(it: dict) -> str:
    rent = f"{it.get('rent_warm') or '?'} EUR warm{' (estimated)' if it.get('rent_estimated') else ''}"
    size = f"{it['size_m2']:g} m2" if it.get("size_m2") else None
    street = (it.get("street") or "").strip()
    if not re.search(r"[A-Za-zÄÖÜäöüß]{3}", street) or re.fullmatch(r"(?i)(stra(ß|ss)e|str\.?|x+[\sx]*)", street):
        street = ""
    area = (it.get("district") or it.get("area_label") or "").strip()
    where = ", ".join(dict.fromkeys(x for x in (street, area) if x))
    air = it.get("airports") or {}
    air_txt = " / ".join(f"{k} {v} min" for k, v in air.items()) if air else None
    avail = it.get("avail_from") or "?"
    if it.get("avail_to"):
        avail += f" to {it['avail_to']}"
    parts = [KIND.get(it.get("kind"), "?"), rent, size, where,
             f"{it.get('commute_min', '?')} min to work", air_txt and f"airports {air_txt}", f"free from {avail}"]
    if it.get("anmeldung") == "yes":
        parts.append("Anmeldung OK")
    return " · ".join(p for p in parts if p)


def outreach(items: list[dict], texts: dict[str, str], limit: int = 15) -> str:
    """Send list: one block per drafted listing (best first) with links and a copy-ready message."""
    ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    todo = sorted((x for x in items if x.get("status") == "drafted" and texts.get(x["id"])),
                  key=lambda x: -(x.get("score") or 0))[:limit]
    sent = sorted((x for x in items if x.get("status") in SENT), key=lambda x: -(x.get("score") or 0))
    lines = [
        f"# Flat hunt: send list ({ts})",
        "",
        "Best open listings first, each with a German message ready to copy. Nothing is sent automatically: "
        "open the link, log in, paste the message, check it, send.",
        "",
        "- WG-Gesucht: use the **Message** link (it opens the contact form; you need to be logged in).",
        "- Kleinanzeigen: open the listing and press **Nachricht schreiben**.",
        "- Ohne-Makler: the form *Nachricht direkt an den Vermieter senden* is at the bottom of the listing.",
        "- Mr. Lodge: press **Jetzt direkt anfragen** on the listing.",
        "- Wunderflats / HousingAnywhere: message or request to book on the listing (needs an account).",
        "- ImmoScout24: press **Nachricht schreiben** on the listing.",
        "- The laptop session records what it sent and heard back in `sent.jsonl`; the next run moves those to *Already contacted*.",
        "",
    ]
    if any("[Telefonnummer]" in (texts.get(it["id"]) or "") for it in todo):
        lines[-1:-1] = ["- Replace `[Telefonnummer]` with your number before sending (or add it to profile.local.yaml)."]
    if not todo:
        lines += ["Nothing waiting to be sent.", ""]
    for i, it in enumerate(todo, 1):
        src = SOURCE_NAMES.get(it.get("source"), it.get("source") or "")
        links = [f"[Listing]({it['url']})"]
        if _contact_url(it):
            links.append(f"[Message]({_contact_url(it)})")
        lines += [
            f"## {i}. Score {it.get('score') or 0:.0f}: {(it.get('title') or '').strip()[:80]}",
            "",
            f"{_facts(it)}",
            "",
            f"{src}: " + " · ".join(links) + f" · id `{it['id']}`",
        ]
        notes = (it.get("highlights") or []) + (it.get("flags") or [])
        if notes:
            lines += ["", "Notes: " + "; ".join(notes)]
        lines += ["", "```text", texts[it["id"]].strip(), "```", ""]
    if sent:
        lines += ["## Already contacted", "", "| Status | Score | Listing | Note |", "|---|---|---|---|"]
        lines += [f"| {x['status']} | {x.get('score') or 0:.0f} | [{(x.get('title') or '')[:60]}]({x['url']}) "
                  f"| {(x.get('note') or '').replace('|', '/')[:120]} |" for x in sent]
        lines.append("")
    return "\n".join(lines) + "\n"
