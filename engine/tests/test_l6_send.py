"""Layer 6 with a stub Smartlead API and stub Jev 1.14 (synthetic data, no network, nothing sent)."""

import json
import shutil

import pytest
import yaml

from conftest import legacy_nl
from gtm import db
from gtm.config import REPO_ROOT, load_client
from gtm.layers import l6_send
from gtm.sources.jev import JevClient, JevUnavailable
from gtm.sources.smartlead import SmartleadClient, SmartleadError, scrub

CLIENT = "the-marble-jar"


class Resp:
    def __init__(self, status, payload):
        self.status_code, self._payload = status, payload
        self.text = json.dumps(payload) if payload is not None else ""

    def json(self):
        return self._payload


class StubSmartlead:
    def __init__(self, mailboxes=None, replies=None):
        self.calls = []
        self.mailboxes = mailboxes if mailboxes is not None else [
            {"id": 1, "from_email": "m@tmj-mail.example", "message_per_day": 15, "warmup_enabled": True},
            {"id": 2, "from_email": "x@tmj-mail.example", "message_per_day": 40, "warmup_enabled": True},
            {"id": 3, "from_email": "y@tmj-mail.example", "message_per_day": 15, "warmup_enabled": False},
            # Another client's healthy mailbox in the same Smartlead account: must never be linked
            {"id": 4, "from_email": "q@other-client.example", "message_per_day": 15, "warmup_enabled": True}]
        self.replies = replies or {}
        self.leads_added = []

    def request(self, method, url, params=None, json=None, timeout=None):
        path = url.split("/api/v1")[1]
        self.calls.append((method, path, params, json))
        assert params["api_key"] == "test-key"
        if path == "/campaigns/create":
            return Resp(200, {"campaign": {"id": 900 + len([c for c in self.calls if c[1] == "/campaigns/create"])}})
        if path == "/email-accounts":
            return Resp(200, self.mailboxes)
        if path.endswith("/leads") and method == "POST":
            self.leads_added.extend(json["lead_list"])
            return Resp(200, {"ok": True})
        if path.endswith("/leads") and method == "GET":
            status = params.get("emailStatus")
            if status == "is_replied":
                return Resp(200, {"data": [{"lead": {"id": 55, "email": e}} for e in self.replies]})
            return Resp(200, {"data": []})
        if path.endswith("/reply-email-thread"):
            return Resp(200, None) if False else Resp(200, {"ok": True})
        if path.endswith("/message-history"):
            email = list(self.replies)[0]
            return Resp(200, {"history": [{"type": "SENT", "email_body": "Hi"},
                                          {"type": "REPLY", "time": "2026-11-20T10:00:00Z", "stats_id": "s-1", "message_id": "<m-1@x>",
                                           "email_body": self.replies[email]}]})
        if path.endswith("/settings") and method == "PATCH":
            return Resp(405, {"error": "use POST"})
        return Resp(200, {"ok": True})


class StubJev:
    def __init__(self):
        self.headers, self.bodies = {}, []

    def post(self, url, json=None, timeout=None):
        self.bodies.append(json)
        text = json["state"]["reply_to_a_sales_email"].lower()
        cat = "unsubscribe" if "remove me" in text else "complaint" if "spam" in text else "interested"
        return Resp(200, {"model": "typesafe/jev-1.14-20261014",
                          "answers": {"category": {"type": "choice", "choice": cat, "probabilities": {cat: 0.9}}},
                          "usage": {"input_tokens": 100, "output_tokens": 5, "cost": 0.000004}})


@pytest.fixture()
def env(tmp_path, monkeypatch):
    return make_env(tmp_path, monkeypatch)


