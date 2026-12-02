#!/usr/bin/env python3
"""daily-hotspots shared library, deterministic primitives, stdlib only.

Everything here is a PURE function (no clock, no network) unless explicitly noted, so the
outputs are byte-reproducible. Network/MCP collection lives
in the SKILL.md orchestration layer (the LLM), not here.

Contents: config discovery + defaults, entity normalization, canonical_key, SimHash + Hamming,
Jaccard, freshness/confidence math, the untrusted-input gate (safe_url + the invisible-character
class every text sanitizer strips), small time helpers.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

try:  # BOM-safe stdout on Windows GBK consoles
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

# --------------------------------------------------------------------------- config

# config.schema.json at the repository root is the one home of every setting and its default
# (CONFIG.md is generated from it). The vendored skill_config loader reads the owner's sparse
# overrides from the PRIVATE companion (config/watchlist.json, config/roster.json), validates them,
# fills the defaults and validates the result. This module adds only the guardrail clamp below.
CONFIG_ENV = "DAILY_HOTSPOTS_CONFIG"


class ConfigError(ValueError):
    """The selected companion exists but cannot supply usable policy."""


def _skill():
    import skill_config
    return skill_config.Skill(__file__)


def schema_defaults() -> dict:
    """The watchlist every unset field falls back to: config.schema.json defaults, nothing else."""
    import skill_config
    view, problems = _skill().effective({}, {}, {})
    if problems:
        raise ConfigError("config.schema.json defaults do not validate: " + "; ".join(problems))
    return skill_config.thaw(view["watchlist"])


def __getattr__(name):
    if name == "DEFAULT_CONFIG":  # read-only view of the schema defaults, for callers and docs
        return schema_defaults()
    raise AttributeError(name)


def load_effective(config_dir: str | None = None):
    """The loader's frozen Config for the companion, or None when no companion is initialized."""
    import skill_config
    try:
        return skill_config.load_config(__file__, config_dir=config_dir)
    except skill_config.Uninitialized:
        return None
    except skill_config.ConfigProblem as exc:
        raise ConfigError(str(exc)) from None


