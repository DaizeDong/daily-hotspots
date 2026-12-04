# daily-hotspots

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

A daily business-opportunity radar for product builders: it collects source evidence, ranks
corroborated opportunities, sends one headlines message to Discord and keeps the full record in a
private archive.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v3.0.1](https://img.shields.io/badge/Version-v3.0.1-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

## What It Is

daily-hotspots is a Claude Code skill that owns the daily cadence, the watchlist, cross-day
deduplication, scoring, delivery and the private archive. The model proposes candidates and
dimension scores; deterministic Python merges signals before counting independent origins, scores,
deduplicates against earlier days and blocks malformed cards. A ranked card needs at least two
independent origins; single-origin leads appear only in a labeled community pulse, and a quiet day
says so instead of filling the slot. The rationale is in [PHILOSOPHY.md](PHILOSOPHY.md);
each step's rules are in its [reference](skills/daily-hotspots/reference/) file.

Each day's message has two ranked columns: 🎯 需求机会 (unmet demand mined from complaints,
reviews, job posts and niche forums, each with a pain quote and evidence link) leads, and 📈 供给热点
(supply-side hotspots) follows.

It is not a one-topic research tool (use `market-intel` directly), a trading signal or a guarantee
that any opportunity is real. Deep dives on selected cards are delegated to `market-intel` or
`small-cap-deepdive`.

In Claude Code, say "跑一下 daily-hotspots", "今天有什么前沿商业机会" or "daily opportunity".

## Install

<!-- generated:install -->
```text
/plugin install github:DaizeDong/daily-hotspots
```
<!-- /generated:install -->

The skill also needs:

- **A PRIVATE companion repository** for configuration and every run output; without it, writers
  fail. Create an empty private repository, clone it, and run
  `python skills/daily-hotspots/scripts/config_cli.py init --config-dir <clone>`. Every setting,
  its default and the setup steps are in [CONFIG.md](CONFIG.md); the companion's tree, one
  described node per file, is [layout.json](layout.json); writes and recovery are in [DATA.md](DATA.md).
- **Python packages**: `pip install -r requirements.txt` (jsonschema) and the runtime resolver,
  `pip install -e "$(git config --get fleet.guards)"`.
- **Sibling skills**, installed from their own repositories and linked under your skills directory
  (default `~/.claude/skills`). The doctor checks they are reachable; it does not install them.

| Skill | Directory to Link | Role Here |
|---|---|---|
| market-intel | `skills/market-intel` | Deep-dive delegate; home of the X and CN-feed source definitions |
| schedule-reminder | `skills/schedule-reminder` | Cross-day dedup ledger and digest items |
| self-evolve | repository root | Method behind the weekly yield pass |
| small-cap-deepdive | repository root | Deep dives on the fintech-crypto track |

Scheduled operation is optional. The tasks are declared in
[automation/tasks.json](automation/tasks.json) and installed with background-task-core's
`install-skill`; see [cron-setup.md](skills/daily-hotspots/reference/cron-setup.md).

## Limits

- Runtime rosters start empty; coverage depends on the accounts and sources you review and add.
- Source availability changes. The [collection reference](skills/daily-hotspots/reference/collect.md)
  records dated probe results; recheck access before relying on them.
- The weekly yield pass stays report-only until it has 7 days of history and whenever the archive
  cannot be read. The track bandit is off by default.
- Outgoing headlines get a bounded structured PII scrub; source content is not redacted at ingest.
- Recovery depends on retained receipts and delivery claims. A digest file alone does not prove
  delivery, and an uncertain delivery is never resent automatically.

## Documentation

<!-- generated:docs -->
- [CONFIG.md](CONFIG.md)
- [DATA.md](DATA.md)
- [PHILOSOPHY.md](PHILOSOPHY.md)
- [ROADMAP.md](ROADMAP.md)
<!-- /generated:docs -->

## Acknowledgements and Citation

Built with [skill-smith](https://github.com/DaizeDong/skill-smith) (MIT); daily-hotspots keeps its own [LICENSE](LICENSE). To cite daily-hotspots, use [CITATION.cff](CITATION.cff) ("Cite this repository" on GitHub).

## License

MIT, see [LICENSE](LICENSE).
