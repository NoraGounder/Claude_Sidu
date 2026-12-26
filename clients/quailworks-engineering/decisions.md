# Quailworks Engineering: decisions (2026-11-19)

Quailworks' second offer: mechanical design engineering for hardware teams, sold through the same lead
engine and tools as Quailworks' own GTM outbound. The user (2026-11-19): use Quailworks to win engineering
design contracts anywhere in the world, hire people to do the work as it grows, and "borrow the tools and
software stack from the Quailworks GTM outbound pipeline ... have one because we're already paying for a
subscription". Operating rule (CLAUDE.md rule 8): decide, record what would change it, move on.

**Objective: the most qualified engineering conversations per dollar**, measured in replies, calls and
won engagements, not emails sent.

Sources: the founder's CV (shared 2026-11-19, kept out of this repository), Quailworks' own decisions
(`clients/quailworks/decisions.md`, cited as quailworks Qn) and its launch numbers (`docs/playbook.md`).

## Inherited from Quailworks (keep unless this client's results say otherwise)

- **T1. Signals before lists.** Write only to companies with a dated reason and quote its source; Jev checks
  each job-ad match first (`ai.yaml job_evidence`).
- **T2. Verify before sending.** Every address waits for MillionVerifier (`gate.yaml verify_statuses`);
  catch-alls at most 15%.
- **T3. Best first** (`sending.yaml send_order`).
- **T4. Warm mailboxes only.** 14 days and 95% reputation; 5 a day per mailbox in week 1, 10 in week 2,
  15 after, each step only with bounces under 2% and no complaints.
- **T5. One contact per company at a time**, Tier 1-2 only at launch.
- **T6. A low-effort ask.** Email 1 offers something useful with no call (here: the engineer's profile, E6).
- **T7. Cleaned company names** (`company_suffixes`, `company_name_cut`).

## This client's decisions

- **E1. One stack, nothing new to subscribe to.** Every tool Quailworks already pays for is shared, each
  with this client's own caps in `limits.yaml` (the budget guard counts clients separately):
  BlitzAPI's flat plan (discovery by hiring signal, job postings, work emails; 5,000 of its 200,000 monthly
  records), Harvest on Apify (UK industry searches), FullEnrich (email fallback), MillionVerifier (prepaid
  checks), TypeSafe Jev 1.14 through OpenRouter, the one Smartlead account (`QWE` campaigns), Quailworks'
  own HubSpot portal (`HUBSPOT_TOKEN_QUAILWORKS`; deals read "Quailworks Engineering | company"), and the
  Notion GTM Brain. Same company and same founder, so one CRM is right. Would change: the engineering work
  growing into its own company or brand (then its own portal).
- **E2. The one thing not shared: mailboxes.** A sending domain belongs to one client (engine rule), and
  Quailworks GTM's eleven mailboxes are its own limit: about 164 new leads a week once all are warm, with
  286 contacts already waiting (quailworks Q48). Splitting them would slow the GTM launch and mix two
  offers on one reputation. Needed from the user: **one domain with three SmartSenders mailboxes** in the
  founder's name, warm-up on (about $13.50 a month plus about $13 a year), bought through the existing
  Smartlead account. Three mailboxes at 15 a day is about 45 new leads a week, enough for a market of a
  few hundred Tier 1-2 companies. Until they are warm (14 days), outreach is the warm list and LinkedIn
  (E10). Would change: GTM mailboxes left idle (then lend one domain by moving it in `sending.yaml`).
- **E3. Offer: design capacity on demand** (`offer.md`). A senior mechanical design engineer on the
  client's programme from next week, concept to released, toleranced drawings, as a day rate (how
  companies already buy contract designers) or a fixed-price package with a written scope. The client
  keeps design authority. "Any domain or industry" (the user) is the long-term reach; the first campaigns
  stay where the CV is proof (E5), because engineering buyers hire specialists. Would change: replies
  asking for another kind of work (analysis, manufacturing engineering) more than for design.
- **E4. Market: the UK first, the US second, by email; the rest of Europe by LinkedIn and referrals.** The
  UK has the densest cluster of motorsport, performance-vehicle and space companies, the founder's own
  track record, a one-hour time difference and no export-control barrier; PECR allows business email to
  limited companies with an opt-out. The US is the largest market for EV, space, eVTOL and robotics, with
  CAN-SPAM rules. Germany, Poland, Denmark and other consent-first countries: no cold email (quailworks Q8);
  their companies (including hypercar makers) are reached through the warm list and LinkedIn by hand.
  Would change: one market booking calls at under half the other's cost after 100 contacts each.