def make_env(tmp_path, monkeypatch):
    """Copy of the client config with a test sender, in a temporary clients and data folder."""
    clients = tmp_path / "clients"
    shutil.copytree(REPO_ROOT / "clients" / CLIENT, clients / CLIENT, ignore=shutil.ignore_patterns("private"))
    legacy_nl(clients / CLIENT)
    sending = clients / CLIENT / "sending.yaml"
    data = yaml.safe_load(sending.read_text(encoding="utf-8"))
    data["mailbox_domains"] = ["tmj-mail.example"]          # the stub's mailboxes
    sending.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (clients / CLIENT / "private").mkdir()
    (clients / CLIENT / "private" / "sender.yaml").write_text("first_name: Sam\nfull_name: Sam Example\n")
    monkeypatch.setenv("GTM_CLIENTS_DIR", str(clients))
    monkeypatch.setenv("GTM_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("OPENROUTER_API_KEY", "proxy-injected")
    return clients / CLIENT


def _approved(conn, company, country, first, email, contact_status="ready", draft_status="approved", rank=1, acc=None):
    if acc is None:
        cur = conn.execute("INSERT INTO accounts(client, name, domain, country, segments, source, status, first_seen,"
                           " last_seen) VALUES (?,?,?,?,?,?,?,?,?)",
                           (CLIENT, company, email.split("@")[1], country, "[]", "t", "tier_1", "t", "t"))
        acc = cur.lastrowid
    cur = conn.execute("INSERT INTO contacts(client, account_id, person_id, first_name, last_name, status, email,"
                       " email_status, data_source, rank, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (CLIENT, acc, first, first, "Tester", contact_status, email, "DELIVERABLE", "FullEnrich", rank,
                        "t", "t"))
    steps = [{"day": d, "body": f"Body {d} for {first}"} for d in (0, 3, 7, 14)]
    conn.execute("INSERT INTO drafts(client, contact_id, language, hook, process, subject, steps_json, facts_json,"
                 " status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                 (CLIENT, cur.lastrowid, "en", "generic", "orders", f"Subject for {first}", json.dumps(steps), "{}",
                  draft_status, "t", "t"))
    conn.commit()
    return acc


def test_sequence_payload_uses_relative_delays_and_threads_followups():
    seq = l6_send.sequence_payload([0, 3, 7, 14])
    assert [s["seq_delay_details"]["delay_in_days"] for s in seq] == [0, 3, 4, 7]
    assert seq[0]["subject"] == "{{tmj_subject}}" and all(s["subject"] == "" for s in seq[1:])
    assert seq[2]["email_body"] == "{{tmj_email_3}}"


def test_scrub_hides_the_api_key():
    assert "secret123" not in scrub("GET https://server.smartlead.ai/api/v1/x?api_key=secret123&limit=1")
    with pytest.raises(SmartleadError):
        SmartleadClient(api_key="proxy-injected")


def test_plan_applies_every_guard(env):
    cfg = load_client(CLIENT)
    conn = db.connect()
    acc = _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    _approved(conn, "Groothandel BV", "NL", "Bram", "bram@groothandel.example", rank=2, acc=acc)   # same company
    _approved(conn, "Klein BV", "NL", "Cas", "cas@klein.example", draft_status="needs_review")    # not approved
    _approved(conn, "Held BV", "NL", "Dirk", "dirk@held.example", contact_status="held")
    _approved(conn, "Duits GmbH", "DE", "Eva", "eva@duits.example")                              # no region
    _approved(conn, "Uk Ltd", "GB", "Finn", "finn@uk.example")
    db.add_suppression(conn, CLIENT, "email", "finn@uk.example", "asked to stop")
    conn.commit()
    plan = l6_send.plan_push(cfg, conn)
    assert [lead["email"] for lead in plan.eligible["nl"]] == ["anna@groothandel.example"]
    assert plan.held == {"another_contact_at_this_company_is_active": 1, "contact_not_ready:held": 1,
                         "no_region_for_country:DE": 1, "suppressed": 1}
    lead = plan.eligible["nl"][0]
    assert lead["custom_fields"]["tmj_email_1"] == "Body 0 for Anna" and lead["custom_fields"]["tmj_subject"]


def test_companies_another_offer_emailed_are_held(env):
    """sending.yaml avoid_overlap_with: a company emailed by another of the sender's own offers in the last
    overlap_days waits; other companies, and companies that offer emailed long ago, go ahead."""
    path = env / "sending.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data.update({"avoid_overlap_with": ["other-offer"], "overlap_days": 90})
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    cfg = load_client(CLIENT)
    conn = db.connect()
    for name, domain, pushed in (("Groothandel BV", "groothandel.example", "2099-01-01T00:00:00"),
                                 ("Oud BV", "oud.example", "2000-01-01T00:00:00")):
        acc = conn.execute("INSERT INTO accounts(client, name, domain, country, segments, source, status, first_seen,"
                           " last_seen) VALUES (?,?,?,?,?,?,?,?,?)",
                           ("other-offer", name, domain, "NL", "[]", "t", "tier_1", "t", "t")).lastrowid
        contact = conn.execute("INSERT INTO contacts(client, account_id, person_id, status, data_source, created_at,"
                               " updated_at) VALUES (?,?,?,?,?,?,?)",
                               ("other-offer", acc, f"p-{domain}", "ready", "t", "t", "t")).lastrowid
        conn.execute("INSERT INTO outbound(contact_id, client, account_id, draft_id, campaign_id, status, pushed_at)"
                     " VALUES (?,?,?,?,?,?,?)", (contact, "other-offer", acc, 0, 0, "pushed", pushed))
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")    # emailed by the other offer
    _approved(conn, "Oud BV", "NL", "Bram", "bram@oud.example")                    # emailed long ago
    _approved(conn, "Klein BV", "NL", "Cas", "cas@klein.example")                  # never emailed
    plan = l6_send.plan_push(cfg, conn)
    assert sorted(lead["email"] for lead in plan.eligible["nl"]) == ["bram@oud.example", "cas@klein.example"]
    assert plan.held == {"emailed_by_another_offer": 1}
    data.pop("avoid_overlap_with")
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert len(l6_send.plan_push(load_client(CLIENT), conn).eligible["nl"]) == 3     # opt-in: off by default


