"""Migration 0 -> 1: the pre-schema companion layout to config.schema.json.

Before: watchlist.json (deep-merged over built-in defaults, with comment keys), roster.json (owner
entries mixed with the rotation cursor and receipts) and the archive at the companion root.
After: config/watchlist.json and config/roster.json hold only the owner's values that differ from
the schema defaults, data/roster-state.json holds the runtime roster state, and the archive moves
under data/ (a data_moves entry). Comment keys (any key starting with `_`) and the keys no code
reads are dropped; migrations.json lists them under `retire`.

Pure over the tree {companion path: parsed content}; it reads only config.schema.json for the
defaults. No real value appears in this file.
"""
import copy
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEAD = {
    (): ("schema_version", "schedule"),
    ("push",): ("channel", "quiet", "quiet_hours_tz"),
    ("delegation", "market-intel"): ("trigger",),
    ("community_pulse",): ("rank_by",),
    ("sources", "twitterapi"): ("roster_ref",),
    ("sources", "linux.do"): ("keep_rule",),
}


def _defaults():
    spec = importlib.util.spec_from_file_location(
        "_dh_skill_config", REPO / "skills" / "daily-hotspots" / "scripts" / "skill_config.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    view, problems = module.Skill(REPO / "config.schema.json").effective({}, {}, {})
    if problems:
        raise ValueError("config.schema.json defaults do not validate")
    return module.thaw(view)


def _clean(value, path=()):
    """Drop comment keys and the dead keys, recursively."""
    if not isinstance(value, dict):
        return copy.deepcopy(value)
    dead = DEAD.get(path, ())
    return {k: _clean(v, path + (k,)) for k, v in value.items() if not k.startswith("_") and k not in dead}


def _sparse(value, default):
    """Only what differs from the default: objects key by key, arrays and scalars whole."""
    if isinstance(value, dict) and isinstance(default, dict):
        out = {}
        for k, v in value.items():
            if k in default:
                kept = _sparse(v, default[k])
                if kept is not _SAME:
                    out[k] = kept
            else:
                out[k] = v
        return out if out else _SAME
    return _SAME if value == default else value


_SAME = object()


def _gitignore(text):
    lines = []
    for line in text.splitlines():
        for prefix in ("/archive/", "!/archive/"):
            if line.startswith(prefix):
                line = line.replace("/archive/", "/data/archive/", 1)
        lines.append(line)
    return "\n".join(lines) + "\n"


def migrate(tree, ctx):
    tree = dict(tree)
    defaults = _defaults()
    watch = tree.pop("watchlist.json", None)
    if watch is not None:
        if not isinstance(watch, dict):
            raise ValueError("watchlist.json is not a JSON object")
        sparse = _sparse(_clean(watch), defaults["watchlist"])
        tree["config/watchlist.json"] = {} if sparse is _SAME else sparse
    roster = tree.pop("roster.json", None)
    if roster is not None:
        entries = roster if isinstance(roster, list) else (roster or {}).get("entries")
        if not isinstance(entries, list):
            raise ValueError("roster.json has no entries array")
        tree["config/roster.json"] = {"entries": copy.deepcopy(entries)}
        state = {"schema_version": 1, "rotation_cursor": 0, "rotation_runs": {}, "suppressed": {}}
        if isinstance(roster, dict):
            cursor = roster.get("rotation_cursor")
            if isinstance(cursor, int) and not isinstance(cursor, bool):
                state["rotation_cursor"] = cursor
            if isinstance(roster.get("rotation_runs"), dict):
                state["rotation_runs"] = copy.deepcopy(roster["rotation_runs"])
        tree["data/roster-state.json"] = state
    if isinstance(tree.get(".gitignore"), str):
        tree[".gitignore"] = _gitignore(tree[".gitignore"])
    tree[".companion"] = ctx["skill"] + "\n"
    json.dumps(tree)  # the result must stay serializable
    return tree
