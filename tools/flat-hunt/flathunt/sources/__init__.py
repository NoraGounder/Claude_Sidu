"""Listing sources. Each module exposes search(client, cfg) -> list[dict] and detail(client, item) -> dict."""
from __future__ import annotations

import datetime as dt
import re

MONTHS = {
    "januar": 1, "jan": 1, "februar": 2, "feb": 2, "märz": 3, "maerz": 3, "april": 4, "apr": 4, "mai": 5,
    "juni": 6, "juli": 7, "august": 8, "aug": 8, "september": 9, "sep": 9, "oktober": 10, "okt": 10,
    "november": 11, "nov": 11, "dezember": 12, "dez": 12,
}


def num(text: str | None) -> float | None:
    """'1.195 €' -> 1195.0, '21,55 m²' -> 21.55, '1,5 Zi.' -> 1.5"""
    if not text:
        return None
    m = re.search(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?", text)
    if not m:
        return None
    return float(m.group(0).replace(".", "").replace(",", "."))


def date_de(text: str | None) -> dt.date | None:
    """'01.01.2027' or 'Januar 2027' or 'ab sofort' -> date."""
    if not text:
        return None
    t = text.lower()
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", t)
    if m:
        try:
            return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    m = re.search(r"([a-zäö]+)\.?\s+(\d{4})", t)
    if m and m.group(1) in MONTHS:
        return dt.date(int(m.group(2)), MONTHS[m.group(1)], 1)
    if "sofort" in t:
        return dt.date.today()
    return None


MOVE_IN = re.compile(
    r"(?:ab|zum|frei ab|verfügbar ab|bezugsfrei ab|bezugsfertig ab|einzug ab|available from|from):?\s+(?:dem\s+)?"
    r"(sofort|\d{1,2}\.\s+[a-zäö]+(?:\s+\d{4})?|\d{1,2}\.\d{1,2}\.(?:\d{4}|\d{2})?|(?:(anfang|mitte|ende)\s+)?([a-zäö]+)(?:\s+(\d{4}))?)"
)


def move_in_from_text(text: str | None, today: dt.date | None = None) -> dt.date | None:
    """First move-in date stated in free text: 'ab Mitte Januar', 'bezugsfrei ab 01.02.2027'."""
    if not text:
        return None
    today = today or dt.date.today()
    for m in MOVE_IN.finditer(text.lower()):
        tok = m.group(1)
        if tok == "sofort":
            return today
        dm = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})?", tok)
        dn = re.fullmatch(r"(\d{1,2})\.\s+([a-zäö]+)(?:\s+(\d{4}))?", tok)
        if dn and dn.group(2) in MONTHS:
            day, month = int(dn.group(1)), MONTHS[dn.group(2)]
            year = int(dn.group(3)) if dn.group(3) else None
        elif dm:
            day, month = int(dm.group(1)), int(dm.group(2))
            year = int(dm.group(3)) if dm.group(3) else None
            if year and year < 100:
                year += 2000
        elif m.group(3) in MONTHS:
            month, year = MONTHS[m.group(3)], int(m.group(4)) if m.group(4) else None
            day = {"mitte": 15, "ende": 28}.get(m.group(2) or "", 1)
        else:
            continue
        if not 1 <= month <= 12:
            continue
        if year is None:
            year = today.year if month >= today.month else today.year + 1
        try:
            return dt.date(year, month, day)
        except ValueError:
            continue
    return None


def clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()
