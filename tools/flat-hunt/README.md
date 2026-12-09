# flat-hunt

Finds rental listings, works out the real door-to-door commute for each one, scores them, and drafts a reply for the best new ones. You review each draft and send it yourself.

```
scrape  ->  enrich  ->  score  ->  digest + drafts  ->  you send  ->  track status
```

| Stage | What happens | Source |
|---|---|---|
| Scrape | Newest WG rooms, 1-room and larger flats | WG-Gesucht (Munich, Germering), Kleinanzeigen (Germering +10 km, Munich), Facebook groups (via Firecrawl) |
| Detail | Opens the listing page: warm rent, deposit, dates, address, flatmate wishes, full text | same sites |
| Geocode | Street or postcode to coordinates | OpenStreetMap Nominatim |
| Commute | Door-to-door public transport time for a Monday 08:00 departure, plus an estimate with a bike parked at the work-side station | MVG journey planner |
| Daily life | Supermarkets within 600 m, walk to the first stop | Nominatim, MVG |
| Airport | Airport S-Bahn station to the home, Monday 08:00 | MVG journey planner |
| Read | For listings within reach: warm rent, move-in date, Anmeldung, who may apply, wanted ads, scam signals, highlights, one personal sentence for the reply | Claude Haiku 5.5 via OpenRouter |
| Score | 0–100 with hard filters and scam flags (below) | `config.yaml` |
| Output | `out/outreach.md` send list (best drafted listings, links, German message to copy; `python -m flathunt outreach` rebuilds it), `out/latest.md` digest, `out/latest.json`, `out/drafts/*.txt` | local only |

## Setup

```bash
pip install requests beautifulsoup4 lxml pyyaml
cp profile.example.yaml profile.local.yaml   # then fill in: name, job, work location, budget
python -m flathunt run
```

`profile.local.yaml`, `data/` and `out/` are gitignored. Keep it that way: this repository is public.

## Commands

```bash
python -m flathunt run                       # scrape, score, write the digest, draft up to 5 replies
python -m flathunt run --pages 8 --details 80   # deeper backfill
python -m flathunt status wgg:14468854 contacted --note "sent 9:10"
python -m flathunt list --status contacted,viewing
python -m flathunt ad                        # "wanted" ad texts for WG-Gesucht, Kleinanzeigen, Facebook groups
```

Statuses: `new → drafted → contacted → replied → viewing → applied → won`, or `rejected` / `ignored`.

## Scoring

| Part | Points | Full points when |
|---|---|---|
| Commute | 30 | door to door ≤ `target_commute_min` (25); zero at `max_commute_min` (40) |
| Airport | 10 | airport S-Bahn station to home ≤ `target_airport_min` (50); zero at `max_airport_min` (80) |
| Price | 20 | warm rent ≤ 65 % of the budget for that type; zero at the budget |
| Area | 5 | area character from `config.yaml → areas` (lively, shops, people around) |
| Daily life | 10 | ≤ 5 min walk to the first stop and 2+ supermarkets within 600 m |
| Fit | 15 | own 1–1.5 room flat > WG room > 2+ rooms; furnished, small WG and "for weekly commuters" get a bonus |
| Timing | 10 | free between `earliest_move_in` and `latest_move_in` |

Hard rejects: over budget, commute over the limit, free too late, sublet shorter than `min_months`, too small, women only, flatmate age range that excludes you, "no Anmeldung", swap offers, wanted ads.

Scam flags (−35 points, shown in Notes): payment by Western Union or "Airbnb", keys by post, landlord abroad, deposit before viewing, rent per m² under 55 % of the median for that type, Kleinanzeigen accounts younger than 30 days. Never pay anything before you have seen the flat and signed a contract.

## The LLM step

The HTML parsers read the fixed fields. Free text ("ab Mitte Januar bezugsfrei", "KVR not possible",
"nur an Studentinnen") is read by a small LLM through OpenRouter (`flathunt/llm.py`):

- Only listings within reach are read (commute at most `max_commute_min` + 8), after the detail page.
- Parsed HTML fields win; the LLM fills gaps (warm rent, dates) and adds rejects (wanted ad, women or
  students only, no Anmeldung) and scam flags.
- Its one sentence about the listing opens each reply draft, so the landlord sees you read the ad.
- Only the listing text is sent, with phone numbers and e-mail addresses masked. Nothing from
  `profile.local.yaml` is sent.
- Cost: about $0.0004 per listing with `anthropic/claude-haiku-5.5` (reasoning off). Results are cached
  per listing text. `llm.max_per_run` and `llm.max_usd_per_run` cap each run.
- Key: in a Claude Code cloud session the proxy adds it; elsewhere set `OPENROUTER_API_KEY`.
  `FLATHUNT_LLM=0` turns the step off.

## Why it drafts replies but does not send them

