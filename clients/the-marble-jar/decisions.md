# The Marble Jar: decisions Quailworks made (2026-11-09)

Operating rule: Quailworks decides, Mithun takes meetings. We do not send him questions we can
answer ourselves from his website, public data or our own results. Each decision says what would
make us change it. Results (replies, meetings, won deals) change decisions, not questionnaires.

Sources: themarblejar.io (read 2026-11-09), the user's instructions of 2026-11-06 to 2026-11-09.

## Offer and copy

- **D1. Lead offer:** design-first automation of manual operations and finance work (orders,
  invoices, data entry), plus custom software where off-the-shelf does not fit. Why: it is what the
  website leads with ("design-first. automation-driven."), and its homepage demo is an invoice flow.
  Change if: replies show a different service is wanted.
- **D2. No claims we cannot back:** no integrations, timelines ("2 to 3 weeks") or fixed prices in
  outreach. The website does not state them. Change if: Mithun volunteers them.
- **D3. Not sold in outbound:** Mendix (no longer offered), pebls and the new November platform
  (not confirmed as the same thing). Change if: the new platform is public on the website.
- **D4. Next step offered:** a 30-minute call. No free prototype or other free work is promised
  on The Marble Jar's behalf. Change if: calls do not convert and Mithun offers a free first step.
- **D5. Proof:** no client names in emails. The website shows client logos; prospects can look.
  The email can point to the invoice example on themarblejar.io (from email 2 on).
- **D6. Voice and competitors:** Quailworks writes in a short, plain, humble tone. Competitors and
  objections are learned from replies and meeting notes (`brain.yaml`).

## Targeting

- **D7. Market and order:** the Netherlands first, Tier 1-2 only, about 40 emails a day
  (`launch-plan.md`). US, UK and Ireland after the Dutch results show a working message.
- **D8. Size and industries:** 50-500 employees in logistics, wholesale, installation and
  manufacturing, as built. Change if: meetings come mainly from one size band or sector.
- **D9. Who we email:** operations and finance leaders; the owner at companies under about 150.
- **D10. Lookalikes:** the logos on the website (universities, start-ups, a multinational) are not
  like our targets, so they are excluded from outreach but not used as lookalikes. Our own won
  deals become the lookalike list (`best-clients`), so the engine learns without asking.

## Compliance and sending

- **D11. Do not contact:** every company shown on themarblejar.io is excluded
  (`private/exclusions.csv`). Before launch Mithun gets the list of companies, for information
  only: no reply needed, but he can name any to skip.
- **D12. Footer address:** The Marble Jar BV, Verlengde Poolseweg 16, 4818 CL Breda, The
  Netherlands, as published on the website.
- **D13. Sending domains:** Quailworks picks 2-3 brand variants of the company name (never
  themarblejar.io itself) and sets them up, with mailboxes in Mithun's name only (no made-up
  personas, no unrelated pre-warmed domains). Quailworks sp. z o.o. is the registrant and pays;
  if the engagement ends, Quailworks transfers the domains to The Marble Jar on request.
- **D14. Consent:** sending in Mithun's name is confirmed (2026-11-06).

## Deliverability (2026-11-16)

- **D15. Warm mailboxes only:** a mailbox joins a campaign after 14 days of warm-up and at least 95%
  warm-up reputation. Why: the Outlook mailboxes on marblejarhub.com were at 86-96% on 2026-11-16.
  Change if: Smartlead's warm-up stays below 95% for a mailbox that sends fine.
- **D16. Best first:** uploads go in order of tier, then signal and fit, so the small early volume
  reaches the strongest companies. Change if: the `learn` report shows Tier 2 replying better.
- **D17. Re-check every email before sending:** finder results rated DELIVERABLE or HIGH_PROBABILITY
  are verified again with MillionVerifier (`gate --recheck`, about $0.004 each) at launch. Why: a
  bounce rate above about 2% hurts new domains, and in a Quailworks sample 2 of 7 "deliverable"
  results failed a second check. Change if: re-checks keep agreeing with the finder.
