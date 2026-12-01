# The Private Companion: Setup, Tuning and Recovery

Load this when setting up, tuning or switching the companion, or when recovering an interrupted run.
Field defaults live in `scripts/lib.py:DEFAULT_CONFIG`; the companion's artifact layout, producers
and retention live in [storage.contract.json](../../../storage.contract.json). This file explains the
workflows that use them.

## What the Companion Is

All configuration and every real run output live in a separate PRIVATE Git repository
(`daily-hotspots-config`) that you create. This repository never holds either, and there is no
fallback into it. The daily wrapper commits, rebases and pushes the archive after a successful run,
so before collection it requires an attached branch with a locally available upstream and exactly
one fetch and one push URL; a detached branch, a missing upstream or several URLs stop the run. The
runtime does not query visibility: PRIVATE publication is enforced at commit time by the
fleet-guards hooks.

Daily archive commits include the effective `roster.json`. The weekly applying yield pass checks the
same publication repository before it runs and commits and pushes the roster afterwards;
`-ReportOnly` neither publishes nor needs a publication branch. A publication failure stays a
failure even after local pruning completed: inspect the retained local state before retrying.

## Discovery and Switching

`DAILY_HOTSPOTS_DATA_DIR` selects the DATA directory and `DAILY_HOTSPOTS_CONFIG` the companion root;
the shared fleet_guards resolver checks them in that order, then a proven sibling
(`daily-hotspots-config` beside this repository), and nothing else: no home-directory location, no
XDG search. An explicit invalid selector fails rather than falling through. Runtime uses an existing
`data/` child when present, otherwise the companion root; roster and archive follow that choice.
`--config-dir` on the doctor selects one companion in isolation from inherited selectors.

A companion is self-contained, so you can keep several and switch by repointing the variable and
clearing or updating any DATA override:

```bash
export DAILY_HOTSPOTS_CONFIG=~/configs/work       # config A
export DAILY_HOTSPOTS_CONFIG=~/configs/personal   # config B, same skill, different state
```

To confirm a swap, initialize both, run `verify_config.py --config-dir <each>`, then flip the
variable; both must report READY.

## First-Time Setup

Create or clone the PRIVATE companion first; the initializer does not create the Git repository.
Install the sibling skills the README lists.

```bash
python skills/daily-hotspots/scripts/init_config.py --out <companion dir>
export DAILY_HOTSPOTS_CONFIG=<companion dir>   # not needed for a sibling companion
python skills/daily-hotspots/scripts/verify_config.py
```

The initializer writes `{"schema_version": 1}` as `watchlist.json`, an empty `roster.json`, an empty
`registry.json`, a `.gitignore` and `secrets/`, and preserves existing files unless `--force` is
given. The doctor checks configuration, the effective roster path and local dependencies; MCP
reachability is probed only with `--check-mcp`. An unreadable or malformed watchlist holds the run
instead of falling back to default thresholds and exclusions.

## What You Author

- **`watchlist.json`**, deep-merged over `DEFAULT_CONFIG`. Every key is optional. A list you supply
  replaces the default list, except `exclude`, which is united with the built-ins. Print the
  defaults rather than trusting any copy:

  ```bash
  python -c "import sys,json;sys.path.insert(0,'skills/daily-hotspots/scripts');import lib;print(json.dumps(lib.DEFAULT_CONFIG,ensure_ascii=False,indent=2))"
  ```

  What each knob does to a card is in [scoring](scoring.md), the source blocks in
  [collect](collect.md), the `yield` block in [roster evolution](roster-evolution.md) and the dedup
  knobs in [dedup evolution](dedup-evolution.md). Knobs a module reads with its own fallback, outside
  `DEFAULT_CONFIG`: `scoring.bandit.enabled` (literal `true` turns the bandit on permanently;
  `run.py --bandit` turns it on for one run) and `scoring.dedup_char_ngram_threshold` / `_n`. If you
  replace `tracks`, keep a keyword-less catch-all equivalent to `unclassified`, last.
  `scoring.guardrail_notes` is output, not input.
- **Guardrails only tighten.** After the merge, `lib._clamp_guardrails()` floors
  `min_independent_sources`, `min_score_to_archive` and `min_score_to_push` at their defaults and
  records every clamp that bit in `scoring.guardrail_notes`.
- **`roster.json`**, the X account roster, validated by `roster.validate_roster`. It starts empty;
  add only accounts you choose to monitor. The weekly yield engine disables entries reversibly and
  proposes additions for review.

  ```jsonc
  {
    "schema_version": 1,
    "rotation_cursor": 0,          // written by roster.advance_rotation; absent = 0
    "entries": [{
      "handle": "synth_ai_01",     // no @
      "track": "ai-agents",        // must match a watchlist track id
      "tier": 1,                   // 1 = pulled every run, 2 = reserve
      "enabled": true,             // auto-prune sets false, reversibly
      "topic_filter": "(AI OR coding OR ship)",  // optional
      "added_at": "2026-07-13T00:00:00Z",
      "provenance": "seed",        // seed | approved (came through the review queue)
      "notes": "Invented example"  // optional
    }]
  }
  ```

