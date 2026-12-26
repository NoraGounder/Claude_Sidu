"""Layer 3: find decision-makers and their work emails, paying as little as possible.

Per Tier 1-3 account (cheapest first, nothing paid twice):
 1. FullEnrich people search: company domain + our persona titles, at most `search_limit` people
    (0.25 credit per person returned).
 2. Python rules: drop junior titles, owner-director titles at companies over the owner-led size,
    and anything suppressed.
 3. TypeSafe Jev 1.14 rates each remaining job title for buying relevance. Only titles are sent,
    never names. Jev failure stops the run; no other model is used.
 4. Keep the best `max_contacts` per tier (scoring.yaml enrichment_policy).
 5. FullEnrich work-email enrichment for the kept contacts only, in batches of up to 100
    (1 credit per email found, nothing when not found).
Every contact stores its data source (GDPR Art. 14). Contacts live only in data/ (gitignored).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from gtm import brain, budget, db
from gtm.config import ClientConfig
from gtm.normalize import pick
from gtm.sources.fullenrich import EnrichmentPending, FullEnrichClient
from gtm.sources.jev import JevClient, JevResult, JevUnavailable, check_policy, scrub

VENDOR = "fullenrich"
SEARCH_KEY = "fullenrich:person_returned"
EMAIL_KEY = "fullenrich:work_email"
OWNER_LED_MAX_EMPLOYEES = 150
ACCEPT_EMAIL = {"DELIVERABLE", "HIGH_PROBABILITY", "VALID"}
CATCH_ALL = {"CATCH_ALL", "ACCEPT_ALL", "RISKY"}


@dataclass
class ContactPlan:
    accounts: list[dict]
    search_limit: int
    est_search_cost: float


def policy(cfg: ClientConfig, tier: str) -> dict:
    return cfg.scoring.get("enrichment_policy", {}).get(tier, {"max_contacts": 1})


def _title_match(needle: str, title: str) -> bool:
    """Whole-word match, so 'COO' does not match 'Coordinator' and 'CEO' needs the word itself."""
    return re.search(r"(?<![\w-])" + re.escape(needle.lower()) + r"(?![\w-])", title.lower()) is not None


def title_excluded(title: str, keywords: list[str]) -> str | None:
    """The exclude_titles entry a job title contains, or None. An entry may sit at the end of a Dutch
    compound ("managementassistent", "werkstudent") but must not run on into a longer word, so
    "Intern" drops "Finance Intern" and keeps "International Sales Director"."""
    low = (title or "").lower()
    for kw in keywords:
        if re.search(re.escape(kw.lower()) + r"(?![^\W\d_])", low):
            return kw
    return None


def persona_of(cfg: ClientConfig, title: str) -> str | None:
    for persona, titles in cfg.icp.personas.items():
        if persona == "exclude_titles":
            continue
        if any(_title_match(t, title or "") for t in titles):
            return persona
    return None


def plan(cfg: ClientConfig, conn, limit: int | None = None, search_limit: int = 4,
         countries: list[str] | None = None, skip_industries: list[str] | None = None) -> ContactPlan:
    rows = conn.execute(
        "SELECT a.*, s.tier, s.fit, s.signal FROM accounts a JOIN l2_scores s ON s.account_id=a.id"
        " WHERE a.client=? AND a.status IN ('tier_1','tier_2','tier_3') AND a.domain IS NOT NULL"
        " AND a.id NOT IN (SELECT account_id FROM l3_progress)"
        " ORDER BY CASE s.tier WHEN 'tier_1' THEN 1 WHEN 'tier_2' THEN 2 ELSE 3 END, s.signal DESC, s.fit DESC",
        (cfg.slug,)).fetchall()
    suppressed = {k: db.suppressed_values(conn, cfg.slug, k) for k in ("domain", "company", "linkedin")}
    # Checked again here, before any paid lookup: the do-not-contact list may have grown since Layer 1.
    # Tiers with max_contacts 0 are parked: no people search, nothing spent.
    accounts = [dict(r) for r in rows
                if r["domain"] not in suppressed["domain"] and (r["name"] or "").lower() not in suppressed["company"]
                and (r["linkedin_url"] or "") not in suppressed["linkedin"]
                and policy(cfg, r["tier"]).get("max_contacts", 1) > 0
                and (not countries or (r["country"] or "").upper() in countries)
                and (r["industry"] or "").lower() not in {i.lower() for i in skip_industries or []}]
    if limit:
        accounts = accounts[:limit]
    est = budget.estimate(cfg, SEARCH_KEY, len(accounts) * search_limit) if accounts else 0.0
    return ContactPlan(accounts, search_limit, est)


def _person_fields(p: dict) -> dict:
    return {
        "person_id": str(pick(p, "id") or ""),
        "full_name": pick(p, "full_name"),
        "first_name": pick(p, "first_name"),
        "last_name": pick(p, "last_name"),
        "title": pick(p, "employment.current.title", "headline"),
        "linkedin_url": pick(p, "social_profiles.professional_network.url"),
        "country": pick(p, "location.country_code", "location.country"),
        "source": p.get("_source") or "FullEnrich people search",
    }


def _same_company(a: str | None, b: str | None) -> bool:
    from gtm.normalize import normalize_linkedin_company_url
    return bool(a and b) and normalize_linkedin_company_url(a) == normalize_linkedin_company_url(b)


def blitz_person(result: dict, company_linkedin_url: str | None) -> dict:
    """One BlitzAPI waterfall result in the FullEnrich person shape that `screen` reads. The title is the
    person's current job at this company (their LinkedIn headline only when no current job is listed)."""
    p = result.get("person") or {}
    jobs = [e for e in p.get("experiences") or [] if e.get("job_is_current")]
    here = next((e for e in jobs if _same_company(e.get("company_linkedin_url"), company_linkedin_url)), None)
    title = (here or (jobs[0] if jobs else {})).get("job_title") or p.get("headline")
    url = p.get("linkedin_url")
    return {"id": url, "full_name": p.get("full_name"), "first_name": p.get("first_name"),
            "last_name": p.get("last_name"), "employment": {"current": {"title": title}}, "headline": p.get("headline"),
            "social_profiles": {"professional_network": {"url": url}},
            "location": {"country_code": (p.get("location") or {}).get("country_code")},
            "_source": "BlitzAPI people search"}


