# daily-hotspots

<!-- generated:languages -->
**English** | [简体中文](README_CN.md)
<!-- /generated:languages -->

A Claude Code skill for product builders who want a daily business opportunity briefing on Discord.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v3.1.0](https://img.shields.io/badge/Version-v3.1.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v2](https://img.shields.io/badge/Config%20Schema-v2-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->

The briefing starts with unmet demand found in reviews, job posts and forums, then covers supply trends. Each ranked lead links to evidence from at least two independent origins. The skill checks earlier briefings for repeats and keeps the full digest in a private archive. Single-source community leads can appear in a separate, unranked section. If no lead qualifies for ranking, the briefing says so.

## Alternatives

<!-- generated:comparison -->
| Project | What It Looks For | What You Receive |
|---|---|---|
| **[daily-hotspots](skills/daily-hotspots/SKILL.md)** | Unmet demand and supply trends corroborated by independent sources | One ranked Discord briefing per day, with source links and a full private digest |
| [business-idea-finder](https://github.com/allexp1/business-idea-finder-AI-skill#readme) | Business ideas that fit a founder’s skills, contacts and assets, informed by user workarounds | A dashboard of shortlisted and rejected ideas, with a quick way to test each shortlisted idea |
| [tech-news-digest](https://github.com/draco-agent/tech-news-digest#readme) | Tech stories from RSS, GitHub, Reddit and other sources, grouped by topic | A scheduled OpenClaw digest for Discord or email, with PDF output available |
| [trend-digest](https://github.com/everyinfra/trend-digest#readme) | Trending repositories, product launches, Reddit posts and news | A daily chat digest via GitHub Actions and a browsable archive on GitHub Pages |

Project documentation checked on 2026-12-06.

- In a collection dry run on three generated records, the skill kept one synthetic USAspending award and rejected two records whose links used the wrong source domains. (2026-12-06, [evidence](skills/daily-hotspots/reference/examples/synthetic-collection-example.md))
<!-- /generated:comparison -->

## Install

The in-session plugin command requires Claude Code 2.1.275 or later. Running a briefing also requires the private companion and dependencies listed below.

<!-- generated:install -->
```text
/plugin install daily-hotspots --marketplace DaizeDong/daily-hotspots
```

```bash
npx skills add DaizeDong/daily-hotspots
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

`sources.x.provider` selects Apify or the official X API for public X reads. The launcher supplies the provider credential.

<!-- generated:badges -->
[![Claude Code: Skill](https://img.shields.io/badge/Claude%20Code-Skill-D97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Version: v3.2.0](https://img.shields.io/badge/Version-v3.2.0-blue)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Config Schema: v3](https://img.shields.io/badge/Config%20Schema-v3-informational)](CONFIG.md)
[![Built with: skill-smith](https://img.shields.io/badge/Built%20with-skill--smith-blueviolet)](https://github.com/DaizeDong/skill-smith)
<!-- /generated:badges -->