WG-Gesucht's robots.txt disallows its message-sending page, and both sites ban accounts that message automatically. In Munich a flat gets dozens of replies within hours, so what wins is a fast, specific, personal message. The pipeline does the finding, ranking and first draft. You add one personal line and press send. That takes about a minute per listing.

## Sources

| Source | How | Notes |
|---|---|---|
| WG-Gesucht | Public search and listing pages, read directly | Free. Main source for WG rooms |
| Kleinanzeigen | Public search and ad pages, read directly | Free |
| Facebook groups | Firecrawl provider `scrapecreators / facebook/group-posts`, called by Claude; saved JSON goes to `--facebook-json` | Public groups only. About 1 Firecrawl credit per 3 posts. Mostly noise (wanted ads, sales), so the parser rejects most posts |
| ImmobilienScout24 | Not scraped: it blocks scripts, and getting around that is off the table | Saved search with instant email alerts, read through the Gmail connector (parser to be built once Gmail is connected) |
| Ohne-Makler.net | Germering search page (everything within about 10 km), plus each listing page for running costs | Private landlords, no agent fee. Card rent is cold; the listing page adds Nebenkosten and Heizkosten (heating estimated at 1.20 EUR/m2 when not listed) |
| Wunderflats | Plain Munich city pages, 30 listings each with embedded JSON (price, size, free-from date, coordinates) | Furnished, all-inclusive rent. robots.txt blocks the API and filtered URLs, so only plain pages are read. Anmeldung is not given per listing |
| HousingAnywhere | Four plain Germering pages (all, studios, private rooms, flats), 23 nearest listings each | Furnished, bills included. Each listing says whether Anmeldung is possible; that field beats the LLM. Query-string pages are off limits in robots.txt |
| Mr. Lodge | Plain list `/wohnen-auf-zeit-muenchen/<page>`, about 15 per page with street and postcode | Furnished flats on 6-48 month leases; rent includes utilities, electricity and internet; Anmeldung possible. Pricey: most are over the limits |
| Immowelt / Immonet | Not scraped (HTTP 403; Immonet now redirects to Immowelt) | Same approach as ImmoScout if needed |
| Wohnungsbörse.net | Not scraped (redirects to ImmoScout24) | Covered by the ImmoScout alerts |

### Facebook in a Claude run

1. For each group in `config.yaml → sources.facebook.groups`, call the Firecrawl tool `alexandria_library_read` with `{"provider": "scrapecreators", "capability": "facebook/group-posts", "options": {"url": GROUP, "sort_by": "CHRONOLOGICAL"}}`. Up to 10 groups fit in one call.
2. Keep only posts that offer a room or flat in the Munich area. Write them to `data/fb_posts.json` as `{group_url: [{"id", "url", "creation_time", "text"}]}`. Leave out phone numbers and names.
3. `python -m flathunt run --facebook-json data/fb_posts.json`

Posts hold other people's names and phone numbers. They stay in `data/`, which is gitignored.

## Running it on a schedule

`./scheduled_run.sh` is one scheduled run: load state, scrape, enrich, score, draft, save state. Extra
arguments go to `flathunt run` (for example `--facebook-json data/fb_latest.json`). It never messages anyone.

State lives in a **private** git repo, never in this public one: `profile.local.yaml`, the database
exported as text (`state/listings.jsonl`, `state/cache.jsonl`), and the latest digest and drafts.

```bash
./state.sh load            # restore profile and database on a fresh machine
./state.sh save "message"  # export, commit and push the private repo
```

`FLATHUNT_STATE_REPO` is the private checkout (default `/workspace/flat-hunt-data`); `FLATHUNT_STATE_URL`
clones it when missing. After changing a listing's status (`python -m flathunt status <id> contacted`),
run `./state.sh save` so the change survives the next fresh machine.

### The laptop session: ImmoScout24, sending, replies

A local Claude session on Sid's computer, opened on a clone of the private repo, works in his own
logged-in browser (Claude in Chrome or the desktop app's Browser pane). The private repo's
`CLAUDE.md` tells it what to do on "flat hunt":

1. **Inbox**: read replies on the sites (and Gmail), record `replied` / `viewing` / `rejected`, and
   draft answers for Sid to approve.
2. **Scout**: search ImmoScout24 (which blocks scripts) and append what it finds to `found.jsonl`.
   Clear fits in the S8 corridor are messaged right away from `out/messages.md`.
3. **Send**: work down `out/outreach.md`. In `review` mode Sid says "send" per batch; in `auto`
   mode it sends listings above a score on its own. At most 10 a day, and it never works around a
   captcha.

Everything it did goes into `sent.jsonl`. On the next cloud run, `./state.sh load` loads
`found.jsonl` (`python -m flathunt found FILE`: routed, scored and drafted like any listing) and
then applies `sent.jsonl` (`python -m flathunt sent FILE`: statuses only move forward). The
profile in the private repo is the source of truth, and `state.sh save` writes
`out/messages.md`, the ready-made messages for listings contacted between runs.
