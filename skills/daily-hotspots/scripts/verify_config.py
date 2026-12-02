#!/usr/bin/env python3
"""The daily-hotspots verify step: is the selected companion ready for a run?

It checks the configuration through the vendored loader and config.schema.json (stamp, stored
overrides, effective view), reports values the guardrail clamp will tighten, reads the roster
state, confirms the pseudonym salt has a source, and probes the sibling skills. CONFIG.md describes
every field. Values of secrets are never read into the output.
"""
import argparse
import math
import os
import re
import sys

PASS, FAIL = "PASS", "FAIL"

ENV_VAR = "DAILY_HOTSPOTS_CONFIG"

# Make the skill's lib importable from this directory.
_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB_DIR = _HERE
if os.path.isdir(_LIB_DIR) and _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)
try:
    import lib  # type: ignore
except Exception:
    lib = None
try:
    import roster  # type: ignore  # roster.read_state, the roster state reader
except Exception:
    roster = None

import private_storage


# Sibling skills this design delegates to. daily-hotspots is an orchestration product;
# a missing sibling must fail LOUD here, never silently degrade at run time. The deterministic
# reachability probe is a junction/dir-existence check against the skills root (default
# ~/.claude/skills; override with $DAILY_HOTSPOTS_SKILLS_DIR for tests / alt installs).
DEPENDENCY_SKILLS = ("market-intel", "self-evolve", "schedule-reminder", "small-cap-deepdive")
SKILLS_DIR_ENV = "DAILY_HOTSPOTS_SKILLS_DIR"

# MCP servers the source-wiring layer needs. Probed only with --check-mcp (a
# subprocess to `claude mcp list`), OFF by default; the companion path check always runs.
REQUIRED_MCPS = ("twitterapi", "brightdata")


def skills_root():
    """Resolve the skills install root (where sibling skills are junctioned)."""
    v = os.environ.get(SKILLS_DIR_ENV)
    if v:
        return os.path.abspath(os.path.expanduser(v))
    return os.path.abspath(os.path.expanduser(os.path.join("~", ".claude", "skills")))


def check_dependency_skills(skills_dir=None, required=DEPENDENCY_SKILLS):
    """Junction-probe each sibling skill. Returns ``[(name, ok, detail)]``, ok when the
    skill directory is reachable under skills_dir. Pure filesystem, no network (deterministic)."""
    root = skills_dir or skills_root()
    out = []
    for name in required:
        p = os.path.join(root, name)
        out.append((name, os.path.isdir(p), p))
    return out


def check_required_mcps(required=REQUIRED_MCPS, runner=None):
    """Require a successful listing and explicit connected status for each required MCP.

    An unavailable probe means readiness is unverified. Tests may inject listing text
    or a subprocess result; the real command must also return zero.
    """
    if runner is None:
        def runner():
            import subprocess
            return subprocess.run(["claude", "mcp", "list"], capture_output=True, text=True,
                                  timeout=20)
    try:
        result = runner()
        if not isinstance(result, str):
            if result.returncode != 0:
                raise RuntimeError('MCP listing returned an error')
            result = result.stdout
        if not isinstance(result, str):
            raise TypeError('MCP listing is not text')
        text = re.sub(r'\x1b\[[0-9;]*m', '', result)
    except Exception as e:
        return [(name, False, "MCP reachability unverified (%s)" % type(e).__name__)
                for name in required]
    out = []
    for name in required:
        entries = [line.split(':', 1)[1].strip() for line in text.splitlines()
                   if re.match(r'^\s*' + re.escape(name) + r'\s*:', line, re.IGNORECASE)]
        statuses = [re.split(r'\s+-\s+', entry)[-1].lstrip('✓ ').casefold() for entry in entries]
        connected = statuses == ['connected']
        out.append((name, connected, 'reachable' if connected else
                    'required MCP connection failed, absent or unverified'))
    return out


