"""Kleinanzeigen: public search result pages and ad pages (read only, no messaging)."""
from __future__ import annotations

import html as html_lib
import re
import sys

from bs4 import BeautifulSoup

from . import clean, date_de, move_in_from_text, num

BASE = "https://www.kleinanzeigen.de"


def _kind(cat: str, title: str, rooms: float | None) -> str:
    t = (title or "").lower()
    if re.search(r"\bwg\b|wg-zimmer|mitbewohner|room in|zimmer in (einer|meiner|unserer|der) ", t) or (cat == "199" and "zimmer" in t and "wohnung" not in t):
        return "wg"
    if rooms is None:
        return "wg" if re.search(r"\bwg\b|wg-zimmer|mitbewohner", t) else "unknown"
    return "studio" if rooms < 2 else "flat"


def parse_search(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article[data-adid]"):
        href = art.get("data-href") or ""
        m = re.search(r"/(\d+)-(\d+)-(\d+)$", href)
        cat = m.group(2) if m else ""
        for x in art.find_all(["svg", "script", "style", "img"]):
            x.decompose()
        strings = list(art.stripped_strings)
        loc = next((s for s in strings if re.match(r"^\d{5}\s", s)), "")
        title_el = art.find(["h2", "h3"])
        title = clean(title_el.get_text(" ", strip=True)) if title_el else ""
        if not title:
            # newer markup has no heading: the title is the string after the location
            idx = strings.index(loc) if loc in strings else -1
            title = strings[idx + 1] if 0 <= idx < len(strings) - 1 else ""
        facts = next((s for s in strings if re.match(r"^[\d\.,]+\s*m²", s) or re.match(r"^[\d,]+\s*Zi\.", s)), "")
        price = next((s for s in strings if s.endswith("€")), "")
        size = re.search(r"([\d\.,]+)\s*m²", facts)
        rooms = re.search(r"([\d,]+)\s*Zi\.", facts)
        rooms_v = num(rooms.group(1)) if rooms else None
        desc_idx = strings.index(title) + 1 if title in strings else -1
        snippet = strings[desc_idx] if 0 < desc_idx < len(strings) else ""
        provider = "private" if any("Von Privat" in s for s in strings) else "company"
        out.append({
            "id": f"ka:{art['data-adid']}",
            "source": "kleinanzeigen",
            "url": BASE + href,
            "title": title,
            "kind": _kind(cat, title, rooms_v),
            "rooms": rooms_v,
            "wg_size": None,
            "rent": num(price),
            "rent_basis": "unknown",
            "size_m2": num(size.group(1)) if size else None,
            "city": "",
            "district": loc[6:].strip() if loc else "",
            "street": "",
            "postcode": loc[:5] if loc else None,
            "avail_from": None,
            "avail_to": None,
            "provider": provider,
            "online": None,
            "snippet": snippet[:300],
            "is_wanted_ad": bool(re.search(r"\bgesuch\b", " ".join(strings[:3]).lower())),
        })
    return out


def search(client, cfg) -> list[dict]:
    src = cfg["sources"]["kleinanzeigen"]
    items, seen = [], set()
    for tmpl in src["searches"]:
        for page in range(1, src.get("pages", 2) + 1):
            url = tmpl.format(page="" if page == 1 else f"seite:{page}/")
            r = client.get(url)
            if r is None or r.status_code != 200:
                print(f"kleinanzeigen: {r.status_code if r is not None else 'no response'} for {url}", file=sys.stderr)
                break
            found = parse_search(r.text)
            if not found:
                print(f"kleinanzeigen: no listings parsed from {url} ({len(r.text)} bytes)", file=sys.stderr)
                break
            for it in found:
                if it["id"] not in seen:
                    seen.add(it["id"])
                    items.append(it)
    return items


LOCALIZED = re.compile(r'"localizedValue":\[0,"([^"]*)"\],"localizedName":\[0,"([^"]*)"\]')
ATTR_BLOCK = re.compile(r'"((?:[a-z_]+_[bdis]:[^|"]*\|)+[a-z_]+_[bdis]:[^|"]*)"')
ATTR_NAMES = {"warmmiete_i": "Warmmiete", "nebenkosten_i": "Nebenkosten", "heizkosten_i": "Heizkosten",
              "qm_d": "Wohnfläche", "zimmer_d": "Zimmer", "kaution_i": "Kaution"}


def tracking_attrs(html: str) -> dict:
    """The ad's attributes from the page's tracking data ('warmmiete_i:817|zimmer_d:1.5|...').

    Present in every page layout, so it backs up the visible details list, which some layouts lack."""
    m = ATTR_BLOCK.search(html)
    if not m:
        return {}
    out = {}
    for part in m.group(1).split("|"):
        k, _, v = part.partition(":")
        out[k] = v
    return out


def localized_attrs(page: str) -> dict:
    """Details as embedded in the newer page layout, which has no visible details list."""
    if "localizedName" not in page:
        return {}
    out: dict = {}
    for val, name in LOCALIZED.findall(html_lib.unescape(page)):
        out.setdefault(name, val)  # the ad itself comes first, recommendations later
    return out


def _details_from_attrs(a: dict) -> dict:
    d = {}
    for k, name in ATTR_NAMES.items():
        if a.get(k):
            d[name] = a[k].replace(".", ",") + (" m²" if k == "qm_d" else "" if k == "zimmer_d" else " €")
    if a.get("verfuegbary_i"):
        d["Verfügbar ab"] = f"01.{int(a.get('verfuegbarm_i') or 1):02d}.{a['verfuegbary_i']}"
    return d


def parse_detail(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    d: dict = {}
    details = {}
    for li in soup.select(".addetailslist--detail"):
        val = li.select_one(".addetailslist--detail--value")
        key = clean(li.get_text(" ", strip=True).replace(val.get_text(" ", strip=True), "")) if val else ""
        if val:
            details[key] = clean(val.get_text(" ", strip=True))
    for k, v in localized_attrs(html).items():
        details.setdefault(k, v)
    attrs = tracking_attrs(html)
    for k, v in _details_from_attrs(attrs).items():
        details.setdefault(k, v)
    if "Verfügbar ab" not in details:
        y = re.search(r'"Verfuegbar_ab_Jahr":"(\d{4})"', html)
        m = re.search(r'"Verfuegbar_ab_Monat":"(\d{1,2})"', html)
        if y:
            details["Verfügbar ab"] = f"01.{int(m.group(1)) if m else 1:02d}.{y.group(1)}"
    if attrs.get("swap_s") == "t":
        d["swap"] = True
    if re.search(r'"Angebotstyp":"Gesuch"', html):
        d["is_wanted_ad"] = True
    if not soup.select_one("#viewad-locality"):
        m = re.search(r'"plz":"(\d{5})"', html)
        if m:
            d["postcode"] = m.group(1)
    d["details_map"] = details
    warm = details.get("Warmmiete")
    nk = details.get("Nebenkosten")
    if warm and num(warm):
        d["rent"] = num(warm)
        d["rent_basis"] = "warm"
    elif nk and num(nk):
        d["extra_costs"] = num(nk)
        d["rent_basis"] = "cold+nk"
    else:
        d["rent_basis"] = "cold?"
    if details.get("Wohnfläche"):
        d["size_m2"] = num(details["Wohnfläche"])
    if details.get("Zimmer"):
        d["rooms"] = num(details["Zimmer"])
    if details.get("Verfügbar ab"):
        av = date_de(details["Verfügbar ab"])
        d["avail_from"] = str(av) if av else None
    for key in ("Mietdauer", "Verfügbar bis", "Befristung"):
        if details.get(key):
            d["term"] = details[key]
            until = date_de(details[key])
            if until:
                d["avail_to"] = str(until)
    street = soup.select_one("#street-address")
    if street:
        st = clean(street.get_text(" ", strip=True)).rstrip(",")
        if re.search(r"[A-Za-zÄÖÜäöüß]{3}", st):  # not a phone number typed into the street field
            d["street"] = st
    loc = soup.select_one("#viewad-locality")
    if loc:
        lt = clean(loc.get_text(" ", strip=True))
        m = re.match(r"(\d{5})\s+(.*)", lt)
        if m:
            d["postcode"], d["city"] = m.group(1), m.group(2)
    desc = soup.select_one("#viewad-description-text")
    d["description"] = clean(desc.get_text(" ", strip=True))[:4000] if desc else ""
    if not d.get("avail_from"):
        av = move_in_from_text(d["description"])
        if av:
            d["avail_from"], d["avail_source"] = str(av), "description"
    flat = (d["description"] + " " + " ".join(f"{k} {v}" for k, v in details.items())).lower()
    d["furnished"] = bool(re.search(r"\bmöbliert|furnished", flat)) and "unmöbliert" not in flat
    if details.get("Tauschangebot", "").lower().startswith("tausch"):
        d["swap"] = True
    contact = soup.select_one("#viewad-contact")
    if contact:
        ct = clean(contact.get_text(" ", strip=True))
        m = re.search(r"Aktiv seit (\d{2}\.\d{2}\.\d{4})", ct)
        if m:
            d["poster_since"] = str(date_de(m.group(1)))
    return d


def detail(client, item: dict) -> dict:
    r = client.get(item["url"])
    if r is None or r.status_code != 200:
        return {}
    return parse_detail(r.text)