def test_overlap_also_reads_the_other_offers_campaigns_in_smartlead(env):
    """Each client runs in its own chat and database, so the other offer's uploads are read from the shared
    Smartlead account: campaigns with its campaign_prefix, leads added within overlap_days."""
    path = env / "sending.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data.update({"avoid_overlap_with": ["other-offer"], "overlap_days": 90})
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (env.parent / "other-offer").mkdir()
    (env.parent / "other-offer" / "sending.yaml").write_text('campaign_prefix: "OO"\n')

    class FakeSmartlead:
        def campaigns(self):
            return [{"id": 1, "name": "OO | UK | 2099-01"}, {"id": 2, "name": "XYZ | UK | 2099-01"}]

        def leads(self, campaign_id):
            return {1: [{"created_at": "2099-01-02T10:00:00", "lead": {"email": "x@groothandel.example", "company_name": "Groothandel BV"}},
                        {"created_at": "2000-01-01T10:00:00", "lead": {"email": "y@oud.example", "company_name": "Oud BV"}}],
                    2: [{"created_at": "2099-01-02T10:00:00", "lead": {"email": "z@klein.example", "company_name": "Klein BV"}}]}[campaign_id]

    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")    # in the other offer's campaign
    _approved(conn, "Oud BV", "NL", "Bram", "bram@oud.example")                    # added there long ago
    _approved(conn, "Klein BV", "NL", "Cas", "cas@klein.example")                  # another client's campaign
    plan = l6_send.plan_push(cfg, conn, sl=FakeSmartlead())
    assert sorted(lead["email"] for lead in plan.eligible["nl"]) == ["bram@oud.example", "cas@klein.example"]
    assert plan.held == {"emailed_by_another_offer": 1}
    assert len(l6_send.plan_push(cfg, conn).eligible["nl"]) == 3    # without Smartlead: this database only


def test_consent_is_required(env):
    path = env / "client.yaml"
    path.write_text(path.read_text().replace("consent_to_send_in_name: granted", "consent_to_send_in_name: pending"))
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    plan = l6_send.plan_push(cfg, conn)
    assert plan.eligible == {} and plan.held == {"sender_consent_not_granted": 1}


def test_push_creates_paused_campaign_with_checked_mailboxes_and_never_starts(env):
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    stub = StubSmartlead()
    t = l6_send.push(cfg, conn, sl=SmartleadClient(api_key="test-key", session=stub))
    assert t["pushed"] == 1 and set(t["campaigns"]) == {"nl"}
    assert len(t["mailbox_problems"]) == 2                       # 40/day mailbox and no-warm-up mailbox refused
    paths = [(m, p) for m, p, _, _ in stub.calls]
    assert ("POST", "/campaigns/900/email-accounts") in paths or ("POST", "/campaigns/901/email-accounts") in paths
    link = next(j for m, p, _, j in stub.calls if p.endswith("/email-accounts") and m == "POST")
    assert link == {"email_account_ids": [1]}                    # not 4: another client's domain
    assert not any(p.endswith("/status") for _, p in paths)      # push never starts a campaign
    settings = next(j for m, p, _, j in stub.calls if p.endswith("/settings") and m == "POST")   # PATCH->POST fallback
    assert settings["track_settings"] == ["DONT_TRACK_EMAIL_OPEN", "DONT_TRACK_LINK_CLICK"]   # Smartlead's format
    assert settings["stop_lead_settings"] == "REPLY_TO_AN_EMAIL" and settings["send_as_plain_text"] is True
    schedule = next(j for m, p, _, j in stub.calls if p.endswith("/schedule"))
    assert schedule["timezone"] == "Europe/Amsterdam" and schedule["days_of_the_week"] == [1, 2, 3, 4]
    assert "_contact_id" not in stub.leads_added[0]              # internal fields never leave the engine
    assert l6_send.plan_push(cfg, conn).eligible == {}           # never uploaded twice


