"""Fill reply templates for a listing. Drafts are for you to review and send yourself."""
from __future__ import annotations

import datetime as dt
import re
from collections import defaultdict

from .config import ROOT

MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
EN_WORDS = re.compile(r"\b(the|and|with|room|flat|apartment|available|looking|you|we|is|for)\b")
DE_WORDS = re.compile(r"\b(der|die|das|und|mit|zimmer|wohnung|ab|wir|ist|für|sich)\b")


def _date_de(d: dt.date) -> str:
    return f"{d.day}. {MONTHS_DE[d.month - 1]} {d.year}"


def _date_en(d: dt.date) -> str:
    return d.strftime("%-d %B %Y")


def is_english(it: dict) -> bool:
    t = " ".join(str(it.get(k) or "") for k in ("title", "description", "snippet")).lower()
    return len(EN_WORDS.findall(t)) > 1.5 * max(1, len(DE_WORDS.findall(t)))


def move_in(it: dict, cfg: dict) -> dt.date:
    earliest = cfg["search"]["earliest_move_in"]
    target = dt.date(earliest.year + (earliest.month == 12), 1, 1) if earliest.month == 12 else earliest
    if it.get("avail_from"):
        return max(dt.date.fromisoformat(it["avail_from"]), target)
    return target


def _age(me) -> dict:
    age = me.get("age") if hasattr(me, "get") else None
    return {"age_de": f", {age} Jahre alt," if age else "", "age_en": f", {age}," if age else ""}


def _anmeldung(it: dict) -> dict:
    """Ask about registering the address only when the listing doesn't already say yes."""
    if it.get("anmeldung") == "yes":
        return {"anmeldung_flat_de": "", "anmeldung_wg_de": "", "anmeldung_en": ""}
    return {
        "anmeldung_flat_de": "Ist eine Wohnsitzanmeldung möglich?",
        "anmeldung_wg_de": "Kann ich mich unter der Adresse anmelden?",
        "anmeldung_en": "Could I register my address (Anmeldung) at the flat?",
    }


def _optional(fields: dict, me: dict) -> None:
    """Profile fields with a fallback rather than "…"."""
    fields["employer_en"] = me.get("employer_en") or me.get("employer") or "…"


def render(it: dict, cfg: dict) -> str:
    """German first, always: most landlords answer German messages. English listings also get an English version below."""
    me = defaultdict(lambda: "…", cfg.get("me") or {})
    tmpl = "reply_wg_de.txt" if it.get("kind") == "wg" else "reply_flat_de.txt"
    mi = move_in(it, cfg)
    fields = defaultdict(lambda: "…", me)
    fields.update(
        name_part="",
        title=it.get("title") or "",
        move_in=_date_de(mi),
        move_in_en=_date_en(mi),
        **_age(me),
        **_anmeldung(it),
    )
    _optional(fields, cfg.get("me") or {})
    text = (ROOT / "templates" / tmpl).read_text().format_map(fields)
    if is_english(it):
        text = text.rstrip() + "\n\n---\n(English version)\n\n" + (ROOT / "templates" / "reply_en.txt").read_text().format_map(fields)
    return _tidy(text)


def _tidy(text: str) -> str:
    """Drop the gaps an empty optional line leaves behind."""
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text)


def generic(cfg: dict) -> str:
    """The three messages without a listing, as markdown: for listings found and contacted between runs."""
    mi = move_in({}, cfg)
    english = {"title": "flat", "description": "the room is available and we are looking for you", "kind": "flat"}
    parts = [
        "# Ready-made messages",
        "",
        "For listings the laptop session contacts before the next run has drafted them (ImmoScout24 first of "
        f"all). Written for a move-in on {_date_de(mi)}: if the listing is free later, use its date. If the "
        "listing already says registration (Anmeldung) is possible, leave that question out.",
        "",
        "## Flat or studio (German)", "", "```text", render({"kind": "flat"}, cfg).strip(), "```", "",
        "## WG room (German)", "", "```text", render({"kind": "wg"}, cfg).strip(), "```", "",
        "## English (only under the German one, for listings written in English)", "", "```text",
        render(english, cfg).split("(English version)", 1)[1].strip(), "```", "",
    ]
    return "\n".join(parts)


def wanted_ad(cfg: dict) -> str:
    me = cfg.get("me") or {}
    fields = defaultdict(lambda: "…", me)
    mi = move_in({}, cfg)
    fields.update(
        **_age(me),
        move_in=_date_de(mi),
        move_in_en=_date_en(mi),
        budget_studio=cfg["search"]["max_rent"]["studio"],
        budget_wg=cfg["search"]["max_rent"]["wg"],
    )
    _optional(fields, me)
    return _tidy((ROOT / "templates" / "wanted_ad.txt").read_text().format_map(fields))
