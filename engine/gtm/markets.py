"""Market lists: for each segment, the companies its buyers work at that are hiring now (job postings,
BlitzAPI). Email 1 names three of them, so the prospect sees the work before being asked for anything.

A list is refreshed at most weekly (`markets --refresh`) and kept in data/markets/<segment>.json. Only
company names, posting titles, dates and links are stored: no people. Companies that are themselves in
the client's prospect list (vendors like the prospect) are never named, nor the prospect.
"""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from gtm import db
from gtm.config import ClientConfig, data_dir

REFRESH_DAYS = 7   # default; markets.yaml refresh_days overrides


def load_config(cfg: ClientConfig) -> dict | None:
    path = Path(cfg.root) / "markets.yaml"
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _path(cfg: ClientConfig, segment: str) -> Path:
    return data_dir() / "markets" / cfg.slug / f"{segment}.json"


def load_list(cfg: ClientConfig, segment: str) -> dict | None:
    p = _path(cfg, segment)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def refresh(cfg: ClientConfig, conn, force: bool = False, client=None, max_postings: int | None = None) -> dict:
    """Fetch job postings per segment and keep the hiring companies. Skips lists newer than a week."""
    from gtm.layers import l1_hiring
    from gtm.sources.blitz import BlitzClient

    conf = load_config(cfg) or {}
    max_postings = max_postings or conf.get("postings_per_segment", 50)
    out = {}
    for segment, spec in (conf.get("segments") or {}).items():
        current = load_list(cfg, segment)
        days = conf.get("refresh_days", REFRESH_DAYS)
        if current and not force and datetime.fromisoformat(current["refreshed_at"]) > datetime.now(timezone.utc) - timedelta(days=days):
            out[segment] = "fresh"
            continue
        l1_hiring.check_records(conn, cfg, max_postings)
        api = client or BlitzClient()
        job = {"title": {"include": spec["roles"]}, "date_posted": {"last_days": conf.get("posted_last_days", 30)}}
        if conf.get("exclude_title_words"):
            job["title"]["exclude"] = conf["exclude_title_words"]
        company = {"employee_count": {"min": conf.get("min_employees", 51), "max": conf.get("max_employees", 10000)},
                   "hq": {"country_code": {"include": spec.get("countries") or ["US"]}}}
        if spec.get("keywords"):
            company["keywords"] = {"include": spec["keywords"]}
        if conf.get("exclude_industries"):
            company["industry"] = {"exclude": conf["exclude_industries"]}
        run_id = db.start_run(conn, cfg.slug, "MARKET", l1_hiring.VENDOR, f"market:{segment}", 0.0, {"job": job, "company": company})
        data = api.jobs(job, company, max_postings)
        companies: dict[str, dict] = {}
        for p in data.get("results") or []:
            name = (p.get("company_name") or "").strip()
            if not name:
                continue
            c = companies.setdefault(name.lower(), {"name": name, "linkedin_url": p.get("company_linkedin_url"), "postings": []})
            if p.get("ai_summary") and not c.get("summary"):
                c["summary"] = str(p["ai_summary"])[:300]       # what the job is about: used by the fit check
            c["postings"].append({"title": p.get("title"), "date": str(p.get("date_posted") or "")[:10], "url": p.get("url")})
        ranked = sorted(companies.values(), key=lambda c: (len(c["postings"]), max(x["date"] for x in c["postings"])), reverse=True)
        result = {"segment": segment, "role": spec["role_label"], "refreshed_at": datetime.now(timezone.utc).isoformat(),
                  "companies": ranked[:conf.get("companies_per_segment", 30)]}
        path = _path(cfg, segment)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        db.finish_run(conn, run_id, "succeeded", len(data.get("results") or []), 0.0, f"{len(ranked)} companies")
        out[segment] = len(ranked)
    return out


def pick(cfg: ClientConfig, conn, account: dict, n: int = 3) -> dict | None:
    """Three hiring companies for this account's market, varied per account (not the same three for every
    email), never the account itself and never a company in the client's own prospect list."""
    segments = json.loads(account.get("segments") or "[]")
    lst = next((x for x in (load_list(cfg, s) for s in segments) if x and x.get("companies")), None)
    if not lst:
        return None
    own = {r[0].lower() for r in conn.execute("SELECT name FROM accounts WHERE client=?", (cfg.slug,))}
    me = (account.get("name") or "").lower()
    conf = load_config(cfg) or {}
    never = [w.lower() for w in conf.get("never_name", [])]       # vendors, integrators, recruiters
    pool = [c for c in lst["companies"][:15]
            if c["name"].lower() not in own and c["name"].lower() != me and me not in c["name"].lower()
            and not any(w in c["name"].lower() for w in never)][:12]
    if len(pool) < n:
        return None
    start = int(hashlib.sha1(str(account["id"]).encode()).hexdigest(), 16) % len(pool)
    chosen = [pool[(start + i) % len(pool)] for i in range(n)]
    from gtm.layers.l5_copy import clean_company
    names = [clean_company(c["name"], ["inc", "llc", "ltd", "plc", "corp", "corporation", "co", "limited", "group"],
                           [" - ", " | "]) for c in chosen]
    return {"names": names, "role": lst["role"], "sources": [c["postings"][0]["url"] for c in chosen],
            "refreshed_at": lst["refreshed_at"]}


