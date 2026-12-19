# Step 6, Daily schedule + digest cron

## Scheduler = OS Task Scheduler, NOT in-session CronCreate

The in-session `CronCreate` tool ends with its session. The skill's tasks are declared in
`automation/tasks.json` at the repository root and installed through background-task-core:

```powershell
python -m background_task_core install-skill --skill-root <daily-hotspots checkout> [--dry-run] <runtime arguments>
```

`DAILY_HOTSPOTS_CONFIG` must name the private companion. Machine choices (enabled, another time,
console category and description) go in the companion's `automation/tasks.local.json`, never in the
manifest. The daily task runs at an off-:00 minute (08:07) and starts `scripts/wrapper.ps1`. The wrapper invokes
`llmcall.call(prompt, mode="agent", timeout=3600)` once and inherits the installed routing, model
and fallback policy. The timeout is the wrapper's own: llmcall's agent default (1800s) gave the
head rung 1368s and cut a full collection short. The wrapper does not launch a second provider CLI
or replay an uncertain agent run.

The wrapper resolves absolute Python and Git paths, rejects the WindowsApps Python alias, and
checks the llmcall import through the same isolated shim used for the run. It sets the working
directory to the verified PRIVATE companion and sets `SCHEDULE_DB_PATH` to a local ledger path.
Log destinations must pass the companion path check before opening; failure at that stage leaves
console diagnostics and no fallback log. Abort notifications report their own delivery failure.

### Agent handoff and completion

The agent runs in Codex's `workspace-write` sandbox, so durable writes stay with the parent.
The agent therefore writes its raw collection payload to `<run dir>/sources.json` and previews signals with
`run.py --sources ... --dry-run`. After the agent returns, whatever its exit code, the parent runs
`run.py --sources <run dir>/sources.json --run-id <run id>` to record the pulls-log denominator,
pull errors and collection record, then runs the finalizer. A missing payload or a failed record
alerts.

A successful transport exit code establishes only that the agent returned. The agent writes
`candidates.json` and a `candidate-ready.json` receipt containing the current run ID, nonce and
SHA-256 of the candidate bytes. The parent validates that exact handoff, reserves the logical
run, and invokes the deterministic driver through `finalize_handoff.py`.

A reserved run remains reserved after a crash, uncertain send or failed driver result. A retry
requires inspection; a new nonce does not authorize another delivery for the same logical run.
Collection receipts and fingerprint upserts support their respective accounting and dedup steps,
but neither alone proves that finalization or delivery completed.

The wrapper checks the final digest artifact and uses pull records as a weaker diagnostic:

| rc | diagnostic meaning |
| --- | --- |
| 0 | finalizer and subsequent verification/publication steps returned success |
| 1 | preflight, transport or publication failure |
| 3 | no digest and no collection trace |
| 4 | missing/invalid handoff, or collection present without a completed digest |
| 5 | driver invocation failure or digest-clobber refusal |

Consult the stage-labelled diagnostics because finalizer and wrapper failure codes share values.
An empty day still produces an honest empty-day digest. A digest's presence alone does not prove
delivery; the driver result and retained finalization state also matter.

Archive publication observes every `add`, `commit`, `pull --rebase --autostash` and `push` exit
code. It uses the verified upstream remote and branch. A failed rebase leaves the local commit
for inspection and prevents the push.

## Weekly self-evolve yield pass, `DailyHotspotsYield`

The manifest **also declares a WEEKLY task** `DailyHotspotsYield` (Monday 08:37) →
`scripts/yield-wrapper.ps1`. It is the self-evolve loop that keeps the X KOL roster honest, and
without it the engine is **inert** (yield stays `unknown`, auto-prune never fires):

- **What it does**: replays the archive against the daily pulls-log to keep the roster honest. The
  rules, the guards and the review queue live in `reference/roster-evolution.md`; this file only
  owns the schedule.