def test_daily_new_leads_shared_only_by_regions_with_leads(env):
    # Audit C2: three regions are defined, but only nl has leads; nl gets the whole daily share.
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    stub = StubSmartlead()
    l6_send.push(cfg, conn, sl=SmartleadClient(api_key="test-key", session=stub))
    schedule = next(j for m, p, _, j in stub.calls if p.endswith("/schedule"))
    daily = cfg.limits.sending.get("max_emails_per_day", 120)
    assert len(l6_send.load_sending(cfg)["regions"]) >= 3
    assert schedule["max_new_leads_per_day"] == daily // 4


def test_sync_classifies_masked_replies_and_suppresses_unsubscribes(env):
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    sl_stub = StubSmartlead()
    sl = SmartleadClient(api_key="test-key", session=sl_stub)
    l6_send.push(cfg, conn, sl=sl)

    sl_stub.replies = {"anna@groothandel.example":
                       "Please remove me from your list. Anna Tester, +31 6 1234 5678, anna@groothandel.example"}
    jev_stub = StubJev()
    t = l6_send.sync(cfg, conn, sl=sl, jev=JevClient(cfg.ai, session=jev_stub))
    assert t["replies"] == 1 and t["categories"] == {"unsubscribe": 1} and t["unsubscribed"] == 1
    sent = json.dumps(jev_stub.bodies)
    assert "Anna" not in sent and "1234" not in sent and "@groothandel" not in sent
    assert {b["model"] for b in jev_stub.bodies} == {"typesafe/jev-1.14"}
    assert "anna@groothandel.example" in db.suppressed_values(conn, CLIENT, "email")
    assert any(p == "/leads/55/unsubscribe" for _, p, _, _ in sl_stub.calls)   # global unsubscribe by lead id
    # The same reply is not processed twice
    assert l6_send.sync(cfg, conn, sl=sl, jev=JevClient(cfg.ai, session=jev_stub))["replies"] == 0


def test_mailbox_check_uses_real_smartlead_fields_and_own_domains(env):
    cfg = load_client(CLIENT)
    sending = l6_send.load_sending(cfg)
    real = [  # the shape Smartlead's GET /email-accounts returns
        {"id": 10, "from_email": "a@tmj-mail.example", "message_per_day": 15, "is_smtp_success": True,
         "is_imap_success": True, "warmup_details": {"status": "ACTIVE", "blocked_reason": None}},
        {"id": 11, "from_email": "b@tmj-mail.example", "message_per_day": 15, "is_smtp_success": False,
         "is_imap_success": True, "warmup_details": {"status": "ACTIVE"}},
        {"id": 12, "from_email": "c@tmj-mail.example", "message_per_day": 15, "is_smtp_success": True,
         "is_imap_success": True, "warmup_details": {"status": "ACTIVE", "blocked_reason": "spam"}},
        {"id": 13, "from_email": "d@other-client.example", "message_per_day": 15,
         "warmup_details": {"status": "ACTIVE"}}]
    ok, problems = l6_send.check_mailboxes(cfg, sending, real)
    assert ok == [10] and len(problems) == 2
    sending["mailbox_domains"] = []
    assert l6_send.check_mailboxes(cfg, sending, real) == ([], [])     # no list: no mailbox at all


def test_mailboxes_still_warming_up_are_held_back_when_the_client_sets_a_minimum(env):
    from datetime import datetime
    cfg = load_client(CLIENT)
    now = datetime(2026, 12, 1, 9, 0)
    def box(i, created, rep):
        return {"id": i, "from_email": f"m{i}@tmj-mail.example", "message_per_day": 15, "is_smtp_success": True,
                "is_imap_success": True, "created_at": created,
                "warmup_details": {"status": "ACTIVE", "warmup_reputation": rep}}
    boxes = [box(1, "2026-11-10T08:00:00.000Z", "100%"),   # 21 days, warm
             box(2, "2026-11-25T08:00:00.000Z", "100%"),   # 6 days: too new, whatever the reputation says
             box(3, "2026-11-10T08:00:00.000Z", "80%"),    # old enough, reputation too low
             box(4, None, "100%")]                         # age unknown: held
    sending = {**l6_send.load_sending(cfg), "mailbox_domains": ["tmj-mail.example"]}
    assert l6_send.check_mailboxes(cfg, sending, boxes, now)[0] == [1, 2, 3, 4]   # default: no minimum
    ok, problems = l6_send.check_mailboxes(cfg, {**sending, "min_warmup_days": 14, "min_warmup_reputation": 95},
                                           boxes, now)
    assert ok == [1] and len(problems) == 3
    assert any("6 of 14 days" in p for p in problems) and any("80.0%" in p for p in problems)
    # a mailbox ceiling above the per-mailbox cap: held by default, used when the campaign total keeps the cap
    cfg.limits.sending["max_per_mailbox_per_day"] = 5
    assert l6_send.check_mailboxes(cfg, sending, boxes[:1], now)[0] == []
    assert l6_send.check_mailboxes(cfg, {**sending, "spread_daily_cap": True}, boxes[:1], now)[0] == [1]


