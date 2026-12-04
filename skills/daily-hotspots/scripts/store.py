"""Every companion path by its layout.json address.

The tree in layout.json decides where each file lives; code asks for an address. The companion is an
explicit root, else DAILY_HOTSPOTS_CONFIG, else the proven sibling clone (fleet_guards.runtime).
Readers degrade when there is no companion; writers raise ArchiveDirNotInitialized.

    python store.py path <address> [name=value ...] [--companion DIR] [--relative] [--run-id ID]
    python store.py dir <address> [--companion DIR]
"""
from __future__ import annotations

import argparse
import re
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKILL = "daily-hotspots"
RUN_PREFIX = "daily-"


class ArchiveDirNotInitialized(RuntimeError):
    """No PRIVATE companion resolved, so a writer has nowhere legitimate to write.

    A hard failure on purpose: an uninitialized install must not invent a home for real run output
    (no $HOME default, no in-repository fallback)."""


@lru_cache(maxsize=8)
def layout(companion: str | None = None):
    try:
        from fleet_guards.runtime import layout as load
    except ImportError as exc:
        raise RuntimeError(
            'fleet_guards is not installed; install it: pip install -e "$(git config --get fleet.guards)"'
        ) from exc
    return load(source_root=str(ROOT), companion=companion or None)


def _key(companion) -> str | None:
    if companion is None or not str(companion).strip():
        return None
    path = Path(companion).expanduser().resolve()
    if path.is_relative_to(ROOT) or ROOT.is_relative_to(path):
        raise RuntimeError("the companion must be a separate PRIVATE repository, not this source tree")
    return str(path)


def root(explicit=None) -> Path | None:
    """The companion root, or None when the skill is not initialized. Creates nothing."""
    root = layout(_key(explicit)).companion_root(required=False)
    return None if root is None else Path(root)


def require(explicit=None) -> Path:
    found = root(explicit)
    if found is None:
        raise ArchiveDirNotInitialized(
            "daily-hotspots has no PRIVATE companion, so it has nowhere to keep real run output.\n"
            "Initialize it, do not let it invent a home:\n"
            "    create an empty private repository, clone it, then run\n"
            "    python skills/daily-hotspots/scripts/config_cli.py init --config-dir <clone>\n"
            "    and set DAILY_HOTSPOTS_CONFIG to that clone (or pass --companion for one run).")
    return found


def path(address: str, companion=None, **params) -> Path:
    """The file or directory of an address in a required companion (pure; creates nothing)."""
    return Path(layout(str(require(companion))).path(address, **params))


def find(address: str, companion=None, **params) -> Path | None:
    """Like path(), but None when there is no companion (the reader seam)."""
    found = root(companion)
    return None if found is None else Path(layout(str(found)).path(address, **params))


def directory(address: str, companion=None) -> Path:
    """The directory a collection, each-group or tree owns, in a required companion."""
    lay = layout(str(require(companion)))
    node = lay.node(address)
    if node.dir is None:
        raise ValueError("%s owns no directory" % address)
    return Path(lay.place_root(node.place, check=False)) / node.dir


def data_pathspecs(companion=None) -> list[str]:
    """Companion-relative paths of every top-level data node the skill writes: what a run commits."""
    lay = layout(str(require(companion)))
    out = []
    for node in lay.nodes.values():
        if node.place == "companion" and node.section == "data" and node.parent is None and node.writer == "skill":
            out.append(node.dir or node.template)
    return sorted(out)


def entries(address: str, companion=None):
    """[(path, params)] of the existing entries of a collection or each-group; [] without a companion."""
    found = root(companion)
    if found is None:
        return []
    return [(Path(p), params) for p, params in layout(str(found)).entries(address)]


def relative(address: str, companion=None, **params) -> str:
    """The address's path relative to the companion root, POSIX style (for git pathspecs)."""
    return path(address, companion, **params).relative_to(require(companion)).as_posix()


def run_key(run_id: str) -> str:
    """The runs/ folder name of a logical run: its id without the daily- prefix."""
    key = run_id[len(RUN_PREFIX):] if run_id.startswith(RUN_PREFIX) else run_id
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", key or ""):
        raise ValueError("run id %r does not name a run folder ([a-z0-9-], lower case)" % (run_id,))
    return key


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("path", help="print the path of an address")
    one.add_argument("address")
    one.add_argument("params", nargs="*", help="name=value")
    one.add_argument("--companion")
    one.add_argument("--relative", action="store_true", help="relative to the companion root")
    one.add_argument("--run-id", help="bind {run} from a logical run id")
    many = commands.add_parser("dir", help="print the directory a collection or tree owns")
    many.add_argument("address")
    many.add_argument("--companion")
    args = parser.parse_args(argv)
    try:
        if args.command == "dir":
            print(directory(args.address, args.companion), end="")
            return 0
        params = dict(item.split("=", 1) for item in args.params)
        if args.run_id:
            params["run"] = run_key(args.run_id)
        if args.relative:
            print(relative(args.address, args.companion, **params), end="")
        else:
            print(path(args.address, args.companion, **params), end="")
    except (ValueError, RuntimeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
