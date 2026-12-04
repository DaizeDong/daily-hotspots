# Private Data and Recovery

Read this to see where a run writes, how an interrupted run is recovered and how a finished run's
workspace is compacted. The companion's tree, one described node per file, is
[layout.json](layout.json) and is rendered below; how the companion is selected and set up is in
[CONFIG.md](CONFIG.md).

## Reads Degrade, Writes Fail

Real observations live only in the PRIVATE companion. Before it is initialized, read-only helpers
and offline previews (`run.py --dry-run --no-ledger`) may use the config.schema.json defaults; every
writer raises `ArchiveDirNotInitialized` or `RosterPathNotInitialized`. Nothing falls back to this
repository or to an unversioned directory.

## Reaching Files by Address

Code never builds a companion path. It asks `skills/daily-hotspots/scripts/store.py` for an address
(`store.path("pulls", month="2026-12")`), which resolves it through `fleet_guards.runtime` from the
tree below. Wrappers do the same from PowerShell:

```powershell
python skills/daily-hotspots/scripts/store.py path digests year=2026 date=2026-12-01
python skills/daily-hotspots/scripts/store.py path run-log --run-id daily-2026-12-01
python skills/daily-hotspots/scripts/store.py dir pulls
```

The companion is `--companion`, then `DAILY_HOTSPOTS_CONFIG`, then the proven sibling clone. The
machine-local root (locks, the in-flight marker, task logs) is printed by `config_cli.py where`.

## Runtime Writes

`skills/daily-hotspots/scripts/private_storage.py` checks every companion destination by path only:
it must sit inside a separate Git worktree found by its nearest `.git` marker, never inside this
source tree, its Git metadata, a bare repository, a link or a hardlink. No subprocess runs. Atomic
replacement stages under the companion's ignored `.staging/`.

The daily wrapper logs into its run folder (`run-log`); the weekly yield pass and the monthly
identity sweep log into the machine-local `task-logs` tree. An explicit `-LogDir` must pass the
companion check before any file opens. After each run the wrapper commits every top-level data node
the skill writes (`store.data_pathspecs()`), then pushes. Which module writes which node is the
table in [push and archive](skills/daily-hotspots/reference/push-archive.md).

## Run Identity and Workspace Recovery

A logical run is `daily-<date>`; its folder is `data/runs/<date>/`, and everything about that run
lives there:

- `run.py --sources` freezes the selected roster batch in `sources.json` before any pull, stores pull
  receipts in the `pulls` ledger and moves the cursor in `data/roster/state.json` once, after every
  selected handle succeeds. Partial batches keep their successful receipts for replay under the
  same run ID ([roster evolution](skills/daily-hotspots/reference/roster-evolution.md)).
- The finalizer reserves `handoff.json` before the deterministic tail runs, and every non-preview
  `run.py --in` reserves `delivery.json` before sending. Successful and uncertain claims stay
  reserved; changing the candidate input does not authorize another send. Dry runs reserve nothing.
- The wrapper works in `workspace/` (`$DAILY_HOTSPOTS_RUN_DIR`): raw responses, helper scripts,
  readiness receipts and snapshots; transport helpers use `transport-<attempt>/` beneath it.

A normal run writes its result before completing its delivery claim, copies the exact
`candidates.json` and `result.json` bytes into the run folder, and compacts the workspace before its
archive commit. Failed runs keep their workspace as evidence and attempt publication without
retrying delivery. An acknowledged delivery followed by an archive failure must be inspected,
because the retained claim forbids retrying that run. Finalization and publication failures of the
scheduled task are covered in [scheduling](skills/daily-hotspots/reference/cron-setup.md).

To compact an existing workspace, preview first:

```powershell
python skills/daily-hotspots/scripts/runstore.py compact daily-2000-01-01 --dry-run
```

Use the real run ID, then drop `--dry-run`. Compaction requires a completed handoff claim, a
matching candidate hash, a valid result (candidates up to 20,000,000 bytes, results up to 1 MiB) and
byte-identical promotion. Links, junctions, hardlinks, nested repositories, lock or PID markers and
changed files refuse deletion. Only `runstore.py compact` may remove a workspace; claims are never
removed. Compaction never rewrites private history.

## Upgrading a Companion

