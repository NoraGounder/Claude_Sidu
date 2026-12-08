"""Markdown digest of ranked listings."""
from __future__ import annotations

import datetime as dt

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
