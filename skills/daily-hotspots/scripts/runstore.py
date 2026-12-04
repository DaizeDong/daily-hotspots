#!/usr/bin/env python3
"""Keep each run's replay inputs and durable claims in its `runs` folder (path-checked; PRIVATE publication is enforced at commit time).

Completed workspaces can be compacted after both replay files and the finalization
claim are preserved. Uncertain or incomplete runs keep their recovery inputs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
from pathlib import Path

SKILL = "daily-hotspots"

# Handoff and replay promotion accept the same candidate byte limit.
MAX_CANDIDATE_BYTES = 20_000_000
KEEP: dict[str, tuple[tuple[str, ...], int]] = {
    "candidates.json": (("candidates.json",), MAX_CANDIDATE_BYTES),
    "result.json": (("result.json",), 1024 * 1024),
}

_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


class RunStoreError(RuntimeError):
    """Refusal on a WRITE path. Readers degrade; writers raise (see archive.py for the same seam)."""


def run_dir(run_id: str, create: bool = True, companion=None) -> Path:
    """The run's `run-workspace` node, checked as a PRIVATE destination before it is created."""
    if not _RUN_ID_RE.fullmatch(run_id or ""):
        raise RunStoreError("run_id %r is not a safe directory name" % (run_id,))
    import store
    from private_storage import prove
    try:
        directory = prove(store.path("run-workspace", companion, run=store.run_key(run_id)))
    except (OSError, ValueError, RuntimeError) as exc:
        raise RunStoreError("cannot establish PRIVATE run workspace: " + str(exc)) from exc
    if create:
        directory.mkdir(parents=True, exist_ok=True)
    return directory


def _run_date(run_id: str) -> str:
    m = _DATE_RE.search(run_id or "")
    if not m:
        raise RunStoreError(
            "cannot read a date out of run_id %r, so the promoted slice would have no home.\n"
            "Run ids carry their date (daily-YYYY-MM-DD)." % (run_id,))
    return m.group(1)


def promote(src, companion, run_id: str, dry_run: bool = False) -> dict:
    """Copy the allow-listed slice of one run's workspace into its run folder (run-candidates, run-result).

    Returns a report naming everything promoted AND everything skipped with the reason, because a
    retention policy that quietly drops things is indistinguishable from data loss. Missing scratch
    is a refusal, not a shrug: this runs on the write path.
    """
    from private_storage import exclusive_path
    src = exclusive_path(src, inspect_tree=True)
    if not src.is_dir():
        raise RunStoreError("run scratch does not exist: %s" % src)
    import store
    _run_date(run_id)
    key = store.run_key(run_id)
    targets = {"candidates.json": store.path("run-candidates", companion, run=key),
               "result.json": store.path("run-result", companion, run=key)}
    dest = exclusive_path(targets["candidates.json"].parent, inspect_tree=False)

    promoted, skipped = [], []
    for canonical, (aliases, cap) in KEEP.items():
        chosen = None
        for name in aliases:
            p = src / name
            if not p.is_file():
                continue
            size = p.stat().st_size
            if size > cap:
                skipped.append({"name": name, "reason": "over_cap", "size": size, "cap": cap})
                continue
            chosen = (p, size)
            break
        if chosen is None:
            skipped.append({"name": canonical, "reason": "absent",
                            "looked_for": list(aliases)})
            continue
        p, size = chosen
        target = targets[canonical]
        # Never overwrite a kept file with different bytes. The archive is the record; a promotion
        # that quietly replaces yesterday's record is the same defect as the digest clobber this
        # remediation already fixed one layer up. Identical bytes are an idempotent re-run and pass.
        if target.is_file() and target.read_bytes() != p.read_bytes():
            skipped.append({"name": canonical, "reason": "would_clobber", "existing": str(target)})
            continue
        if not dry_run:
            from private_storage import authorize_write
            target = authorize_write(target)
            dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
        promoted.append({"name": canonical, "from": p.name, "size": size})

    return {"run_id": run_id, "date": _run_date(run_id), "src": str(src), "dest": str(dest),
            "promoted": promoted, "skipped": skipped, "dry_run": bool(dry_run)}


def handoff_claim(run_id: str, companion=None) -> Path:
    """The run's durable handoff claim (`run-handoff`), separate from its delivery claim."""
    import store
    from private_storage import prove
    return prove(store.path("run-handoff", companion, run=store.run_key(run_id)))


def _workspace_entries(directory: Path) -> dict:
    """Snapshot ordinary leaves without following links or accepting active markers."""
    from private_storage import exclusive_path
    entries, pending = {}, [directory]
    while pending:
        current = pending.pop()
        for child in current.iterdir():
            exclusive_path(child)
            if child.name.lower() == '.git' or child.name.lower().endswith(('.lock', '.pid')):
                raise RunStoreError('workspace contains repository metadata or an active marker')
            info = child.lstat()
            if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
                raise RunStoreError('workspace contains an unsupported file type')
            entries[child] = (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)
            if stat.S_ISDIR(info.st_mode):
                pending.append(child)
    return entries