def _clamp_guardrails(cfg: dict) -> dict:
    """Guardrails only TIGHTEN, never loosen (信条 / audit LOW#1).

    A user's config/watchlist.json overrides the schema defaults and could otherwise *relax* a safety rail
, drop min_independent_sources to 0, blank out `exclude`, or push the score floors down to flood
    the channel. We re-impose the built-in defaults as a FLOOR: the user may make a rail stricter
    (raise a threshold, add excludes) but can never weaken it below the shipped baseline. Idempotent.
    """
    defaults = schema_defaults()
    d = defaults["scoring"]
    sc = cfg.setdefault("scoring", {})
    # Every clamp that actually BITES appends a human-readable line here, so "the config was checked
    # and nothing needed changing" (empty list) and "a rail silently rewrote your config" (non-empty)
    # are different, inspectable outputs. Reset first, so re-running is idempotent and never
    # accumulates duplicate notes.
    notes: list[str] = []
    sc["guardrail_notes"] = notes
    # safety-critical numeric floors: a user value is accepted only if it is >= the built-in default
    for k in ("min_independent_sources", "min_score_to_archive", "min_score_to_push"):
        try:
            sc[k] = max(float(sc.get(k, d[k])), float(d[k]))
        except (TypeError, ValueError):
            sc[k] = d[k]
    # ints stay ints (min_independent_sources is a count)
    sc["min_independent_sources"] = int(sc["min_independent_sources"])

    # ---- demand-bar reachability rail (2026-08-27) --------------------------------------------
    # This one clamps in the OPPOSITE direction from the rails above, and deliberately so. The rails
    # above stop a config from WEAKENING a safety floor. This one stops a config from raising the
    # demand bar so far above the supply bar that the demand lane can no longer clear it, which is
    # not a stricter filter but a silent, permanent outage: the skill shipped 45 days with a demand
    # bar it could not reach and reported each of those days as "今日无合格需求机会", indistinguishable
    # from an honestly empty day. A bar must be higher on a scale the lane can actually reach.
    #   lower bound: min_score_to_archive        (demand is the QUALITY column, never an easier bar)
    #   upper bound: min_score_to_archive + max_demand_floor_premium
    # Both ends are config-tunable (raise max_demand_floor_premium to buy a wider premium on
    # purpose), and any clamp that bites is recorded in guardrail_notes rather than applied silently.
    try:
        _cap_prem = float(sc.get("max_demand_floor_premium", d["max_demand_floor_premium"]))
    except (TypeError, ValueError):
        _cap_prem = float(d["max_demand_floor_premium"])
        notes.append("max_demand_floor_premium malformed, reset to shipped default "
                     f"{_cap_prem}")
    _cap_prem = max(0.0, _cap_prem)
    sc["max_demand_floor_premium"] = _cap_prem
    _arch = float(sc["min_score_to_archive"])
    try:
        _bar = float(sc.get("min_score_to_surface_demand", d["min_score_to_surface_demand"]))
    except (TypeError, ValueError):
        _bar = float(d["min_score_to_surface_demand"])
        notes.append("min_score_to_surface_demand malformed, reset to shipped default "
                     f"{_bar}")
    if _bar < _arch:
        notes.append(f"min_score_to_surface_demand {_bar} was BELOW min_score_to_archive {_arch}; "
                     f"raised to {_arch} (demand is the quality column, never the easier bar)")
        _bar = _arch
    elif _bar > _arch + _cap_prem:
        notes.append(f"min_score_to_surface_demand {_bar} exceeded min_score_to_archive {_arch} + "
                     f"max_demand_floor_premium {_cap_prem}; lowered to {_arch + _cap_prem} "
                     f"(an unreachable demand bar is a silent outage, not a stricter filter)")
        _bar = _arch + _cap_prem
    sc["min_score_to_surface_demand"] = _bar
    sc["demand_floor_premium"] = round(_bar - _arch, 6)
    # exclude list is UNION (never lose a built-in exclusion); user may add, never remove
    user_excl = cfg.get("exclude") or []
    if not isinstance(user_excl, list):
        user_excl = []
    cfg["exclude"] = sorted(set(defaults["exclude"]) | set(str(x) for x in user_excl))

    # §9 anti-self-deception yield rails only TIGHTEN, never loosen (same invariant as the scoring
    # rails, audit HARDEN). A user's config/watchlist.json overrides the defaults and could otherwise
    # GUT the roster in one --apply run, set yield.floor:1000 (every pulled handle reads "dead"),
    # prune_after_weeks:1 (prune on a single week), or min_history_days:0 (nullify the cold-start
    # guard). We re-impose the built-in defaults as a SAFE bound in the anti-mass-prune direction:
    #   * floor, higher floor = more handles counted dead  -> CAP at the default (0)
    #   * prune_after_weeks, fewer weeks = faster prune                 -> FLOOR at the default (2)
    #   * min_history_days, less history = weaker cold-start guard     -> FLOOR at the default (7)
    #   * window_days, the reach of the §1/§9 pre-viral prune guard; a shorter window blinds it
    #                        while decide_prune still prunes (audit HARDEN r3). The guard's unique
    #                        protection is for catches OLDER than the prune window, so it must be floored
    #                        at max(shipped default 30, prune span 7*prune_after_weeks), NOT merely at
    #                        the prune span (which would neuter it). yield._clamp_yield_guardrails
    #                        re-imposes the same rail at the engine boundary; kept here so the loaded
    #                        config never even carries a guard-blinding window.
    # The user may still make each STRICTER (prune slower / require more history / a LARGER window).
    # The remaining knobs (propose_add_min_count, human-gated, noisy_*, pre_viral) stay tunable both
    # ways. Idempotent; a malformed value resets to the shipped default.
    yd = defaults["yield"]
    y = cfg.get("yield")
    if not isinstance(y, dict):
        y = {}
    cfg["yield"] = y
    _fl = y.get("floor", yd["floor"])
    try:
        y["floor"] = _fl if float(_fl) <= float(yd["floor"]) else yd["floor"]
    except (TypeError, ValueError):
        y["floor"] = yd["floor"]
    _pw = y.get("prune_after_weeks", yd["prune_after_weeks"])
    try:
        y["prune_after_weeks"] = _pw if float(_pw) >= float(yd["prune_after_weeks"]) \
            else yd["prune_after_weeks"]
    except (TypeError, ValueError):
        y["prune_after_weeks"] = yd["prune_after_weeks"]
    _mh = y.get("min_history_days", yd["min_history_days"])
    try:
        y["min_history_days"] = _mh if float(_mh) >= float(yd["min_history_days"]) \
            else yd["min_history_days"]
    except (TypeError, ValueError):
        y["min_history_days"] = yd["min_history_days"]
    # window_days floored at max(shipped default, prune span 7*prune_after_weeks) so the §1/§9
    # pre-viral guard can never be blinded from below; a larger window is honored.
    try:
        _floor = max(int(yd["window_days"]), 7 * int(float(y["prune_after_weeks"])))
        _wd = y.get("window_days", yd["window_days"])
        y["window_days"] = _wd if float(_wd) >= _floor else _floor
    except (TypeError, ValueError, KeyError):
        y["window_days"] = yd["window_days"]
    return cfg


