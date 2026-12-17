"""CLI.

  python -m flathunt run [--pages N] [--details N] [--drafts N]   scrape, enrich, score, digest
  python -m flathunt status <id> <status> [--note TEXT]            track outreach
  python -m flathunt list [--status contacted]                     show tracked listings
  python -m flathunt ad                                            print the "wanted" ad texts
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from . import config, drafts, llm, report
from .enrich import Enricher
from .http import Client
from .score import medians, score
from .sources import browser, facebook, housinganywhere, kleinanzeigen, mrlodge, ohnemakler, wggesucht, wunderflats
from .store import STATUSES, Store

SOURCES = {"wggesucht": wggesucht, "kleinanzeigen": kleinanzeigen, "ohnemakler": ohnemakler,
           "wunderflats": wunderflats, "housinganywhere": housinganywhere, "mrlodge": mrlodge}
DETAIL = {"wg-gesucht": wggesucht, "kleinanzeigen": kleinanzeigen, "ohne-makler": ohnemakler}


def log(msg: str):
    print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", file=sys.stderr, flush=True)


def prefilter(it: dict, cfg: dict) -> bool:
    """Cheap checks before spending requests on detail pages and routing."""
    s = cfg["search"]
    kind = it.get("kind") if it.get("kind") in s["max_rent"] else "studio"
    if it.get("kind") == "house" or it.get("is_wanted_ad") or it.get("for_sale") or it.get("elsewhere"):
        return False
    rent = it.get("rent")
    if rent and rent > s["max_rent"][kind] * (1.0 if it.get("rent_basis") == "warm" else 0.95):
        return False
    if it.get("avail_from") and dt.date.fromisoformat(it["avail_from"]) > s["latest_move_in"]:
        return False
    return True


def cmd_run(args, cfg):
    if not cfg.get("work", {}).get("lat"):
        log("no work location in profile.local.yaml: commute will be unknown")
    st = Store(cfg["_data_dir"] / "flathunt.db")
    cl = Client()
    found = []
    for name, mod in SOURCES.items():
        if args.no_scrape or not cfg["sources"].get(name, {}).get("enabled"):
            continue
        if args.pages:
            cfg["sources"][name]["pages"] = args.pages
        got = mod.search(cl, cfg)
        log(f"{name}: {len(got)} listings")
        found += got
    if args.facebook_json:
        got = facebook.load(args.facebook_json)
        log(f"facebook: {len(got)} posts from {args.facebook_json}")
        found += got
    new_ids = {it["id"] for it in found if st.upsert(it)}
    st.commit()
    log(f"{len(new_ids)} new")

    en = Enricher(cl, st, cfg)
    reader = llm.Reader(st, cfg)
    near_enough = cfg["search"]["max_commute_min"] + 8
    found_ids = {it["id"] for it in found}

    def needs_work(c):
        if c.get("commute_note") == "too far to route":
            return False
        if c["id"] in found_ids or c.get("commute_min") is None or not c.get("detail_done"):
            return True
        codes = {a["code"] for a in cfg["search"].get("airports") or []}
        if c["commute_min"] <= near_enough and not codes <= set(c.get("airports") or {}):
            return True
        if c["commute_min"] <= near_enough and c.get("lat") is not None and "sbahn_m" not in c:
            return True
        return reader.enabled and c.get("llm_key") != reader.key(c) and c["commute_min"] <= near_enough

    candidates = [c for c in st.active() if prefilter(c, cfg) and needs_work(c)]
    details_left = args.details
    log(f"{len(candidates)} candidates to enrich")
    for n, it in enumerate(candidates, 1):
        if n % 25 == 0:
            log(f"enriched {n}/{len(candidates)}")
        if it.get("geo_precision") is None or not it.get("lat"):
            en.geocode(it)
        crow = en.crow_km(it)
        plausible = crow is None or crow <= cfg["search"]["max_crow_km"]
        if plausible and not it.get("detail_done") and details_left > 0 and it["source"] in DETAIL:
            extra = DETAIL[it["source"]].detail(cl, it)
            details_left -= 1
            if extra and (extra.get("details_map") or it["source"] != "kleinanzeigen"):
                better_address = (extra.get("street") and extra["street"] != it.get("street")) or (extra.get("postcode") and not it.get("postcode"))
                it.update(extra)
                it["detail_done"] = True
                if it["source"] == "kleinanzeigen" and it.get("kind") != "wg" and it.get("rooms"):
                    it["kind"] = "studio" if it["rooms"] < 2 else "flat"
                if better_address:
                    en.geocode(it)
        en.commute(it)
        cm = it.get("commute_min")
        if cm is not None and cm <= near_enough:
            en.supermarkets(it)
            en.airports(it)
            en.sbahn(it)
        if plausible and (cm is None or cm <= near_enough) and (it.get("detail_done") or it["source"] not in DETAIL):
            llm.apply(it, reader.read(it))
        st.save(it)
        st.commit()

    if reader.enabled:
        log(f"LLM: {reader.calls} listings read, ${reader.spent:.3f}")
    active = st.active()
    med = medians(active)
    ranked, rejected = [], []
    for it in active:
        res = score(it, cfg, med)
        it.update(res)
        st.save({k: v for k, v in it.items() if k not in ("first_seen", "last_seen", "score", "status", "note")}, res["score"])
        dropped = res["rejects"] or not prefilter(it, cfg) or it.get("status") in ("ignored", "rejected")
        (rejected if dropped else ranked).append(it)
    st.commit()
    ranked.sort(key=lambda x: -x["score"])

    out_drafts = {}
    if cfg["_has_profile"]:
        ddir = cfg["_out_dir"] / "drafts"
        ddir.mkdir(exist_ok=True)
        redo = [x for x in ranked if args.redraft and x["status"] == "drafted"]
        for it in redo + [x for x in ranked if x["status"] == "new"][: args.drafts]:
            text = drafts.render(it, cfg)
            out_drafts[it["id"]] = text
            (ddir / f"{it['id'].replace(':', '_')}.txt").write_text(f"{it['url']}\n\n{text}")
            st.set_status(it["id"], "drafted")
            it["status"] = "drafted"
    else:
        log("no profile.local.yaml: skipping reply drafts")

    stats = {"scanned": len(found), "new": len(new_ids)}
    md = report.digest(ranked, rejected, new_ids, out_drafts, stats)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    (cfg["_out_dir"] / f"digest-{stamp}.md").write_text(md)
    (cfg["_out_dir"] / "latest.md").write_text(md)
    keep = ("id", "score", "kind", "rent_warm", "size_m2", "district", "postcode", "street", "commute_min", "commute_pt",
            "commute_bike", "airports", "walk_to_stop", "first_stop", "sbahn_m", "sbahn_station", "supermarkets_600m", "avail_from", "avail_to", "url", "title",
            "flags", "plus", "highlights", "anmeldung", "parts", "online_hours", "status", "provider", "source")
    (cfg["_out_dir"] / "latest.json").write_text(json.dumps([{k: it.get(k) for k in keep} for it in ranked], ensure_ascii=False, indent=1))
    log(f"{len(ranked)} ranked, {len(rejected)} rejected -> {cfg['_out_dir'] / 'latest.md'}")
    log(f"send list -> {write_outreach(cfg, st, ranked)}")
    for it in ranked[:10]:
        print(f"{it['score']:5.1f}  {it.get('kind'):6} {it.get('rent_warm')}EUR  {it.get('commute_min')}min  {(it.get('district') or '')[:24]:24} {it['url']}")


def write_outreach(cfg, st, ranked=None):
    """out/outreach.md: drafted listings that still pass the filters, best first, with their messages."""
    if ranked is None:
        ranked = [it for it in st.active() if not it.get("rejects") and prefilter(it, cfg)
                  and it.get("status") not in ("ignored", "rejected")]
    ids = {x["id"] for x in ranked}
    items = ranked + [x for x in st.by_status(report.SENT) if x["id"] not in ids]
    ddir = cfg["_out_dir"] / "drafts"
    texts = {}
    for it in items:
        if it.get("status") != "drafted":
            continue
        f = ddir / f"{it['id'].replace(':', '_')}.txt"
        if f.exists():
            texts[it["id"]] = f.read_text().split("\n\n", 1)[-1]
        elif cfg["_has_profile"]:
            texts[it["id"]] = drafts.render(it, cfg)
    path = cfg["_out_dir"] / "outreach.md"
    path.write_text(report.outreach(items, texts))
    return path


def cmd_outreach(args, cfg):
    print(write_outreach(cfg, Store(cfg["_data_dir"] / "flathunt.db")))


def cmd_status(args, cfg):
    st = Store(cfg["_data_dir"] / "flathunt.db")
    st.set_status(args.id, args.status, args.note)
    print(f"{args.id} -> {args.status}")


def cmd_list(args, cfg):
    st = Store(cfg["_data_dir"] / "flathunt.db")
    rows = st.by_status(tuple(args.status.split(","))) if args.status else st.active()
    for it in sorted(rows, key=lambda x: -(x.get("score") or 0)):
        print(f"{it.get('score') or 0:5.1f}  {it['status']:9} {it['id']:18} {it.get('rent_warm')}EUR {it.get('commute_min')}min  {it['url']}")


# what the laptop session may report, and the status each result moves a listing to
RESULTS = {"sent": "contacted", "replied": "replied", "viewing": "viewing", "applied": "applied",
           "won": "won", "rejected": "rejected", "gone": "ignored"}
ORDER = ("new", "drafted", "contacted", "replied", "viewing", "applied", "won")


def cmd_sent(args, cfg):
    """Apply the log the laptop session keeps in the private repo (one JSON object per line):
    {"id": ..., "result": "sent" | "replied" | "viewing" | "rejected" | "gone" | "skipped", "at": ..., "note": ...}.
    Listings only move forward: a later line never undoes an earlier one."""
    path = Path(args.file)
    if not path.exists():
        print(f"no send log at {path}")
        return
    st = Store(cfg["_data_dir"] / "flathunt.db")
    moved = 0
    for line in path.read_text().splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict) or not isinstance(e.get("id"), str) or e.get("result") not in RESULTS:
            continue
        it = st.get(e["id"])
        if not it or it["status"] not in ORDER:
            continue  # unknown, or already rejected / ignored
        to = RESULTS[e["result"]]
        if to in ORDER and ORDER.index(to) <= ORDER.index(it["status"]):
            continue
        if e["result"] == "gone" and it["status"] not in ("new", "drafted"):
            continue
        note = e["result"] if e["result"] != "gone" else "offline when the send round opened it"
        note = " ".join(str(x) for x in (note, e.get("at") or "", e.get("note") or "") if x)[:300]
        st.set_status(it["id"], to, note)
        moved += 1
    st.commit()
    print(f"send log: {moved} listings updated")


def cmd_found(args, cfg):
    """Load listings the laptop session found in Sid's browser (found.jsonl in the private repo)."""
    path = Path(args.file)
    if not path.exists():
        print(f"no found log at {path}")
        return
    st = Store(cfg["_data_dir"] / "flathunt.db")
    items = browser.load(path)
    new = sum(st.upsert(it, it["seen_at"]) for it in items)
    st.commit()
    print(f"found log: {len(items)} recent listings, {new} new")