def test_sync_survives_a_jev_outage(env):
    """Without Jev 1.14 no other model steps in: replies wait for a person, a plain opt-out is honoured, no crash."""
    class DownJev:
        def decide(self, *a, **k):
            raise JevUnavailable("Jev returned HTTP 403: Key limit exceeded")

    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    sl_stub = StubSmartlead()
    sl = SmartleadClient(api_key="test-key", session=sl_stub)
    l6_send.push(cfg, conn, sl=sl)
    sl_stub.replies = {"anna@groothandel.example": "Sounds good, can you stop by our office on Tuesday?"}
    t = l6_send.sync(cfg, conn, sl=sl, jev=DownJev())
    assert t["unclassified"] == 1 and t["needs_human"] == 1 and "Jev 1.14 unavailable" in t["warnings"][0]
    assert "anna@groothandel.example" not in db.suppressed_values(conn, CLIENT, "email")
    sl_stub.replies = {"anna@groothandel.example": "Stop, thanks."}
    assert l6_send.sync(cfg, conn, sl=sl, jev=DownJev())["unsubscribed"] == 1
    assert "anna@groothandel.example" in db.suppressed_values(conn, CLIENT, "email")
    # nothing was stored as classified, so the reply is read properly once Jev is back
    sl_stub.replies = {"anna@groothandel.example": "Please remove me from your list."}
    assert l6_send.sync(cfg, conn, sl=sl, jev=JevClient(cfg.ai, session=StubJev()))["replies"] == 1


def test_sync_pauses_an_active_campaign_on_a_complaint(env):
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    sl_stub = StubSmartlead()
    sl = SmartleadClient(api_key="test-key", session=sl_stub)
    l6_send.push(cfg, conn, sl=sl)
    conn.execute("UPDATE campaigns SET status='ACTIVE'")
    conn.commit()
    sl_stub.replies = {"anna@groothandel.example": "This is spam. I will report you to the ACM."}
    jev_stub = StubJev()
    t = l6_send.sync(cfg, conn, sl=sl, jev=JevClient(cfg.ai, session=jev_stub))
    assert len(t["paused"]) == 1 and "complaint" in t["paused"][0]
    assert conn.execute("SELECT status FROM campaigns").fetchone()[0] == "PAUSED"
    assert "anna@groothandel.example" in db.suppressed_values(conn, CLIENT, "email")


def test_rehearsal_emails_only_the_seeds_and_cleans_up(env):
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    stub = StubSmartlead()
    sl = SmartleadClient(api_key="test-key", session=stub)
    r = l6_send.rehearse(cfg, conn, ["me@seed.example", "me2@seed.example"], sl=sl)
    assert r["seeds"] == 2 and r["days"] == [0, 1, 2, 3]
    assert {lead["email"] for lead in stub.leads_added} == {"me@seed.example", "me2@seed.example"}
    assert all("Anna" not in v for lead in stub.leads_added for v in lead["custom_fields"].values())
    assert l6_send.plan_push(cfg, conn).eligible["nl"][0]["email"] == "anna@groothandel.example"  # prospect untouched
    with pytest.raises(RuntimeError):
        l6_send.rehearse(cfg, conn, ["me@seed.example"], sl=sl)                        # one at a time
    out = l6_send.cleanup_rehearsal(cfg, conn, sl=sl)
    assert out["removed"] == 2
    assert conn.execute("SELECT COUNT(*) FROM campaigns").fetchone()[0] == 0


