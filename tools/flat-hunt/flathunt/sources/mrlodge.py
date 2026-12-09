"""Mr. Lodge: Munich agency for furnished flats on time-limited leases.

The plain list /wohnen-auf-zeit-muenchen/<page> shows about 15 flats per page with
price, free-from date, lease length, rooms and size; each card carries schema.org data
with street and postcode, so no listing page is needed. Prices include utilities,
electricity, heating and internet. Mr. Lodge issues the Wohnungsgeberbestätigung,
so tenants can register (Anmeldung).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys

from bs4 import BeautifulSoup

from . import clean, date_de, num

BASE = "https://www.mrlodge.de"
TERM = re.compile(r"(\d{2}\.\d{2}\.\d{4}|ab sofort)\s*für\s*(\d+)(?:\s*-\s*(\d+))?\s*Monate", re.I)


def _schema(soup) -> dict[str, dict]:
    out = {}
    for s in soup.select('script[type="application/ld+json"]'):
        try:
            d = json.loads(s.string or "")
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("@type") == "Apartment" and d.get("url"):
            out[d["url"].rstrip("/").rsplit("-", 1)[-1]] = d
    return out


def _add_months(day: dt.date, months: int) -> dt.date:
    y, m = divmod(day.month - 1 + months, 12)
    return dt.date(day.year + y, m + 1, min(day.day, 28))


def parse_search(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    schema = _schema(soup)
    out, seen = [], set()
    for a in soup.select('a.stretched-link[href^="/wohnen-auf-zeit/"]'):
        lid = a["href"].rstrip("/").rsplit("-", 1)[-1]
        card = a.find_parent(class_="card")
        if not lid.isdigit() or lid in seen or card is None:
            continue
        seen.add(lid)
        text = clean(card.get_text(" | ", strip=True))
        term = TERM.search(text)
        avail = date_de(term.group(1)) if term else None
        max_months = int(term.group(3) or term.group(2)) if term else None
        rm = re.search(r"\|\s*(\d+(?:[.,]5)?)\s*Zimmer", text)
        rooms = float(rm.group(1).replace(",", ".")) if rm else None
        size = num((re.search(r"([\d,]+)\s*m²", text) or [None, None])[1])
        price = num((re.search(r"\|\s*([\d.]+)\s*\|\s*€/Monat", text) or [None, None])[1])
        loc = card.select_one(".ic-map-pin")
        place = clean(loc.find_next("div").get_text()) if loc else ""
        sd = schema.get(lid, {})
        addr = sd.get("address") or {}
        pc = str(addr.get("postalCode") or "") or None
        locality = addr.get("addressLocality") or place.split("-")[0]
        munich = locality.startswith("München")
        out.append({
            "id": f"ml:{lid}",
            "source": "mrlodge",
            "url": BASE + a["href"],
            "title": clean(a.get_text()) or sd.get("description") or "",
            "kind": "studio" if (rooms or 1) < 2 else "flat",
            "rooms": rooms,
            "wg_size": None,
            "rent": price,
            "rent_basis": "warm",
            "size_m2": size or num(str((sd.get("floorSize") or {}).get("value") or "")),
            "city": "München" if munich else locality,
            "district": place.split("-", 1)[1] if munich and "-" in place else ("" if munich else locality),
            "street": addr.get("streetAddress") or "",
            "postcode": pc,
            "avail_from": str(avail) if avail else None,
            "avail_to": str(_add_months(avail, max_months)) if avail and max_months and max_months < 12 else None,
            "provider": "company",
            "furnished": True,
            "anmeldung": "yes",
            "anmeldung_src": "yes",
            "details_map": {k: v for k, v in {"Mietdauer": f"{term.group(2)}-{term.group(3) or term.group(2)} Monate" if term else "",
                            "Miete": "inkl. Nebenkosten, Strom, Heizung, Internet", "Etage": sd.get("floorLevel") or ""}.items() if v},
            "description": sd.get("description") or "",
        })
    return out


def search(client, cfg) -> list[dict]:
    src = cfg["sources"]["mrlodge"]
    items: list[dict] = []
    for page in range(1, src.get("pages", 13) + 1):
        url = src["url"] + (f"/{page}" if page > 1 else "")
        r = client.get(url)
        if r is None or r.status_code != 200:
            print(f"mr-lodge: {r.status_code if r is not None else 'no response'} for {url}", file=sys.stderr)
            break
        found = parse_search(r.text)
        if not found:
            if page == 1:
                print(f"mr-lodge: no listings parsed from {url}", file=sys.stderr)
            break
        known = {x["id"] for x in items}
        items += [x for x in found if x["id"] not in known]
        latest = str(cfg["search"]["latest_move_in"])
        if all((x["avail_from"] or "") > latest for x in found):
            break  # the list is sorted by free-from date: the rest is too late
    return items
