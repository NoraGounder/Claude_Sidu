"""WG-Gesucht: public search result pages and listing pages (read only, no messaging)."""
from __future__ import annotations

import re
import sys
import time

from bs4 import BeautifulSoup

from . import clean, date_de, num

BASE = "https://www.wg-gesucht.de"
CHECK = re.compile(r"<title>\s*Überprüfung", re.I)  # WG-Gesucht's bot-check page, served now and then


def _get(client, url: str, pause: float = 45):
    """Fetch a page; on WG-Gesucht's check page wait once and try again. Never tries to get past the check."""
    for attempt in range(2):
        r = client.get(url)
        if r is None or r.status_code != 200 or not CHECK.search(r.text[:5000]):
            return r
        if attempt == 0:
            print(f"wg-gesucht: check page for {url}, waiting {pause:.0f}s", file=sys.stderr)
            time.sleep(pause)
    print(f"wg-gesucht: check page again, skipped {url}", file=sys.stderr)
    return None


def _kind(label: str) -> tuple[str, float | None, int | None]:
    """'3er WG' -> ('wg', None, 3); '1-Zimmer-Wohnung' -> ('studio', 1, None); '2-Zimmer-Wohnung' -> ('flat', 2, None)."""
    label = label or ""
    m = re.search(r"(\d+)er WG", label)
    if m:
        return "wg", None, int(m.group(1))
    m = re.search(r"(\d+(?:,\d)?)-Zimmer", label)
    if m:
        rooms = float(m.group(1).replace(",", "."))
        return ("studio" if rooms < 2 else "flat"), rooms, None
    if "haus" in label.lower():
        return "house", None, None
    return "unknown", None, None


