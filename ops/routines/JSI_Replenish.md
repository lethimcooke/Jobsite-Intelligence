# JSI replenish (Mon, Wed, Fri 4:55 PM ET)

Separate from sending: adds send-ready first touches to the reserve without touching records planned or drafted for today
or the next business day. Scaled from ASI (5 first touches a day instead of 15): **target 25 newly ready first touches
a week** (about 8 a run); **reserve line 50** ready (10 business days).

**User, Dec 4: fill the share.** Every send day now goes out at the full 15, and first emails fill what the due
follow-ups leave (5 to 15 a day, about 10 on average). The reserve drains about twice as fast, so the real targets are
**50 newly ready first touches a week** (about 17 a run) and a **reserve line of 100**. Always run in full mode until the
reserve is over 100, and treat a run that adds fewer than 17 as SHORT.

**New-metro reminder (user, Dec 4: "remind me when we need to open other JSI metros").** Do not open a metro yourself
(each needs its own sender alias the user creates, as DFW did). Put `ALERT: OPEN A NEW METRO` at the top of the run log
line and the run's report when any of these holds: two SHORT runs in a row; the ready reserve covers under 3 send days
(about 30) after this run; or Houston and DFW searches return mostly known domains, nationals or lead-gen templates (fewer
than 1 new own-site email per 5 searches). Name the next metro to open (Austin; San Antonio opened Dec 4), its estimated
hauler pool from `pull_haulers.py --metro <X>` if it supports it, and the alias step (e.g. satxjobsite@, never an ASI alias).