- **Not adopted from the Quailworks build (2026-11-16):** naming hiring companies in the prospect's
  market (conflicts with D5, no names in emails); a free sample list as the ask (conflicts with D4, no
  free work promised); job-board feeds (Greenhouse, Lever and Ashby rarely cover Dutch companies;
  a Recruitee feed could, later). Revisit after the first 100 contacts. (BlitzAPI was adopted
  on 2026-11-17: D24.)

## Legal basis in the Netherlands (2026-11-17)

- **D18. First batch to Dutch companies by email, risk accepted by Sidarth.** The audit of
  2026-11-16 found that article 11.7 of the Telecommunicatiewet requires prior consent for
  commercial email to companies too (ACM), so an opt-out line alone does not make cold email to
  Dutch addresses compliant. Sidarth decided on 2026-11-17 to send the initial, already enriched
  batch of Dutch contacts anyway and accepts that risk knowingly. Conditions that keep the risk low:
  low volume (limits.yaml), the sender's full identity and an opt-out line in every email (audit
  H1), every "stop" and every unsubscribe honoured at once and suppressed for good, and a pause on
  any spam complaint. Scope: this first batch only; new Dutch contacts after it need a new
  decision. Change if: a complaint, a regulator letter, or legal advice says otherwise.

## Launch scope (2026-11-17, Sidarth's answers to the audit of 2026-11-16)

- **D19. Proof first, then scale.** No new discovery spend until the first batch has run. The
  first batch is everything already paid for: Tier 1-2 contacts with approved drafts, the Tier 1
  companies still without a contact (found with FullEnrich credits already bought, audit H3), the
  Belgian companies (D20), and BlitzAPI's flat plan for discovery by admin vacancy (D24). Because the
  fixed costs (Smartlead, mailboxes) run every month whatever we send, speed beats extra volume:
  the throttle fix (audit C2) comes first. Scale (a paid Apify plan, a monthly discovery run) as
  soon as there is one booked meeting or three positive replies. If every first-batch contact has
  had emails 1 and 2 with no positive reply, change the message, not the volume.
- **D20. Belgium is in.** The Belgian Tier 1-2 companies already in the pipeline are sent to,
  in English, in the Netherlands campaign (same time zone). Belgian law also asks for prior
  consent for email to a named person's work address, so this carries the same risk as D18 and
  the same conditions apply; Sidarth accepts it for these companies. New Belgian contacts after
  this batch need a new decision.
- **D21. English only.** Every email is in English: Mithun does not speak Dutch, so a Dutch
  reply could not be handled by him on a call. Dutch job-ad titles may still be quoted as they
  appear in the ad. Change if: replies show English costs us meetings and Mithun brings in a
  Dutch speaker.
- **D22. Website pointer stays.** Email 2 still points to the invoice example on themarblejar.io.
  The website is being refreshed to show the current services (a separate project, rule 7).
  Change if: replies mention Mendix or pebls.
- **D23. Backups (audit C4).** An encrypted snapshot of the database and `private/` after every
  state-changing run, kept off the container in a separate private GitHub repository (never this
  code repository), only the latest 14 snapshots, with a tested `restore` that runs when a fresh
  session finds no database. The encryption key lives in the cloud environment's settings and in
  Sidarth's password manager; without it the archive is unreadable, and destroying it erases every
  old copy at once. A weekly encrypted copy also goes to Sidarth's own device. `push --live` and
  `start` refuse to run when the last backup is older than the last change. Change if: Sidarth
  prefers an EU storage provider, or the DPA annex (audit H9) needs one.

