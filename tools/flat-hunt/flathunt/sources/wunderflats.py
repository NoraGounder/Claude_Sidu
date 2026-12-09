"""Wunderflats: furnished flats, usually one month or longer.

The plain city list /en/furnished-apartments/munich/<page> embeds 30 listings per page as
JSON (price, rooms, size, free-from date, coordinates). robots.txt blocks the API and
filtered URLs, so only these plain pages are read. Rents are all-inclusive.
"""
from __future__ import annotations

import json
import re
import sys

from bs4 import BeautifulSoup

BASE = "https://wunderflats.com"


def _data(html: str) -> dict | None:
    soup = BeautifulSoup(html, "lxml")
    for s in soup.find_all("script"):
        txt = s.string or ""
        if txt.startswith("{") and '"listingResults"' in txt:
            try:
                return json.loads(txt)
            except ValueError:
                return None
    return None


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:80] or "apartment"


def parse_search(html: str) -> list[dict]:
    d = _data(html)
    if not d:
        return []
    links = {m.group(2): m.group(1) for m in re.finditer(r'href="(/en/furnished-apartment/[^"?/]+/([0-9a-f]{24}))', html)}
    out = []
    for x in (d.get("pageData") or {}).get("listingResults", {}).get("items") or []:
        title = (x.get("title") or {})
        t_de, t_en = title.get("de") or "", title.get("en") or ""
        addr = x.get("address") or {}
        coords = (addr.get("location") or {}).get("coordinates") or [None, None]
        rooms = x.get("rooms")
        city = addr.get("city") or ""
        munich = city.startswith(("München", "Munich"))
        price = x.get("price")
        out.append({
            "id": f"wf:{x['_id']}",
            "source": "wunderflats",
            "url": BASE + links.get(x["_id"], f"/en/furnished-apartment/{_slug(t_en or t_de)}/{x['_id']}"),
            "title": t_de or t_en,
            "title_en": t_en,
            "kind": "studio" if (rooms or 1) < 2 else "flat",
            "rooms": rooms,
            "wg_size": None,
            "rent": price / 100 if price else None,
            "rent_basis": "warm",
            "size_m2": x.get("area"),
            "city": "München" if munich else city,
            "district": "" if munich else city,
            "street": addr.get("street") or "",
            "postcode": None,
            "lat": coords[1],
            "lon": coords[0],
            "geo_precision": "street" if coords[1] else None,
            "avail_from": (x.get("availableFrom") or "")[:10] or None,
            "avail_to": None,
            "provider": "company",
            "furnished": True,
            "students_only": bool((x.get("restrictions") or {}).get("onlyStudentsAllowed")),
            "details_map": {k: v for k, v in {"Stay": x.get("stayType") or "", "Accommodates": str(x.get("accommodates") or ""),
                            "Floor": str(x.get("floor") if x.get("floor") is not None else "")}.items() if v},
            "description": t_en if t_de and t_en and t_en != t_de else "",
        })
    return out


def search(client, cfg) -> list[dict]:
    src = cfg["sources"]["wunderflats"]
    items: list[dict] = []
    for page in range(1, src.get("pages", 13) + 1):
        url = src["url"] + (f"/{page}" if page > 1 else "")
        r = client.get(url)
        if r is None or r.status_code != 200:
            print(f"wunderflats: {r.status_code if r is not None else 'no response'} for {url}", file=sys.stderr)
            break
        found = parse_search(r.text)
        if not found:
            if page == 1:
                print(f"wunderflats: no listings parsed from {url}", file=sys.stderr)
            break
        known = {x["id"] for x in items}
        items += [x for x in found if x["id"] not in known]
    return items
