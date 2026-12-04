#!/usr/bin/env python3
"""Append-only opportunity archive (mechanical 宁缺毋滥).

Writes the PRIVATE companion's `opportunities` and `dedup-state` nodes (layout.json, resolved by
store.py through fleet_guards.runtime, or an explicit --companion). There is no default and no
fallback: an uninitialized install raises ArchiveDirNotInitialized rather than inventing a home.
  * opportunities: the canonical append-only store (git history = backup)
  * dedup-state: fingerprint -> {first_seen,last_seen,push_count,cluster_id}
  * digests are written by digest.py, not here.

archive_card() re-asserts the quality gate (distinct ORIGIN >= 2 AND score >= min_score_to_archive)
before any write, a low-quality card is mechanically refused, returning ("refused", reason). This
is the deterministic backstop to the verify gate; nothing low-quality reaches disk.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from lib import iso, load_config, now_utc, opportunity_id

SKILL = "daily-hotspots"


from store import ArchiveDirNotInitialized  # noqa: F401  (re-exported for callers)


ARCHIVE_SCHEMA_VERSION = 2


def _jsonl_record(card: dict) -> dict:
    """Project the allow-listed card fields into the durable ledger.

    Schema 2 retains demand attribution and corroboration detail. Readers treat
    optional fields absent from older rows as unknown."""
    ck = card["canonical_key"]
    return {
        "opportunity_id": card.get("opportunity_id") or opportunity_id(ck),
        "canonical_key": ck,
        "cluster_id": card.get("cluster_id", ""),
        "first_seen": card.get("first_seen") or iso(now_utc()),
        "last_seen": iso(now_utc()),
        "status": card.get("status", "new"),
        "title": card.get("title", ""),
        "summary": card.get("summary", ""),
        "track": card.get("track"),
        "focus_tags": card.get("focus_tags", []),
        "machine_type": card.get("machine_type", []),
        "score": card.get("final_score"),
        "grade": card.get("grade"),
        "score_breakdown": card.get("score_breakdown", {}),
        "raw_score_breakdown": card.get("raw_score_breakdown", card.get("score_breakdown", {})),
        "score_inputs": card.get("score_inputs", {}),
        "why_now": card.get("why_now", ""),
        "contrarian_insight": card.get("contrarian_insight", ""),
        "action": card.get("action", ""),
        "evidence": card.get("evidence", []),
        "independent_source_count": int(card.get("independent_source_count", 0)),
        "pushed": bool(card.get("pushed", False)),
        "push_count": int(card.get("push_count", 0)),
        "delegated_deepdive": card.get("delegated_deepdive"),
        "lifecycle_stage": card.get("lifecycle_stage", ""),
        "run_id": card.get("run_id", ""),
        # --- the demand triple: without these the lane cannot be measured after the fact ---
        "side": str(card.get("side", "supply")).strip().lower() or "supply",
        "crowdedness": card.get("crowdedness"),
        "pain_evidence": card.get("pain_evidence", ""),
        # --- corroboration detail, so a past ranking can be re-justified rather than re-guessed ---
        "confidence": card.get("confidence"),
        "source_set": card.get("source_set", []),
        "schema_version": ARCHIVE_SCHEMA_VERSION,
    }


def archive_card(card: dict, companion: str | None = None,
                 cfg: dict | None = None, dry_run: bool = False) -> tuple[str, str]:
    cfg = cfg or load_config()
    sc = cfg["scoring"]
    from verify_gate import validate_card
    ok, errors = validate_card(card, cfg)
    if not ok:
        return ('refused', '; '.join(errors))
    floor_key = 'min_score_to_surface_demand' if card.get('side', 'supply') == 'demand' else 'min_score_to_archive'
    floor = float(sc.get(floor_key, 60 if card.get('side') == 'demand' else 55))
    if float(card['final_score']) < floor:
        return ('refused', 'score is below ' + floor_key)

    # dry_run re-asserts the quality gate above (so preview surfaces exactly what WOULD persist)
    # but writes nothing, mirrors push/ledger/digest dry_run semantics. Critical: a test or preview
    # run that has $DAILY_HOTSPOTS_CONFIG set must NOT leak fake cards into the real archive.
    if dry_run:
        return ("would-archive", card.get("opportunity_id") or opportunity_id(card.get("canonical_key", "")))

    import store
    from private_storage import authorize_write as prove
    ledger_path = prove(store.path('opportunities', companion))
    state_path = prove(store.path('dedup-state', companion))
    base = state_path.parent
    base.mkdir(parents=True, exist_ok=True)
    rec = _jsonl_record(card)

    # Read and validate all existing state before appending anything to the ledger.
    state = json.loads(state_path.read_text(encoding='utf-8')) if state_path.exists() else {}
    if not isinstance(state, dict) or any(not isinstance(entry, dict) for entry in state.values()):
        raise ValueError('dedup state must map keys to records')
    ck = rec['canonical_key']
    entry = dict(state.get(ck, {}))
    count = entry.get('push_count', 0)
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError('dedup push_count is invalid')
    entry.setdefault('first_seen', rec['first_seen'])
    entry.update(last_seen=rec['last_seen'], push_count=count + (1 if card.get('pushed') else 0),
                 cluster_id=rec['cluster_id'] or entry.get('cluster_id', ''), opportunity_id=rec['opportunity_id'])
    state[ck] = entry
    import uuid
    temporary = base / ('.dedup-state-' + uuid.uuid4().hex + '.tmp')
    prove(temporary)
    with temporary.open('x', encoding='utf-8', newline='\n') as f:
        temporary_identity = os.fstat(f.fileno())
        json.dump(state, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    # Any append or replace failure propagates, retaining the prior state and prepared file.
    with prove(ledger_path).open('a', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(rec, ensure_ascii=False, allow_nan=False) + '\n')
        f.flush()
        os.fsync(f.fileno())
    prove(state_path)
    prove(temporary)
    if not os.path.samestat(temporary_identity, temporary.lstat()):
        raise RuntimeError('dedup temporary file changed identity before publication')
    os.replace(temporary, state_path)
    return ("archived", rec["opportunity_id"])


def main() -> int:
    data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig", "replace") or "{}")
    cards = data if isinstance(data, list) else [data]
    out = []
    for c in cards:
        status, detail = archive_card(c)
        out.append({"title": c.get("title", "?"), "status": status, "detail": detail})
    print(json.dumps(out, ensure_ascii=False))
    return 1 if any(item["status"] == "refused" for item in out) else 0


if __name__ == "__main__":
    sys.exit(main())
