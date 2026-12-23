"""Smartlead REST API (https://server.smartlead.ai/api/v1).

The key goes in the URL (?api_key=...), so a cloud proxy cannot add it as a header: run Layer 6
where SMARTLEAD_API_KEY is set for real (for example a laptop with .env). The key is never logged
and is scrubbed from every error message. 429 and 5xx responses are retried with backoff.

The public docs disagree on POST vs PATCH for /status and /settings; the client tries the
documented method and falls back to the other on 404/405.
"""

from __future__ import annotations

import os
import re
import time

import requests

API = "https://server.smartlead.ai/api/v1"


class SmartleadError(RuntimeError):
    pass


def scrub(text: str) -> str:
    return re.sub(r"(api_key=)[^&\s\"']+", r"\1[redacted]", text)


class SmartleadClient:
    def __init__(self, api_key: str | None = None, session: requests.Session | None = None,
                 retries: int = 3, backoff_secs: float = 2.0):
        key = api_key or os.environ.get("SMARTLEAD_API_KEY")
        if not key or key == "proxy-injected":
            raise SmartleadError("SMARTLEAD_API_KEY is not set. Smartlead takes the key in the URL, so run "
                                 "Layer 6 where the real key is in .env (the cloud proxy cannot add it).")
        self.key = key
        self.http = session or requests.Session()
        self.retries, self.backoff = retries, backoff_secs

    def _req(self, method: str, path: str, json=None, params=None, alt_method: str | None = None):
        query = {"api_key": self.key, **(params or {})}
        attempt = 0
        while True:
            try:
                resp = self.http.request(method, f"{API}{path}", params=query, json=json, timeout=60)
            except requests.RequestException as exc:
                raise SmartleadError(f"Smartlead {method} {path} failed: {type(exc).__name__}") from None
            if resp.status_code in (404, 405) and alt_method:
                method, alt_method = alt_method, None
                continue
            # A campaign made seconds ago can briefly read as "Campaign not found" (seen 2026-11-30 on two new
            # campaigns, on the first and third set-up call): wait and retry like a rate limit.
            new_campaign_lag = resp.status_code == 404 and "campaign not found" in (resp.text or "").lower()
            if (resp.status_code in (429, 500, 502, 503) or new_campaign_lag) and attempt < self.retries:
                attempt += 1
                time.sleep(self.backoff * 2 ** (attempt - 1))
                continue
            if resp.status_code >= 400:
                raise SmartleadError(f"Smartlead {method} {path} -> {resp.status_code}: {scrub(resp.text[:300])}")
            if not resp.text:
                return {}
            try:
                return resp.json()
            except ValueError:
                return {"text": resp.text[:300]}   # e.g. reply-email-thread answers in plain text when queued

    # campaigns
    def create_campaign(self, name: str) -> int:
        data = self._req("POST", "/campaigns/create", json={"name": name})
        cid = (data.get("campaign") or {}).get("id") or data.get("id")
        if not cid:
            raise SmartleadError("Smartlead did not return a campaign id.")
        return int(cid)

    def save_sequences(self, campaign_id: int, sequences: list[dict]) -> dict:
        return self._req("POST", f"/campaigns/{campaign_id}/sequences", json={"sequences": sequences})

    def set_schedule(self, campaign_id: int, schedule: dict) -> dict:
        return self._req("POST", f"/campaigns/{campaign_id}/schedule", json=schedule)

    def update_settings(self, campaign_id: int, settings: dict) -> dict:
        return self._req("PATCH", f"/campaigns/{campaign_id}/settings", json=settings, alt_method="POST")

    def set_status(self, campaign_id: int, status: str) -> dict:
        return self._req("POST", f"/campaigns/{campaign_id}/status", json={"status": status}, alt_method="PATCH")

    def link_email_accounts(self, campaign_id: int, account_ids: list[int]) -> dict:
        return self._req("POST", f"/campaigns/{campaign_id}/email-accounts", json={"email_account_ids": account_ids})

    def unlink_email_accounts(self, campaign_id: int, account_ids: list[int]) -> dict:
        return self._req("DELETE", f"/campaigns/{campaign_id}/email-accounts", json={"email_account_ids": account_ids})

    def campaign_email_accounts(self, campaign_id: int) -> list[dict]:
        data = self._req("GET", f"/campaigns/{campaign_id}/email-accounts")
        return data if isinstance(data, list) else data.get("data") or []

    def campaign_analytics(self, campaign_id: int) -> dict:
        """Counts for one campaign (sent_count, unique_sent_count, reply_count, bounce_count, ...)."""
        return self._req("GET", f"/campaigns/{campaign_id}/analytics")

    def campaigns(self) -> list[dict]:
        """Every campaign in the account: [{id, name, status, created_at, ...}]."""
        data = self._req("GET", "/campaigns")
        return data if isinstance(data, list) else data.get("data", data.get("campaigns", []))

    # email accounts
    def email_accounts(self) -> list[dict]:
        data = self._req("GET", "/email-accounts", params={"limit": 100})
        return data if isinstance(data, list) else data.get("data", data.get("email_accounts", []))

    # leads
    def set_mailbox_limit(self, account_id: int, per_day: int) -> dict:
        return self._req("POST", f"/email-accounts/{account_id}", json={"max_email_per_day": per_day})

    def update_lead(self, campaign_id: int, lead_id: int, lead: dict) -> dict:
        return self._req("POST", f"/campaigns/{campaign_id}/leads/{lead_id}", json=lead)

    def pause_lead(self, campaign_id: int, lead_id: int) -> dict:
        return self._req("POST", f"/campaigns/{campaign_id}/leads/{lead_id}/pause")

    def resume_lead(self, campaign_id: int, lead_id: int) -> dict:
        return self._req("POST", f"/campaigns/{campaign_id}/leads/{lead_id}/resume", json={"resume_lead_with_delay_days": 0})

    def emailed_addresses(self, campaign_id: int) -> set[str]:
        """Addresses this campaign has sent at least one email to, from Smartlead's own send log."""
        out, offset = set(), 0
        while True:
            page = self._req("GET", f"/campaigns/{campaign_id}/statistics", params={"offset": offset, "limit": 500})
            rows = page.get("data", []) if isinstance(page, dict) else page
            out |= {str(r.get("lead_email", "")).lower() for r in rows if r.get("sent_time")}
            if len(rows) < 500:
                return out
            offset += 500

    def add_leads(self, campaign_id: int, leads: list[dict]) -> dict:
        if len(leads) > 400:
            raise SmartleadError("At most 400 leads per import.")
        return self._req("POST", f"/campaigns/{campaign_id}/leads", json={
            "lead_list": leads,
            "settings": {"ignore_global_block_list": False, "ignore_unsubscribe_list": False,
                         "ignore_duplicate_leads_in_other_campaign": False}})

    def leads(self, campaign_id: int, **filters) -> list[dict]:
        out, offset = [], 0
        while True:
            page = self._req("GET", f"/campaigns/{campaign_id}/leads",
                             params={"offset": offset, "limit": 100, **filters})
            items = page.get("data", page.get("leads", [])) if isinstance(page, dict) else page
            out.extend(items)
            if len(items) < 100:
                return out
            offset += 100

    def message_history(self, campaign_id: int, lead_id: int) -> list[dict]:
        for path in (f"/campaigns/{campaign_id}/leads/{lead_id}/message-history",
                     f"/campaigns/{campaign_id}/leads/{lead_id}/activity"):
            try:
                data = self._req("GET", path)
            except SmartleadError as exc:
                if "-> 404" in str(exc):
                    continue
                raise
            if isinstance(data, list):
                return data
            return data.get("history") or data.get("events") or data.get("data") or []
        return []

    def reply_in_thread(self, campaign_id, stats_id: str, body_html: str, to_email: str | None = None,
                        cc: str | None = None, reply_message_id: str | None = None,
                        reply_time: str | None = None) -> dict:
        """Reply inside a lead's thread (api-reference/campaigns/reply-email-thread); `to_email` may be
        another person (a referral), with `cc` for the person who referred."""
        body = {"email_stats_id": stats_id, "email_body": body_html, "add_signature": False}
        for k, v in (("to_email", to_email), ("cc", cc), ("reply_message_id", reply_message_id),
                     ("reply_email_time", reply_time)):
            if v:
                body[k] = v
        return self._req("POST", f"/campaigns/{campaign_id}/reply-email-thread", json=body)

    def unsubscribe_lead(self, lead_id) -> dict:
        """Unsubscribe a lead from every current and future campaign in the account
        (api-reference/leads/unsubscribe; the old /leads/block-list path does not exist, found 2026-11-19)."""
        return self._req("POST", f"/leads/{lead_id}/unsubscribe")