- **D24. BlitzAPI for The Marble Jar.** Quailworks pays a flat BlitzAPI plan (200,000 records a
  month) and uses a small part of it, so The Marble Jar uses it too, at no extra cost: (1) discovery
  by the signal itself, companies in our sectors with an admin vacancy posted in the last 30 days,
  and (2) work emails first through BlitzAPI, FullEnrich for the misses. Test on 2026-11-17: 68
  companies in the Netherlands and Belgium (50-500 employees, our sectors) with such a vacancy; 47
  were new to us and 10 of the ones we had were parked in Tier 3 because our crawl missed the
  vacancy. Layer 2 still confirms every vacancy on the company's own site. The Marble Jar's own
  monthly records cap goes in `limits.yaml`; the Quailworks chat is told. Before BlitzAPI sees any
  person's data, Mithun gets the sub-processor notice (DPA 5.2) in the launch message. This is
  Quailworks' tool and Quailworks' cost, not a reuse of either client's data. Change if: the
  Quailworks chat needs the records, or the found emails bounce more than FullEnrich's.

## Implementation of the audit (2026-11-17, Sidarth: "whatever achieves the outcome, go ahead")

- **D25. Only companies with a confirmed admin vacancy are Tier 1-2.** The careers-page title count
  no longer counts as growth, manual-process words alone cannot make Tier 2 (10 points, was 20),
  Tier 1 needs 45 signal points (two admin vacancies), and local arms of international groups
  (Nederland, Benelux, Europe in the name, or "part of ... Group" on the site) are parked in Tier 3.
  Job postings from BlitzAPI count as vacancies once Jev 1.14 confirms the title. Result: 48 Tier 1 and
  44 Tier 2, every one with an admin vacancy; 78 have a contact. Change if: `learn` shows a parked
  group converting.
- **D26. Every email carries Mithun's full name, title and an opt-out**; `approve` refuses a draft
  without "'stop'" in every step. Email 3 no longer states a salary figure. A confirmed vacancy whose
  title cannot be quoted cleanly opens with "is hiring for admin work".
- **D27. Sending Monday to Thursday** (was Tuesday to Thursday, which stretched the sequence to about
  four weeks), no new companies after 12 December, pause 19 December to 5 January.
- **D28. Automatic pause.** `sync` pauses an active campaign on any complaint, or when more than 3% of
  uploaded leads bounced (from 20 on). Restarting needs Sidarth's OK.
- **Left open (needs Sidarth or a later run):** the backup vault repository and key; the rehearsal
  with seed inboxes; Smartlead's reply notification to Sidarth; a DMARC report address away from the
  sending mailboxes (audit M12); a different first email for the second contact at a company (M11);
  BlitzAPI as first email source once Mithun has had the sub-processor notice (D24).

## Volume (2026-11-19, Sidarth's answers)

- **D29. The NL/BE risk decision (D18, D20) covers every new Dutch and Belgian contact, not only the
  first batch.** Same conditions: low volume, identity and opt-out in every email, every stop honoured
  at once, automatic pause on any complaint (D28). Change if: a complaint, a regulator letter, or legal
  advice.
- **D30. Company size 20-1,000 employees** (was 50-500, D8). With an open admin vacancy as the
  requirement, the 50-500 pool in our sectors is about 100 companies a month; smaller firms reply and
  decide faster, and firms up to 1,000 still buy from a studio. The 80-300 sweet spot keeps its bonus,
  so they are emailed first. Change if: `learn` shows one size band without meetings.
- **More roles in the hiring search** (customs, invoicing, back office, purchasing, payroll): Jev 1.14
  still decides whether each posting is manual admin work before it counts.

## Replies (2026-12-02, Sidarth's explicit instruction)