def parse_search(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("a.wgg-list-card.offer_list_item[data-id]"):
        if "campaign_click" in (card.get("class") or []) and not card.get("href", "").startswith("/"):
            continue  # partner ad
        lid = card["data-id"]
        det = card.select_one(".card-offer-details-text")
        # drop material-icon names such as 'bedroom_child', 'map', 'location_on', 'home'
        parts = [p for p in (det.get_text("|", strip=True).split("|") if det else [])
                 if not re.fullmatch(r"[a-z_]+", p)]
        # parts like ['3er WG', 'München', 'Schwabing-Freimann', 'Josef-Wirth-Weg 42']
        if parts and not re.search(r"WG|Zimmer|Wohnung|Haus", parts[0]):
            parts.insert(0, "")
        label = parts[0] if parts else ""
        kind, rooms, wg_size = _kind(label)
        if kind == "unknown":  # fall back to the URL: /wg-zimmer-in-, /1-zimmer-wohnungen-in-, /wohnungen-in-
            href = card.get("href", "")
            kind = ("wg" if href.startswith("/wg-zimmer") else "studio" if href.startswith("/1-zimmer")
                    else "flat" if href.startswith("/wohnungen") else "house" if href.startswith("/haeuser") else "unknown")
            rooms = 1 if kind == "studio" else rooms
        content = card.select_one(".card-content-offer")
        text = clean(content.get_text(" ", strip=True)) if content else ""
        dates = re.search(r"calendar_today\s+(\d{2}\.\d{2}\.\d{4})(?:\s*-\s*(\d{2}\.\d{2}\.\d{4}))?", text)
        online = re.search(r"Online:\s*update\s+(.+?)$", text)
        title_el = card.select_one(".card-offer-title-text")
        price_el = card.select_one(".price-row .card-main-text")
        size_el = card.select_one(".card-offer-property-size")
        out.append({
            "id": f"wgg:{lid}",
            "source": "wg-gesucht",
            "url": BASE + card["href"] if card["href"].endswith(f".{lid}.html") else f"{BASE}/{lid}.html",
            "title": clean(title_el.get_text(" ", strip=True)) if title_el else "",
            "kind": kind,
            "rooms": rooms,
            "wg_size": wg_size,
            "rent": num(price_el.get_text() if price_el else None),
            "rent_basis": "warm",
            "size_m2": num(size_el.get_text() if size_el else None),
            "city": parts[1] if len(parts) > 1 else "München",
            "district": parts[2] if len(parts) > 2 else "",
            "street": parts[3] if len(parts) > 3 else "",
            "postcode": None,
            "avail_from": str(date_de(dates.group(1))) if dates else None,
            "avail_to": str(date_de(dates.group(2))) if dates and dates.group(2) else None,
            "provider": "company" if "Unternehmen" in text else "private",
            "online": online.group(1) if online else None,
        })
    return out


def search(client, cfg) -> list[dict]:
    src = cfg["sources"]["wggesucht"]
    urls = src.get("city_urls") or [src["city_url"]]
    items = []
    for url in urls:
        pages = src.get("pages", 3) if "{page}" in url else 1
        for page in range(pages):
            r = _get(client, url.format(page=page))
            if r is None or r.status_code != 200:
                print(f"wg-gesucht: {r.status_code if r is not None else 'no response'} for {url.format(page=page)}", file=sys.stderr)
                break
            found = parse_search(r.text)
            if not found:
                if page == 0:
                    print(f"wg-gesucht: no listings parsed from {url.format(page=page)}", file=sys.stderr)
                break
            items.extend(found)
    seen, out = set(), []
    for it in items:
        if it["id"] not in seen:
            seen.add(it["id"])
            out.append(it)
    return out


def parse_detail(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    for x in soup(["script", "style", "svg"]):
        x.decompose()
    main = soup.select_one("#main_column") or soup
    text = main.get_text("\n", strip=True)
    flat = clean(text)
    d: dict = {}
    m = re.search(r"Gesamtmiete\s*:\s*([\d\.]+)\s*€", flat)
    if m:
        d["rent"] = num(m.group(1))
    m = re.search(r"Kaution:\s*([\d\.]+)\s*€", flat)
    if m:
        d["deposit"] = num(m.group(1))
    m = re.search(r"Adresse\s+(.+?)\s+(\d{5})\s+([^\n]+?)\s+Verfügbarkeit", flat)
    if m:
        d["street"] = m.group(1).strip()
        d["postcode"] = m.group(2)
    m = re.search(r"frei ab:\s*(\d{2}\.\d{2}\.\d{4})", flat)
    if m:
        d["avail_from"] = str(date_de(m.group(1)))
    m = re.search(r"frei bis:\s*(\d{2}\.\d{2}\.\d{4})", flat)
    if m:
        d["avail_to"] = str(date_de(m.group(1)))
    m = re.search(r"Gesucht wird\s*:?\s*(.{0,140})", flat)
    if m:
        d["wanted"] = m.group(1)
        ages = re.search(r"zwischen\s+(\d{2})\s+und\s+(\d{2})\s+Jahren", m.group(1))
        if ages:
            d["age_min"], d["age_max"] = int(ages.group(1)), int(ages.group(2))
        if re.search(r"\bFrau\b", m.group(1)) and not re.search(r"Mann|egal", m.group(1)):
            d["women_only"] = True
    # free text blocks: everything between the availability block and the documents block
    desc = re.search(r"Online:\s*\n.*?\n(.*?)(?:Benötigte Unterlagen|WG-Details|Angaben zum Objekt)", text, re.S)
    d["description"] = clean(desc.group(1))[:4000] if desc else ""
    det = re.search(r"WG-Details(.*?)(?:Statistiken|Kontakt|$)", text, re.S)
    d["details"] = clean(det.group(1))[:1500] if det else ""
    d["furnished"] = bool(re.search(r"\bmöbliert\b", flat, re.I)) and not re.search(r"unmöbliert|nicht möbliert", flat, re.I)
    return d


def detail(client, item: dict) -> dict:
    r = _get(client, item["url"], pause=20)
    if r is None or r.status_code != 200:
        return {}
    return parse_detail(r.text)