def test_latest_reply_cuts_gmail_quote_without_line_break():
    body = ("<div>Sounds interesting can we talk next week?</div><div>On Tue 17. Nov 2026 at 12:14, Mithun "
            "&lt;m@x.example&gt; wrote:<blockquote>Hello, I saw the vacancy &#39;stop&#39;</blockquote></div>")
    text, _ = l6_send.latest_reply([{"type": "SENT", "email_body": "Hi"}, {"type": "REPLY", "email_body": body}])
    assert text == "Sounds interesting can we talk next week?"
    text, _ = l6_send.latest_reply([{"type": "REPLY", "email_body": "stop\n\nOp di 17 nov 2026 schreef Mithun:\n> Hoi"}])
    assert text == "stop"



def test_new_leads_a_day_follow_each_regions_share_when_asked(env, monkeypatch):
    from gtm.layers.l6_send import PushPlan
    calls = []

    class SL:
        def email_accounts(self):
            return [{"id": 1, "from_email": "a@tmj-mail.example", "message_per_day": 15, "is_smtp_success": True,
                     "is_imap_success": True, "warmup_details": {"status": "ACTIVE"}}]
        def create_campaign(self, name): return 100 + len(calls)
        def save_sequences(self, *a): return {}
        def update_settings(self, *a): return {}
        def set_schedule(self, cid, schedule): calls.append(schedule["max_new_leads_per_day"]); return {}
        def link_email_accounts(self, *a): return {}
        def add_leads(self, *a): return {}

    cfg = load_client(CLIENT)
    sending = dict(l6_send.load_sending(cfg))
    sending["regions"] = {"aa": {"countries": ["NL"], "timezone": "Europe/Amsterdam"},
                          "bb": {"countries": ["BE"], "timezone": "Europe/Brussels"}}
    sending["mailbox_domains"], sending["split_daily_by_leads"] = ["tmj-mail.example"], True
    monkeypatch.setattr(l6_send, "load_sending", lambda c: sending)
    monkeypatch.setitem(cfg.limits.sending, "max_emails_per_day", 40)
    lead = lambda i: {"email": f"p{i}@x.example", "_contact_id": i, "_account_id": i, "_draft_id": i,
                      "_days": [0, 3, 7, 14]}
    plan = PushPlan(eligible={"aa": [lead(i) for i in range(30)], "bb": [lead(99)]}, held={})
    try:
        l6_send.push(cfg, db.connect(), sl=SL(), plan=plan)
    except Exception:
        pass                                   # later bookkeeping may need real rows; the schedule is what we test
    assert calls[:2] == [10, 1]                # 40 a day / 4 emails = 10 new leads: 30 of 31 leads -> 10, 1 of 31 -> 1


def test_a_new_campaign_that_briefly_reads_as_not_found_is_retried(monkeypatch):
    monkeypatch.setattr("gtm.sources.smartlead.time.sleep", lambda s: None)

    class Lagging:
        def __init__(self, misses):
            self.misses, self.calls = misses, 0

        def request(self, method, url, params=None, json=None, timeout=None):
            self.calls += 1
            if self.calls <= self.misses:
                return Resp(404, {"error": "Campaign not found - Invalid campaign_id."})
            return Resp(200, {"ok": True})

    lag = Lagging(misses=2)
    assert SmartleadClient(api_key="test-key", session=lag).set_schedule(901, {"timezone": "Europe/London"}) == {"ok": True}
    assert lag.calls == 3
    # A campaign that stays missing still stops, after the retries
    gone = Lagging(misses=99)
    with pytest.raises(SmartleadError, match="404"):
        SmartleadClient(api_key="test-key", session=gone, retries=3).set_schedule(901, {})
    assert gone.calls == 4


def test_latest_reply_cuts_dutch_outlook_quote():
    body = ("Please for hr ; contact the office. Met vriendelijke groet, Marc Van: Mithun Mendez <m@x.example> "
            "Verzonden: dinsdag 1 december 2026 09:03 Aan: Marc Onderwerp: admin work Hello Marc, I saw")
    text, _ = l6_send.latest_reply([{"type": "REPLY", "email_body": body}])
    assert text.endswith("Marc") and "Verzonden" not in text and "Hello Marc" not in text