**Run targets.** Two numbers, both logged:
- **8 send-ready first touches added**, all from usable addresses (MillionVerifier ok, or published on the hauler's own
  site under the tracker's rules). Step 1 comes first and is the main source.
- **150 new addresses found for verification (user, Nov 24, same as ASI; was 20).** Never skip or cut the search short
  because of an unverified backlog: finding addresses for the user to verify is this routine's main job, and a big backlog
  is fine. Stop only at the target, the time cap, or 5-hour usage over 90%. Hauler-first: FMCSA and Comptroller pulls (`scripts/enrich_haulers.py`,
  `scripts/pull_haulers.py`), then Exa (two queries per service and area, `numResults=10`), then Crawl4AI for own-site
  emails. A hauler qualifies when its email is on its own site, it publishes roll-off, dumpster or portable toilet
  service, and a fresh TCEQ site sits in an area it publishes.
- **No copy before verification.** An unverified address gets a `data/to_verify_<today>.csv` row (columns email, company,
  metro, site: the matched site's RN) and nothing else: no copy, no queue row.
- **Reserve full (ready at or over 50): focus mode.** Still run, but only where leads come easiest: read
  `data/research/yield.csv` and work the 2 service and area pairs with the most own-site emails per search over the last
  3 runs (a pair with no history counts as average). Targets drop to 100 new addresses (user, Nov 24); step 1 still runs first; stop at
  45 minutes. Every run appends one row per pair it worked to `data/research/yield.csv` (columns date, metro, service,
  area, searches, own_site_emails, send_ready_added; create it with that header if missing).
Work until both targets are met or the run reaches 2 hours (45 minutes in focus mode), as ASI. If it ends short, the run log line
starts with "SHORT:" plus the counts and says what ran out (fresh ACTIVE sites, haulers with an own-site email, or
verified haulers to match); that line is an alert.

Read `README.md` here, `AGENTS.md` (prospector rules), `docs/Outreach_Copy_v2.md` (S1) and the tracker's site rules
(45-day window, ACTIVE, priority 1-2, not named for a person, used once). Claude buys nothing.
PY = `D:\Workspace\austin-signage-repo\local\tools\asi-venv\Scripts\python.exe`. Scratch: `D:\Workspace\austin-signage-repo\local\tools\scratch\routines\<today>\jsi\replenish\`.
Call `get_usage` first (README, Logging).

1. **Recover what is close to ready** (cheapest):
   - Verified haulers with no live first touch (`data/verified_emails.csv` Deliverable, older `data/verified_*.csv` ok, own-site
     catch-all under the tracker's rule): match each to a fresh site from step 2, write the S1.
   - Held stale rows (`status: held_stale`): a fresh ACTIVE site in the same hauler's published area -> rewrite the S1 with
     the new hook, convert into a new queue `ops/queue/JI-<B>R-S1.json` and leave the old row held.
2. **Sites:** `PY scripts/pull_noi_sites.py --metro Houston --days 45 --out <scratch>\sites_houston_<today>.csv`. Keep priority
   1-2, a business operator, not person-named, record date at most 30 days old today (so it survives to a send day inside
   45), and not used in any `data/packet_*.csv`. Check each kept site live with `node ops/routines/tools/hook_recheck.js <TXR15 IDs>`
   (ACTIVE only; PENDING sites are rechecked next run). Run every metro with a sender in `ops/rules.json`: Houston, DFW, and San Antonio (sajobsite@ since Dec 4; `--metro "San Antonio"`, Bexar, Comal, Guadalupe; list `data/hauler_list_san_antonio.csv`).
3. **Haulers for the kept sites:**
   - **Named haulers first (user, Nov 24):** work `data/research/hauler_names_to_work.csv` (Comptroller/FMCSA names we
     don't have; `pull_haulers.py` gives names only, never a website or email). Take rows with `status` todo, fitting names
     (`name_fit`) first, then the rest: Exa by name (`query="<company> <yard city> TX"`, `numResults=5`) to find the hauler's
     own site, then Crawl4AI its home and contact pages. Set each row's `website`, `email`, `status` (`found`, `no_site`,
     `no_email`, `national`, `not_a_hauler`) and `checked_on`; found emails go to `data/to_verify_<today>.csv` and the hauler
     list like any other. Re-running `pull_haulers.py` appends only names not already in the file or the hauler lists.
   - FMCSA and Comptroller (`enrich_haulers.py`, `pull_haulers.py`); then Exa by service and area (PowerShell only):
     `& (Join-Path (npm prefix -g) 'mcporter.ps1') call exa.web_search_exa query="roll-off dumpster rental <area> TX" numResults=10`
     and `"portable toilet rental <area> TX"`. Time each search; save raw output under scratch.
     **Exa connector (user, Dec 1):** when the claude.ai Exa connector's tools are loaded in the run, search with its web search tool instead (same queries and result counts); it is signed in, so it should hit fewer 429s than keyless mcporter. Use its "find similar" search on the site of a shop that replied or bought to find lookalike firms in the same metro. If the connector is missing or fails, fall back to mcporter and say so in the run log.
   - Own-site evidence with Crawl4AI: `D:\Workspace\austin-signage-repo\local\tools\crawl4ai-venv\Scripts\python.exe ops/routines/tools/crawl_sites.py <scratch>\sites <home, services and contact URLs>`.
     Services and areas from the hauler's own pages; email only if published there (grade A), else the contact form URL
     (Option A forms stay with the user, CLAUDE.md). Skip national haulers, franchises and anyone in another business's list.
4. **Packet and dedupe:** `PY scripts/build_packet.py ...` (or by hand in its columns) into `data/packet_<B>.csv` (batch `<B>` =
   next H number), then `PY scripts/check_packet.py data/packet_<B>.csv`: 0 flags, or drop the flagged rows (never edit
   lists to clear a flag).
5. **Verification and copy:** rows with usable evidence get the S1 now: `PY scripts/write_s1.py --packet data/packet_<B>.csv --metro Houston --out outreach/<B>_S1_Copy.md`
   (review the names table), `check_copy.py ... --stage S1`, `check_packet.py outreach/<B>_S1_Copy.md` (0 flags), then
   `ji_ops.py convert outreach/<B>_S1_Copy.md --batch JI-<B> --city Houston --stage S1 --title-prefix <B> --out ops/queue/JI-<B>-S1.json`,
   fill `hook_type`, `validate` PASS for the next send day. Not planned here. Rows without evidence go to
   `data/to_verify_<today>.csv` (append if it exists) with no copy and no queue row; add the hauler to
   `data/hauler_list_houston.csv` as `Not contacted`.
5a. **Owner names (user, Dec 1: mirror of ASI).** After queue rows exist, run
   `D:\Workspace\austin-signage-repo\local\tools\sellbird-venv\Scripts\python.exe ops/routines/tools/owner_names.py --repo . find --lists "data/hauler_list_*.csv"`.
   It reads each open S1 hauler's own site for the owner (Sellbird's free people finder, no model calls) and writes
   `data/owner_names.csv`. Mark each `candidate` `ok` only for a real person named as owner, founder or president of that
   hauler; `reject` slogans, brands or a name other than the one the address belongs to. Then `... owner_names.py --repo . apply`
   turns "Hi <company> team," into "Hi <First>," and `validate` each changed queue. Never guess an owner's address.
5b. **MillionVerifier: website only, one CSV for ASI and Jobsite (user, Nov 20).** Never call the API; the tool has no API
   code and never reads `MILLIONVERIFIER_API_KEY`.
   - Import first: `PY -I ops/routines/tools/mv_bulk.py --repo . import-inbox` (every results file in
     `D:\Workspace\austin-signage-repo\verify\inbox\` and `inbox\done\` without a Jobsite marker; only addresses in Jobsite's open batches are
     taken, ASI's rows are ignored; it writes `<file>.jsi_imported.txt` beside each file). Never move or delete files there:
     ASI moves a file to `done\` once both businesses have imported it. Then write copy (step 5) for every new ok row, and
     for catch-all rows whose address is on the hauler's own site, matched to its site.
   - Export last: `PY -I ops/routines/tools/mv_bulk.py --repo . collect --max 1000` appends the new addresses to
     `D:\Workspace\austin-signage-repo\verify\outbox\<today>.csv` (columns `email,business`, business `JSI`; it creates the file with that header
     if missing and never repeats an address already there; an open, unverified batch never blocks a new one). The run report ends with: "Verify
     `D:\Workspace\austin-signage-repo\verify\outbox\<today>.csv` on the MillionVerifier website and save the results file in
     `D:\Workspace\austin-signage-repo\verify\inbox\`." Log the batch id, rows, and per-result counts of each import.
6. **Record the run:** commit and push (only files this run changed), then one line in `run_log.md`: sites pulled and kept,
   haulers found (Exa searches and seconds per search), send-ready added (verified), unverified rows queued, ready reserve
   and business days, week's total against 25, mode (full or focus), usage. Alert when SHORT (fewer new addresses than the
   run's target), or when the week's added ready rows are under 15 by Friday. An unverified backlog is not an alert; the
   run report always ends with the verify line.
