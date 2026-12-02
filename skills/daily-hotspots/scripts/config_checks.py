"""Cross-field configuration checks named in config.schema.json x-config.checks.

Each check is a pure (view) -> [message] over the effective view {document: value}. Messages name
the field and never carry a value. Stdlib only, so the loader can run them without importing the
rest of the skill.
"""


def check_track_ids(view):
    """Track ids must be unique: a card stores its track id, so two tracks with one id merge."""
    ids = [t.get("id") for t in (view.get("watchlist") or {}).get("tracks") or ()]
    if len(ids) != len(set(ids)):
        return ["config/watchlist.json /tracks: track ids must be unique"]
    return []


def duplicate_handles(entries):
    """[(first index, second index)] for handles that repeat, ignoring case and a leading @."""
    seen, out = {}, []
    for i, e in enumerate(entries or ()):
        handle = e.get("handle") if hasattr(e, "get") else None
        if not isinstance(handle, str) or not handle.strip():
            continue
        key = handle.strip().lstrip("@").strip().lower()
        if key in seen:
            out.append((seen[key], i))
        else:
            seen[key] = i
    return out


def check_unique_handles(view):
    """Roster handles must be unique: a duplicate would make prune and rotation ambiguous."""
    entries = (view.get("roster") or {}).get("entries") or ()
    return ["config/roster.json /entries/*/handle: duplicate handle (entries %d and %d)" % pair
            for pair in duplicate_handles(entries)]
