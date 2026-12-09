"""HousingAnywhere: furnished rooms, studios and flats, booked online.

Its Germering pages (plain and per category) list the nearest 23 listings each, which
are all within about 15 km of the office. The page embeds them as JSON with price
(bills included), size, free-from date, coordinates and whether Anmeldung is
possible. robots.txt blocks the API and search URLs with a query string, so only
these plain pages are read.
"""
from __future__ import annotations

import json
import re
import sys

BASE = "https://housinganywhere.com"
HYDRATE = re.compile(r"window\.__staticRouterHydrationData = JSON\.parse\((\".*?\")\);</script>", re.S)
KIND = {"STUDIO": "studio", "PRIVATE_ROOM": "wg", "SHARED_ROOM": "wg", "APARTMENT": "flat"}


def _listings(html: str) -> list[dict]:
    m = HYDRATE.search(html)
    if not m:
        return []
    try:
        d = json.loads(json.loads(m.group(1)))
    except ValueError:
        return []
    for v in (d.get("loaderData") or {}).values():
        if isinstance(v, dict) and isinstance(v.get("listings"), list):
            return v["listings"]
    return []


def _m2(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


def parse_search(html: str) -> list[dict]:
    out = []
    for x in _listings(html):
        ptype = x.get("propertyType") or ""
        beds = int(x.get("facility_bedroom_count") or 0) if str(x.get("facility_bedroom_count") or "").isdigit() else 0
        kind = KIND.get(ptype, "unknown")
        if kind == "flat" and beds <= 1:
            kind = "studio" if beds == 0 else "flat"
        rooms = None if kind == "wg" else (1 if kind == "studio" else beds + 1)
        size = x.get("facility_total_size")
        geo = x.get("_geoloc") or {}
        start = (x.get("bookableDateFromStart") or "")[:10]
        reg = x.get("facility_registration_possible") or ""
        label = {"STUDIO": "Studio", "PRIVATE_ROOM": "Privatzimmer", "SHARED_ROOM": "Geteiltes Zimmer",
                 "APARTMENT": "Wohnung"}.get(ptype, ptype.title())
        city = "München" if (x.get("city") or "") in ("Munich", "München") else (x.get("city") or "")
        out.append({
            "id": f"ha:{x.get('unitTypeInternalID') or x.get('id')}",
            "source": "housinganywhere",
            "url": BASE + (x.get("unitTypePath") or x.get("listingPath") or ""),
            "title": f"{label}, {x.get('street') or city}",
            "kind": kind,
            "rooms": rooms,
            "wg_size": None,
            "rent": x.get("minPrice"),
            "rent_basis": "warm" if x.get("utilities") == "I" else "cold",
            "size_m2": _m2(x.get("facility_bedroom_size")) if kind == "wg" else _m2(size),  # a room's size, not the flat's
            "city": city,
            "district": "" if city == "München" else city,
            "street": x.get("street") or "",
            "postcode": None,
            "lat": geo.get("lat"),
            "lon": geo.get("lng"),
            "geo_precision": "street" if geo.get("lat") else None,
            "avail_from": start if start and not start.startswith("0001") else None,
            "avail_to": None,
            "provider": "company" if x.get("landlordType") == "rental-company" else "private",
            "furnished": x.get("facility_bedroom_furnished") == "yes" or None,
            "anmeldung": reg if reg in ("yes", "no") else "unknown",
            "anmeldung_src": reg if reg in ("yes", "no") else None,
            "students_only": x.get("facility_student_housing") == "yes",
            "details_map": {k: v for k, v in {"Typ": label, "Mindestmietdauer": f"{x.get('minimalRentalPeriod')} Monate" if x.get("minimalRentalPeriod") else "",
                            "Nebenkosten": "inklusive" if x.get("utilities") == "I" else "extra",
                            "Anmeldung": {"yes": "möglich", "no": "nicht möglich"}.get(reg, "")}.items() if v},
            "description": "Shared room / Mehrbettzimmer" if ptype == "SHARED_ROOM" else "",
        })
    return out


def search(client, cfg) -> list[dict]:
    items, seen = [], set()
    for url in cfg["sources"]["housinganywhere"]["urls"]:
        r = client.get(url)
        if r is None or r.status_code != 200:
            print(f"housinganywhere: {r.status_code if r is not None else 'no response'} for {url}", file=sys.stderr)
            continue
        found = parse_search(r.text)
        if not found:
            print(f"housinganywhere: no listings parsed from {url}", file=sys.stderr)
        for it in found:
            if it["id"] not in seen:
                seen.add(it["id"])
                items.append(it)
    # one building often lists several identical units: keep the cheapest of each
    best: dict[tuple, dict] = {}
    for it in items:
        key = (it["street"], it["kind"], it["size_m2"], round(it["lat"] or 0, 4))
        if key not in best or (it["rent"] or 1e9) < (best[key]["rent"] or 1e9):
            best[key] = it
    return list(best.values())