def load_config(config_dir: str | None = None) -> dict:
    """The effective watchlist: owner overrides over schema defaults, with guardrails clamped.

    No companion yet means the schema defaults (a fresh clone still runs its keyword lane);
    an invalid or unmigrated companion raises ConfigError naming the fix."""
    import skill_config
    cfg = load_effective(config_dir)
    if cfg is None:
        return schema_defaults()
    watch = skill_config.thaw(cfg.view["watchlist"])
    # Lanes are probed and reported in the schema's declared order, whatever order the file uses.
    order = cfg.skill.resolve(cfg.skill.schema["$defs"]["watchlist"])["properties"]["sources"]["properties"]
    watch["sources"] = {k: watch["sources"][k] for k in order if k in watch["sources"]}
    return _clamp_guardrails(watch)


# --------------------------------------------------------------------------- entities

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+.#-]*|[一-鿿぀-ヿ가-힯]+")
_ALIAS = {
    "opendatalab-mineru": "mineru",
    "gpt4": "gpt-4", "gpt-4o": "gpt-4", "gpt4o": "gpt-4",
    "claude-3": "claude", "claude3": "claude",
    "llm": "llm", "llms": "llm",
    "agents": "agent",
}
_ENTITY_STOP = set(
    "the a an of to for and or in on with show hn ask new release launch open source how why "
    "is are be it its your you this that we i my our using use used can will just now today "
    "vs via from into out up down get got make made build built app tool".split()
)


def slug(s: str) -> str:
    s = (s or "").strip().lower()
    s = _ALIAS.get(s, s)
    return s


def extract_entities(text: str, max_n: int = 8) -> list[str]:
    """Deterministic, dependency-free NER stand-in: lowercase content tokens, alias-folded,
    stop-word filtered, dedup-preserving order, capped. Good enough for a canonical_key ,
    the heavy lifting is the multi-signal dedup (entities + semantic + time)."""
    toks = _TOKEN_RE.findall((text or "").lower())
    out, seen = [], set()
    for t in toks:
        if (t.isascii() and len(t) < 3) or t in _ENTITY_STOP:
            continue
        t = slug(t)
        if t in seen:
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= max_n:
            break
    return out


def canonical_key(entities: list[str], track: str) -> str:
    """Content-pure dedupe key = sorted unique entity slugs ⊕ track. NEVER includes a timestamp
    or tracking param (replay-safe). Used directly as the schedule-reminder idempotency_key."""
    ents = sorted(set(slug(e) for e in entities if e))
    base = "|".join(ents) + "::" + slug(track or "")
    return base