def blitz_cascade(cfg: ClientConfig) -> list[dict]:
    """The personas, in priority order, as BlitzAPI waterfall tiers (at most 10 tiers of 50 titles)."""
    excluded = cfg.icp.personas.get("exclude_titles", [])
    return [{"include_title": titles[:50], "exclude_title": excluded[:50], "location": ["WORLD"],
             "include_headline_search": False}
            for persona, titles in cfg.icp.personas.items() if persona != "exclude_titles" and titles][:10]


def people_first(cfg: ClientConfig) -> str | None:
    """Optional (scoring.yaml enrichment_policy.people_first: blitzapi): search people on BlitzAPI's flat plan
    first, and pay FullEnrich only for companies BlitzAPI returns nobody for."""
    return cfg.scoring.get("enrichment_policy", {}).get("people_first")


def sendable_countries(cfg: ClientConfig) -> set[str] | None:
    """Layer 4's contact countries, when the client opts in (scoring.yaml enrichment_policy
    only_sendable_countries): then people the send gate would hold back are never selected or paid for."""
    if not cfg.scoring.get("enrichment_policy", {}).get("only_sendable_countries"):
        return None
    from gtm.layers.l4_gate import load_rules
    return {c.upper() for c in load_rules(cfg).get("contact_countries", [])}


