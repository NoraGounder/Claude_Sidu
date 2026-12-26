"""`crm-import`: copy the shortlist (Tier 1-2 companies and their verified contacts) into the client's own HubSpot.

HubSpot is a readable copy; data/engine.db stays the master. Dry run unless --live (CLAUDE.md rule 3). Safe to run
again: companies are matched by domain and contacts by email, nothing is ever deleted, and on a record that is already
there only our own fields change. A lead status set by a person in HubSpot is kept. Suppressed people are never added;
one who opted out after an earlier import is marked UNQUALIFIED. Only HubSpot's built-in fields are used, because the
free plan allows few custom ones, and it caps contacts at 1,000 (checked before writing).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from gtm import db
from gtm.config import ClientConfig
from gtm.layers.l5_copy import clean_title

BATCH = 100
CONTACT_CAP = 1000
OURS = {"", "NEW", "ATTEMPTED_TO_CONTACT"}      # lead statuses this import sets; any other was chosen by a person
SIGNALS = {"sales_job_ad": "hiring for sales", "multiple_sales_ads": "several sales vacancies at once",
           "headcount_growth": "growing headcount", "sales_stack": "names a CRM or sales tool",
           "venture_backed": "venture-backed", "channel_sales": "sells through partners",
           "supplier_certification": "aerospace or automotive certified", "trade_show": "exhibits at trade shows"}


@dataclass
class ImportPlan:
    companies: list[dict] = field(default_factory=list)      # {domain, props}
    contacts: list[dict] = field(default_factory=list)       # {email, domain, props}
    suppressed: set[str] = field(default_factory=set)


def _why(row, titles: dict) -> str:
    signals = json.loads(row["breakdown"] or "{}").get("signals", {})
    parts = [SIGNALS.get(s, s.replace("_", " ")) for s in signals]
    jobs = []
    for title, p in sorted(titles.items(), key=lambda t: -float(t[1])):
        short = clean_title(title) or ""
        if float(p) >= 0.6 and 0 < len(short) <= 60 and short.lower() not in [j.lower() for j in jobs]:
            jobs.append(short)
    text = f"Why it is on the list: {', '.join(parts) or 'good fit'}."
    if jobs:
        text += f" Open sales roles seen: {', '.join(jobs[:3])}."
    if row["home_title"]:
        text += f" Website title: {row['home_title'][:120]}."
    return text + f" Fit {row['fit']}/100, signal {row['signal']}. Checked {str(row['scored_at'])[:10]}."


def plan(cfg: ClientConfig, conn, emailed: set[str]) -> ImportPlan:
    """What would be written. `emailed`: addresses Smartlead has really sent to (not only uploaded)."""
    out = ImportPlan(suppressed={v.lower() for v in db.suppressed_values(conn, cfg.slug, "email")})
    blocked = {v.lower() for v in db.suppressed_values(conn, cfg.slug, "domain")}
    rows = conn.execute(
        "SELECT a.*, s.fit, s.signal, s.breakdown, s.home_title, s.scored_at, j.titles_json FROM accounts a"
        " JOIN l2_scores s ON s.account_id=a.id LEFT JOIN jev_decisions j ON j.account_id=a.id"
        " WHERE a.client=? AND a.status IN ('tier_1','tier_2') AND a.domain IS NOT NULL ORDER BY a.id",
        (cfg.slug,)).fetchall()
    for a in rows:
        if a["domain"].lower() in blocked:
            continue
        people = [k for k in conn.execute("SELECT * FROM contacts WHERE account_id=? AND client=? AND status='ready'"
                                          " AND email IS NOT NULL ORDER BY rank", (a["id"], cfg.slug))
                  if k["email"].lower() not in out.suppressed]
        touched = any(k["email"].lower() in emailed for k in people)
        out.companies.append({"domain": a["domain"].lower(), "props": {
            "name": a["name"], "domain": a["domain"].lower(), "country": a["country"], "city": a["city"],
            "numberofemployees": a["employee_count"], "linkedin_company_page": a["linkedin_url"],
            "description": _why(a, json.loads(a["titles_json"] or "{}")), "hs_ideal_customer_profile": a["status"],
            "hs_lead_status": "ATTEMPTED_TO_CONTACT" if touched else "NEW"}})
        for k in people:
            source = f"{k['data_source']}; email: {k['email_source'] or 'unknown'}"
            out.contacts.append({"email": k["email"].lower(), "domain": a["domain"].lower(), "props": {
                "email": k["email"].lower(), "firstname": k["first_name"], "lastname": k["last_name"],
                "jobtitle": k["title"], "country": k["country"], "hs_linkedin_url": k["linkedin_url"],
                "message": f"Data source: {source}.", "hs_legal_basis": "Legitimate interest – prospect/lead",
                "hs_lead_status": "ATTEMPTED_TO_CONTACT" if k["email"].lower() in emailed else "NEW"}})
    seen: set[str] = set()
    out.contacts = [c for c in out.contacts if not (c["email"] in seen or seen.add(c["email"]))]
    return out


TEXT = {"companies": "description", "contacts": "message"}      # the long text field we write per object


def _keep_notes(new: str, old: str, tags: list[str]) -> str:
    """Our text, plus the lines another offer in the same portal added (client.yaml crm.keep_lines)."""
    kept = [line for line in (old or "").splitlines() if any(line.startswith(t) for t in tags)]
    return "\n\n".join([new, *kept])


def _existing(hs, obj: str, key: str) -> dict[str, dict]:
    """Every record already in the portal, by domain or email: {value: {id, lead status, text}}."""
    out, after = {}, None
    while True:
        page = hs._req("GET", f"/crm/v3/objects/{obj}?limit=100&properties={key},hs_lead_status,{TEXT[obj]}"
                              + (f"&after={after}" if after else ""))
        for r in page.get("results", []):
            value = (r["properties"].get(key) or "").lower()
            if value:
                out[value] = {"id": str(r["id"]), "status": r["properties"].get("hs_lead_status") or "",
                              "text": r["properties"].get(TEXT[obj]) or ""}
        after = ((page.get("paging") or {}).get("next") or {}).get("after")
        if not after:
            return out


def _write(hs, obj: str, key: str, items: list[dict], have: dict[str, dict], tags: list[str]) -> tuple[dict[str, str], int, int]:
    clean = lambda p: {k: str(v) for k, v in p.items() if v not in (None, "")}  # noqa: E731
    ids = {k: v["id"] for k, v in have.items()}
    new = [i for i in items if i[key] not in have]
    old = [i for i in items if i[key] in have]
    for n in range(0, len(new), BATCH):
        res = hs._req("POST", f"/crm/v3/objects/{obj}/batch/create",
                      json={"inputs": [{"properties": clean(i["props"])} for i in new[n:n + BATCH]]})
        ids |= {r["properties"][key].lower(): str(r["id"]) for r in res["results"]}
    for n in range(0, len(old), BATCH):
        inputs = []
        for i in old[n:n + BATCH]:
            props = clean(i["props"])
            if have[i[key]]["status"] not in OURS:
                props.pop("hs_lead_status", None)
            if props.get(TEXT[obj]):
                props[TEXT[obj]] = _keep_notes(props[TEXT[obj]], have[i[key]]["text"], tags)
            inputs.append({"id": have[i[key]]["id"], "properties": props})
        hs._req("POST", f"/crm/v3/objects/{obj}/batch/update", json={"inputs": inputs})
    return ids, len(new), len(old)


def write(conn, cfg: ClientConfig, p: ImportPlan, hs) -> dict:
    """Only call after the user approved CRM writes."""
    companies, contacts = _existing(hs, "companies", "domain"), _existing(hs, "contacts", "email")
    total = len(contacts) + sum(c["email"] not in contacts for c in p.contacts)
    if total > CONTACT_CAP:
        raise RuntimeError(f"HubSpot would hold {total} contacts; the free plan allows {CONTACT_CAP}. Nothing written.")
    tags = list((cfg.client.get("crm") or {}).get("keep_lines") or [])
    # Companies first: HubSpot links a new contact to an existing company with the same domain instead of making one.
    company_ids, c_new, c_old = _write(hs, "companies", "domain", p.companies, companies, tags)
    contact_ids, k_new, k_old = _write(hs, "contacts", "email", p.contacts, contacts, tags)
    links = [{"from": {"id": contact_ids[c["email"]]}, "to": {"id": company_ids[c["domain"]]}} for c in p.contacts]
    for n in range(0, len(links), BATCH):
        hs._req("POST", "/crm/v4/associations/contacts/companies/batch/associate/default",
                json={"inputs": links[n:n + BATCH]})
    gone = [{"id": v["id"], "properties": {"hs_lead_status": "UNQUALIFIED"}} for e, v in contacts.items()
            if e in p.suppressed and v["status"] in OURS]
    if gone:
        hs._req("POST", "/crm/v3/objects/contacts/batch/update", json={"inputs": gone[:BATCH]})
    run = db.start_run(conn, cfg.slug, "L7-import", "hubspot", "shortlist", 0.0, {"contacts": len(p.contacts)})
    db.finish_run(conn, run, "succeeded", len(p.companies) + len(p.contacts), 0.0, "HubSpot import")
    return {"companies_new": c_new, "companies_updated": c_old, "contacts_new": k_new, "contacts_updated": k_old,
            "linked": len(links), "opted_out": len(gone)}