def opportunity_id(canonical: str) -> str:
    return "op-" + hashlib.sha1(canonical.encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------- similarity

def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def _hash64(token: str) -> int:
    h = hashlib.md5(token.encode("utf-8")).digest()[:8]
    return int.from_bytes(h, "big")


def simhash(text: str) -> int:
    """64-bit SimHash over content tokens. Deterministic (md5-seeded), no external deps."""
    toks = [t for t in _TOKEN_RE.findall((text or "").lower())
            if not (t.isascii() and len(t) < 3) and t not in _ENTITY_STOP]
    if not toks:
        return 0
    v = [0] * 64
    for t in toks:
        hv = _hash64(slug(t))
        for i in range(64):
            v[i] += 1 if (hv >> i) & 1 else -1
    out = 0
    for i in range(64):
        if v[i] > 0:
            out |= (1 << i)
    return out


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


# --------------------------------------------------------------------------- scoring math

def freshness(age_hours: float, half_life_h: float = 72.0, gravity: float = 1.8) -> float:
    """Monotone non-increasing in age, range (0,1]. Exponential half-life is the spine (≈1 when
    very fresh, 0.5 at one half-life, decaying smoothly) so a strong fresh opportunity is not
    crushed before any multiplier stack. `gravity` adds a mild high-frequency tilt that slightly
    rewards the first hours and slightly steepens late decay, without tanking same-day items."""
    age_hours = max(0.0, float(age_hours))
    half = 0.5 ** (age_hours / float(half_life_h))           # 1.0 @0, 0.5 @half_life
    grav = (24.0 / (age_hours + 24.0)) ** (float(gravity) / 6.0)  # gentle: ~0.97 @4h, ~0.79 @72h
    return round(min(1.0, max(0.0, 0.8 * half + 0.2 * grav)), 6)


def confidence(n_sources: int, min_sources: int = 2) -> float:
    """Independent-source confidence multiplier. HARD-GATED upstream (n < min => culled), here
    only the multiplier mapping. Monotone non-decreasing in n_sources."""
    n = int(n_sources)
    if n <= 1:
        return 0.5      # below the red line; callers gate this out, multiplier is a floor
    if n == 2:
        return 0.8
    return 1.0


# --------------------------------------------------------------------------- dual-track routing
#
# Design §7. The pipeline splits every candidate into two tracks:
#   Track 1, opportunity card: >=2 independent origins AND score >= gate (the scored radar, and
#             the ONLY thing that becomes a scored card). Unchanged.
#   Track 2, community pulse: a SINGLE-origin signal that is (a) from a configured community source
#             (linux.do / v2ex / cn-feeds ...), (b) fresh, (c) a real track-keyword hit, and (d) not
#             excluded, is surfaced as a lightweight rumor (link + one-liner, NO score) instead of
#             being silently dropped. Everything else single-origin stays a below-source GAP.
# These are the PURE predicates the routing turns on (verify_gate.route_below_gate composes them,
# run.py wires them). Methodology is constant; every threshold here is config-tunable (信条).

# Community source classes/tags whose single-origin signals are Track-2 eligible. Config-driven via
# community_pulse.community_sources; this is the fallback when config is silent, the design's named
# lanes plus the concrete origin_source tags the collect layer emits (qbitai for the cn-feeds lane).
DEFAULT_COMMUNITY_SOURCES = ("linux.do", "v2ex", "cn-feeds", "qbitai")

# "Fresh enough to surface as a rumor" window, in hours (community_pulse.max_age_hours).
DEFAULT_PULSE_MAX_AGE_H = 72.0


def community_source_set(cfg: dict | None) -> set:
    """Lowercased set of source/origin labels that qualify a single-origin signal for Track 2.

    Reads ``community_pulse.community_sources`` (a list) when present + non-empty; otherwise the
    built-in default lane set, so recognition works even when the list is emptied."""
    cp = ((cfg or {}).get("community_pulse") or {})
    srcs = cp.get("community_sources")
    if isinstance(srcs, list):
        got = {str(s).strip().lower() for s in srcs if str(s).strip()}
        if got:
            return got
    return set(DEFAULT_COMMUNITY_SOURCES)


def evidence_origin_labels(evidence) -> set:
    """Every lowercased origin label an evidence list carries, ``origin_source`` (the community
    attribution tag) then ``source`` then ``origin``, so a community item is recognizable no matter
    which attribution field the collector populated."""
    out: set = set()
    for e in (evidence or []):
        if not isinstance(e, dict):
            continue
        for k in ("origin_source", "source", "origin"):
            v = e.get(k)
            if v:
                out.add(str(v).strip().lower())
    return out


def is_community_signal(evidence, cfg: dict | None) -> bool:
    """True when at least one evidence item is from a configured community source (§7)."""
    return bool(evidence_origin_labels(evidence) & community_source_set(cfg))


def pulse_max_age_hours(cfg: dict | None) -> float:
    cp = ((cfg or {}).get("community_pulse") or {})
    try:
        v = float(cp.get("max_age_hours", DEFAULT_PULSE_MAX_AGE_H))
        return v if v > 0 else DEFAULT_PULSE_MAX_AGE_H
    except (TypeError, ValueError):
        return DEFAULT_PULSE_MAX_AGE_H


def is_fresh_for_pulse(age_hours_val, cfg: dict | None) -> bool:
    """Freshness gate for Track 2: the signal's age must fall within the pulse window. A missing/
    unparseable age is treated as fresh (0h) so an undated community item is not unfairly buried ,
    mirroring the renderer's neutral-freshness handling; the collect lane already dropped anything
    older than last_run, so this is a second, tunable belt."""
    try:
        a = float(age_hours_val) if age_hours_val is not None else 0.0
    except (TypeError, ValueError):
        a = 0.0
    return max(0.0, a) <= pulse_max_age_hours(cfg)


def community_pulse_eligible(card: dict, cfg: dict | None) -> bool:
    """Track-2 predicate (§7). Applied ONLY to a candidate that already FAILED the >=2-independent-
    source red line (the caller, verify_gate.route_below_gate / run.process, owns that gate): such
    a single-origin candidate becomes a community-pulse rumor iff it is (a) from a community source,
    (b) fresh, (c) a genuine track-keyword hit (``track_matched``, not the classifier's default
    fallback), and (d) not excluded. Pure, no clock, no network."""
    if not isinstance(card, dict):
        return False
    if card.get("excluded") or card.get("_excluded"):
        return False
    if not card.get("track_matched"):
        return False
    if not is_community_signal(card.get("evidence"), cfg):
        return False
    return is_fresh_for_pulse(card.get("age_hours"), cfg)


# --------------------------------------------------------------------------- untrusted input

# ONE url gate and ONE invisible-character class for the whole pipeline, because there used to be
# two url checks and the WEAKER one guarded the push. safe_url parses the authority, but it was
# reached only by the six demand parsers in run.py; everything the agent collected went to Discord
# through digest._clean_url, a shape-only check that accepted "https://good.example@evil.example/x"
# (the request goes to evil.example), a host carrying a bidi override, and an unbounded-length url.
# Both sides call safe_url now, so there is exactly one answer to "may this url be emitted".

MAX_URL_CHARS = 2048

# Characters that carry no meaning in a title or a quote and DO carry meaning to whatever reads them
# next: C0/C1 controls, zero-width joiners and spaces, the bidi override family, and the BOM.
# Stripped from every ingested text field and refused outright inside every url. Written as \u
# escapes so this source file itself stays free of invisible characters.
INVISIBLE_RE = re.compile(
    "[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f"
    "\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff]")
WS_RE = re.compile(r"\s+")

# The two characters a url must never carry into the pushed markdown: they end an inline span and
# open a tag. digest._clean_url refused them before this gate replaced it, so they stay refused.
_URL_MARKUP_CHARS = "<>"


def strip_invisible(s: str) -> str:
    """Remove the invisible/control class from a string field, leaving whitespace alone.

    Kept separate from the whitespace collapse because the ORDER matters and each caller collapses
    differently: Python's \\s does NOT match the Cf category, so a sanitizer that only collapses
    whitespace passes a zero-width space or a bidi override straight through to the reader. Strip
    first, collapse second."""
    return INVISIBLE_RE.sub("", s)


def clean_text(v) -> str:
    """One untrusted field to a single-line plain string, with NOTHING truncated.

    Invisible and control characters are removed and whitespace runs collapse to one space. The
    length is deliberately left alone: a pain quote is the evidence, and a quote cut at N characters
    is a quote whose ending nobody can check. Only the DISPLAY title is shortened, and only where the
    existing lanes already shorten it.

    Non-strings are refused rather than coerced, EXCEPT a plain int or float, which the JSON feeds do
    hand over for an id or a rating. ``True`` is not a rating, so bool is refused ahead of the
    numeric branch: ``isinstance(True, int)`` is true, and without that guard a boolean field would
    render as the text "True".

    Lives here, beside INVISIBLE_RE and safe_url, because the collection side (run.py) and the
    render side (digest._inline) must strip the same class of characters. They did not always: the
    renderer collapsed whitespace only, the regex whitespace class does not match the Cf category, and a
    zero-width space rode an LLM-supplied title into the pushed message."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return ""
    if not isinstance(v, str):
        if isinstance(v, (int, float)):
            v = str(v)
        else:
            return ""
    return WS_RE.sub(" ", INVISIBLE_RE.sub("", v)).strip()


def safe_url(u, allowed_hosts=None) -> str:
    """Validate an untrusted url and return it, or return "" when it must not be emitted.

    Rules, all of them refusals rather than repairs: it must be a string; it must carry no control or
    invisible characters (``https://trustpilot.com\u202e...`` reads as a different host to a human
    than to a parser); it must carry no ``<`` or ``>`` (the url is pasted into markdown that gets
    pushed to Discord); the scheme must be http or https (so no ``javascript:`` and no ``data:``); it
    must have a host; it must carry no ``userinfo@`` (``https://trustpilot.com@evil.example`` is a
    request to evil.example); and it must be at most 2048 characters, refused rather than truncated.

    ``allowed_hosts`` PINS the host: the url's host must equal one of them or be a subdomain of one.
    That is the control that keeps an untrusted review body from publishing an arbitrary link under
    this source's origin tag, and it is compared on parsed host segments, never on the raw string.
    A caller rendering an already-attributed link (the digest) passes no hosts and still gets every
    other rule; the six demand parsers pin their own source's host."""
    if not isinstance(u, str):
        return ""
    t = u.strip()
    if not t or len(t) > MAX_URL_CHARS:
        return ""
    if INVISIBLE_RE.search(t) or WS_RE.search(t):
        return ""
    if "\\" in t or any(ch in t for ch in _URL_MARKUP_CHARS):
        return ""
    low = t.lower()
    for scheme in ("https://", "http://"):
        if low.startswith(scheme):
            rest = t[len(scheme):]
            break
    else:
        return ""
    try:
        parsed = urlsplit(t)
        host = (parsed.hostname or '').rstrip('.').lower()
        port = parsed.port
    except ValueError:
        return ''
    if not host or parsed.username is not None or parsed.password is not None:
        return ''
    if '%' in parsed.netloc or any(ch not in 'abcdefghijklmnopqrstuvwxyz0123456789.-:[]' for ch in host):
        return ''
    if allowed_hosts:
        ok = False
        for h in allowed_hosts:
            h = str(h).strip(".").lower()
            if host == h or host.endswith("." + h):
                ok = True
                break
        if not ok:
            return ""
    return t


# --------------------------------------------------------------------------- time

def now_utc() -> datetime:
    """Clock seam: SCHEDULE_NOW / DAILY_HOTSPOTS_NOW override for deterministic tests/replay."""
    for var in ("DAILY_HOTSPOTS_NOW", "SCHEDULE_NOW"):
        v = os.environ.get(var)
        if v:
            return parse_ts(v)
    return datetime.now(timezone.utc)


def parse_ts(s: str) -> datetime:
    s = (s or "").strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def age_hours(ts: str, ref: datetime | None = None) -> float:
    ref = ref or now_utc()
    try:
        return max(0.0, (ref - parse_ts(ts)).total_seconds() / 3600.0)
    except Exception:
        return 0.0

# --------------------------------------------------------------------------- pull records (shared)
# These live here rather than in run.py or collect.py because BOTH legs need them and neither owns
# them: the collection leg writes pull records, the deterministic core reads and routes them. Moved
# out of run.py verbatim on 2026-08-29 when the collection leg became its own module; the bodies are
# byte-identical to what run.py carried, and `rt` is roster, imported below as run.py imported it.
import roster as rt

def _handle_origin(handle: str) -> str:
    """Per-account origin label so two DIFFERENT roster handles count as two distinct origins in the
    >=2-origin gate, while the same handle's tweets collapse to one."""
    return "x.com/" + rt.normalize_handle(handle).lower()


# --------------------------------------------------------------------------- failed vs zero-yield
# A pull that FAILED and a pull that HONESTLY RETURNED NOTHING are different facts, and the pulls-log
# is the denominator the weekly auto-prune reads. Recording a failure as ``pulled=0, kept=0`` told
# yield.py "this handle was observed and produced nothing", which is how an unreachable source turns
# into a prune recommendation. So a failed unit gets an ERROR record instead: it carries ``error`` +
# ``observed: False``, travels in the same ``pulls`` list (the return shape is contract), and
# append_pulls routes it to the pull-errors ledger, NEVER to the denominator. yield.py globs
# ``pulls-*.jsonl`` and therefore never sees it, so a failure can no longer be read as a zero.
#
# NOTE on retry: run.py is the deterministic core and does NO network, so it cannot re-issue the
# failed call. What it CAN do, and now does, is make the failure a first-class, machine-readable
# record that the SKILL orchestration layer retries on (--sources reports sources_failed) instead of
# a silent zero nobody ever looks at.

def failed_pull(unit: dict, error: str, run_id: str, now,
                attempts: int = 1, outcome: str | None = None) -> dict:
    """One failed-pull record: the unit that was attempted, why it failed, and NOT an observation.

    ``attempts`` is how many times the pull was actually issued before it was given up on, and
    ``outcome`` is the terminal verdict (default ``failed_after_<attempts>_attempts``). Both travel
    into ``sources_failed`` so the digest can tell "we tried once and the API was down" apart from
    "we tried three times with backoff and it is still down", which is the difference between a
    flake and a lane that needs a new fetch route. arctic-shift returns HTTP 500 on roughly half of
    all calls (measured 6 of 12 sequential pulls), so a single-attempt failure there is close to a
    coin flip and must not read the same as an exhausted retry budget."""
    rec = {"run_id": run_id, "ts": iso(now)}
    rec.update(unit)
    rec["error"] = str(error)[:300]
    rec["observed"] = False
    try:
        n = max(1, int(attempts))
    except (TypeError, ValueError):
        n = 1
    rec["attempts"] = n
    rec["outcome"] = str(outcome) if outcome else f"failed_after_{n}_attempts"
    return rec


def is_failed_pull(rec) -> bool:
    return isinstance(rec, dict) and bool(rec.get("error")) and rec.get("observed") is False


def split_pulls(records) -> tuple[list, list]:
    """(observed denominator lines, failed-pull records). A non-dict record is neither, and is
    reported as a malformed record rather than silently dropped, by append_pulls_report."""
    observed, failed = [], []
    for r in records or []:
        if is_failed_pull(r):
            failed.append(r)
        elif isinstance(r, dict):
            observed.append(r)
    return observed, failed