A layout change ships as a transition in `skills/daily-hotspots/config/migrations.json`. Pause the
scheduled tasks and the nightly companion sync, then run `config_cli.py migrate`, read the plan,
rerun it with `--apply`, regenerate the companion README with skill-smith's `companion_readme.py`,
and commit in the companion. Schema 2 moved the flat `data/archive/` into the tree below: each run's
hashed claim and rotation files joined its run folder, monthly ledgers moved under `data/sources/`
and `data/roster/`, and historical imports joined `data/legacy/`.

## Layout

<!-- generated:layout -->
Generated from `layout.json`. Code asks for an address; the tree decides the path.

- `config/`: owner-written settings, never written by the skill
  - `watchlist.json` `watchlist`: Tracks, thresholds, lanes, delegation and delivery choices; overrides of the schema defaults only (validated by `config.schema.json` document `watchlist`).
  - `roster.json` `roster`: Curated X accounts the roster loop reads; enabled is the owner's intent (validated by `config.schema.json` document `roster`).
  - `task-secrets.json` `task-secrets`: Which credential-store entries the monthly sweep's launcher injects as environment variables; entry names only, never values.
- `secrets/`: credentials, never printed
  - `pseudonym-salt` `pseudonym-salt`: HMAC salt behind author pseudonyms; a new value breaks pseudonym continuity, so it is never regenerated (written by the owner; versioned, recovery never-regenerate; secret `pseudonym_salt`).
- `data/`: everything else the skill keeps
  - `opportunities.jsonl` `opportunities`: Every accepted card with its scores, evidence and delivery status; append-only, the canonical record (protected).
  - `dedup-state.json` `dedup-state`: Cross-day fingerprint state: first and last seen, push count and cluster per canonical key; replaced atomically.
  - `digests/{year}/{date}.md` `digests`: The full daily headline digest, one per day, that the delivered message links to.
  - `completeness.json` `completeness`: Latest scan of the digests for missing days (rebuild: `python skills/daily-hotspots/scripts/completeness.py --report <path>`).
  - `sources/` `sources`: What collection pulled, month by month.
    - `pulls/{month}.jsonl` `pulls`: One line per successful pull of a roster account or community source: the yield denominator the weekly pass replays (protected).
    - `observations/{month}.jsonl` `observations`: Everything one run collected, keyed by run, so the scoring leg can report what was dropped (protected).
    - `errors/{month}.jsonl` `pull-errors`: Failed pulls, kept apart from the denominator so an unreachable source is never read as an empty one.
  - `roster/` `roster-upkeep`: Runtime state and reviews that keep the roster honest.
    - `state.json` `roster-state`: Rotation cursor, committed rotation receipts and the yield pass's reversible suppressions.
    - `review.md` `roster-review`: Weekly yield review: pruned accounts and proposed additions waiting for the owner.
    - `identity/{month}.json` `identity-sweeps`: Monthly sweep of every roster account for renames and dead accounts; report only.
  - `runs/{run}/` `runs`: One folder per daily run, named by the run id without its daily- prefix: what it planned, claimed, produced and logged (protected).
    - `sources.json` `run-sources`: The frozen source batch and roster position, written before any pull so a retry selects the same batch.
    - `handoff.json` `run-handoff`: Handoff claim: the candidate hash and state reserved before the deterministic tail ran.
    - `delivery.json` `run-delivery`: Delivery claim reserved before sending; a completed or uncertain claim forbids another send.
    - `candidates.json` `run-candidates`: The exact candidate input, kept for replay.
    - `result.json` `run-result`: The run's compact result.
    - `log.txt` `run-log`: The wrapper's diagnostics for this run.
    - `workspace/` `run-workspace`: Raw responses, helper scripts and receipts while the run works; removed by compaction once its replay files and claim are kept, retained as evidence otherwise.
  - `legacy/` `legacy`: Records imported from layouts before the companion existed; read only for recovery, never written (written by the importer; protected).
- local, `%LOCALAPPDATA%/skill-local/daily-hotspots-<id8>/`: losable caches, logs and scratch
  - `sources.lock` `sources-lock`: Held while a source transaction writes receipts; a stale one needs inspection before the next collection.
  - `roster.lock` `roster-lock`: Held while the rotation cursor moves.
  - `inflight.json` `inflight`: Marker of the daily run in progress, so the next start can report one that never finished.
  - `logs/` `task-logs`: Diagnostics of the weekly yield pass and the monthly identity sweep.

Skeleton: `.companion`, `.skill-config.json`, `README.md`, `.gitignore`, `automation/tasks.local.json`, `notes/` (the owner's, never read by the skill).
<!-- /generated:layout -->