def cmd_messages(args, cfg):
    """The ready-made messages, for listings the laptop session contacts before the next run."""
    Path(args.file).parent.mkdir(parents=True, exist_ok=True)
    Path(args.file).write_text(drafts.generic(cfg))
    print(f"messages: {args.file}")


def cmd_state(args, cfg):
    st = Store(cfg["_data_dir"] / "flathunt.db")
    res = st.export_state(args.folder) if args.action == "export" else st.import_state(args.folder)
    print(f"{args.action}: {res['listings']} listings, {res['cache']} cache entries ({args.folder})")


def main():
    ap = argparse.ArgumentParser(prog="flathunt")
    ap.add_argument("--config")
    ap.add_argument("--profile")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--pages", type=int, help="result pages per search (default from config)")
    r.add_argument("--details", type=int, default=80, help="max listing pages to open this run")
    r.add_argument("--drafts", type=int, default=5, help="replies to draft for the best new listings")
    r.add_argument("--facebook-json", help="posts saved from the Firecrawl facebook/group-posts provider")
    r.add_argument("--no-scrape", action="store_true", help="skip WG-Gesucht and Kleinanzeigen (rescore, or Facebook only)")
    r.add_argument("--redraft", action="store_true", help="also rewrite drafts that are not sent yet (status drafted)")
    s = sub.add_parser("status")
    s.add_argument("id")
    s.add_argument("status", choices=STATUSES)
    s.add_argument("--note")
    lst = sub.add_parser("list")
    lst.add_argument("--status")
    sub.add_parser("ad")
    sub.add_parser("outreach", help="rewrite out/outreach.md (send list) from the database, without scraping")
    sn = sub.add_parser("sent", help="apply the laptop's send log (sent.jsonl): contacted, replied, viewing ...")
    sn.add_argument("file")
    fd = sub.add_parser("found", help="load listings the laptop found in the browser (found.jsonl)")
    fd.add_argument("file")
    ms = sub.add_parser("messages", help="write the ready-made messages for the laptop session")
    ms.add_argument("file")
    sp = sub.add_parser("state", help="export or import the database as text (for a private git repo)")
    sp.add_argument("action", choices=("export", "import"))
    sp.add_argument("folder")
    args = ap.parse_args()
    cfg = config.load(args.config, args.profile)
    if args.cmd == "run":
        cmd_run(args, cfg)
    elif args.cmd == "status":
        cmd_status(args, cfg)
    elif args.cmd == "list":
        cmd_list(args, cfg)
    elif args.cmd == "outreach":
        cmd_outreach(args, cfg)
    elif args.cmd == "sent":
        cmd_sent(args, cfg)
    elif args.cmd == "found":
        cmd_found(args, cfg)
    elif args.cmd == "messages":
        cmd_messages(args, cfg)
    elif args.cmd == "ad":
        print(drafts.wanted_ad(cfg))
    elif args.cmd == "state":
        cmd_state(args, cfg)


if __name__ == "__main__":
    main()