def _role_in(title: str, roles: list[str]) -> str | None:
    """The searched role a posting title contains ("Senior Controls Engineer II" -> "controls engineer")."""
    return next((r.lower() for r in roles if r.lower() in (title or "").lower()), None)


def candidates(cfg: ClientConfig, conn, account: dict) -> list[dict]:
    """Hiring companies that could be named to this prospect, its own segment's list first, then the other
    lists for the same country. Each posting must contain a searched role, so the email can state it."""
    conf = load_config(cfg) or {}
    specs = conf.get("segments") or {}
    own_segments = [s for s in json.loads(account.get("segments") or "[]") if s in specs]
    country = lambda s: (specs[s].get("countries") or ["US"])[0]  # noqa: E731
    home = country(own_segments[0]) if own_segments else (account.get("country") or "US")
    order = own_segments + [s for s in specs if s not in own_segments and country(s) == home]
    own = {r[0].lower() for r in conn.execute("SELECT name FROM accounts WHERE client=?", (cfg.slug,))}
    me = (account.get("name") or "").lower()
    never = [w.lower() for w in conf.get("never_name", [])]
    out, seen = [], set()
    for segment in order:
        for c in (load_list(cfg, segment) or {}).get("companies") or []:
            low = c["name"].lower()
            if low in seen or low in own or low == me or (me and me in low) or any(w in low for w in never):
                continue
            hit = next(((r, p) for p in c["postings"] if (r := _role_in(p.get("title"), specs[segment]["roles"]))), None)
            if hit:
                seen.add(low)
                out.append({"name": c["name"], "role": hit[0], "posting": hit[1], "summary": c.get("summary") or ""})
    return out[: int((conf.get("fit") or {}).get("max_candidates", 45))]


def pick_fit(cfg: ClientConfig, conn, account: dict, jev, log=None, n: int = 3) -> dict | None:
    """Optional (markets.yaml `fit`): the companies Jev 1.14 finds most likely to buy what THIS prospect sells,
    from the prospect's own description and the job posting. None when fewer than `n` pass the threshold, so
    an irrelevant company is never named (audit 2026-12-23: a genetics lab was named to robot makers)."""
    fit = (load_config(cfg) or {})["fit"]
    pool = candidates(cfg, conn, account)
    if len(pool) < n:
        return None
    raw = json.loads(account.get("raw_json") or "{}")
    seller = {"company": account["name"], "tagline": raw.get("tagline") or "", "industry": account.get("industry") or "",
              "description": str(raw.get("description") or "")[:900], "specialities": (raw.get("specialities") or [])[:15]}
    size = int(fit.get("per_request", 15))
    batches = [pool[i:i + size] for i in range(0, len(pool), size)]

    def ask(batch: list[dict]):
        state = {"seller": seller, "possible_buyers": {f"b{i}": {"company": c["name"], "hiring": c["posting"]["title"],
                                                                "the_job": c["summary"]} for i, c in enumerate(batch)}}
        questions = {f"b{i}": {"type": "noul", "instructions": fit["question"].format(buyer=c["name"], seller=account["name"]),
                               "criteria": {"true": fit["true"], "false": fit["false"]}} for i, c in enumerate(batch)}
        return jev.decide(state, questions)            # JevUnavailable stops the run: no fallback

    scored = []
    with ThreadPoolExecutor(max_workers=int(cfg.ai.get("workers", 4))) as workers:
        for batch, result in zip(batches, workers.map(ask, batches)):
            if log:
                log(result)
            scored += [(float(result.answers[f"b{i}"]["noul"]), c) for i, c in enumerate(batch)]
    good = [(p, c) for p, c in sorted(scored, key=lambda x: -x[0]) if p >= float(fit.get("threshold", 0.6))]
    if len(good) < int(fit.get("min_list", n)):        # email 1 offers a longer list: it has to exist
        return None
    from gtm.layers.l5_copy import clean_company
    top = [c for _, c in good[:n]]
    names = [clean_company(c["name"], ["inc", "llc", "ltd", "plc", "corp", "corporation", "co", "limited", "group"],
                           [" - ", " | ", ", a "]) for c in top]
    return {"names": [f"{name} ({c['role']})" for name, c in zip(names, top)], "role": "engineers",
            "sources": [c["posting"]["url"] for c in top], "fit": [round(p, 2) for p, _ in good[:n]],
            "list": [{"name": c["name"], "role": c["role"], "url": c["posting"]["url"], "fit": round(p, 2)} for p, c in good[:12]]}


def join_names(names: list[str]) -> str:
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]