def screen(cfg: ClientConfig, account: dict, people: list[dict]) -> list[dict]:
    """Deterministic checks: right persona, not junior, owner titles only at owner-led sizes, and
    (opt-in) based in a country the send gate allows."""
    kept, seen = [], set()
    excluded = cfg.icp.personas.get("exclude_titles", [])
    allowed = sendable_countries(cfg)
    size_mid = None
    nums = [int(n) for n in re.findall(r"\d+", account.get("employee_range") or "")]
    if nums:
        size_mid = sum(nums[:2]) / len(nums[:2])
    for raw in people:
        p = _person_fields(raw)
        if not p["title"] or not (p["first_name"] and p["last_name"]):
            continue
        if p["person_id"] in seen or title_excluded(p["title"], excluded):
            continue
        country = str(p.get("country") or "").upper()
        if allowed is not None and len(country) == 2 and country not in allowed:
            continue
        persona = persona_of(cfg, p["title"])
        if persona is None:
            continue
        if persona == "owner_led" and size_mid and size_mid > OWNER_LED_MAX_EMPLOYEES:
            continue
        seen.add(p["person_id"])
        kept.append(p | {"persona": persona})
    return kept


CONTACT_QUESTION = ('Would a person with the job title "{title}" at this company decide on, or '
                    "strongly influence, buying automation of operations and finance admin processes?")


def relevance_request(account: dict, candidates: list[dict], offer: str = "",
                      seller: dict | None = None, question: str | None = None) -> tuple[dict, dict]:
    """Jev request with job titles only (no names: data minimisation). `question` comes from
    ai.yaml `contact_question` ({title} is replaced); the default is The Marble Jar's."""
    state = {"company": account["name"], "industry": account.get("industry"),
             "employees": account.get("employee_range"),
             "offer": offer or "Automating manual operations and finance admin (invoices, orders, data entry)"}
    if seller:
        state["seller_context"] = seller
    questions = {}
    for n, c in enumerate(candidates):
        questions[f"c{n}"] = {
            "type": "noul",
            "instructions": (question or CONTACT_QUESTION).replace("{title}", c["title"]),
            "criteria": {"true": "Decision-maker or strong influencer", "false": "Not involved in such a decision"},
        }
    return state, questions


def _log_jev(conn, cfg, account_id, result: JevResult | None, error: str | None) -> None:
    conn.execute(
        "INSERT INTO jev_calls(client, account_id, requested_model, model_id, input_tokens, output_tokens,"
        " cost_usd, latency_ms, request_id, status, error, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (cfg.slug, account_id, cfg.ai["model"], result.model_id if result else None,
         result.input_tokens if result else None, result.output_tokens if result else None,
         result.cost_usd if result else None, result.latency_ms if result else None,
         result.request_id if result else None, "succeeded" if result else "failed",
         scrub(error)[:500] if error else None, db.now_iso()))


def _store(conn, cfg, account_id: int, c: dict, status: str, rank: int | None, reason: str | None = None) -> int:
    ts = db.now_iso()
    conn.execute(
        "INSERT INTO contacts(client, account_id, person_id, full_name, first_name, last_name, title, linkedin_url,"
        " country, persona, jev_relevance, rank, status, status_reason, data_source, created_at, updated_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(client, account_id, person_id) DO UPDATE SET"
        " status=excluded.status, rank=excluded.rank, jev_relevance=excluded.jev_relevance, updated_at=excluded.updated_at",
        (cfg.slug, account_id, c["person_id"], c["full_name"], c["first_name"], c["last_name"], c["title"],
         c["linkedin_url"], c["country"], c["persona"], c.get("jev_relevance"), rank, status, reason,
         f"{c.get('source') or 'FullEnrich people search'}, {ts[:10]}", ts, ts))
    return conn.execute("SELECT id FROM contacts WHERE client=? AND account_id=? AND person_id=?",
                        (cfg.slug, account_id, c["person_id"])).fetchone()[0]


