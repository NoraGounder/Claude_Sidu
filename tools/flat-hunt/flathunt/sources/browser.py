"""Listings the laptop session found in Sid's own browser (ImmoScout24 first of all).

The session appends one JSON object per listing to found.jsonl in the private repo, and
`flathunt found <file>` loads the ones seen in the last few days into the database, where
the normal run geocodes, routes, scores and drafts them. Nothing here fetches a page:
ImmoScout24 is only ever read in Sid's own logged-in browser, at his pace.

    {"id": "is24:158390211", "url": "https://www.immobilienscout24.de/expose/158390211",
     "title": "...", "rooms": 1.5, "size_m2": 38, "rent_cold": 890, "extra_costs": 210,
     "rent_warm": 1100, "street": "Musterstr. 3", "postcode": "82110", "city": "Germering",
     "district": "", "avail_from": "2027-01-01", "furnished": false, "provider": "private",
     "description": "...", "found_at": "2026-12-10T19:05:00+01:00"}
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

ID = re.compile(r"^[a-z0-9]{2,12}:[A-Za-z0-9_-]{1,40}$")
SOURCES = {"is24": "immoscout"}


def _num(v) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    if isinstance(v, str):
        m = re.search(r"\d+(?:[.,]\d+)?", v.replace(".", "").replace(" ", "") if re.search(r"\d\.\d{3}", v) else v)
        return float(m.group(0).replace(",", ".")) if m else None
    return None


def _date(v) -> str | None:
    if not isinstance(v, str):
        return None
    try:
        return dt.date.fromisoformat(v[:10]).isoformat()
    except ValueError:
        return None


def _when(v) -> dt.datetime | None:
    if not isinstance(v, str):
        return None
    try:
        t = dt.datetime.fromisoformat(v)
    except ValueError:
        return None
    return (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)).astimezone(dt.timezone.utc)


def _text(v, limit: int) -> str:
    return v.strip()[:limit] if isinstance(v, str) else ""


def normalize(e) -> dict | None:
    """One found.jsonl entry as a listing, or None if it lacks an id, link or date."""
    if not isinstance(e, dict):
        return None
    lid, url, seen = e.get("id"), e.get("url"), _when(e.get("found_at"))
    if not isinstance(lid, str) or not ID.match(lid) or not isinstance(url, str) or not url.startswith("https://") or not seen:
        return None
    rooms, size = _num(e.get("rooms")), _num(e.get("size_m2"))
    warm, cold, extra = _num(e.get("rent_warm")), _num(e.get("rent_cold")), _num(e.get("extra_costs"))
    kind = e.get("kind") if e.get("kind") in ("wg", "studio", "flat") else (
        "unknown" if rooms is None else "studio" if rooms < 2 else "flat")
    it = {
        "id": lid,
        "source": SOURCES.get(lid.split(":")[0], lid.split(":")[0]),
        "url": url,
        "title": _text(e.get("title"), 200),
        "kind": kind,
        "rooms": rooms,
        "rent": warm or cold,
        "rent_basis": "warm" if warm else "cold",
        "extra_costs": extra if (cold and not warm) else None,
        "size_m2": size,
        "street": _text(e.get("street"), 120),
        "postcode": _text(e.get("postcode"), 10) or None,
        "city": _text(e.get("city"), 80),
        "district": _text(e.get("district"), 80),
        "avail_from": _date(e.get("avail_from")),
        "avail_to": _date(e.get("avail_to")),
        "description": _text(e.get("description"), 4000),
        "provider": e.get("provider") if e.get("provider") in ("private", "agent", "company") else None,
        "seen_at": seen.isoformat(timespec="seconds"),
        "detail_done": True,  # the session copied the listing page; there is nothing to fetch
    }
    if e.get("furnished") is True:
        it["furnished"] = True
    return {k: v for k, v in it.items() if v not in (None, "")}


def load(path: Path, max_age_days: int = 4) -> list[dict]:
    """Entries seen in the last max_age_days, the newest sighting of each listing."""
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=max_age_days)
    best: dict[str, dict] = {}
    for line in path.read_text().splitlines():
        try:
            it = normalize(json.loads(line))
        except ValueError:
            continue
        if it and dt.datetime.fromisoformat(it["seen_at"]) >= cutoff:
            if it["id"] not in best or it["seen_at"] > best[it["id"]]["seen_at"]:
                best[it["id"]] = it
    return list(best.values())