- **D31. Quailworks answers replies itself, in Mithun's name, without waiting for Sidarth.** Sidarth on
  2 December: "I want you to take decisions as long as it delivers the results ... time is crucial and
  waiting around for me might not be ideal." So the reply check (three times each working day) answers
  interested and question replies with the brief's first answer and the Calendly link (`respond <contact>
  --send`), and a referral with one short email to the named person, in the same thread with the referrer in
  copy, when the reply gives the address. Never answered: unsubscribes and complaints (suppressed at once),
  "not now", "wrong person" and out-of-office. Every sent answer is reported to Sidarth in the chat right
  after, word for word. Still needs his "go": uploading new leads, starting or restarting a campaign, new
  spend above the caps. Change if: an answer goes wrong, or Sidarth asks to approve answers again.

## Mailboxes (2026-12-07, Sidarth's "go")

- **D32. Only healthy mailboxes send.** On 7 December two marblejarhub.com mailboxes in the campaign had
  fallen to 87% and 92% warm-up reputation (the rule to join is 95%), each still sending about 13 emails a
  day. With Sidarth's go they were unlinked the same day; they keep warming up and are linked back once
  they pass 95% again. The three getmarblejar.com mailboxes (98-100%) carry up to 45 emails a day, above
  the planned 40. Since 8 December (Sidarth: "turn it on") `sync` does this by itself, three times each
  working day (`sending.yaml mailbox_health: true`): a linked mailbox below the rule leaves the campaign,
  one of our mailboxes that passes again is linked back, and the last mailbox is never removed (reported
  instead). Every change is reported in the chat. Change if: sending volume falls below plan, or Sidarth
  wants to approve each mailbox change.

- **D33. BlitzAPI finds work emails first (2026-12-09).** The 14-day objection period for the DPA notice
  of 25 November ended with no objection from Mithun (Sidarth, 9 December), so `scoring.yaml
  enrichment_policy.email_first: blitzapi` is on, as D24 planned; FullEnrich only for the misses. Every
  address still goes through the gate and MillionVerifier. Change if: BlitzAPI's addresses bounce more
  than FullEnrich's.
- **D34. Warm-up recovery (2026-12-09, Sidarth: "warm them up again").** Warm-up was on everywhere; the
  problem was placement: over 7 days about 1 in 5 warm-up emails from the three marblejarhub.com
  (Outlook) mailboxes landed in spam (reputation 81-88%), against 0-2 of about 50 for getmarblejar.com
  (Gmail). SPF, DKIM and DMARC pass on both domains; SURBL clean. Changed in Smartlead: marblejarhub.com
  warm-up 20 to 12 a day, reply rate 25% to 40%; getmarblejar.com 20 a day, reply rate 25% to 40%.
  `sync` links a mailbox back once it is at 95% again (D32). Change if: no recovery within about two
  weeks; then ask SmartSenders about the Outlook tenant and blocklists, or replace the domain.
- **D35. marblejarhub.com: wait for the 16 December read (2026-12-11, Sidarth: "wait for the 16 Dec read").**
  Spamhaus (including DBL), SURBL and URIBL list neither domain. Smartlead support sees marblejarhub.com warm-up in
  spam rising three weeks running (about 6%, 9%, 17%) with no failed sends or blocks, so the problem is that domain's
  Microsoft tenant. Reputation covers 7 days, so 16 December is the first fair read of the lower warm-up (D34).
  The three getmarblejar.com mailboxes (about 45 a day) are enough for the 6 January restart, so marblejarhub.com
  is not needed by then. Change if: on 16 December the domain has not turned (still under 90%, spam share not
  falling) or SmartSenders says the tenant will not recover; then propose a costed replacement domain for
  Sidarth's go (new spend and a Smartlead change).

## Copy v2 and a bigger list (2026-12-14, Sidarth: "Go build v2")

- **D36. Orders only, a lighter ask, more companies.** (Reply counts corrected in D39.) First batch (100 people, 25 Nov to 14 Dec): 4 replies, all
  on email 1 (1 referral, 1 wrong person, 2 out of office), 0 meetings. Every reply came from the orders version
  (2 of 28 people) and the operations persona; the invoices version gave 0 of 74, and emails 2-4 gave 0 of 88.
  A 1% useful-reply rate is normal for cold email, so the main limit was list size (102 companies), then the
  ask. Changes in `templates/sequence.yaml`:
  - one process, orders ("from an incoming order (email or PDF) to entry in your system"); invoices dropped;
  - email 1 ends with an easy question (is this a problem worth solving, or under control?), not a call request;
  - email 2 describes the order flow and asks for the call; email 3 asks who owns order entry (referral);
    email 4 is the polite close. Same claims as v1: no integrations, timelines, prices or free work.
  - Unsent drafts were redrafted with v2 (125, all passed `approve`); the 102 sent drafts are kept as sent.
  List: Tier 3 joins the send plan (`sending.yaml send_tiers`), and `hiring.yaml company_searches` adds
  wholesale and manufacturing companies in NL from BlitzAPI (flat plan) next to the monthly hiring search.
  January target: about 220 people emailed, at least 2% useful replies, at least 2 meetings.
  Change if: the first 100 people on v2 give no useful reply (then change the offer, not the wording), or
  finance or owners reply better than operations.
- **D37. Daily cap raised (2026-12-15, Sidarth: "raise the daily cap... more inboxes once we have at least one
  meeting booked").** `limits.yaml`: 40 to 75 emails a day, 18 to 25 per mailbox. In Smartlead: the three
  getmarblejar.com mailboxes from 15 to 25 a day, and the campaign from 10 to 18 new leads a day (75 / 4 steps).
  The three marblejarhub.com mailboxes stay at 15 and out of the campaign (D35). Real capacity now is
  3 x 25 = 75 a day, about 18 new companies a day, about 290 in January's 16 sending days, so most of the
  306 first contacts. Guards: `auto_pause` on bounces, `mailbox_health` unlinks a mailbox below 95%.
  New mailboxes only after the first booked meeting (Sidarth). Change if: a getmarblejar.com mailbox falls
  below 95%, bounces pass 2%, or a spam complaint comes in; then back to 18 per mailbox.
- **D38. Replace marblejarhub.com, don't add to it (2026-12-17, Sidarth: "What is the right strategy... do
  that").** Smartlead support (16 Dec) confirmed marblejarhub.com is not recovering (80-84%, about 19% of
  warm-up to spam) and advised SmartSenders' Replace: a new domain with three fresh mailboxes. Asked support to
  process it as a swap (still six mailboxes, so within the "no new inboxes before a meeting" rule), to name the
  price first if it costs more than now, and to cancel marblejarhub.com once the new ones are live. Why: all of
  January otherwise rests on one domain at 25 a mailbox; a second healthy domain lets getmarblejar.com go back to
  18 a mailbox and keeps sending if one domain slips. Ordered by 18 Dec, it is warm around 6-8 Jan. When it
  arrives: add the domain to `sending.yaml` `mailbox_domains`, warm-up at 15, link it only when warm
  (`min_warmup_days`, 95%+). Capacity is not the bottleneck: the January test (D36) is. Change if: the
  replacement costs more than about $15 a month extra (then cancel marblejarhub.com and stay on one domain).

## Pipeline audit (2026-12-23, Sidarth: "do a complete audit and optimize")

- **D39. What the first batch really showed, and what changes.** Corrects D36: the reply texts show 1 real reply
  (the referral), 1 delivery failure that had been filed as "wrong person", and 3 out-of-office. So 1 human reply
  from 102 people, 1 bounce, 0 meetings. "Orders beat invoices" rested on one person and is not evidence; orders
  stays as the single message because one message is testable, not because it won.
  Reading: 320 emails is less than the 360 to 500 per meeting that agencies publish (their own figures), so no
  meeting yet is not proof of failure, but nothing shows it works either. Weak points, in order: no proof in the
  email or on the client's website (which leads with other services); little volume; two thirds of openings generic;
  inbox placement at Microsoft (most recipients) never measured; mailbox connections that fail unnoticed.
  The data tools are not a weak point (about $0.17 per usable contact).
  Changed now:
  - a delivery-failure notice counts as a bounce and is suppressed, never as a reply (`l6_send.py`);
  - a vacancy is quoted only when the role plausibly includes order entry (`quote_title_only`, `quote_title_never`);
  - project and construction sectors are held, operations go before owners and finance (`hold_industries`,
    `persona_order`): 274 companies ready for January, 69 of them Tier 1-2;
  - the campaign is paused in Smartlead. D27's holiday pause had been recorded but never applied: 55 follow-ups
    went out on 21 and 22 December.
  Tools: keep Smartlead (its API starts at Pro, $94; Instantly has an API from $47, but moving six mailboxes and
  two offers mid-test costs more than it saves), BlitzAPI, MillionVerifier and Jev. FullEnrich is only a fallback now:
  no monthly renewal. No new tool is bought before a placement test shows a need.
  Stop rule: after 100 new people on v2 with no interested reply, stop emailing and change the offer. No meeting by
  the end of January: stop the paid tools for this client until the offer has proof.
  Change if: the placement test shows spam at Microsoft (then fix delivery before sending anything).

- **D40. Collect before the BlitzAPI plan ends (2026-12-26, Sidarth: "make the best use of the tool... get as much
  contacts or detail data that you want").** The plan resets on 16 January and is likely to be cancelled. This client's
  cap goes from 5,000 to 40,000 records. Collected once, in this order:
  - every company in our order-heavy sectors with 20-1,000 people in NL, BE, the UK and Ireland (company data only,
    no expiry), plus companies hiring for order and admin work, and their job postings;
  - then the website check and scoring; then people and work emails for the strongest companies only, from the flat
    plan alone (`contacts --flat-plan-only`, no paid FullEnrich).
  Limits: at most two people a company, business data only, no phone numbers (legitimate interest assessment). People
  we never email are deleted after 90 days (`retention`), so we look up only as many as can be emailed by then.
  UK and Irish contacts are held from upload (`sending.yaml hold_regions`) until Sidarth clears that market (D7).
  Stored in the engine database with encrypted backups, not in Quailworks' HubSpot portal: that would mix The Marble
  Jar's data with Quailworks' own (DPA article 8.4). Change if: The Marble Jar gets its own HubSpot portal.

- **D41. Collect people without AI decisions while Jev 1.14 is off (2026-12-26).** The shared OpenRouter key has used its
  fixed $10 limit, and the plan with the people data ends on 16 January. So `contacts --collect-only` stores people and
  work emails from the flat plan using the title rules alone, with the status `collected`. The send gate never reads that
  status: nobody collected this way can be emailed until `contacts --rank-collected` has asked Jev 1.14. No other model
  stands in. The 90-day deletion rule runs from today for these people. Change if: Jev is back before the plan ends (then
  score companies first and look up people in the normal way).

  Result (2026-12-26): 13,371 scored companies in the database (1,273 before): 153 Tier 1, 257 Tier 2, 12,961 Tier 3, the new
  ones scored by rules only. 1,198 people collected at 1,068 companies, 825 with a work email; 740 of those pass the send
  gate's hard checks (577 NL and BE, 163 UK and IE, held by `hold_regions`), 85 fail on domain or country. About 23,700
  records used. Unused collected people reach the 90-day deletion date on 26 March 2027.

## Needed from Mithun (only what we cannot do for him)

One message, at launch, a few minutes:

1. **Done (11 November 2026):** Mithun accepted the data processing agreement in writing
   (GDPR Art. 28). The user keeps his message as the signed copy.
2. **A booking link or two time slots a week** for meetings. Until then, Quailworks forwards
   interested replies to him and proposes times.
3. **Sent 25 November 2026** (launch day): the launch message asking for the booking link, the list of
   102 companies (D11, for information), and the DPA notice (Annex 2 update, BlitzAPI as sub-processor).
   No objection by 9 December means BlitzAPI may be used as the first email source (D24).
4. **Booking link received 27 November 2026** (Calendly, 30-minute intro call). It is in
   private/sender.yaml, so every meeting brief's suggested answer now offers it.

Everything else is decided above.