def find_people(cfg: ClientConfig, conn, cp: ContactPlan, fe: FullEnrichClient | None = None,
                jev: JevClient | None = None, blitz=None, flat_plan_only: bool = False) -> dict:
    """Steps 1-4. Stops on a Jev failure (no fallback); people already found are kept. With
    enrichment_policy.people_first: blitzapi, BlitzAPI's flat plan searches first and FullEnrich (paid per
    person) only searches companies BlitzAPI returned nobody for, each within FullEnrich's budget.
    `flat_plan_only` never falls back to FullEnrich: a company without people stays unsearched there."""
    check_policy(cfg.ai)
    jev = jev or JevClient(cfg.ai)
    use_blitz = people_first(cfg) == "blitzapi"
    if use_blitz:
        from gtm.layers.l1_hiring import check_records
        from gtm.sources.blitz import BlitzClient
        check_records(conn, cfg, len(cp.accounts) * cp.search_limit)
        blitz = blitz or BlitzClient()
        cascade = blitz_cascade(cfg)
    else:
        budget.check(conn, cfg, VENDOR, cp.est_search_cost)
    titles = [t for p, ts in cfg.icp.personas.items() if p != "exclude_titles" for t in ts]
    credit_usd = cfg.limits.unit_price_usd["fullenrich:credit"]
    per_account = budget.estimate(cfg, SEARCH_KEY, cp.search_limit)
    totals = {"accounts": 0, "people_returned": 0, "candidates": 0, "selected": 0, "credits": 0.0,
              "blitzapi_people": 0, "fullenrich_searches": 0}
    run_id = db.start_run(conn, cfg.slug, "L3-search", VENDOR, f"people search x{len(cp.accounts)}",
                          0.0 if use_blitz else cp.est_search_cost, {"accounts": len(cp.accounts), "limit": cp.search_limit})
    blitz_run = db.start_run(conn, cfg.slug, "L3-search", "blitzapi", f"people search x{len(cp.accounts)}", 0.0,
                             {"accounts": len(cp.accounts), "limit": cp.search_limit}) if use_blitz else None
    outcome = "failed"
    try:
        for acc in cp.accounts:
            people: list[dict] = []
            if use_blitz and acc.get("linkedin_url"):
                found = blitz.people(acc["linkedin_url"], cascade, max_results=cp.search_limit)
                people = [blitz_person(r, acc["linkedin_url"]) for r in found]
                totals["blitzapi_people"] += len(people)
            credits = 0.0
            if not people and not (use_blitz and flat_plan_only):
                fe = fe or FullEnrichClient()
                if use_blitz:
                    budget.check(conn, cfg, VENDOR, per_account)    # fallback only, within FullEnrich's cap
                res = fe.search_people(acc["domain"], titles, limit=cp.search_limit)
                people, credits = res.people, res.credits
                totals["fullenrich_searches"] += 1
            totals["accounts"] += 1
            totals["people_returned"] += len(people)
            totals["credits"] += credits
            candidates = screen(cfg, acc, people)
            totals["candidates"] += len(candidates)
            conn.execute("INSERT OR REPLACE INTO l3_progress(account_id, searched_at, found, credits)"
                         " VALUES (?,?,?,?)", (acc["id"], db.now_iso(), len(candidates), credits))
            if candidates:
                state, questions = relevance_request(acc, candidates, cfg.icp.offer_summary,
                                                     brain.jev_context(cfg, "contact"),
                                                     cfg.ai.get("contact_question"))
                try:
                    result = jev.decide(state, questions)
                except JevUnavailable as exc:
                    _log_jev(conn, cfg, acc["id"], None, str(exc))
                    conn.commit()
                    raise
                _log_jev(conn, cfg, acc["id"], result, None)
                for n, c in enumerate(candidates):
                    c["jev_relevance"] = float(result.answers[f"c{n}"]["noul"])
                candidates.sort(key=lambda c: c["jev_relevance"], reverse=True)
                keep = policy(cfg, acc["tier"]).get("max_contacts", 1)
                for rank, c in enumerate(candidates, start=1):
                    chosen = rank <= keep and c["jev_relevance"] >= 0.5
                    _store(conn, cfg, acc["id"], c, "selected" if chosen else "candidate", rank,
                           None if chosen else "lower relevance or over the tier's contact limit")
                    totals["selected"] += chosen
            conn.commit()
        outcome = "succeeded"
    finally:
        db.finish_run(conn, run_id, outcome, totals["people_returned"] - totals["blitzapi_people"],
                      round(totals["credits"] * credit_usd, 4), json.dumps(totals))
        if blitz_run is not None:   # records on the flat plan count towards limits.yaml blitzapi_records
            db.finish_run(conn, blitz_run, outcome, totals["blitzapi_people"], 0.0,
                          f"records remaining on the plan: {getattr(blitz, 'records_remaining', None)}")
    totals["cost_usd"] = round(totals["credits"] * credit_usd, 4)
    return totals


