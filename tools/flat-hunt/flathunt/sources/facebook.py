"""Facebook groups: parse posts fetched through the Firecrawl Alexandria provider
`scrapecreators / facebook/group-posts` (public groups only).

The fetch happens outside Python (Claude calls the provider and saves the JSON), so this
module only turns free-text posts into listings. Posts often hold the poster's name and phone
number: they stay in the gitignored data/ folder and are never committed.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from . import clean, date_de

MONTHS_EN = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}
MONTHS_EN.update({m[:3]: i for m, i in list(MONTHS_EN.items())})
MON = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\.?"
MUNICH_AREA_PC = re.compile(r"\b(80\d{3}|81\d{3}|82(?:008|024|031|041|049|054|061|110|131|140|152|166|178|194|205))\b")
OTHER_CITIES = re.compile(r"\b(nürnberg|nuremberg|augsburg|ingolstadt|regensburg|berlin|hamburg|frankfurt|stuttgart|köln|cologne|würzburg|erlangen|landshut|rosenheim|freising)\b")
WANTED = re.compile(r"(^|\W)(ich suche|wir suchen|suche (eine|ein|nach)? ?(wohnung|zimmer|wg|bleibe)|\[suche\]|looking for (a|an) (room|flat|apartment|place|studio)|i am looking for|i'm looking for (a|an) (room|flat|apartment)|searching for (a|an) (room|flat|apartment))")
OFFER = re.compile(r"(available|verfügbar|frei ab|zu vermieten|\[biete\]|biete|nachmieter|untermieter gesucht|mitbewohner(in)? gesucht|looking for (a )?(new )?(flatmate|roommate|tenant|nachmieter)|for rent|rent:|miete:)")
SALE = re.compile(r"(zu verkaufen|kaufpreis|for sale|eigentumswohnung|gewerberaum|praxisraum|büroraum|office space|stellplatz zu vermieten|garage zu vermieten)")
WANTED_TITLE = re.compile(r"\b(wanted|gesucht|suche|searching|looking for)\b")
OFFER_TITLE = re.compile(r"(mitbewohner(in)?|nachmieter(in)?|untermieter(in)?|flatmate|roommate|tenant)\W*(wanted|gesucht)")
SHORT = re.compile(r"(?:für|for)\s+(\d{1,2})\s+(?:wochen|weeks)|(\d{1,2})\s*(?:wochen|weeks)\b")
STREET = re.compile(r"([A-ZÄÖÜ][\wäöüß\-]+(?:straße|strasse|str\.|weg|platz|allee|ring|gasse))\s*(\d+\s?[a-z]?)?")


def _date_any(text: str) -> dt.date | None:
    d = date_de(text)
    if d:
        return d
    m = re.search(MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})", text)
    if m:
        return dt.date(int(m.group(3)), MONTHS_EN[m.group(1)], int(m.group(2)))
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+" + MON + r",?\s+(\d{4})", text)
    if m:
        return dt.date(int(m.group(3)), MONTHS_EN[m.group(2)], int(m.group(1)))
    m = re.search(r"\b(january|february|march|april|december)\b", text)
    if m:
        month = MONTHS_EN[m.group(1)]
        year = 2026 if month == 12 else 2027
        return dt.date(year, month, 1)
    return None


def _rent(text: str) -> tuple[float | None, str]:
    amounts = []
    for m in re.finditer(r"(?:€|eur|euro)\s*(\d{1,2}[\.,]?\d{3}|\d{3,4})|(\d{1,2}[\.,]?\d{3}|\d{3,4})\s*(?:€|eur\b|euro)", text):
        raw = m.group(1) or m.group(2)
        val = float(raw.replace(".", "").replace(",", ""))
        ctx = text[max(0, m.start() - 30): m.end() + 30]
        if re.search(r"kaution|deposit|provision|ablöse|kaufpreis", ctx):
            continue
        if 200 <= val <= 4000:
            amounts.append((val, ctx))
    if not amounts:
        return None, "unknown"
    for val, ctx in amounts:
        if re.search(r"warm|all.?inclusive|inkl|inclusive|gesamtmiete", ctx):
            return val, "warm"
    for val, ctx in amounts:
        if re.search(r"miete|rent|price|preis|monat|month", ctx):
            return val, "cold?"
    return amounts[0][0], "unknown"


def _kind(text: str) -> tuple[str, float | None]:
    if re.search(r"\bwg\b|wg-zimmer|flatshare|flat share|shared (flat|apartment)|room in|zimmer in (einer|meiner|unserer)|mitbewohner|flatmate|roommate|private room", text):
        return "wg", None
    m = re.search(r"(\d(?:[\.,]5)?)\s*-?\s*(?:zimmer|zi\.|room|rooms|zkb)\b", text)
    if m:
        rooms = float(m.group(1).replace(",", "."))
        return ("studio" if rooms < 2 else "flat"), rooms
    if re.search(r"studio|apartment|appartement|einzimmer", text):
        return "studio", 1.0
    return "unknown", None


def parse_posts(posts: list[dict], group_url: str = "") -> list[dict]:
    out = []
    for p in posts:
        raw = p.get("text") or ""
        if len(raw) < 40:
            continue
        t = raw.lower()
        head = t[:250]
        lines = [clean(x) for x in raw.split("\n") if len(clean(x)) >= 12]
        first = (lines[0] if lines else clean(raw)).lower()
        wanted = (bool(WANTED.search(head)) and not OFFER.search(t)) or (
            bool(WANTED_TITLE.search(first)) and not OFFER_TITLE.search(first))
        rent, basis = _rent(t)
        size = re.search(r"(\d{1,3}(?:[\.,]\d{1,2})?)\s*(?:m²|m2|qm|sqm|square)", t)
        pcs = re.findall(r"\b(\d{5})\b", raw)
        pc_munich = MUNICH_AREA_PC.search(raw)
        elsewhere = (pcs and not pc_munich) or (not pc_munich and OTHER_CITIES.search(t) and "münchen" not in t and "munich" not in t)
        kind, rooms = _kind(t)
        avail_from = avail_to = None
        rng = re.search(r"(\d{1,2}\.\d{1,2}\.\d{4})\s*[-–bis]+\s*(\d{1,2}\.\d{1,2}\.\d{4})", raw)
        if rng:
            avail_from, avail_to = date_de(rng.group(1)), date_de(rng.group(2))
        else:
            for m in re.finditer(r"(ab|from|available|verfügbar|frei|move.?in|einzug|starting)[^\n]{0,40}", t):
                avail_from = _date_any(m.group(0))
                if avail_from:
                    break
            m = re.search(r"(until|bis|till|to)\s+([^\n]{0,25})", t)
            if avail_from and m:
                avail_to = _date_any(m.group(2))
            if not avail_from and re.search(r"ab sofort|immediately|right away", t):
                avail_from = dt.date.today()
        weeks = SHORT.search(t)
        street = STREET.search(raw)
        created = p.get("creation_time")
        first_line = (lines[0] if lines else clean(raw))[:90]
        item = {
            "id": f"fb:{p.get('id')}",
            "source": "facebook",
            "url": p.get("url") or p.get("permalink") or group_url,
            "group": group_url,
            "title": first_line,
            "kind": kind,
            "rooms": rooms,
            "wg_size": None,
            "rent": rent,
            "rent_basis": basis if basis == "warm" else "unknown",
            "size_m2": float(size.group(1).replace(",", ".")) if size else None,
            "city": "München",
            "district": "",
            "street": (street.group(1) + (" " + street.group(2) if street.group(2) else "")) if street else "",
            "postcode": pc_munich.group(1) if pc_munich else None,
            "avail_from": str(avail_from) if avail_from else None,
            "avail_to": str(avail_to) if avail_to else None,
            "provider": "private",
            "posted_at": created,
            "description": clean(raw)[:4000],
            "furnished": bool(re.search(r"möbliert|furnished", t)) and not re.search(r"unmöbliert|unfurnished", t),
            "is_wanted_ad": wanted,
            "swap": bool(re.search(r"tausch|swap", t)),
            "for_sale": bool(SALE.search(t)),
            "elsewhere": bool(elsewhere),
            "short_weeks": int(weeks.group(1) or weeks.group(2)) if weeks else None,
        }
        out.append(item)
    return out


def load(path: Path) -> list[dict]:
    """Read a JSON file saved from one or more alexandria_library_read calls.

    Accepts the raw tool response ({"data": {"alexandria": [...]}}), a list of such responses,
    or a plain {"group_url": [posts...]} mapping.
    """
    data = json.loads(Path(path).read_text())
    items: list[dict] = []
    blobs = data if isinstance(data, list) else [data]
    for blob in blobs:
        if isinstance(blob, dict) and "data" in blob and "alexandria" in blob.get("data", {}):
            for res in blob["data"]["alexandria"]:
                posts = (res.get("data") or {}).get("posts") or []
                items += parse_posts(posts, (res.get("options") or {}).get("url", ""))
        elif isinstance(blob, dict):
            for group, posts in blob.items():
                if isinstance(posts, list):
                    items += parse_posts(posts, group)
    seen, uniq = set(), []
    for it in items:
        if it["id"] not in seen:
            seen.add(it["id"])
            uniq.append(it)
    return uniq