- **No LLM**: the yield pass is a pure deterministic replay (`yield.py`), so `yield-wrapper.ps1` calls
  `python scripts/run.py --yield --apply --write-review` DIRECTLY, cheapest and most robust (no agent
  transport at all). The shipped declaration passes `-ReportOnly`, so the weekly pass is
  report-only.
- **Weekly registration**: the `daily-hotspots:yield:<week>` item is an idempotent durable trace.
  Registration is not an apply lock; repeated applies still rely on the roster-evolution guards.

## Monthly identity sweep, `DailyHotspotsIdentitySweep` (§9 guardrail 4)

Handle drift (`cygaar_dev`→`0xCygaar`) and dead accounts (`statusesCount:0`, 404/suspended) need a
`get_user_info` lookup over the roster. The producer is **`scripts/identity_sweep.py`**, a pure REST
caller using `GET /twitter/user/info`. TwitterAPI.io has shut down. To resume the sweep, inject
`BLIPBIRD_API_KEY` through the companion vault mapping for this task ($0.18 per 1,000 profiles
returned). This takes precedence over `TWITTERAPI_IO_TOKEN`, which only goes to the retired
host. Do not put either value in the roster. The sweep is deterministic and uses no MCP or LLM. It was the one missing wire: `flag_drift_and_dead` + the
`run.py --yield --user-info` ingest were already built + tested; nothing GENERATED the sweep.

- **What it does**: sweeps every ENABLED handle → writes `data/roster/identity/YYYY-MM.json`
  (`{handle: <user data>|null}`), then (`--feed-yield`) pipes it into `run.py --yield --user-info
  <sweep> --write-review` (report-only). What happens to a flag from there is
  `reference/roster-evolution.md`. A transient network error RAISES (fails loud) rather than
  silently marking a live account dead.
- **Cadence**: MONTHLY task `DailyHotspotsIdentitySweep` (day 1 @ 11:00, after the daily run's
  window) → `credvault exec` → `scripts/identity-sweep-wrapper.ps1`.

**All three wrappers share `scripts/wrapper-common.ps1`.** They resolve Python, write UTF-8 logs
after the destination check, and report abort-notification failures. The native-call helper captures
the child exit code under `Continue` so incidental stderr text does not replace that result.
The log path check can fail before a file exists; consult console diagnostics in that case.
- **Manual run**: `credvault exec --map <companion>/config/task-secrets.json -- python scripts/identity_sweep.py --feed-yield` (respects `DAILY_HOTSPOTS_CONFIG`).

## Opt-in completeness scan, `DailyHotspotsCompleteness`

Declared with `enabled: false`: `wrapper.ps1 -CompletenessOnly` daily at 09:11 names every date
without a digest (`data/completeness.json`). Turn it on with `"enabled": true` for its ID in the
companion's `automation/tasks.local.json` and re-run `install-skill`.

## Base due/tick integration (A + B)

- **A, digest trigger**: `digest.py:register_digest_item` registers the
  `daily-hotspots:digest:<date>` idempotency key. This deduplicates registration.
  Delivery is governed separately by the retained logical-run finalization claim.
- **B, follow-up todos**: high-score opportunities the user should act on can be added as base
  `task` items (`--ext x_daily_hotspots_*`), optionally `depends-on` a market-intel deep-dive item.

Delivery stays decoupled: the digest is delivered by **this skill's own relay**, NOT by the base's
tick→its-own-Discord-relay (channel + card format differ). The base is only a state store
(due/list read-only).

## Hook into an existing daily summary

This skill exposes a "今日商业机会总结" block. If a daily fixed-time summary routine exists, fold
that block into it (don't stand up a competing channel for it).

## At-least-once + dedupe on oversleep

Catch-up collection can overlap the previous observation window. Fingerprint upserts reconcile
observations, source receipts prevent duplicate consumption, and logical-run finalization claims
prevent automatic delivery replay. Inspect an uncertain prior claim before retrying.
`SCHEDULE_NOW` / `DAILY_HOTSPOTS_NOW` inject a clock for replay and tests.