COLLECTED = "collected"          # found, not yet judged by Jev 1.14: the send gate never looks at these


def collect(cfg: ClientConfig, conn, cp: ContactPlan, blitz=None) -> dict:
    """People and work emails from BlitzAPI's flat plan alone, without any AI decision (The Marble Jar D41).
    For when a data plan ends before Jev 1.14 is available. The rule-based checks still apply; per company
    the tier's number of contacts is kept, in BlitzAPI's title order. Rows get the status `collected`, which
    no later layer reads, until `rank_collected` has asked Jev about them."""
    from gtm.layers.l1_hiring import check_records
    from gtm.sources.blitz import BlitzClient
    check_records(conn, cfg, len(cp.accounts) * (cp.search_limit + 1))
    blitz = blitz or BlitzClient()
    cascade = blitz_cascade(cfg)
    totals = {"accounts": 0, "people_returned": 0, "collected": 0, "emails": 0}
    run_id = db.start_run(conn, cfg.slug, "L3-search", "blitzapi", f"collect x{len(cp.accounts)}", 0.0,
                          {"accounts": len(cp.accounts), "limit": cp.search_limit})
    outcome = "failed"
    try:
        for acc in cp.accounts:
            if not acc.get("linkedin_url"):
                continue
            people = [blitz_person(r, acc["linkedin_url"])
                      for r in blitz.people(acc["linkedin_url"], cascade, max_results=cp.search_limit)]
            totals["accounts"] += 1
            totals["people_returned"] += len(people)
            keep = policy(cfg, acc["tier"]).get("max_contacts", 1)
            kept = screen(cfg, acc, people)[:keep]
            for rank, c in enumerate(kept, start=1):
                cid = _store(conn, cfg, acc["id"], c, COLLECTED, rank, "waiting for Jev 1.14")
                totals["collected"] += 1
                email = blitz.work_email(c["linkedin_url"]) if c.get("linkedin_url") else None
                if email:
                    ts = db.now_iso()
                    conn.execute("UPDATE contacts SET email=?, email_status='DELIVERABLE', email_source='BlitzAPI',"
                                 " updated_at=?, verified_at=? WHERE id=?", (email.lower(), ts, ts, cid))
                    totals["emails"] += 1
            conn.execute("INSERT OR REPLACE INTO l3_progress(account_id, searched_at, found, credits)"
                         " VALUES (?,?,?,0)", (acc["id"], db.now_iso(), len(kept)))
            conn.commit()
        outcome = "succeeded"
    finally:
        db.finish_run(conn, run_id, outcome, totals["people_returned"] + totals["emails"], 0.0,
                      f"{json.dumps(totals)}; records remaining {getattr(blitz, 'records_remaining', None)}")
        if outcome == "failed":              # records_used counts succeeded runs only: keep the cap honest
            conn.execute("UPDATE runs SET status='succeeded', notes='stopped early; ' || notes WHERE id=?", (run_id,))
            conn.commit()
    return totals


