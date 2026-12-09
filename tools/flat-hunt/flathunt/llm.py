"""Read a listing's free text with a small, cheap LLM through OpenRouter.

It fills the gaps the HTML parsers leave (warm rent, move-in date, Anmeldung, who may apply, wanted
ads, scam signals) and writes one sentence about the listing for the reply draft.

Privacy: only the listing's own text is sent. Phone numbers and e-mail addresses in it are masked,
and nothing from profile.local.yaml leaves this machine.

Cost: about 1,500 tokens per listing, i.e. roughly $0.0003 each with Claude Haiku 5.5. Results are
cached per listing text, so a listing is only read again when its text changes.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys

import requests

API = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM = """You read one rental listing from the Munich area (German or English) and answer with one JSON object only, no prose, no code fence.
Today is {today}. Keys:
"type": "offer" | "wanted" | "swap" | "sale" | "commercial" | "other"   (wanted = the poster is LOOKING for a place; swap = Wohnungstausch)
"kind": "wg" | "studio" | "flat" | null   (wg = a room in a shared flat; studio = own flat under 2 rooms; flat = own flat, 2+ rooms)
"rent_warm": number|null   total monthly rent incl. Nebenkosten and heating, if stated or the sum of stated parts; never the deposit
"rent_cold": number|null
"size_m2": number|null
"rooms": number|null
"avail_from": "YYYY-MM-DD"|null   ("ab sofort" = today; a month alone = its 1st; "Mitte" = 15th; "Ende" = 28th; no year = the next such date)
"avail_to": "YYYY-MM-DD"|null     end date of a fixed term or sublet, if any
"anmeldung": "yes" | "no" | "unknown"   is registering one's address there (Wohnsitzanmeldung, KVR) possible?
"who": "any" | "women_only" | "men_only" | "students_only" | "unknown"   who may apply (students_only also for a student residence or Studentenwohnung that requires enrolment)
"furnished": true | false | null
"scam_signals": list of short English strings, ONLY for classic rental-fraud patterns: the landlord says they live abroad or cannot show the flat; money, deposit or ID asked before a viewing; keys sent by post or courier; payment through a booking platform's "escrow"; a sob story pushing for a quick transfer. A company, agency, furnished-room provider or platform (e.g. Spacest, HousingAnywhere, Wunderflats, Mr. Lodge) is NOT a scam signal, nor are its reference photos. "Online-Besichtigung: nicht möglich" only means there is no virtual tour: not a signal. Do not judge the price. Empty list if none.
"highlights": list of up to 3 short English strings a tenant would care about (e.g. "balcony", "new fitted kitchen", "3-person WG, professionals")
"hook_de": one natural German sentence, at most 22 words, that a prospective tenant could write to show they read THIS listing; refer to one concrete detail of the flat or the flatmates (not price, rental term, dates, location or commute); no greeting, do not start with "Ich bin"
"hook_en": the same sentence in English"""

PHONE = re.compile(r"(?<![\d.,])\+?\d[\d \t/()\-]{7,}\d(?!\d|[.,]\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def mask(text: str) -> str:
    return EMAIL.sub("[email]", PHONE.sub("[phone]", text))


def listing_text(it: dict) -> str:
    # only fields the sources set, never ones apply() changes: the text is the cache key
    lines = [f"Title: {it.get('title') or ''}"]
    for k in ("district", "postcode", "city"):
        if it.get(k):
            lines.append(f"{k}: {it[k]}")
    for k, v in (it.get("details_map") or {}).items():
        lines.append(f"{k}: {v}")
    if it.get("details") and isinstance(it["details"], str):
        lines.append(it["details"][:600])
    if it.get("wanted"):
        lines.append(f"Gesucht wird: {it['wanted']}")
    body = it.get("description") or it.get("snippet") or ""
    lines.append("")
    lines.append(body[:3500])
    return mask("\n".join(lines))


def _json(text: str) -> dict | None:
    text = text.strip()
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        return None
    try:
        return json.loads(text[a:b + 1])
    except json.JSONDecodeError:
        return None


class Reader:
    def __init__(self, store, cfg: dict):
        c = cfg.get("llm") or {}
        self.st = store
        self.enabled = bool(c.get("enabled")) and os.environ.get("FLATHUNT_LLM", "1") != "0"
        self.model = c.get("model", "anthropic/claude-haiku-5.5")
        self.left = int(c.get("max_per_run", 150))
        self.max_usd = float(c.get("max_usd_per_run", 0.30))
        self.spent = 0.0
        self.calls = 0
        self.s = requests.Session()
        key = os.environ.get("OPENROUTER_API_KEY")
        if key:
            self.s.headers["Authorization"] = f"Bearer {key}"
        self.s.headers["X-Title"] = "flat-hunt"

    def _call(self, text: str) -> dict | None:
        body = {
            "model": self.model,
            "temperature": 0,
            "max_tokens": 700,
            "usage": {"include": True},
            "reasoning": {"enabled": False},  # plain extraction: hidden reasoning only costs tokens
            "messages": [
                {"role": "system", "content": SYSTEM.format(today=dt.date.today().isoformat())},
                {"role": "user", "content": text},
            ],
        }
        try:
            r = self.s.post(API, json=body, timeout=60)
        except requests.RequestException as e:
            print(f"llm: {e}", file=sys.stderr)
            return None
        if r.status_code == 402:
            print("llm: OpenRouter credit used up; skipping the LLM step", file=sys.stderr)
            self.left = 0
            return None
        if r.status_code != 200:
            print(f"llm: HTTP {r.status_code} {r.text[:200]}", file=sys.stderr)
            return None
        data = r.json()
        self.calls += 1
        self.spent += float((data.get("usage") or {}).get("cost") or 0)
        try:
            return _json(data["choices"][0]["message"]["content"] or "")
        except (KeyError, IndexError, TypeError):
            return None

    def key(self, it: dict) -> str:
        """Changes when the listing text, the prompt or the model changes."""
        return f"{it['id']}:{hashlib.sha1((SYSTEM + listing_text(it)).encode()).hexdigest()[:12]}:{self.model}"

    def read(self, it: dict) -> dict | None:
        """Return the extracted facts for a listing (cached), or None if the LLM step is off or failed."""
        if not self.enabled:
            return None
        text = listing_text(it)
        key = self.key(it)
        if self.st.cache_has("llm", key):
            it["llm_key"] = key
            return self.st.cache_get("llm", key)
        if self.left <= 0 or self.spent >= self.max_usd:
            return None
        self.left -= 1
        res = self._call(text)
        if res is not None:  # failures are not cached, so they are retried next run
            self.st.cache_put("llm", key, res)
            it["llm_key"] = key
        return res


def _date(v) -> str | None:
    try:
        return dt.date.fromisoformat(str(v)).isoformat() if v else None
    except ValueError:
        return None


def _num(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def apply(it: dict, x: dict | None) -> None:
    """Merge LLM facts into a listing. Parsed HTML fields win; the LLM fills gaps and adds flags."""
    if not x:
        return
    for k in ("llm_scam", "highlights", "llm_hook_de", "llm_hook_en"):
        it.pop(k, None)
    it["llm"] = x
    t = x.get("type")
    if t == "wanted":
        it["is_wanted_ad"] = True
    elif t == "swap":
        it["swap"] = True
    elif t in ("sale", "commercial"):
        it["for_sale"] = True
    if x.get("kind") in ("wg", "studio", "flat") and (it.get("kind") in (None, "unknown") or it.get("source") == "facebook"):
        it["kind"] = x["kind"]

    warm = _num(x.get("rent_warm"))
    shown = it.get("rent")
    if warm and it.get("rent_basis") not in ("warm", "cold+nk"):
        if not shown or 0.9 * shown <= warm <= 1.8 * shown:  # guards against a deposit read as rent
            it["rent"], it["rent_basis"], it["rent_source"] = warm, "warm", "llm"
    elif not shown and _num(x.get("rent_cold")):
        it["rent"], it["rent_basis"] = _num(x["rent_cold"]), "cold?"
    for k in ("size_m2", "rooms"):
        if not it.get(k) and _num(x.get(k)):
            it[k] = _num(x[k])
    if not it.get("avail_from") and _date(x.get("avail_from")):
        it["avail_from"], it["avail_source"] = _date(x["avail_from"]), "llm"
    if not it.get("avail_to") and _date(x.get("avail_to")):
        it["avail_to"] = _date(x["avail_to"])
    if it.get("furnished") is None and isinstance(x.get("furnished"), bool):
        it["furnished"] = x["furnished"]

    it["anmeldung"] = it.get("anmeldung_src") or x.get("anmeldung") or "unknown"  # a site's own field wins
    who = x.get("who")
    if who == "women_only":
        it["women_only"] = True
    elif who == "students_only":
        it["students_only"] = True
    it["llm_scam"] = [s for s in (x.get("scam_signals") or []) if isinstance(s, str)][:3]
    it["highlights"] = [s for s in (x.get("highlights") or []) if isinstance(s, str)][:3]
    for k in ("hook_de", "hook_en"):
        v = x.get(k)
        if isinstance(v, str) and 0 < len(v) <= 220:
            it[f"llm_{k}"] = v.strip()