def test_mailbox_health_unlinks_weak_mailboxes_relinks_healthy_and_keeps_the_last(env):
    """The Marble Jar D32: a linked mailbox below the warm-up rule leaves the campaign and keeps warming up;
    a mailbox that passes again comes back; the last mailbox is never removed."""
    def box(i, rep):
        return {"id": i, "from_email": f"m{i}@tmj-mail.example", "message_per_day": 15, "is_smtp_success": True,
                "is_imap_success": True, "warmup_details": {"status": "ACTIVE", "warmup_reputation": f"{rep}%"}}

    class SL:
        def __init__(self, boxes, linked):
            self.boxes, self.linked, self.calls = boxes, set(linked), []
        def email_accounts(self): return self.boxes
        def campaign_email_accounts(self, cid): return [b for b in self.boxes if b["id"] in self.linked]
        def link_email_accounts(self, cid, ids): self.calls.append(("link", ids)); self.linked |= set(ids)
        def unlink_email_accounts(self, cid, ids): self.calls.append(("unlink", ids)); self.linked -= set(ids)

    cfg = load_client(CLIENT)
    sending = {"mailbox_domains": ["tmj-mail.example"], "min_warmup_reputation": 95, "mailbox_health": True}
    camp = {"name": "TMJ | NL", "smartlead_id": 7}
    sl, t = SL([box(1, 98), box(2, 87), box(3, 92), box(4, 96)], linked=[1, 2, 3]), {}
    l6_send._mailbox_health(cfg, sending, camp, sl, t)
    assert sl.calls == [("link", [4]), ("unlink", [2, 3])] and sl.linked == {1, 4}
    assert t["mailboxes_unlinked"] == ["tmj-mail.example", "tmj-mail.example"]

    sl, t = SL([box(1, 80)], linked=[1]), {}
    l6_send._mailbox_health(cfg, sending, camp, sl, t)
    assert sl.calls == [] and sl.linked == {1} and "none unlinked" in t["warnings"][0]


class CountingSmartlead:
    """Smartlead's per-campaign counts and status changes, for auto_pause."""

    def __init__(self, emailed):
        self.emailed, self.status = emailed, {}

    def campaign_analytics(self, campaign_id):
        return {"unique_sent_count": str(self.emailed[campaign_id])}

    def set_status(self, campaign_id, status):
        self.status[campaign_id] = status


def _two_campaigns_with_bounces(conn, bounced_uk=2, pushed_us=1):
    for region, sl_id in (("uk", 101), ("us", 102)):
        conn.execute("INSERT INTO campaigns(client, region, smartlead_id, name, timezone, status, created_at)"
                     " VALUES (?,?,?,?,?,?,?)", (CLIENT, region, sl_id, f"T | {region.upper()}", "UTC", "ACTIVE", "t"))
    ids = {r["region"]: r["id"] for r in conn.execute("SELECT id, region FROM campaigns")}
    for i in range(bounced_uk + pushed_us):
        acc = _approved(conn, f"Co {i}", "GB", f"P{i}", f"p{i}@co{i}.example")
        contact = conn.execute("SELECT id FROM contacts WHERE account_id=?", (acc,)).fetchone()[0]
        draft = conn.execute("SELECT id FROM drafts WHERE contact_id=?", (contact,)).fetchone()[0]
        region, status = ("uk", "bounced") if i < bounced_uk else ("us", "pushed")
        conn.execute("INSERT INTO outbound(contact_id, client, account_id, draft_id, campaign_id, status, pushed_at)"
                     " VALUES (?,?,?,?,?,?,?)", (contact, CLIENT, acc, draft, ids[region], status, "t"))
    conn.commit()
    return ids


def _judged(conn):
    return [(c, 0) for c in conn.execute("SELECT * FROM campaigns ORDER BY id").fetchall()]


def test_auto_pause_counts_people_emailed_across_the_clients_campaigns(env):
    conn = db.connect()
    _two_campaigns_with_bounces(conn)                      # 2 bounces, both in the small UK campaign
    sl = CountingSmartlead({101: 8, 102: 16})               # 24 people emailed in all

    totals = {"paused": []}                                 # default rule: leads uploaded, one campaign at a time
    l6_send.auto_pause(conn, sl, {"max_bounce_rate": 0.03, "min_sent": 20}, _judged(conn), totals)
    assert totals["paused"] == [] and sl.status == {}       # the blind spot: 2 uploaded leads never reach 20

    rule = {"max_bounce_rate": 0.03, "min_sent": 20, "count": "emailed", "scope": "client"}
    l6_send.auto_pause(conn, sl, rule, _judged(conn), totals)
    assert sl.status == {101: "PAUSED", 102: "PAUSED"}      # 2/24 emailed, shared mailboxes: both stop
    assert "bounce rate 2/24 emailed" in totals["paused"][0]
    assert {r[0] for r in conn.execute("SELECT status FROM campaigns")} == {"PAUSED"}


