"""Ohne-Makler.net: private landlords, no agent fee.

The Germering search page lists every rental within about 10 km (Pasing, Aubing,
Hadern, Gauting, Gröbenzell ...) on one page. robots.txt allows the search and
listing pages. Cards show the cold rent; the listing page adds running costs.
"""
from __future__ import annotations

import re
import sys

from bs4 import BeautifulSoup

from . import clean, date_de, move_in_from_text, num

BASE = "https://www.ohne-makler.net"
LOC = re.compile(r"^(\d{5})\s+([^()]+?)\s*(?:\(([^)]+)\))?$")


def _kind(title: str, rooms: float | None) -> str:
    if re.search(r"wg-zimmer|\bwg\b|zimmer in (einer|der) wg", title, re.I):
        return "wg"
    if rooms is None:
        return "unknown"
    return "studio" if rooms < 2 else "flat"


def parse_search(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select('a[data-om-id][data-om-type="RENT"]'):
        parts = [clean(p) for p in a.get_text("|", strip=True).split("|") if clean(p)]
        img = a.select_one("img[alt]")
        title = clean(img["alt"]) if img else (parts[1] if len(parts) > 1 else "")
        price = next((num(p) for p in parts if p.endswith("€")), None)
        loc_i = next((i for i, p in enumerate(parts) if LOC.match(p)), None)
        pc = city = district = ""
        rooms = size = None
        if loc_i is not None:
            pc, city, district = LOC.match(parts[loc_i]).groups()
            district = district or ""
            after = parts[loc_i + 1:]
            rooms = next((num(p) for p in after if re.fullmatch(r"\d+(,5)?", p)), None)
            size = next((num(p) for p in after if p.endswith("m²")), None)
        munich = city.startswith("München")
        out.append({
            "id": f"om:{a['data-om-id']}",
            "source": "ohne-makler",
            "url": BASE + a["href"],
            "title": title,
            "kind": _kind(title, rooms),
            "rooms": rooms,
            "wg_size": None,
            "rent": price,
            "rent_basis": "cold",
            "size_m2": size,
            "city": "München" if munich else city,
            "district": district or ("" if munich else city),
            "street": "",
            "postcode": pc or None,
            "avail_from": None,
            "avail_to": None,
            "provider": "private",
        })
    return out


def search(client, cfg) -> list[dict]:
    items, seen = [], set()
    for url in cfg["sources"]["ohnemakler"]["urls"]:
        r = client.get(url)
        if r is None or r.status_code != 200:
            print(f"ohne-makler: {r.status_code if r is not None else 'no response'} for {url}", file=sys.stderr)
            continue
        found = parse_search(r.text)
        if not found:
            print(f"ohne-makler: no listings parsed from {url}", file=sys.stderr)
        for it in found:
            if it["id"] not in seen:
                seen.add(it["id"])
                items.append(it)
    return items


def parse_detail(html: str, size_m2: float | None = None) -> dict:
    soup = BeautifulSoup(html, "lxml")
    rows = {}
    for tr in soup.select("tr"):
        cells = tr.find_all(["td", "th"])
        if len(cells) >= 2:
            label, value = clean(cells[0].get_text(" ", strip=True)), clean(cells[1].get_text(" ", strip=True))
            if label and value and not re.fullmatch(r"[\d.,]+\s*k?m", label):
                rows[label] = value
    desc = " ".join(clean(d.get_text(" ", strip=True)) for d in soup.select("div.prose"))[:4000]
    out: dict = {"details_map": rows, "description": desc}
    warm = num(rows.get("Warmmiete"))
    nk = num(rows.get("Nebenkosten ohne Heizkosten") or rows.get("Nebenkosten"))
    heat = num(rows.get("Heizkosten"))
    if warm:
        out["rent"], out["rent_basis"] = warm, "warm"
    elif nk is not None:
        out["extra_costs"] = nk + (heat or 0)
        if heat is None and "Nebenkosten ohne Heizkosten" in rows:
            out["extra_costs"] = round(out["extra_costs"] + 1.2 * (size_m2 or 40))  # heating not listed: about 1.20 EUR/m2
    avail = date_de(rows.get("Übernahme ab") or rows.get("Bezugsfrei ab") or rows.get("Verfügbar ab"))
    if not avail:
        avail = move_in_from_text(desc)
    if avail:
        out["avail_from"] = str(avail)
    if re.search(r"möbliert|furnished", desc, re.I) and not re.search(r"unmöbliert|nicht möbliert", desc, re.I):
        out["furnished"] = True
    return out


def detail(client, item: dict) -> dict:
    r = client.get(item["url"])
    if r is None or r.status_code != 200:
        return {}
    return parse_detail(r.text, item.get("size_m2"))