def rank_collected(cfg: ClientConfig, conn, jev: JevClient | None = None) -> dict:
    """Jev 1.14 judges the collected people, as in `find_people`: relevant ones move on to the send gate
    (`email_found`, or `selected` when no email was found), the others become plain candidates."""
    check_policy(cfg.ai)
    jev = jev or JevClient(cfg.ai)
    totals = {"accounts": 0, "kept": 0, "dropped": 0}
    for (account_id,) in conn.execute("SELECT DISTINCT account_id FROM contacts WHERE client=? AND status=?",
                                      (cfg.slug, COLLECTED)).fetchall():
        acc = dict(conn.execute("SELECT * FROM accounts WHERE id=?", (account_id,)).fetchone())
        dropped = acc["status"] not in ("tier_1", "tier_2", "tier_3")       # Jev may have ruled the company out since
        rows = [dict(r) for r in conn.execute("SELECT * FROM contacts WHERE client=? AND account_id=? AND status=?"
                                              " ORDER BY rank", (cfg.slug, account_id, COLLECTED))]
        scores = [0.0] * len(rows)
        if not dropped:
            state, questions = relevance_request(acc, rows, cfg.icp.offer_summary, brain.jev_context(cfg, "contact"),
                                                 cfg.ai.get("contact_question"))
            try:
                result = jev.decide(state, questions)
            except JevUnavailable as exc:
                _log_jev(conn, cfg, account_id, None, str(exc))
                conn.commit()
                raise
            _log_jev(conn, cfg, account_id, result, None)
            scores = [float(result.answers[f"c{n}"]["noul"]) for n in range(len(rows))]
        for r, score in zip(rows, scores):
            keep = not dropped and score >= 0.5
            status = ("email_found" if r["email"] else "selected") if keep else "candidate"
            conn.execute("UPDATE contacts SET status=?, status_reason=?, jev_relevance=?, updated_at=? WHERE id=?",
                         (status, None if keep else ("company ruled out" if dropped else "lower relevance"),
                          None if dropped else score, db.now_iso(), r["id"]))
            totals["kept" if keep else "dropped"] += 1
        totals["accounts"] += 1
        conn.commit()
    return totals


def _apply_emails(cfg: ClientConfig, conn, result: dict, totals: dict) -> float:
    credits = float((result.get("cost") or {}).get("credits") or 0)
    totals["credits"] += credits
    for item in result.get("data", []):
        cid = int((item.get("custom") or {}).get("contact_id", 0))
        best = (item.get("contact_info") or {}).get("most_probable_work_email") or {}
        email, status = best.get("email"), (best.get("status") or "").upper()
        if email and status in ACCEPT_EMAIL:
            new_status, key = "email_found", "found"
        elif email and status in CATCH_ALL:
            new_status, key = "email_found", "catch_all"
        else:
            new_status, key, email = "no_email", "not_found", None
        totals[key] += 1
        ts = db.now_iso()
        conn.execute("UPDATE contacts SET status=?, email=?, email_status=?, email_source=?, updated_at=?,"
                     " verified_at=? WHERE id=? AND client=?",
                     (new_status, email, status or None, "FullEnrich" if email else None,
                      ts, ts if email else None, cid, cfg.slug))
    conn.commit()
    return credits


def blitz_emails(cfg: ClientConfig, conn, rows: list[dict], blitz=None) -> list[dict]:
    """Optional first email source (scoring.yaml enrichment_policy.email_first: blitzapi): look each
    selected contact up by LinkedIn profile on BlitzAPI's flat plan, and return the contacts it did
    not find, for FullEnrich. Found addresses are stored like any other and wait for the send gate."""
    from gtm.layers import l1_hiring
    from gtm.sources.blitz import BlitzClient

    with_profile = [r for r in rows if r.get("linkedin_url")]
    if not with_profile:
        return rows
    l1_hiring.check_records(conn, cfg, len(with_profile))
    api = blitz or BlitzClient()
    run_id = db.start_run(conn, cfg.slug, "L3-email", l1_hiring.VENDOR, f"work email x{len(with_profile)}", 0.0,
                          {"contacts": [r["id"] for r in with_profile]})
    found: set[int] = set()
    try:
        for r in with_profile:
            email = api.work_email(r["linkedin_url"])
            if email:
                ts = db.now_iso()
                conn.execute("UPDATE contacts SET status='email_found', email=?, email_status='DELIVERABLE',"
                             " email_source='BlitzAPI', updated_at=?, verified_at=? WHERE id=? AND client=?",
                             (email.lower(), ts, ts, r["id"], cfg.slug))
                found.add(r["id"])
        conn.commit()
    except Exception as exc:
        conn.commit()
        db.finish_run(conn, run_id, "failed", len(found), 0.0, str(exc)[:300])
        raise
    db.finish_run(conn, run_id, "succeeded", len(found), 0.0,
                  f"found {len(found)} of {len(with_profile)}; records remaining: {api.records_remaining}")
    return [r for r in rows if r["id"] not in found]