- **E5. Who: companies with 11-500 employees that design their own hardware, hiring a design engineer.**
  Segments, strongest proof first: motorsport and performance or low-volume vehicles (25 points), space,
  aerospace and eVTOL (25), robotics and machine builders (20), energy hardware (15, test). Size: big
  enough to have an engineering team, small enough to buy without a preferred-supplier list. The best
  signal is an open mechanical design role (35 points): the work exists now, budget is set aside, and hiring
  takes months (Quailworks' "hiring for the work you replace", quailworks Q12). Then CAD named in job ads,
  new programmes, funding, shows and growth. Parked: tier-1 parts suppliers (price-led, preferred-supplier
  lists), and US defence and ITAR-controlled work, which needs US persons; Jev's ICP fit marks it poor.
  Would change: `learn` showing a parked type replying well.
- **E6. Free first step: the engineer's one-page profile.** Email 1 asks "Shall I send you a one-page profile
  with the parts I've designed and the CAD I work in? No call needed." It answers the buyer's first question
  without a meeting; the call is offered with it. **Needed before the first send:** the profile itself
  (a PDF built from the CV; employer names are fine there, as on LinkedIn). Would change: profiles requested
  but not turning into calls (then offer the call first).
- **E7. Claims.** Programme types, never names, in cold email and in this repository ("hypercar and race-car
  suspension, a championship-winning touring car, launch-vehicle turbopump components", all in the CV);
  names stay in the profile and on LinkedIn (quailworks Q2: endorsement and NDA risk). "I", not "we" or
  "our engineers", until there is a bench. No rates, team size, results or timelines beyond "next week".
  `banned_phrases` stops drafts that break this. Would change: hires on the bench (then "we" and a named
  team); replies asking "who for?" (then point to LinkedIn in email 2).
- **E8. Price (calls and proposals only).** Day rate quoted per engagement, never below what the founder
  earned as a contractor; fixed-price packages at estimated days x day rate + 15%; monthly invoicing in
  arrears, packages 30/40/30. Margin on hired engineers comes later, from the gap between their cost and
  the client's day rate. Would change: three calls stalling on price, or three accepting at once.
- **E9. Website.** quailworks.co sells GTM engineering; a prospect who looks up the sender's domain should
  find the engineering offer. Proposed: a `/engineering` page (offer, CAD, part types, the founder, contact),
  linked from the footer. A public change, so it needs the user's OK; ready before the first send.
- **E10. Warm list and LinkedIn first.** The founder writes personally to 20-30 people from past programmes
  and contract agencies; the fastest first contract, and free. Former employers go in `private/exclusions.csv`
  so the engine never cold-emails them. The day after email 1, a plain LinkedIn connection request to Tier 1
  contacts (`linkedin` command), by hand, about 5 a day. The headline must mention design engineering.
- **E11. Engineering consultancies are partners, not prospects.** They sell the same thing, so the engine
  never emails them (`not_a_buyer`, `name_keywords`, 0 fit points). Overflow subcontracting with them is
  worth having, but by personal introduction, not a sequence. Would change: a partner programme the founder
  wants to run at volume (then a separate client with its own copy).
- **E12. One founder, one conversation per company.** Quailworks GTM sells to sales leaders at robotics,
  industrial-software and aerospace companies; this offer sells to engineering leaders, sometimes at the
  same companies. `sending.yaml avoid_overlap_with: [quailworks]` holds any company Quailworks GTM emailed
  in the last 90 days (engine change of 2026-11-19, `l6_send.overlap_companies`, company names and domains
  only). Since 2026-11-24 `push` also reads Quailworks GTM's `QW` campaigns in the shared Smartlead account,
  because each chat has its own database (the GTM chat's question). Quailworks GTM can add the mirror rule
  (`avoid_overlap_with: [quailworks-engineering]`) in its own `sending.yaml` once this engine code is on its branch. Would change: never, while one person sends both.
- **E13. Delivery as it grows.** The user plans to hire engineers and outsource the work. Before the first
  hire: a contractor agreement with NDA, IP assignment and flow-down of each client's terms; professional
  indemnity insurance for Quailworks sp. z o.o.; client consent where a contract restricts subcontracting;
  no export-controlled data to anyone the client has not approved. The founder checks every drawing until
  the bench is proven. Recorded here so the offer never promises what delivery cannot keep.

- **E2 update (2026-11-24): no new domain; two of Quailworks' own are lent (the user: "yes, go ahead").**
  The user does not want to buy more domains. Quailworks now has 16 mailboxes on 6 domains (quailworks Q50), all
  in the founder's name, active and at 97-100% warm-up reputation except one at 89% (Smartlead, read 2026-11-24).
  Quailworks GTM's ramp is a campaign total of 30 a day in week 1, 60 in week 2 and 90 after, so it needs about six
  mailboxes at 15 a day. Proposed: move **quailworks.work** (3 Google, warm from 30 November) and **quailworks.dev**
  (3 Outlook, warm from 4 December) to this client. Quailworks GTM keeps getquailworks.com, quailworksforward.com,
  teamquailworks.com and quailworkshq.com: 10 mailboxes, 150 a day of headroom for a 90-a-day ramp. Each domain
  still belongs to one client, so replies, bounces and reputation stay separate per offer. Sharing all 16 between
  both offers was rejected: the engine's per-mailbox ramp would be counted twice and one offer's bounces would hurt
  the other. Final split, confirmed by the user in the GTM chat the same day (quailworks Q51, commit 6adb4aa):
  Quailworks GTM keeps getquailworks.com, quailworksforward.com and teamquailworks.com (8 mailboxes, 120 a day
  of capacity for its 90-a-day ramp), this client has quailworks.work and quailworks.dev, and quailworkshq.com
  sends the founder's acquisition outreach (clients/eta). Done: `mailbox_domains` moved to this folder,
  sender consent recorded, and the Quailworks chat told before its next push (its uploads link newly warm
  mailboxes by themselves, the first of these on 30 November). Would change: GTM replies needing more volume than 10 mailboxes.
- **E9 update (2026-11-24): the page is built.** `site/engineering.html` (quailworks.co/engineering): the offer,
  the two ways to buy, the one-page profile, the engineer, an FAQ (CAD, remote work, IP, export control, cost) and
  an enquiry form tagged "Engineering: ..." in the email to hello@. Linked from the homepage founder section and
  footer and listed in the sitemap. It ships with the site's new dark "studio" theme. Not live until the user says
  "deploy".

- **E14. Everything that BlitzAPI can do runs on BlitzAPI (2026-11-24, the user: "use as much as we can").**
  Company discovery moves from Harvest on Apify to BlitzAPI's company search (`discover-companies`, hiring.yaml
  `company_searches`, the same six markets), and people search from FullEnrich to BlitzAPI's title waterfall
  (`scoring.yaml enrichment_policy.people_first: blitzapi`, the personas as tiers in priority order). FullEnrich
  stays only for companies BlitzAPI returns nobody for, and for emails BlitzAPI does not find, each within its
  $20 cap; Apify's cap for this client is 0. The records cap rises from 5,000 to 10,000 of the plan's 200,000.
  Checked on the live API the same day: company search found 476 UK companies under 500 people with "motorsport"
  as a keyword; people search returns the current job title, location and LinkedIn profile. Every company still
  goes through Layer 2 (crawl, signals, Jev) and every address through MillionVerifier. Would change: BlitzAPI's
  people search missing the right person at more than a third of Tier 1 companies (then FullEnrich first again).

## Offer v2: the Grand Slam Offer (2026-11-25, the user: "implement Alex Hormozi's skills and create a compelling grand slam offer")

Built with the $100M Offers method; four MIT-licensed Hormozi skills (github.com/alexsmedile/hormozi-skills) are
vendored in `.claude/skills/` for every chat. Full offer: `offer.md`. The user can veto any number before the
first send.

- **E15. From a day rate to a dated outcome: the First-Part Sprint.** v1 sold capacity on a day rate, which
  buyers compare hour for hour with agency contractors (a commodity). v2 sells one part, scoped in writing,
  supplier-ready in two weeks at a fixed price (from £4,500 / $6,000; £8,500 / $11,500 for a sub-assembly),
  then continuity as an Embedded Design Engineer at £600 / $850 a day, month to month, with the Sprint fee
  credited if they continue within 30 days. Value Equation: the dream outcome is the build date met; time
  delay and effort are where we win (fixed start, two weeks, the Standards Pack, one review a week). Would
  change: three calls in a row stalling on the Sprint price, or Sprints running past 7.5 days of our time.
- **E16. Lead magnet: the 40-Point Release Check** (`assets/40-point-release-check.md`), offered in email 1 instead of
  the one-page profile (E6). It is useful on its own, needs no call and no data from the prospect, and reveals
  the release backlog the Sprint solves. After a reply, the free Drawing Check (one released drawing marked up
  within 48 hours under NDA) gives proof on their own work. Would change: checklists requested but no replies
  after it (then lead with the Drawing Check).
- **E17. Supplier-Ready Guarantee (conditional).** "If your part isn't supplier-ready by the date in the scope,
  you don't pay for the Sprint", plus supplier-found errors of ours fixed in two working days, unbilled.
  Conditions: inputs on day one, review feedback within two working days, the date moves for delays on the
  client's side. One claim costs about 7.5 days of our time; Hormozi's guarantee math says a promise that lifts
  first purchases pays for several claims. Cold emails state it in plain words without the word "guarantee"
  (banned phrase). Would change: two claims in the first ten Sprints.
- **E18. Scarcity and urgency, both real.** Two Sprints start a month, on the 1st and the 15th, which is today's
  real capacity; a slot closes five working days before its start. Motorsport gets a seasonal name (the
  Pre-Season Part Sprint, October-February). Would change: capacity growing with vetted engineers (E13).
- **E19. Company voice.** The user (2026-11-24): Quailworks is its own thing. Emails and the site speak as
  Quailworks ("we"); the sender introduces himself as being "with Quailworks Engineering". Never headcount
  ("our engineers", "team of" are banned), never results we have not had, programme types only. This replaces
  the "I" rule in E7.

- **E20. Live (2026-11-25, the user: "make the checklist PDF and deploy").** The 40-Point Release Check is a branded
  three-page A4 PDF (`assets/40-point-release-check.pdf`, built from the .md with Chromium print: tick boxes,
  drawing fields, the noes tally and the Drawing Check offer), attached to the "interested" reply. quailworks.co
  is deployed with the company-first content, the WebGL heroes, the motion layer and the engineering page selling
  the First-Part Sprint (Worker version 727e1e1e). Checked live: WebGL renderer active, no founder content, the
  four engineering form options, no console errors, no horizontal scroll at 390px.

- **E21. Offer v2's numbers stand, and the pipeline runs (2026-11-25, the user: "the kind of desired results that I
  want, make the right judgment and go ahead").** Quailworks keeps E15-E18 as written: Sprint from £4,500 / $6,000,
  embedded £600 / $850 a day, the Supplier-Ready Guarantee, two Sprints a month. The pipeline runs to approved
  drafts the same day. Not taken as approval to send: the first real emails in the founder's name wait for his
  explicit "go" on drafts he has seen (CLAUDE.md rule 3), and the mailboxes only become warm on 30 November and
  4 December anyway. Off-site backups were not available in this session (the vault repository could not be
  attached), so the database is backed up, encrypted, on this machine only until it is.

- **E22. First run and calibration (2026-11-25).** BlitzAPI found 1,677 companies (company searches 1,567, hiring
  searches 222, 830 live design postings matched to 215 of them); 1,327 passed the first filters; Layer 2 and Jev
  left 66 in Tier 1-2; 110 decision-makers were selected (BlitzAPI people search, FullEnrich only for missing
  emails); 103 work emails; MillionVerifier checked every one; 69 passed the gate; 67 drafts were approved
  automatically, 67 of them opening with the company's own open design role. Spend: $2.04 (FullEnrich $1.46,
  MillionVerifier $0.41, Jev $0.17), BlitzAPI 2,904 records on the flat plan. Calibration, read as the founder
  would: US spacecraft, launch and military-drone companies were landing in Tier 1 although their work is
  export-controlled (ITAR) and needs US persons. Fixed by (1) a scoring rule (`itar_required`, -60) for ITAR,
  US-person, export-control and clearance wording on their pages, (2) a sharper `buyer_profile` that Jev judged
  every company against again (`jev --redo`, $0.07): spacecraft companies fell to Tier 3, civil eVTOL stayed, and
  (3) one US military-drone maker added to `private/exclusions.csv` by hand. Two drafts for a UK/German hypersonics
  company are left for the founder (likely defence work). Upload plan: 40 first contacts (28 US, 12 UK); 27 second
  contacts wait 21 days. Would change: replies showing a segment or country converting better (E4, quailworks Q27).

- **E23. Launch check (2026-11-30).** Signals refreshed before any send: 716 live design postings matched 190
  companies (25 companies' closed postings removed), every site read again, Jev judged 25 companies with new
  titles ($0.004). Gate: 69 ready (MillionVerifier re-check). Drafts redone: 60 approved, 9 left for a person
  (their role closed, so they fell back to the general question and Jev flagged it). Upload plan (dry run): 29
  first contacts (11 UK, 18 US); 11 companies held because Quailworks GTM's campaigns already have them (E12, the
  Smartlead overlap check working); 20 second contacts wait 21 days. Mailboxes: quailworks.work 2 of 3 ready today
  (one at 94% reputation waits for 95%), quailworks.dev from 4 December; week 1 is 5 a day per ready mailbox.
  The shared FullEnrich account is out of credits (one company here could not use the fallback). Waiting for the
  founder's "go" and an off-site backup (`require_backup`) before `push --live`.

- **E24. "Go" (2026-11-30, the user: "go, use option a, drop Hypersonica").** The founder approved sending the first
  wave (29 first contacts, 11 UK and 18 US). Off-site backups: the vault repository is attached to this session and
  `quailworks-engineering/` now has its own folder there next to Quailworks and The Marble Jar (checked intact).
  Hypersonica is on the do-not-contact list (likely defence work). The Gmail mailboxes on quailworks.work pass 14
  days of warm-up at 10:57 UTC, so the upload runs just after 11:00 UTC; the mailbox at 94% reputation stays out
  until it reaches 95%, and quailworks.dev joins on 4 December by itself. The campaigns are checked in Smartlead
  (sequence, schedule, mailboxes, lead count) before `start`.

- **E25. Live (2026-11-30, 11:04 UTC).** `QWE | UK | 2026-11` (11 leads, Europe/London) and `QWE | US | 2026-11`
  (18 leads, America/Chicago) are ACTIVE. Checked in Smartlead before `start`: 4 steps on days 0, 3, 7 and 14;
  Mon-Thu 09:00-16:30 local; plain text, no open or click tracking, stop on reply; only the two warm quailworks.work
  mailboxes linked (98% and 100%); one lead per company; every lead fills every step, no banned words, the GDPR
  notice in email 1, Hypersonica absent. New leads a day: UK 1, US 2 (the 10-a-day week-1 cap, two mailboxes at 5,
  shared by lead count), so the first wave goes out over about two and a half weeks. Smartlead briefly answered
  "Campaign not found" on two calls right after creating each campaign; the push resumed cleanly and the engine
  now retries that answer (shared fix, Between chats note). Next: quailworks.dev reaches 14 days on 4 December;
  a push links mailboxes only when a region has new leads, so they are linked by hand then and the new-leads-a-day
  raised within `limits.yaml` (15 a day, 5 per mailbox). Would change: a bounce rate over 3% or a spam complaint
  (pause, `auto_pause`), or the first replies showing one country or segment converting better (E4).

- **E26. Third mailbox linked (2026-12-04).** sid@quailworks.work reached 95% warm-up reputation and now sends for
  both QWE campaigns (three quailworks.work mailboxes). The quailworks.dev mailboxes passed 14 days but are at 88-93%,
  so they wait for 95% (the daily check links them when they get there). New leads a day stay at UK 1 and US 2: with
  three mailboxes the cap is 15 a day (`limits.yaml`), and 15 / 4 emails shared by lead count (11 UK, 18 US) still
  rounds to 1 and 2. The extra mailbox spreads the same volume thinner (about 4 a day each in week 3), which is
  kinder to warm-up. Week 1 so far: 15 sent to 12 people, 1 bounce (an address MillionVerifier had rated
  deliverable), 1 out-of-office, no other replies. Would change: the quailworks.dev mailboxes reaching 95% (then
  the daily cap's mailbox share no longer limits, and the pace is set by `max_emails_per_day`).

- **E27. Second bounce; re-check instead of pause; quailworks.dev joins (2026-12-10).** A second UK address bounced:
  2 of the 24 people emailed so far (both UK, both rated deliverable by MillionVerifier on 25 November, found by
  two different finders, so most likely people who have left). The engine's `auto_pause` did not fire because it
  divides by leads uploaded, not people emailed, and the UK campaign has only 11. Decided: no pause. Follow-ups only
  go to inboxes that already accepted email 1, so the risk is in the 5 first emails still to go (3 UK, 2 US); those
  were re-checked with MillionVerifier ($0.02, logged as an L4-verify run) and all 5 came back deliverable. Two
  quailworks.dev mailboxes reached 95% (sidarth@ is at 88% and waits) and are linked to both campaigns: five
  mailboxes now share the same volume. New leads a day stay at UK 1 and US 2; the first emails of wave 1 finish
  early next week. Would change: a third bounce (then pause both campaigns and re-check every address before
  another send), or a future upload, which re-checks any address older than 7 days first.

- **E28. All six mailboxes sending (2026-12-11).** sidarth@quailworks.dev reached 95% and is linked to both
  campaigns, so all six mailboxes on quailworks.work and quailworks.dev now share the sending. Pace unchanged (UK 1,
  US 2 new leads a day; 5 first emails left in wave 1). With six warm mailboxes the 15-a-day cap in `limits.yaml`,
  not the mailboxes, now sets the ceiling for the next wave.

- **E29. Auto-pause fixed and applied: both campaigns paused (2026-12-14, Sidarth: "Fix auto pause").** The
  bounce check divided bounces by leads uploaded and judged each campaign alone, so a small campaign (UK, 11 leads)
  could never reach its 20-lead minimum, and big ones read too low early on. Now (`sending.yaml auto_pause`,
  opt-in keys `count: emailed` and `scope: client`) it divides by the people Smartlead has actually emailed and
  pools all QWE campaigns, which send from the same six mailboxes, and pauses them together. `start` records the
  counts at each (re)start, so a restart is judged only on what is sent after it and is not paused again by the
  same old bounces. Thresholds unchanged (3%, at least 20 people). Applied at once: 2 bounces among 25 people
  emailed (8%) paused QWE | UK and QWE | US at 12:49 UTC. Restarting needs Sidarth's OK (`start --i-confirm`).
  Recommended: restart both. Both bounces were people who had left (addresses rated deliverable 15 days
  earlier); the 4 first emails still to go were re-checked on 10 December; follow-ups go only to inboxes that
  accepted email 1. Would change: a bounce after the restart that takes the new count over 3% once 20 more
  people are emailed (pause again, re-check every address).

- **E30. Restarted (2026-12-14, 12:52 UTC, Sidarth: "Restart QWE campaigns").** Both campaigns are ACTIVE again.
  The restart recorded the counts so far (UK 9 emailed, 2 bounced; US 16 emailed, 0 bounced); the bounce check now
  judges only what is sent from here, pooled across both campaigns, once 20 more people are emailed.

- **E31. Audit: why there are no meetings yet, and who we write to next (2026-12-23, the user: "do a complete audit
  and optimize").** *What happened:* 29 people emailed between 30 November and 23 December, 92 emails, 2 bounces, one
  out-of-office, no human reply. *What that proves:* very little about the message. At the published averages for cold
  email (about 2-3.4% of people reply at all, roughly 0.6-1.5% with interest) 27 delivered contacts produce no reply
  40-55% of the time. The real problem is arithmetic and aim: about 6 emails a day against a cap of 15, 843 companies
  parked in Tier 3 because only an open job ad could reach Tier 1, half the emailed companies in robotics while the
  experience line spoke only of race cars, and three or four companies that could never buy.
  *Decided:* (1) **Contract design roles are the strongest signal** (`contract_design_ad`, 40 points): a company
  advertising a contract or temporary mechanical design role is already paying for outside help. BlitzAPI's
  employment-type filter finds them on the flat plan: about 25 companies in 60 days, UK and US, of which a handful
  fit the profile. Few, but they go first.
  (2) **A clear fit is enough for Tier 2** (`tier_2_fit_only`: fit 90, no export-control signal, Jev at least 1.25 of
  2): vehicle and motorsport companies rarely advertise jobs, and they are where the track record is strongest.
  (3) Product development agencies, electrical contractors and student racing teams are not buyers; systems,
  controls and instrumentation managers are not contacts. Would change: the first 100 people on the new list with no
  interested reply (then drop the fit-only group and keep only contract and job-ad signals).

- **E32. Copy, version 3 (2026-12-23).** Email 1 no longer opens like a recruiter ("your ... opening") or offers a
  PDF. It says what the company can hand over, adds the one experience line that matches its product (vehicles,
  aircraft and space, or machines; Jev 1.14 picks), and asks one question about real work: "Is there a part at ...
  waiting for a designer right now?" The checklist and the free drawing mark-up move to email 3; email 4 asks who
  else to talk to. Every email is signed with the full name and company, and every follow-up now carries an opt-out
  and the postal address (US CAN-SPAM asks for both in each message; the old follow-ups had neither). "Two Sprints a
  month, on the 1st and the 15th" is out of the emails until the month's capacity is confirmed. People already emailed finish the
  old sequence. The opening for companies without a visible signal speaks about teams in general: Jev flagged 42 of 43
  drafts of the first wording ("When ... has more parts to release than designers") as a claim we cannot support, and
  none of the final one. Would change: replies to the question that show it is unclear, or 100 people without one.

- **E33. Jev reads the company's own description; the new list and the first wave (2026-12-23).** The websites
  of 177 of the 703 companies re-read today could not be read (most refuse automated visits), and Jev had been judging those on their name alone: about 15
  student racing teams and an events company reached Tier 2 on the first try. The description was already in the
  BlitzAPI record we had paid for (702 of 707 companies have one). With it (`ai.yaml company_description`) the
  student teams score 0.86-0.94 as "not a buyer" and the real race teams stay. We still do not work around sites
  that refuse visits. *Result:* 134 companies in Tier 1-2 (66 before), 89 of them never contacted, mostly vehicle
  makers and race teams. *First wave:* 60 of those, vehicles, motorsport and machines, because contacts older than 45
  days have to be checked again and January can send to about 60-100 people. 65 work emails at a cost of $1.22;
  after every check 50 people are ready to upload (28 UK, 22 US), second contacts from November included, all with
  the new copy. Nothing is uploaded: that waits for the founder's OK. UK aerospace and space wait for the
  second wave, and defence companies stay out (E24). Would change: a vehicle wave of 100 people without an
  interested reply.

- **E34. Pace, pause and tools (2026-12-23).** *Pace:* the new-leads-a-day setting (UK 1, US 2) was fixed when the
  campaigns were created with 11 UK leads. The new list is mostly British, so UK goes to 2 and US to 1 at the
  restart (12 emails a day), then 30 a day once 20 more people have been emailed with bounces under 2%
  (`limits.yaml`, unchanged ramp). *Holidays:* recommended to pause both campaigns until Monday 4 January, like the other
  offers; 13 people are still in the old sequence. *Tools:* nothing in the stack explains the missing replies, so
  nothing is replaced. The one poor buy is BlitzAPI's flat plan: about 5,000 of 200,000 records used this month
  across all offers (2.5%) for $99. The same data pay-as-you-go is $0.001 a record (quailworks Q43-Q44), about $5-10
  a month. *Still missing:* an inbox-placement test (warm-up scores of 95-100% are not proof of placement), and a
  website behind quailworks.work and quailworks.dev, which show nothing when a prospect types them in; the GTM
  domains forward to quailworks.co. Would change: a placement test showing spam (then stop and fix before any
  volume).

- **E35. Holiday pause, January upload and restart (2026-12-26, the founder's OK).** Both QWE campaigns were paused on
  26 December. 50 people with copy version 3 were uploaded while paused (28 UK, 22 US) and read back from Smartlead:
  every text matches the approved draft. New people a day: UK 2, US 1. Restart: Monday 4 January, before the UK
  window opens. Two UK companies whose first contact still has old emails due moved down the queue (to the second and
  third week), so two people there do not hear from us at once. 13 people from November get their last one or two old
  emails after the restart. One linked quailworks.dev mailbox has slipped to a 90% warm-up reputation (it joined above
  95%); the other five are at 95-100%. The founder decided on 26 December to keep it linked. Would change: the founder's word, a complaint, or bounces over 3%.

- **E36. One last BlitzAPI collection on 12 January (2026-12-26, the founder's OK).** The founder is considering cancelling
  the shared plan, which resets on 16 January. Engineering depends on it for finding companies that hire, not for the
  50 people already uploaded. So on Tuesday 12 January: refresh job ads and contract roles, find contacts at the 23
  Tier 1-2 companies not yet searched plus new matches, and verify the addresses (usable for 45 days, to late
  February). At most $5 for FullEnrich and MillionVerifier together; nothing uploaded or sent. Space companies are
  collected but not emailed yet. *Done early, on 26 December (the founder asked why wait):* contacts at the known companies.
  6 of the 23 were dropped (defence work, a launch site, one unclear); at the other 17, 15 verified people at 12
  companies for $0.41. Not drafted or uploaded. Only the January job ads are left for the 12th, because they were
  last refreshed on 23 December and few are posted over the holidays. After a cancellation, `scoring.yaml` `people_first` and `email_first` must be switched
  off so FullEnrich takes over. Would change: the founder keeps the plan, or results by late February that justify a
  paid source.

- **E37. BlitzAPI used in full, stored in HubSpot, and personal messages to agencies (2026-12-26, the founder: "get as
  much use out of it before I cancel it and just store it into a CRM").** *Records:* 23,400 used today; our own limit goes
  from 10,000 to 30,000 a month for that (flat plan, no cost per record), about 157,000 were left on the plan for the other
  offers. *Collected:* 21,207 vehicle, motorsport, aerospace, robotics and machine companies in the UK, US and Europe;
  1,236 design-role adverts placed by recruitment agencies; contacts at 65 agencies and design consultancies. BlitzAPI's
  terms (14.2) let us keep what we collected, for our own use, after cancelling; nothing may be passed on.
  *Screened:* dealers, clubs, weapons makers, US defence and space companies, and firms without design work of their own are left
  out. Jev 1.14 judged 2,318 before the shared OpenRouter key reached its fixed $10 total limit. No other model was
  used, so 3,055 mostly European companies are stored as a reserve, "fit not checked yet".
  *HubSpot (approved):* 3,539 companies and 184 people, matched on domain, email and LinkedIn page, no duplicates and nothing deleted.
  Records of Quailworks GTM keep their own values. The key cannot add custom fields, so every record carries a tag at the start of its
  description: `ENGINEERING - Agency`, `Consultancy`, `Hiring design engineers`, `New prospect`, `Campaign list` or `Reserve`.
  Agencies and consultancies have type Partner. People are kept few on purpose (GDPR, and 1,000 contacts on the free plan,
  shared with GTM: 482 used). *Pipeline:* 185 new UK and US companies wait for Layer 2.
  *Agency messages:* 33 personal texts (21 agencies, 12 consultancies), each built on a real advert or the firm's own description. The founder
  sends them by hand, five a day from 5 January; they wait as HubSpot tasks. This changes E11 only for
  these: written one by one, never in a campaign. Contacts in the Netherlands and Germany are approached on LinkedIn,
  not by cold email. The offer is a fixed design package, remote, not a full-time seat. *Not done on purpose:* people at the new
  companies, because we must write to someone within a month of collecting their details; that follows on 12 January.
  Would change: no agency conversation after 33 messages (then only the consultancies), or two that ask for full-time contractors only.

- **E38. The OpenRouter limit stays at $10 for now (2026-12-26, the founder: "Not now").** Jev 1.14 is therefore off, and no
  other model replaces it. The restart on 4 January goes ahead: the 50 uploaded texts were checked before the stop. `sync` used to
  crash on the first new reply without Jev, before the bounce check; now replies wait for a person, a plain
  "stop" is honoured by rule, and bounces and auto_pause still run (shared engine, tested). On hold until the limit is
  raised: judging the 3,055 reserve companies and the 185 new ones, ranking contacts, and new drafts. Would change:
  the limit raised.

## Needed from the user (only what we cannot do ourselves)

See `client.yaml needed_from_client`. In one message: the domain and three mailboxes (E2), the one-page
profile (E6), OK on the website page (E9), the warm list (E10), and the "go" (CLAUDE.md rule 3).
