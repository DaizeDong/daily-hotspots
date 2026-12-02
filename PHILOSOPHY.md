# daily-hotspots Design Philosophy

daily-hotspots optimizes for a daily message a product builder can act on without rechecking it:
every ranked card is corroborated, scored the same way every day and never repeated as news. It
gives up volume, speed to the earliest rumor and convenience of reruns to get there.

## What It Will Not Trade Away

- A ranked card always rests on at least two independent origins after merging.
- An empty day is reported as empty, never filled.
- Real observations, rosters and credentials stay in the PRIVATE companion; this repository has no
  fallback for them.
- An uncertain delivery is never resent automatically.

## Boundaries

daily-hotspots owns the cadence, the watchlist, cross-day state, scoring, delivery and the private
archive. It does not research one topic on demand (that is `market-intel`), does not give trading
signals, and does not rebuild search or verification: deep dives on selected cards go to
`market-intel` or `small-cap-deepdive`.

## Principles

### The Model Proposes, Deterministic Code Disposes

Candidates, dimension scores and `why_now` are model judgments and stay uncertain. Classification,
scoring, deduplication and schema checks are pure Python (`score.py`, `dedup.py`, `verify_gate.py`,
driven by `run.py`), so the same candidates always produce the same admission decision and a bad card
is blocked rather than argued with. A change to a guardrail needs explicit review. Rejected
alternative: letting the model rank and admit cards directly, which reads well and cannot be
reproduced or audited the next day.

### Merge, Then Count Origins

Reprints of one report are one origin, so signals are merged across sources before independent
origins are counted, and ranked cards need at least two. This can delay an early opportunity by a
day; single-origin leads therefore appear only in the labeled, unverified community pulse, and a lead
that gains a second origin later becomes a card. Rejected alternative: counting articles or sources
before merging, which lets repeated coverage pass as corroboration.

### Own the Seam, Delegate the Engine

This skill owns what changes daily (cadence, watchlist, state, delivery). Search, verification and
synthesis for a selected opportunity go to the research skills under four delegation gates and a
small daily budget, described in [delegation](skills/daily-hotspots/reference/delegation.md). The
gates are caller obligations; no code enforces them. The full deep-dive report stays in the PRIVATE
archive and only a summary returns to the card. Rejected alternative: a second search and
verification stack inside this skill, which would drift from the one the research skills maintain.

### 宁缺毋滥 (Quality Over Quota)

A daily schedule does not oblige a fixed number of cards. Every push and archive path checks the
score and origin thresholds, and a completed collection with nothing qualifying reports
`今日无合格机会`. A failed or unchecked source stays visible in the coverage line and cannot establish
a quiet day. Rejected alternative: a fixed daily quota, which fills slow days with filler and teaches
the reader to skim.

### Guardrails Only Tighten

`config/watchlist.json` overrides the schema defaults, and `lib._clamp_guardrails()` then floors the
independent-origin minimum and the archive and push score bars at their shipped values and unites
`exclude` with the built-ins, recording every clamp that bit. A user can make the radar stricter but
never weaker. Rejected alternative: fully user-tunable thresholds, where one config edit can flood
the channel with single-source cards.

### State Is Durable and Idempotent, Never Re-Derived

Cross-day identity is a content-derived key in the `schedule-reminder` ledger (`api_version 1.0.0`),
so a repeated observation updates the same opportunity and is suppressed or resurfaced instead of
pushed again. The watermark advances only after a successful run. Source receipts stop duplicate pull
counts and cursor moves, and logical-run delivery claims block a resend after success or an uncertain
result. Recovery therefore depends on retained evidence ([DATA.md](DATA.md)); it does not make a full
same-day rerun safe. Rejected alternative: recomputing state from the day's collection, which
re-pushes yesterday's news whenever a run is repeated.
