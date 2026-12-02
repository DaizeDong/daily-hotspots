# Private Data and Recovery

Read this to see where a run writes, how an interrupted run is recovered and how the companion's
working files are compacted and reviewed. Every artifact's path, producer, consumer and retention is
declared in [storage.contract.json](storage.contract.json); how the companion is selected and set up
is in [CONFIG.md](CONFIG.md).

## Reads Degrade, Writes Fail

Real observations live only in the PRIVATE companion. Before it is initialized, read-only helpers
and offline previews (`run.py --dry-run --no-ledger`) may use the config.schema.json defaults; every writer raises
`ArchiveDirNotInitialized` or `RosterPathNotInitialized`. Nothing falls back to this repository or to
an unversioned directory.

## Where DATA Lives

Everything a run writes sits under the companion's `data/`: the archive in `data/archive/` and the
runtime roster state (rotation cursor, committed rotation receipts, the yield engine's reversible
suppressions) in `data/roster-state.json`. The owner's configuration under `config/` is never
written by a run.

## Runtime Writes

`skills/daily-hotspots/scripts/private_storage.py` checks every runtime destination by path only: it
must sit inside a separate Git worktree found by its nearest `.git` marker, never inside this source
tree, its Git metadata, a bare repository, a link or a hardlink. A companion cloned inside another
checkout is accepted. No subprocess runs. Atomic staging uses the narrow `.staging/` patterns in the
storage contract.

Wrapper logs default to `logs/` beneath the resolved archive; an explicit `-LogDir` must pass the
same check before any file opens, and a failed check creates no fallback log. Completeness reports
are written as `completeness.json` beneath the archive. Which module writes which archive file is
the table in [push and archive](skills/daily-hotspots/reference/push-archive.md).

## Run Identity and Workspace Recovery

`run.py --sources` freezes the selected roster batch and stores source plans and pull receipts
under `data/archive/` and the cursor in `data/roster-state.json`. It advances the cursor once, after every selected handle succeeds;
partial batches keep their successful receipts for replay under the same run ID
([roster evolution](skills/daily-hotspots/reference/roster-evolution.md)).

Every non-preview `run.py --in` reserves its logical run ID under `delivery-claims/` before
processing. Successful and uncertain claims stay reserved, and changing the candidate input does not
authorize another send. Dry runs reserve nothing.

The wrapper works in `data/archive/workspaces/<run-id>/` (or `data/archive/` in that layout).
`DAILY_HOTSPOTS_RUN_ROOT` may select another PRIVATE versioned location in the same companion;
automatic compaction requires that. Raw responses, helper scripts, logs, readiness receipts and
snapshots go in `$DAILY_HOTSPOTS_RUN_DIR`; transport helpers use `transport-<attempt>/` beneath it.
A normal run writes the result before completing its delivery claim, preserves the exact
`candidates.json` and `result.json` bytes under `data/archive/runs/`, and compacts the workspace before
its scoped archive commit. Failed runs keep their evidence and attempt scoped publication without
retrying delivery. An acknowledged delivery followed by an archive failure must be inspected,
because the retained claim forbids retrying that run. Finalization and publication failures of the
scheduled task are covered in [scheduling](skills/daily-hotspots/reference/cron-setup.md).

To compact an existing workspace, preview first:

```powershell
python skills/daily-hotspots/scripts/runstore.py compact daily-2000-01-01 --src "$env:DAILY_HOTSPOTS_CONFIG/data/archive/workspaces/daily-2000-01-01" --archive-dir "$env:DAILY_HOTSPOTS_CONFIG/data/archive" --dry-run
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
unresolved workspaces or incident evidence. The retired legacy imports under `data/archive/logs/` and
`data/archive/imports/` accept no new writes; their retention and exact-byte recovery rules are in their
contract entries.