def find_emails(cfg: ClientConfig, conn, fe: FullEnrichClient | None = None, limit: int | None = None,
                blitz=None, flat_plan_only: bool = False) -> dict:
    """Step 5: work emails for selected contacts only, in batches of up to 100.

    A batch FullEnrich has not finished within the wait is recorded as a `pending` run (its
    enrichment id in `notes`) and collected on the next call, so a batch is never paid for twice."""
    totals = {"requested": 0, "found": 0, "catch_all": 0, "not_found": 0, "credits": 0.0, "pending": 0}
    credit_usd = cfg.limits.unit_price_usd["fullenrich:credit"]
    pending_runs = conn.execute("SELECT * FROM runs WHERE client=? AND layer='L3-email' AND status='pending'"
                                " ORDER BY id", (cfg.slug,)).fetchall()
    waiting: set[int] = set()
    if pending_runs:
        fe = fe or FullEnrichClient()
    for run in pending_runs:
        contact_ids = json.loads(run["params_json"] or "{}").get("contacts", [])
        try:
            result = fe.wait_enrichment(run["notes"])
        except EnrichmentPending:
            waiting.update(contact_ids)
            totals["pending"] += len(contact_ids)
            continue
        credits = _apply_emails(cfg, conn, result, totals)
        db.finish_run(conn, run["id"], "succeeded", len(contact_ids), round(credits * credit_usd, 4), run["notes"])
    rows = conn.execute(
        "SELECT c.*, a.domain, a.name AS company FROM contacts c JOIN accounts a ON a.id=c.account_id"
        " WHERE c.client=? AND c.status='selected' ORDER BY c.id", (cfg.slug,)).fetchall()
    rows = [dict(r) for r in rows if r["id"] not in waiting][: limit or None]
    totals["requested"] = len(rows)
    if rows and (cfg.scoring.get("enrichment_policy") or {}).get("email_first") == "blitzapi":
        left = blitz_emails(cfg, conn, rows, blitz)
        totals["found"] += len(rows) - len(left)
        totals["blitzapi_found"] = len(rows) - len(left)
        rows = left
        if flat_plan_only:                    # the misses stay `selected`, for a paid finder later
            totals["not_found"] += len(rows)
            rows = []
    if not rows:
        return totals | {"cost_usd": round(totals["credits"] * credit_usd, 4)}
    budget.check(conn, cfg, VENDOR, budget.estimate(cfg, EMAIL_KEY, len(rows)))
    fe = fe or FullEnrichClient()
    for start in range(0, len(rows), 100):
        batch = rows[start:start + 100]
        est = budget.estimate(cfg, EMAIL_KEY, len(batch))
        run_id = db.start_run(conn, cfg.slug, "L3-email", VENDOR, f"work email x{len(batch)}", est,
                              {"contacts": [r["id"] for r in batch]})
        payload = [{"first_name": r["first_name"], "last_name": r["last_name"], "domain": r["domain"],
                    "company_name": r["company"], "linkedin_url": r["linkedin_url"],
                    "enrich_fields": ["contact.work_emails"], "custom": {"contact_id": str(r["id"])}}
                   for r in batch]
        enrichment_id = None
        try:
            enrichment_id = fe.start_enrichment(f"{cfg.slug} L3 {db.now_iso()[:16]}", payload)
            result = fe.wait_enrichment(enrichment_id)
        except EnrichmentPending as exc:
            db.finish_run(conn, run_id, "pending", 0, None, exc.enrichment_id)
            totals["pending"] += len(batch)
            continue
        except Exception as exc:
            db.finish_run(conn, run_id, "failed", 0, None, scrub(str(exc))[:500])
            raise
        credits = _apply_emails(cfg, conn, result, totals)
        db.finish_run(conn, run_id, "succeeded", len(batch), round(credits * credit_usd, 4), enrichment_id)
    totals["cost_usd"] = round(totals["credits"] * credit_usd, 4)
    return totals
