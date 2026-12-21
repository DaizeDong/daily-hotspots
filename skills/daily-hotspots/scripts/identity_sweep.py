"""Monthly X identity sweep for roster review."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roster as R  # noqa: E402
import private_storage
from x_read import provider, shared_module


def _state_of(data: dict | None) -> str:
    return "gone" if data is None else (
        "sc=0" if (data.get("statusesCount") or 0) <= 0 else "ok"
    )


def sweep(roster: dict, source, delay: float, max_workers: int = 8) -> dict:
    """Fetch enabled profiles. A provider error aborts the sweep before any report is written."""
    infos: dict = {}
    handles = [
        e["handle"]
        for e in R.entries_of(roster)
        if isinstance(e, dict) and e.get("enabled") is True and isinstance(e.get("handle"), str)
    ]
    total = len(handles)
    workers = max(1, min(max_workers, total))

    if workers <= 1:
        for i, h in enumerate(handles, 1):
            infos[h] = source.user(h)
            print(f"  [{i}/{total}] @{h}: {_state_of(infos[h])}", flush=True)
            if i < total:
                time.sleep(delay)
        return infos

    import concurrent.futures as _cf
    done = 0
    with _cf.ThreadPoolExecutor(max_workers=workers) as ex:
        fut_to_h = {ex.submit(source.user, h): h for h in handles}
        for fut in _cf.as_completed(fut_to_h):
            h = fut_to_h[fut]
            data = fut.result()  # fail-loud: a transient-exhausted RuntimeError propagates here
            infos[h] = data
            done += 1
            print(f"  [{done}/{total}] @{h}: {_state_of(data)}", flush=True)
    return infos


def summarize(roster: dict, infos: dict) -> dict:
    """Preview the flags flag_drift_and_dead will raise (single source of truth = yield.py)."""
    # import yield.py by path (module name 'yield' is a keyword -> importlib)
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "dh_yield", str(Path(__file__).resolve().parent / "yield.py")
    )
    Y = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(Y)  # type: ignore[union-attr]
    flags = Y.flag_drift_and_dead(roster, infos)
    dead = [f for f in flags if f["kind"] == "dead"]
    drift = [f for f in flags if f["kind"] == "drift"]
    return {"flags": flags, "dead": dead, "drift": drift}


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description="Monthly get_user_info identity sweep (§9 producer)")
    ap.add_argument("--roster", default=None, help="explicit combined roster file (else the companion roster)")
    ap.add_argument("--out", default=None, help="sweep JSON out path (default: the identity-sweeps node for this month)")
    ap.add_argument("--feed-yield", action="store_true", help="after the sweep, run run.py --yield --user-info <out> --write-review")
    ap.add_argument("--delay", type=float, default=0.15, help="seconds between calls (politeness; serial fallback only)")
    ap.add_argument("--timeout", type=float, default=20.0, help="per-request timeout seconds")
    ap.add_argument("--workers", type=int, default=8, help="parallel fetch pool size (bounded politeness throttle for the paid API; 1 = serial with --delay)")
    a = ap.parse_args(argv)

    # Check the explicit or default report destination before credentials or live collection.
    if a.out:
        out = Path(a.out)
    else:
        import store
        out = store.path("identity-sweeps", month=f"{datetime.now(timezone.utc):%Y-%m}")
    out = private_storage.prove_report(out)
    out.parent.mkdir(parents=True, exist_ok=True)

    roster = R.load_roster(a.roster)
    source = shared_module().XSource(provider(), timeout=a.timeout)
    print(f"[identity-sweep] {datetime.now(timezone.utc).isoformat()}, sweeping enabled handles")
    infos = sweep(roster, source, a.delay, max_workers=a.workers)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(infos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    res = summarize(roster, infos)
    ok = sum(1 for v in infos.values() if isinstance(v, dict) and (v.get("statusesCount") or 0) > 0)
    print(
        f"[identity-sweep] queried={len(infos)} ok={ok} "
        f"DEAD={len(res['dead'])} DRIFT={len(res['drift'])} -> {out}"
    )
    for f in res["flags"]:
        extra = f" -> {f.get('current_handle')}" if f.get("current_handle") else ""
        print(f"    FLAG {f['kind']:5} @{f['handle']}: {f['detail']}{extra}")

    if a.feed_yield:
        runpy = Path(__file__).resolve().parent / "run.py"
        cmd = [sys.executable, str(runpy), "--yield", "--user-info", str(out), "--write-review"]
        print(f"[identity-sweep] feeding yield: {' '.join(cmd)}")
        rc = subprocess.call(cmd)
        if rc != 0:
            print(f"[identity-sweep] run.py --yield exited rc={rc}", file=sys.stderr)
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