- **`registry.json`**, an optional audit inventory (`schema_version`, `spec_version`,
  `companion_of`, `mode`, `tools`). `tools` stays empty: shared data-source keys are not duplicated
  here.
- **`automation/tasks.local.json`** (machine overrides per task ID for the tasks in
  [automation/tasks.json](../../../automation/tasks.json)) and **`automation/vault.map.json`**, the
  `credvault exec` map `{"env": {"TWITTERAPI_IO_TOKEN": "cv://<record>/<credential>"}}` the identity
  sweep uses. Both hold references only.

## Secrets

The skill has no secret of its own. Delivery goes through the shared Agent Center `#hotspots` relay
(schedule-reminder `relay.py`), which owns its webhook. MCP keys for twitterapi and brightdata reuse
`companion-config` or the client's own configuration. The identity sweep's REST key is injected by
`credvault exec`; no file holds it. The reddit lane needs no credential. `secrets/*` is ignored by
default (Mode B, out-of-band backup); a selected Mode A may version credentials in the PRIVATE
companion. If a tool ever needs a repo-local secret, put its `KEY=VALUE` pairs in
`secrets/<slug>.env` (UTF-8, no BOM). Never echo a value.

## Runtime Writes

`scripts/private_storage.py` checks every runtime destination by path only: it must sit inside a
separate Git worktree found by its nearest `.git` marker, never inside this source tree, its Git
metadata, a bare repository, a link or a hardlink. A companion cloned inside another checkout is
accepted. No subprocess runs. Missing initialization raises `ArchiveDirNotInitialized` or
`RosterPathNotInitialized`. Atomic staging uses the narrow `.staging/` patterns in the storage
contract.

Wrapper logs default to `logs/` beneath the resolved archive; an explicit `-LogDir` must pass the
same check before any file opens, and a failed check creates no fallback log. Completeness reports
are written as `completeness.json` beneath the archive. Which module writes which archive file is
the table in [push and archive](push-archive.md).

## Run Identity and Workspace Recovery

`run.py --sources` freezes the selected roster batch and stores source plans, pull receipts and
cursor state in the companion. It advances the cursor once, after every selected handle succeeds;
partial batches keep their successful receipts for replay under the same run ID
([roster evolution](roster-evolution.md)).

Every non-preview `run.py --in` reserves its logical run ID under `delivery-claims/` before
processing. Successful and uncertain claims stay reserved, and changing the candidate input does not
authorize another send. Dry runs reserve nothing.

The wrapper works in `archive/workspaces/<run-id>/` (or `data/archive/` in that layout).
`DAILY_HOTSPOTS_RUN_ROOT` may select another PRIVATE versioned location in the same companion;
automatic compaction requires that. Raw responses, helper scripts, logs, readiness receipts and
snapshots go in `$DAILY_HOTSPOTS_RUN_DIR`; transport helpers use `transport-<attempt>/` beneath it.
A normal run writes the result before completing its delivery claim, preserves the exact
`candidates.json` and `result.json` bytes under `archive/runs/`, and compacts the workspace before
its scoped archive commit. Failed runs keep their evidence and attempt scoped publication without
retrying delivery. An acknowledged delivery followed by an archive failure must be inspected,
because the retained claim forbids retrying that run.

To compact an existing workspace, preview first:

```powershell
python skills/daily-hotspots/scripts/runstore.py compact daily-2000-01-01 --src "$env:DAILY_HOTSPOTS_CONFIG/archive/workspaces/daily-2000-01-01" --archive-dir "$env:DAILY_HOTSPOTS_CONFIG/archive" --dry-run
```

Use the real run ID and archive layout, then drop `--dry-run`. Compaction requires a safe run name,
a shared PRIVATE worktree, a completed reservation, a matching candidate hash, a valid result
(candidates up to 20,000,000 bytes, results up to 1 MiB) and byte-identical promotion. Links,
junctions, hardlinks, nested repositories, lock or PID markers and changed files refuse deletion.
Only `runstore.py compact` may remove workspaces or claim files; a generic retirement command must
not. Compaction never rewrites private history.

## Storage Review

The storage contract sets a 64 MiB review budget for the companion's working files, excluding Git
metadata. It is reported, not enforced at runtime, and never evicts core observations, claims,
unresolved workspaces or incident evidence. The retired legacy imports under `archive/logs/` and
`archive/imports/` accept no new writes; their retention and exact-byte recovery rules are in their
contract entries.