def validate_yield_block(y):
    """Range/type gate for the config/watchlist.json ``yield`` tuning block. Returns
    ``(ok, errors)``.

    The runtime loader (lib._clamp_guardrails) TIGHTENS the §9 anti-self-deception rails so a
    fat-fingered threshold can never actually gut the roster, but a silently-clamped value means the
    doctor would say READY while the user's setting was ignored. So this surfaces LOUDLY any value in
    the loosening direction (it will be clamped, i.e. NOT honored) as well as malformed types:

      * yield.floor > 0            -> would count productive handles "dead" (mass-prune); clamped to 0
      * yield.prune_after_weeks<2  -> prunes on too little evidence; clamped to 2
      * yield.min_history_days<7   -> nullifies the cold-start guard; clamped to 7

    A user may still make each STRICTER (prune slower / require more history) with no complaint."""
    errs = []
    if y is None:
        return True, errs
    if not isinstance(y, dict):
        return False, ["yield must be a JSON object, got %s" % type(y).__name__]

    def _num(k):
        if k not in y:
            return None
        v = y[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            errs.append("yield.%s must be a number, got %r" % (k, v))
            return None
        # NON-FINITE guard (audit HARDEN r4): JSON permits NaN / Infinity / 1e999, all parsed as a
        # python float. The runtime (yield._coerce_num) now degrades a non-finite value to the shipped
        # default rather than crashing on a downstream int(inf)/int(nan), but a silently-ignored value
        # means the doctor would say READY while the user's setting was dropped. Surface it LOUDLY, the
        # same contract as the will-be-clamped values below. Only a float can be non-finite (JSON ints
        # are always finite), so the isinstance(float) guard also avoids OverflowError on a huge int.
        if isinstance(v, float) and not math.isfinite(v):
            errs.append("yield.%s=%r is not finite (NaN/Infinity; runtime ignores it -> default)"
                        % (k, v))
            return None
        return float(v)

    for k in ("window_days", "propose_add_min_count", "pre_viral_faves_threshold",
              "noisy_pull_min", "noisy_yield_max"):
        _num(k)
    fl = _num("floor")
    if fl is not None and fl > 0:
        errs.append("yield.floor=%r > default 0 (would mass-prune; runtime clamps it to 0)" % y.get("floor"))
    pw = _num("prune_after_weeks")
    if pw is not None and pw < 2:
        errs.append("yield.prune_after_weeks=%r < default 2 (prunes too fast; runtime clamps to 2)"
                    % y.get("prune_after_weeks"))
    mh = _num("min_history_days")
    if mh is not None and mh < 7:
        errs.append("yield.min_history_days=%r < default 7 (nullifies cold-start; runtime clamps to 7)"
                    % y.get("min_history_days"))
    # window_days is the §1/§9 pre-viral guard's reach; a window below max(shipped default, prune span)
    # blinds it while decide_prune still prunes (audit HARDEN r3). The runtime FLOORS it up, so a
    # too-small window is silently lifted, surface it here or the user never learns their setting was
    # ignored. prune_after_weeks is itself clamped to >= 2, so the span is >= 14; the default is 30.
    wd = _num("window_days")
    if wd is not None:
        pw_eff = pw if (pw is not None and pw >= 2) else 2
        default_wd = float(lib.DEFAULT_CONFIG["yield"]["window_days"]) if lib is not None else 30.0
        floor = max(default_wd, 7.0 * pw_eff)
        if wd < floor:
            errs.append("yield.window_days=%r < guard floor %d (max of default 30 and prune span "
                        "7*prune_after_weeks); blinds the pre-viral prune guard (runtime floors it "
                        "up to %d)" % (y.get("window_days"), int(floor), int(floor)))
    return (len(errs) == 0), errs


def validate_sources_block(sources, yield_block=None):
    """Range/type gate for config/watchlist.json ``sources.twitterapi.min_faves_rostered``.
    Returns ``(ok, errors)``.

    A rostered pull exists to catch a founder's post BELOW the keyword search's own ``min_faves:500``
    floor (§6 pre-viral). Left unbounded this knob routes AROUND the §9 anti-mass-prune clamp, set it
    high and every rostered pull keeps 0 tweets (numerator 0) while the pulls-log denominator still
    accrues, so after prune_after_weeks weeks the WHOLE roster reads dead and ``--apply`` disables it.
    roster._min_faves_rostered CAPS it at the keyword floor (a user pre_viral_faves_threshold that is
    LOWER tightens the cap), but a silently-capped value means the doctor would say READY while the
    user's setting was ignored, so surface any value in the loosening direction, plus malformed
    types. Mirrors validate_yield_block's contract (loud about a will-be-clamped value)."""
    errs = []
    if not isinstance(sources, dict):
        return True, errs
    tw = sources.get("twitterapi")
    if not isinstance(tw, dict) or "min_faves_rostered" not in tw:
        return True, errs
    v = tw.get("min_faves_rostered")
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False, ["sources.twitterapi.min_faves_rostered must be a number, got %r" % v]
    cap = roster.KEYWORD_FAVES_FLOOR if roster is not None else 500
    if isinstance(yield_block, dict):
        pv = yield_block.get("pre_viral_faves_threshold")
        if not isinstance(pv, bool) and isinstance(pv, (int, float)) and 0 <= pv < cap:
            cap = int(pv)
    if v < 0:
        errs.append("sources.twitterapi.min_faves_rostered=%r < 0 (runtime clamps to 0)" % v)
    elif v > cap:
        errs.append("sources.twitterapi.min_faves_rostered=%r > keyword floor %d (defeats the "
                    "pre-viral catch + routes around the anti-mass-prune clamp; runtime caps to %d)"
                    % (v, cap, cap))
    return (len(errs) == 0), errs


def main():
    ap = argparse.ArgumentParser(description="Verify the daily-hotspots companion: configuration, "
                                             "roster state, secrets and sibling skills.")
    ap.add_argument("--config-dir", default=None)
    ap.add_argument("--check-mcp", action="store_true",
                    help="also probe MCP reachability via `claude mcp list` (subprocess; off by default)")
    a = ap.parse_args()

    import skill_config as sc
    skill = sc.Skill(__file__)
    try:
        cfg_root, how = skill.resolve_root(a.config_dir)
    except sc.ConfigProblem as exc:
        print("NOT READY: " + str(exc))
        return 1
    cfg = str(cfg_root)
    print("Verify for skill 'daily-hotspots'")
    print("Discovery: --config-dir, then %s, then the proven sibling daily-hotspots-config" % ENV_VAR)
    print("  resolved via %s -> %s" % (how, cfg))
    print("-" * 60)

    results = []

    def check(name, ok, detail=""):
        results.append((name, ok, detail))

    try:
        private_storage.prove(cfg)
        check("PRIVATE companion located", True)
    except RuntimeError as exc:
        check("PRIVATE companion located", False, str(exc))

    # The configuration contract: stamp, stored overrides and the effective view, all from
    # config.schema.json through the vendored loader (config_cli.py doctor prints the same facts).
    state, detail = skill.classify(cfg)
    check("config stamp current", state == "current",
          "%s (%s); run python skills/daily-hotspots/scripts/config_cli.py migrate" % (state, detail))
    raw = {}
    if state == "current":
        raw = skill.read_documents(cfg)
        stored = skill.problems(raw, stored=True)
        check("config overrides valid against the stored schema", not stored, "; ".join(stored[:4]))
        if not stored:
            _, effective = skill.effective(raw, os.environ, {})
            check("config effective view valid", not effective, "; ".join(effective[:4]))
        watch = raw.get("watchlist") or {}
        # A loosening value is tightened by the runtime clamp, so report it or the owner never
        # learns the setting was ignored.
        yok, yerrs = validate_yield_block(watch.get("yield"))
        check("yield block within guardrails", yok, "; ".join(yerrs[:4]))
        sok, serrs = validate_sources_block(watch.get("sources"), watch.get("yield"))
        check("min_faves_rostered within anti-mass-prune cap", sok, "; ".join(serrs[:4]))
        for name, spec in skill.x.get("secrets", {}).items():
            if name != "pseudonym_salt":
                continue
            found = [s for s in spec["sources"] if sc.read_secret_source(skill, cfg, s, os.environ)]
            check("secret %s provided" % name, bool(found),
                  "no source present: %s" % ", ".join(spec["sources"]))

    # The runtime roster state (DATA): cursor, receipts and suppressions beside the archive.
    if roster is None:
        check("roster state readable", False, "roster.py is not importable from %s" % _LIB_DIR)
    else:
        try:
            path = private_storage.prove(roster.resolve_config_roster_path(cfg))
            st, err = roster.read_state(path)
            check("roster state readable", err is None,
                  err or "absent means cursor 0 and nothing suppressed")
        except RuntimeError as exc:
            check("roster state readable", False, str(exc))

    for name, ok, detail in check_dependency_skills():
        check("dependency skill reachable: %s" % name, ok,
              "not found at %s (junction it; see the README)" % detail)
    if a.check_mcp:
        for name, ok, detail in check_required_mcps():
            check("MCP reachable: %s" % name, ok, detail)

    # Exercise the real runtime loader, guardrail clamp included.
    if lib is not None and state == "current":
        try:
            loaded = lib.load_config(cfg)
            ok = isinstance(loaded, dict) and int(loaded["scoring"]["min_independent_sources"]) >= 2
            check("lib.load_config loads + guardrails hold (min_independent_sources >= 2)", ok)
        except Exception as e:
            check("lib.load_config loads", False, str(e))

    n_fail = sum(1 for _, ok, _ in results if not ok)
    for nm, ok, detail in results:
        line = "  [%s] %s" % (PASS if ok else FAIL, nm)
        if detail and (not ok or nm.startswith("MCP reachable:")):
            line += "  -> %s" % detail
        print(line)
    if not a.check_mcp:
        print("  [SKIP] MCP reachability NOT verified this run (not requested): %s"
              % ", ".join(REQUIRED_MCPS))
        print("         source-wiring depends on them; re-run with --check-mcp to probe "
              "`claude mcp list`.")
    print("-" * 60)
    if n_fail:
        print("NOT READY: %d check(s) failed. Fix the above; CONFIG.md describes every field." % n_fail)
        return 1
    print("READY: companion at %s conforms." % cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