def compact(src, companion, run_id: str, dry_run: bool = False) -> dict:
    """Retire one completed workspace only after its exact replay core is safe."""
    from private_storage import exclusive_path, prove
    from finalize_handoff import prior_claim
    src = exclusive_path(src, inspect_tree=True)
    if (not _RUN_ID_RE.fullmatch(run_id or '') or not src.is_dir()
            or src.resolve() != run_dir(run_id, create=False, companion=companion).resolve()):
        raise RunStoreError("compact requires the run's own existing workspace")
    src = prove(src)
    report = {'run_id': run_id, 'src': str(src), 'eligible': False,
              'removed': False, 'dry_run': bool(dry_run)}
    try:
        entries = _workspace_entries(src)
        claim = prior_claim(run_id, handoff_claim(run_id, companion))
        if claim is None or claim[1]['state'] != 'completed':
            return {**report, 'reason': 'finalization_missing_or_uncertain'}
        candidate = src/'candidates.json'
        result = next((src/name for name in KEEP['result.json'][0] if (src/name).is_file()), None)
        if (not candidate.is_file() or result is None or candidate.stat().st_size > MAX_CANDIDATE_BYTES
                or result.stat().st_size > KEEP['result.json'][1]):
            return {**report, 'reason': 'core_missing_or_over_cap'}
        data = candidate.read_bytes()
        payload = json.loads(data)
        rows = payload.get('candidates') if isinstance(payload, dict) else payload
        result_data = result.read_bytes()
        outcome = json.loads(result_data)
        if (not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows)
                or not isinstance(outcome, dict) or outcome.get('run_id') != run_id
                or outcome.get('errors') != [] or hashlib.sha256(data).hexdigest() != claim[1]['candidate_sha256']):
            return {**report, 'reason': 'core_does_not_match_completed_claim'}
    except (RunStoreError, ValueError, TypeError) as exc:
        return {**report, 'reason': str(exc)}
    promotion = promote(src, companion, run_id, dry_run=dry_run)
    if promotion['skipped'] or len(promotion['promoted']) != len(KEEP):
        return {**report, 'reason': 'core_promotion_incomplete', 'promotion': promotion}
    report.update(eligible=True, promotion=promotion)
    if dry_run:
        return report
    destination = Path(promotion['dest'])
    for name, expected in (('candidates.json', data), ('result.json', result_data)):
        preserved = exclusive_path(destination/name)
        if preserved.read_bytes() != expected:
            return {**report, 'eligible': False, 'reason': 'promoted_core_changed'}
    durable = prior_claim(run_id, handoff_claim(run_id, companion))
    if durable is None or durable[1] != claim[1] or _workspace_entries(src) != entries:
        raise RunStoreError('workspace or finalization changed before compaction')
    prove(src)
    # Remove only the inspected leaves; a newly created entry makes rmdir fail.
    # Recheck each leaf so a replaced file or link is never followed into deletion.
    for path in sorted(entries, key=lambda item: (len(item.parts), str(item)), reverse=True):
        exclusive_path(path)
        info = path.lstat()
        current = (info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns)
        if stat.S_ISDIR(info.st_mode):
            if current[:3] != entries[path][:3]:
                raise RunStoreError('workspace directory changed during compaction')
            path.rmdir()
        else:
            if current != entries[path]:
                raise RunStoreError('workspace file changed during compaction')
            path.unlink()
    src.rmdir()
    return {**report, 'removed': True}


def _cli(argv=None) -> int:
    ap = argparse.ArgumentParser(description="PRIVATE run workspaces and verified compaction")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("dir", help="resolve and create the run workspace inside the companion")
    p.add_argument("run_id")
    p.add_argument("--no-create", action="store_true")

    p = sub.add_parser("promote", help="copy the keep-slice of one run's workspace into its run folder")
    p.add_argument("run_id")
    p.add_argument("--src", default="", help="workspace (default: the run's own)")
    p.add_argument("--companion", default="")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("compact", help="preserve the replay core and remove one completed workspace")
    p.add_argument("run_id")
    p.add_argument("--src", default="")
    p.add_argument("--companion", default="")
    p.add_argument("--dry-run", action="store_true")

    a = ap.parse_args(argv)
    if a.cmd == "dir":
        print(run_dir(a.run_id, create=not a.no_create))
        return 0

    import store
    try:
        companion = store.require(a.companion or None)
    except store.ArchiveDirNotInitialized as exc:
        raise RunStoreError(str(exc)) from exc
    operation = compact if a.cmd == 'compact' else promote
    rep = operation(a.src or run_dir(a.run_id, create=False, companion=companion), companion, a.run_id, a.dry_run)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if a.cmd == 'compact':
        return 0 if rep['eligible'] else 4
    # A run whose candidate set did not survive is a run that cannot be replayed later. Say so with
    # an exit code rather than only in prose nobody reads.
    return 0 if any(x["name"] == "candidates.json" for x in rep["promoted"]) else 4


if __name__ == "__main__":
    try:
        sys.exit(_cli())
    except RunStoreError as e:
        print("runstore: %s" % e, file=sys.stderr)
        sys.exit(2)