def test_auto_pause_waits_for_enough_people_and_skips_when_counts_are_missing(env):
    conn = db.connect()
    _two_campaigns_with_bounces(conn)
    rule = {"max_bounce_rate": 0.03, "min_sent": 20, "count": "emailed", "scope": "client"}
    totals = {"paused": []}
    l6_send.auto_pause(conn, CountingSmartlead({101: 8, 102: 10}), rule, _judged(conn), totals)
    assert totals["paused"] == []                           # 18 people emailed: too few to judge

    class Down(CountingSmartlead):
        def campaign_analytics(self, campaign_id):
            raise SmartleadError("Smartlead GET /analytics -> 500")
    sl = Down({})
    l6_send.auto_pause(conn, sl, rule, _judged(conn), totals)
    assert sl.status == {} and len(totals["warnings"]) == 2   # no numbers, no pause, said so


def test_a_restarted_campaign_is_judged_on_what_is_sent_after_the_restart(env):
    cfg = load_client(CLIENT)
    conn = db.connect()
    _two_campaigns_with_bounces(conn)
    rule = {"max_bounce_rate": 0.03, "min_sent": 20, "count": "emailed", "scope": "client"}
    sl = CountingSmartlead({101: 8, 102: 16})
    l6_send.auto_pause(conn, sl, rule, _judged(conn), {"paused": []})
    l6_send.start(cfg, conn, "uk", sl=sl)                   # the person restarts both after looking
    l6_send.start(cfg, conn, "us", sl=sl)
    assert conn.execute("SELECT pause_base_sent, pause_base_bounced FROM campaigns WHERE region='uk'").fetchone()[:] \
        == (8, 2)

    sl.emailed = {101: 18, 102: 30}                          # 24 more people, no new bounce: keeps sending
    totals = {"paused": []}
    l6_send.auto_pause(conn, sl, rule, _judged(conn), totals)
    assert totals["paused"] == []

    us = conn.execute("SELECT id FROM campaigns WHERE region='us'").fetchone()[0]
    conn.execute("UPDATE outbound SET status='bounced' WHERE campaign_id=?", (us,))   # one new bounce: 1/24
    conn.commit()
    l6_send.auto_pause(conn, sl, rule, _judged(conn), totals)
    assert "bounce rate 1/24 emailed" in totals["paused"][0]


def test_a_delivery_failure_notice_is_a_bounce_not_a_reply(env):
    """Found 2026-12-23: a "could not be delivered" notice had been counted as a wrong-person reply."""
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Groothandel BV", "NL", "Anna", "anna@groothandel.example")
    sl_stub = StubSmartlead()
    sl = SmartleadClient(api_key="test-key", session=sl_stub)
    l6_send.push(cfg, conn, sl=sl)
    sl_stub.replies = {"anna@groothandel.example": "Uw bericht kan niet worden bezorgd. Het e-mailadres is niet gevonden."}
    jev_stub = StubJev()
    t = l6_send.sync(cfg, conn, sl=sl, jev=JevClient(cfg.ai, session=jev_stub))
    assert t["replies"] == 0 and t["bounced"] == 1 and jev_stub.bodies == []
    assert "anna@groothandel.example" in db.suppressed_values(conn, CLIENT, "email")
    assert conn.execute("SELECT status FROM outbound").fetchone()[0] == "bounced"


def test_held_industries_and_persona_order(env):
    path = env / "sending.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data.update({"hold_industries": ["Construction"], "persona_order": ["operations", "finance"]})
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Bouw BV", "NL", "Anna", "anna@bouw.example")
    _approved(conn, "Een BV", "NL", "Bram", "bram@een.example")
    _approved(conn, "Twee BV", "NL", "Cas", "cas@twee.example")
    conn.execute("UPDATE accounts SET industry='Construction' WHERE name='Bouw BV'")
    conn.execute("UPDATE contacts SET persona='finance' WHERE first_name='Bram'")
    conn.execute("UPDATE contacts SET persona='operations' WHERE first_name='Cas'")
    plan = l6_send.plan_push(cfg, conn)
    assert [lead["email"] for lead in plan.eligible["nl"]] == ["cas@twee.example", "bram@een.example"]
    assert plan.held == {"industry_held": 1}


def test_a_held_region_is_never_uploaded(env):
    path = env / "sending.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["hold_regions"] = ["uk_ie"]
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    cfg = load_client(CLIENT)
    conn = db.connect()
    _approved(conn, "Een BV", "NL", "Bram", "bram@een.example")
    _approved(conn, "Two Ltd", "GB", "Kate", "kate@two.example")
    plan = l6_send.plan_push(cfg, conn)
    assert set(plan.eligible) == {"nl"} and plan.held == {"region_held:uk_ie": 1}
