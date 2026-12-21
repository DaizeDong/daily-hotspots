# Configuration

Everything daily-hotspots reads from its private companion. The schema is [config.schema.json](config.schema.json); the blocks below are generated from it, the companion [layout](layout.json) and the migrations, and the prose around them covers workflows. How runs write, recover and are compacted is in [DATA.md](DATA.md).

## What the Companion Is

All configuration and every real run output live in a separate PRIVATE Git repository (`daily-hotspots-config`) that you create. This repository never holds either, and there is no fallback into it. Your files hold only the values you change: an absent key takes the default shown below, and the effective view is printed by `config_cli.py show`.

The daily wrapper commits, rebases and pushes the archive and the roster state after a run, so before collection it requires an attached branch with a locally available upstream and exactly one fetch and one push URL. The runtime does not query visibility: PRIVATE publication is enforced at commit time by the fleet-guards hooks.

## First Setup

<!-- generated:config-setup -->
Discovery: `--config-dir`, then `DAILY_HOTSPOTS_CONFIG`, then a proven sibling `daily-hotspots-config`; `DAILY_HOTSPOTS_DATA_DIR` is retired and refused.

```bash
python skills/daily-hotspots/scripts/config_cli.py init --config-dir <private-clone>
python skills/daily-hotspots/scripts/config_cli.py doctor
```
<!-- /generated:config-setup -->

Install `jsonschema>=4.17`, the `fleet_guards` runtime resolver and the sibling skills the [README](README.md#install) lists, then run the verify step, which adds the roster state, the pseudonym salt and the sibling skills to what `doctor` checks:

```bash
python skills/daily-hotspots/scripts/verify_config.py
```

A fresh companion runs on the defaults: the demand lanes below are on, no X accounts are rostered, and nothing is delivered until the relay is installed. Add accounts to `config/roster.json` as `entries`, and turn lanes on with `set watchlist /sources/<lane>/enabled true`.

## Upgrading

After installing a release whose schema version is higher than the companion's stamp, run `python skills/daily-hotspots/scripts/config_cli.py migrate`, read the plan, rerun it with `--apply`, review `git diff --cached` in the companion and commit. Values equal to a default are dropped from your files during a migration, so the plan lists them as having no counterpart; the effective view does not change.

## Documents

<!-- generated:config-documents -->
| Document | Path | Shape | Activity |
|---|---|---|---|
| `watchlist` | `config/watchlist.json` | single | always active |
| `roster` | `config/roster.json` | single | always active |
<!-- /generated:config-documents -->

## Choices That Matter

- **Guardrails only tighten.** After loading, `lib._clamp_guardrails()` raises `min_independent_sources`, `min_score_to_archive` and `min_score_to_push` to their defaults when set lower, keeps every shipped `exclude` phrase, keeps the demand bar reachable, and holds the yield engine's prune rails; every clamp that bit is recorded in `scoring.guardrail_notes`, which is output, not input ([why](PHILOSOPHY.md#guardrails-only-tighten)).
- **Tracks.** A supplied `tracks` list replaces the default list whole. Keep a keyword-less catch-all such as `unclassified` last, because the first track is the fallback for a candidate that matches nothing.
- **Lanes.** A lane's key is the join key to its parser and health control. What each lane fetches is in [collect](skills/daily-hotspots/reference/collect.md); what each scoring knob does to a card is in [scoring](skills/daily-hotspots/reference/scoring.md); the `yield` block is in [roster evolution](skills/daily-hotspots/reference/roster-evolution.md); the dedup knobs are in [dedup evolution](skills/daily-hotspots/reference/dedup-evolution.md).
- **Roster.** `config/roster.json` is owner intent: `enabled: false` turns an account off for good. The weekly yield engine never edits it; its reversible prunes live in `data/roster/state.json` under `suppressed`, and deleting a handle's key there un-prunes it.
- **Secrets.** Delivery goes through the shared Agent Center relay, which owns its webhook, so the skill has no bot token. The identity sweep's twitterapi.io key is injected as env by its launcher (`config/task-secrets.json` names the credential-store entries only). MCP keys stay with the MCP client. `secrets/pseudonym-salt` is versioned in the PRIVATE companion so pseudonyms stay stable across machines, and is never regenerated. Values are never printed.

## Fields

<!-- generated:config-fields -->
### `watchlist`

| Pointer | Type | Default | Scope | Override | Description |
|---|---|---|---|---|---|
| `/tracks` | array of object | `[{"id": "ai-agents", "label": "AI agents / dev tooling", "weight": 1.3, "keywords": ["agent", "agents", "mcp", "llm", "rag", "vibe coding", "copilot", "fine-tune", "inference", "prompt", "vector", "embedding"], "enabled": true}, {"id": "dev-tools", "label": "Developer tools", "weight": 1.1, "keywords": ["sdk", "cli", "framework", "devtool", "ci", "observability", "database", "api", "open source", "self-host"], "enabled": true}, {"id": "saas-niche", "label": "Vertical SaaS", "weight": 1.0, "keywords": ["saas", "workflow", "automation", "crm", "billing", "compliance", "vertical", "b2b"], "enabled": true}, {"id": "fintech-crypto", "label": "Fintech / Crypto", "weight": 1.0, "keywords": ["defi", "yield", "stablecoin", "onchain", "wallet", "payments", "fintech", "trading", "tokeniz"], "enabled": true}, {"id": "consumer-social", "label": "Consumer / social", "weight": 0.9, "keywords": ["creator", "social", "consumer", "mobile app", "community", "marketplace"], "enabled": true}, {"id": "hardware-iot", "label": "Hardware / IoT", "weight": 0.9, "keywords": ["hardware", "iot", "device", "robot", "sensor", "wearable", "edge"], "enabled": true}, {"id": "unclassified", "label": "Unclassified", "weight": 1.0, "keywords": [], "enabled": true}]` | shared |  | Opportunity tracks in priority order; a supplied list replaces the default list whole. |
| `/tracks/*/id` | string | required | shared |  | Stable track id stored on every card. |
| `/tracks/*/label` | string | required | shared |  | Display name. |
| `/tracks/*/weight` | number | required | shared |  | Track weight folded into the score. |
| `/tracks/*/keywords` | array of string | required | shared |  | Keywords that classify a candidate into this track; empty for a catch-all. |
| `/tracks/*/enabled` | boolean | `true` | shared |  | Classify into this track. |
| `/focus_topics` | array of string | `["open-source replacing paid API", "solo-founder-doable", "underpriced arbitrage"]` | shared |  | Themes that earn a focus bonus during classification. |
| `/exclude` | array of string | `["crypto pump", "memecoin", "mlm", "nsfw", "giveaway airdrop"]` | shared |  | Phrases that exclude a candidate; the shipped phrases always stay, a supplied list only adds. |
| `/machine_types` | array of string | `["tool-saas", "marketplace", "media", "service", "hardware", "arbitrage", "oss-monetization"]` | shared |  | Business-model labels a card may carry. |
| `/scoring` | group | always active | | | Scoring weights, thresholds and the learning knobs every run reads. |
| `/scoring/weights` | group | always active | | | Supply-side dimension weights; they should sum to 1. |
| `/scoring/weights/track_fit` | number | `0.2` | shared |  | Weight of the track fit dimension. |
| `/scoring/weights/timing` | number | `0.25` | shared |  | Weight of the timing dimension. |
| `/scoring/weights/feasibility` | number | `0.2` | shared |  | Weight of the feasibility dimension. |
| `/scoring/weights/competition` | number | `0.15` | shared |  | Weight of the competition dimension. |
| `/scoring/weights/executability` | number | `0.2` | shared |  | Weight of the executability dimension. |
| `/scoring/demand_weights` | group | always active | | | Dimension weights for demand cards, which judge durable pain rather than recency. |
| `/scoring/demand_weights/track_fit` | number | `0.1` | shared |  | Weight of the track fit dimension. |
| `/scoring/demand_weights/timing` | number | `0.1` | shared |  | Weight of the timing dimension. |
| `/scoring/demand_weights/feasibility` | number | `0.25` | shared |  | Weight of the feasibility dimension. |
| `/scoring/demand_weights/competition` | number | `0.3` | shared |  | Weight of the competition dimension. |
| `/scoring/demand_weights/executability` | number | `0.25` | shared |  | Weight of the executability dimension. |
| `/scoring/crowdedness_mode` | string: `"dimension"`, `"penalty"`, `"off"` | `"dimension"` | shared |  | How a demand card's crowdedness estimate enters the score: `dimension` blends it into competition, `penalty` multiplies the score, `off` ignores it. |
| `/scoring/crowdedness_blend` | number | `0.5` | shared |  | Share of the competition dimension taken from crowdedness in `dimension` mode. |
| `/scoring/crowdedness_penalty` | number | `0.7` | shared |  | Score multiplier for a crowded demand card in `penalty` mode. |
| `/scoring/demand_freshness_mode` | string: `"neutral"`, `"floor"` | `"neutral"` | shared |  | `neutral` leaves demand recency to the judged timing dimension; `floor` replays the legacy freshness floor for calibration. |
| `/scoring/demand_freshness_floor` | number | `0.6` | shared |  | Freshness floor for demand cards, read only in `floor` mode. |
| `/scoring/min_score_to_surface_demand` | number | `60` | shared |  | Score a demand card must reach to surface; clamped into [min_score_to_archive, min_score_to_archive + max_demand_floor_premium]. |
| `/scoring/demand_floor_premium` | number | `5` | shared |  | Recomputed at load time as min_score_to_surface_demand minus min_score_to_archive; a stored value is replaced. |
| `/scoring/max_demand_floor_premium` | number | `10` | shared |  | Widest allowed gap between the demand bar and the archive bar. |
| `/scoring/min_score_to_archive` | number | `55` | shared |  | Lowest score that archives a card. A value below the shipped default is raised to it. |
| `/scoring/min_score_to_push` | number | `70` | shared |  | Lowest score that can headline the daily push. A value below the shipped default is raised to it. |
| `/scoring/min_score_to_deepdive` | number | `80` | shared |  | Lowest score eligible for a delegated deep dive. |
| `/scoring/max_origins_per_platform` | integer | `2` | shared |  | How many origins one platform may contribute to the independent-source count; 0 disables the cap. |
| `/scoring/min_independent_sources` | integer | `2` | shared |  | Distinct origins a card needs to count as corroborated. A value below the shipped default is raised to it. |
| `/scoring/freshness_half_life_h` | number | `72` | shared |  | Hours for a supply signal's freshness to halve. |
| `/scoring/freshness_gravity` | number | `1.8` | shared |  | Exponent of the freshness decay curve. |
| `/scoring/lifecycle_weights` | group | always active | | | Score multiplier per lifecycle stage; an unknown stage is neutral. |
| `/scoring/lifecycle_weights/emerging` | number | `1.0` | shared |  | Multiplier for a emerging opportunity. |
| `/scoring/lifecycle_weights/peak` | number | `0.9` | shared |  | Multiplier for a peak opportunity. |
| `/scoring/lifecycle_weights/declining` | number | `0.75` | shared |  | Multiplier for a declining opportunity. |
| `/scoring/lifecycle_weights/fading` | number | `0.55` | shared |  | Multiplier for a fading opportunity. |
| `/scoring/weight_regression` | group | always active | | | Gate that adjudicates a proposed weight change by re-ranking against the current weights. |
| `/scoring/weight_regression/max_tau` | number | `0.25` | shared |  | Rank distance a change may cause and still pass on its own. |
| `/scoring/weight_regression/max_push_churn_frac` | number | `0.2` | shared |  | Share of pushed cards a change may swap and still pass on its own. |
| `/scoring/weight_regression/catastrophic_tau` | number | `0.6` | shared |  | Rank distance that blocks a change outright. |
| `/scoring/weight_regression/catastrophic_churn_frac` | number | `0.5` | shared |  | Pushed-card churn that blocks a change outright. |
| `/scoring/bandit` | group | always active | | | Track exploration bandit; each track is a Beta-Bernoulli arm learned from realized reward. |
| `/scoring/bandit/enabled` | boolean | `false` | shared |  | Persist and apply the bandit on every run; off keeps the static track weights. `run.py --bandit` turns it on for one run. |
| `/scoring/bandit/prior_alpha` | number | `1.0` | shared |  | Beta prior alpha of every arm. |
| `/scoring/bandit/prior_beta` | number | `1.0` | shared |  | Beta prior beta of every arm. |
| `/scoring/bandit/explore_weight_lo` | number | `0.5` | shared |  | Lowest exploration-adjusted track weight. |
| `/scoring/bandit/explore_weight_hi` | number | `1.5` | shared |  | Highest exploration-adjusted track weight. |
| `/scoring/bandit/reward_pushed` | number | `1.0` | shared |  | Reward of a pushed card. |
| `/scoring/bandit/reward_archived` | number | `0.6` | shared |  | Reward of an archived card. |
| `/scoring/bandit/reward_blocked` | number | `0.0` | shared |  | Reward of a blocked card. |
| `/scoring/dedup_cosine_threshold` | number | `0.83` | shared |  | Cosine similarity at which two write-ups are the same opportunity. |
| `/scoring/dedup_simhash_hamming` | integer | `3` | shared |  | SimHash Hamming distance at or below which two write-ups are the same opportunity. |
| `/scoring/dedup_char_ngram_threshold` | number | `0.1` | shared |  | Character n-gram Jaccard at which two write-ups match; the rung that works on CJK prose. |
| `/scoring/dedup_char_ngram_n` | integer | `3` | shared |  | Character n-gram length of that rung. |
| `/scoring/lookback_days` | integer | `7` | shared |  | Days of ledger history the cross-day dedup compares against. |
| `/scoring/resurface_score_jump` | number | `15` | shared |  | Score rise that lets a known opportunity resurface. |
| `/scoring/samples_cap` | integer | `30` | shared |  | Evidence samples kept per card. |
| `/scoring/fading_quiet_days` | integer | `5` | shared |  | Days without new evidence before an opportunity reads as fading. |
| `/sources` | group | always active | | | Collection lanes. A lane's key is the join key to its parser and health control, so it is spelled exactly as here. |
| `/sources/trustpilot` | group | always active | | | Trustpilot 1 and 2 star reviews through Firecrawl; verbatim pain with dollar figures. |
| `/sources/trustpilot/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/trustpilot/weight` | number | `1.2` | shared |  | Lane weight folded into a signal's score. |
| `/sources/trustpilot/side` | string: `"demand"`, `"supply"` | `"demand"` | shared |  | Which column the lane feeds. |
| `/sources/trustpilot/fetch` | string | `"firecrawl-v2-scrape"` | shared |  | Route the collector uses. |
| `/sources/trustpilot/requires_credential` | string | `"FIRECRAWL_API_KEY"` | shared |  | Name of the environment variable that holds the Firecrawl key; the value is never read from config. |
| `/sources/trustpilot/endpoint` | string | `"https://api.firecrawl.dev/v2/scrape"` | shared |  | Firecrawl scrape endpoint. |
| `/sources/trustpilot/proxy` | string | `"stealth"` | shared |  | Firecrawl proxy mode; without stealth about half the calls hit a block page. |
| `/sources/trustpilot/url_template` | string | `"https://www.trustpilot.com/review/{domain}?stars=1&stars=2"` | shared |  | Review page template; {domain} is the business unit. |
| `/sources/trustpilot/block_signature` | group | always active | | | Shape of a block page, which counts as down, never as an empty result. |
| `/sources/trustpilot/block_signature/contains` | string | `"Verifying your connection"` | shared |  | Text a block page contains. |
| `/sources/trustpilot/block_signature/byte_range` | array of integer | `[153, 170]` | shared |  | Smallest and largest body size of a block page, in bytes. |
| `/sources/trustpilot/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/appstore-rss` | group | always active | | | Apple App Store customer reviews RSS; keyless. |
| `/sources/appstore-rss/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/appstore-rss/weight` | number | `1.1` | shared |  | Lane weight folded into a signal's score. |
| `/sources/appstore-rss/side` | string: `"demand"`, `"supply"` | `"demand"` | shared |  | Which column the lane feeds. |
| `/sources/appstore-rss/fetch` | string | `"https"` | shared |  | Route the collector uses. |
| `/sources/appstore-rss/url_template` | string | `"https://itunes.apple.com/us/rss/customerreviews/page={page}/id={track_id}/sortby=mostrecent/json"` | shared |  | Review feed template; {page} and {track_id}. |
| `/sources/appstore-rss/lookup_template` | string | `"https://itunes.apple.com/search?term={name}&entity=software&country=us"` | shared |  | App lookup template; {name}. |
| `/sources/appstore-rss/max_pages` | integer | `10` | shared |  | Pages read per app; page 11 returns HTTP 400, so a full read reports cap_reached. |
| `/sources/appstore-rss/reviews_per_page` | integer | `50` | shared |  | Reviews per feed page. |
| `/sources/appstore-rss/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/sec-edgar-fts` | group | always active | | | SEC EDGAR full-text search for pain phrases in filings. |
| `/sources/sec-edgar-fts/enabled` | boolean | `true` | shared |  | Collect this lane on every run. |
| `/sources/sec-edgar-fts/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/sec-edgar-fts/side` | string: `"demand"`, `"supply"` | `"demand"` | shared |  | Which column the lane feeds. |
| `/sources/sec-edgar-fts/fetch` | string | `"https"` | shared |  | Route the collector uses. |
| `/sources/sec-edgar-fts/url_template` | string | `"https://efts.sec.gov/LATEST/search-index?q={phrase}&forms={forms}"` | shared |  | Search template; {phrase} and {forms}. |
| `/sources/sec-edgar-fts/default_forms` | string | `"8-K"` | shared |  | Form types searched. |
| `/sources/sec-edgar-fts/user_agent_required` | boolean | `true` | shared |  | SEC rejects requests without a contact User-Agent; the collector reads it from SEC_USER_AGENT. |
| `/sources/sec-edgar-fts/pain_phrases` | array of string | `["material weakness", "manual", "labor shortage"]` | shared |  | Phrases searched on every run. |
| `/sources/sec-edgar-fts/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/federal-register` | group | always active | | | Federal Register significant rules. |
| `/sources/federal-register/enabled` | boolean | `true` | shared |  | Collect this lane on every run. |
| `/sources/federal-register/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/federal-register/side` | string: `"demand"`, `"supply"` | `"demand"` | shared |  | Which column the lane feeds. |
| `/sources/federal-register/fetch` | string | `"https"` | shared |  | Route the collector uses. |
| `/sources/federal-register/url_template` | string | `"https://www.federalregister.gov/api/v1/documents.json"` | shared |  | Documents endpoint. |
| `/sources/federal-register/query` | group | always active | | | Query parameters sent with every request. |
| `/sources/federal-register/query/conditions[type][]` | string | `"RULE"` | shared |  | Document type. |
| `/sources/federal-register/query/conditions[significant]` | string | `"1"` | shared |  | 1 keeps significant rules only. |
| `/sources/federal-register/query/order` | string | `"newest"` | shared |  | Sort order. |
| `/sources/federal-register/query/per_page` | integer | `20` | shared |  | Documents per request. |
| `/sources/federal-register/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/usaspending` | group | always active | | | USAspending awards search. |
| `/sources/usaspending/enabled` | boolean | `true` | shared |  | Collect this lane on every run. |
| `/sources/usaspending/weight` | number | `0.9` | shared |  | Lane weight folded into a signal's score. |
| `/sources/usaspending/side` | string: `"demand"`, `"supply"` | `"demand"` | shared |  | Which column the lane feeds. |
| `/sources/usaspending/fetch` | string | `"https-post"` | shared |  | Route the collector uses. |
| `/sources/usaspending/endpoint` | string | `"https://api.usaspending.gov/api/v2/search/spending_by_award/"` | shared |  | Awards search endpoint. |
| `/sources/usaspending/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/the-muse` | group | always active | | | The Muse public jobs API. |
| `/sources/the-muse/enabled` | boolean | `true` | shared |  | Collect this lane on every run. |
| `/sources/the-muse/weight` | number | `0.9` | shared |  | Lane weight folded into a signal's score. |
| `/sources/the-muse/side` | string: `"demand"`, `"supply"` | `"demand"` | shared |  | Which column the lane feeds. |
| `/sources/the-muse/fetch` | string | `"https"` | shared |  | Route the collector uses. |
| `/sources/the-muse/url_template` | string | `"https://www.themuse.com/api/public/jobs?page={page}"` | shared |  | Jobs endpoint; {page}. |
| `/sources/the-muse/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/brightdata` | group | always active | | | Bright Data as a fetcher for other lanes; quarantined because it fails open. |
| `/sources/brightdata/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/brightdata/role` | string | `"fetcher"` | shared |  | What the row describes; a fetcher is not a lane. |
| `/sources/brightdata/suspect_since` | string | `"2026-08-27"` | shared |  | Date the fetcher was found failing open. |
| `/sources/brightdata/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/gdelt` | group | always active | | | GDELT news lane. |
| `/sources/gdelt/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/gdelt/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/gdelt/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/hackernews` | group | always active | | | Hacker News lane. |
| `/sources/hackernews/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/hackernews/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/hackernews/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/reddit` | group | always active | | | Reddit lane through the arctic-shift search API. |
| `/sources/reddit/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/reddit/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/reddit/fetch` | string | `"arctic-shift"` | shared |  | Route the collector uses to reach Reddit. |
| `/sources/reddit/api` | string | `"https://arctic-shift.photon-reddit.com/api/posts/search"` | shared |  | Search endpoint. |
| `/sources/reddit/subreddits` | array of object | `[]` | shared |  | Subreddits searched on every run, each with its weight. |
| `/sources/reddit/subreddits/*/sub` | string | required | shared |  | Subreddit name without r/. |
| `/sources/reddit/subreddits/*/weight` | number | `1.0` | shared |  | Weight of this subreddit's posts. |
| `/sources/reddit/window_age_hours` | array of integer | `[3, 30]` | shared |  | Youngest and oldest post age, in hours, that a run keeps. |
| `/sources/reddit/limit_per_sub` | integer | `25` | shared |  | Posts fetched per subreddit. |
| `/sources/reddit/drop_homoglyph` | boolean | `true` | shared |  | Drop titles that use look-alike characters. |
| `/sources/reddit/drop_removed` | boolean | `true` | shared |  | Drop removed or deleted posts. |
| `/sources/reddit/dedup_by` | string | `"author+title"` | shared |  | Key that collapses reposts. |
| `/sources/reddit/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/x` | group | always active | | | X lane: the roster's account pulls plus open keyword search. |
| `/sources/x/provider` | string: `"apify"`, `"official"` | `"official"` | shared |  | X read provider. Inject APIFY_TOKEN or X_BEARER_TOKEN for the selected provider. |
| `/sources/x/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/x/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/x/min_faves_rostered` | integer | `0` | shared |  | Faves floor of a rostered pull; capped at the keyword floor 500 and at yield.pre_viral_faves_threshold when that is lower. |
| `/sources/x/max_handles_per_run` | integer or null | `null` | shared |  | Most rostered handles pulled per run, in rotation; null pulls every enabled tier-1 handle. |
| `/sources/x/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/linux.do` | group | always active | | | linux.do community lane. |
| `/sources/linux.do/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/linux.do/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/linux.do/fetch` | string | `"brightdata"` | shared |  | Route the collector uses to reach the lane. |
| `/sources/linux.do/routes` | array of string | `["/latest.rss", "/top.rss?period=daily"]` | shared |  | Feed paths collected on every run. |
| `/sources/linux.do/keep_categories` | array of string | `[]` | shared |  | Categories kept regardless of keywords. |
| `/sources/linux.do/keep_nodes` | array of string | `[]` | shared |  | Nodes kept regardless of keywords; read before keep_categories. |
| `/sources/linux.do/drop_categories` | array of string | `[]` | shared |  | Categories always dropped. |
| `/sources/linux.do/drop_nodes` | array of string | `[]` | shared |  | Nodes always dropped; read before drop_categories. |
| `/sources/linux.do/keep_keywords` | array of string | `[]` | shared |  | Title or body keywords that keep an item. |
| `/sources/linux.do/drop_keywords` | array of string | `[]` | shared |  | Keywords that drop an item even when it was kept. |
| `/sources/linux.do/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/v2ex` | group | always active | | | V2EX community lane. |
| `/sources/v2ex/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/v2ex/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/v2ex/fetch` | string | `"webfetch"` | shared |  | Route the collector uses to reach the lane. |
| `/sources/v2ex/routes` | array of string | `["/api/topics/hot.json", "/api/topics/latest.json"]` | shared |  | Feed paths collected on every run. |
| `/sources/v2ex/keep_categories` | array of string | `[]` | shared |  | Categories kept regardless of keywords. |
| `/sources/v2ex/keep_nodes` | array of string | `[]` | shared |  | Nodes kept regardless of keywords; read before keep_categories. |
| `/sources/v2ex/drop_categories` | array of string | `[]` | shared |  | Categories always dropped. |
| `/sources/v2ex/drop_nodes` | array of string | `[]` | shared |  | Nodes always dropped; read before drop_categories. |
| `/sources/v2ex/keep_keywords` | array of string | `[]` | shared |  | Title or body keywords that keep an item. |
| `/sources/v2ex/drop_keywords` | array of string | `[]` | shared |  | Keywords that drop an item even when it was kept. |
| `/sources/v2ex/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/cn-feeds` | group | always active | | | Chinese RSS feeds lane. |
| `/sources/cn-feeds/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/cn-feeds/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/cn-feeds/fetch` | string | `"webfetch"` | shared |  | Route the collector uses to reach the feeds. |
| `/sources/cn-feeds/feeds` | array of object | `[]` | shared |  | RSS feeds collected on every run. |
| `/sources/cn-feeds/feeds/*/source` | string | required | shared |  | Origin label stamped on the feed's signals. |
| `/sources/cn-feeds/feeds/*/url` | string | required | shared |  | Feed URL. |
| `/sources/cn-feeds/feeds/*/label` | string or null | `null` | shared |  | Display name; null shows the source label. |
| `/sources/cn-feeds/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/product-hunt` | group | always active | | | Product Hunt lane. |
| `/sources/product-hunt/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/product-hunt/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/product-hunt/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/arxiv` | group | always active | | | arXiv lane. |
| `/sources/arxiv/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/arxiv/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/arxiv/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/google-news-trends` | group | always active | | | Google News trends lane. |
| `/sources/google-news-trends/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/google-news-trends/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/google-news-trends/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/sources/duckduckgo` | group | always active | | | DuckDuckGo lane; its server hangs, so keep it off. |
| `/sources/duckduckgo/enabled` | boolean | `false` | shared |  | Collect this lane on every run. |
| `/sources/duckduckgo/weight` | number | `1.0` | shared |  | Lane weight folded into a signal's score. |
| `/sources/duckduckgo/health` | object or null | `null` | shared |  | Health probe spec that replaces the built-in control joined by lane name; null uses the built-in control. |
| `/community_pulse` | group | always active | | | Track 2: single-origin community signals shown as a labelled rumor list, never scored. |
| `/community_pulse/enabled` | boolean | `true` | shared |  | Render the community pulse section. |
| `/community_pulse/max_per_day` | integer | `8` | shared |  | Most pulse items per digest. |
| `/community_pulse/label` | string | `"\u26a0\ufe0f \u5355\u6e90\u672a\u9a8c\u8bc1 \u00b7 \u793e\u533a\u5c0f\u9053\u6d88\u606f"` | shared |  | Heading of the pulse section. |
| `/community_pulse/community_sources` | array of string | `["linux.do", "v2ex", "cn-feeds", "qbitai"]` | shared |  | Origin labels that qualify a single-origin signal; an empty list uses the shipped set. |
| `/community_pulse/max_age_hours` | number | `72.0` | shared |  | Oldest signal, in hours, that may surface as a pulse item. |
| `/community_pulse/dedup_retention_days` | number | `14` | shared |  | Days a shown pulse item is remembered so it is not shown again. |
| `/yield` | group | always active | | | Signal-yield engine: reversible auto-prune of dead roster handles and the propose-add queue. |
| `/yield/window_days` | integer | `30` | shared |  | Rolling window of the yield ratio; floored at max(30, 7 x prune_after_weeks). |
| `/yield/floor` | number | `0` | shared |  | Weekly contributions still counted as dead; capped at the shipped 0. |
| `/yield/prune_after_weeks` | integer | `2` | shared |  | Consecutive fully observed dead weeks before a prune; floored at the shipped 2. |
| `/yield/min_history_days` | integer | `7` | shared |  | Days of real history before pruning; report-only until then. Floored at the shipped 7. |
| `/yield/propose_add_min_count` | integer | `2` | shared |  | Distinct records before a non-roster handle is proposed. |
| `/yield/pre_viral_faves_threshold` | integer | `500` | shared |  | Faves floor a rostered pull is meant to catch posts under. |
| `/yield/noisy_pull_min` | integer | `10` | shared |  | Pulls before a low-yield handle gets a suggested topic filter. |
| `/yield/noisy_yield_max` | number | `0.1` | shared |  | Yield below which a busy handle gets a suggested topic filter. |
| `/yield/min_observed_days_per_week` | integer | `0` | shared |  | Pulled days a week needs to count as fully observed; 0 uses only the relative bar. |
| `/delegation` | group | always active | | | Tier-1 deep dives the collector may delegate; gated in reference/delegation.md. |
| `/delegation/market-intel` | group | always active | | | Commercial deep dives through market-intel. |
| `/delegation/market-intel/enabled` | boolean | `true` | shared |  | Allow delegation to market-intel. |
| `/delegation/market-intel/scale` | string: `"standard"`, `"deep"` | `"standard"` | shared |  | Depth requested from market-intel; reserve deep for a rare flagship. |
| `/delegation/market-intel/daily_cap` | integer | `4` | shared |  | Most deep dives per day; overflow waits for the next day. |
| `/push` | group | always active | | | Daily delivery. |
| `/push/max_per_day` | integer | `5` | per-user |  | Most headlines in the daily push. |

- `/tracks`: The first track is the classifier's fallback for a candidate that matches no keyword, so the shipped list ends with a keyword-free `unclassified` catch-all. Track ids must be unique.
- `/tracks/*/id`: Synthetic example: `"example-track"`.
- `/tracks/*/label`: Synthetic example: `"Example track"`.
- `/tracks/*/weight`: Synthetic example: `1.0`.
- `/tracks/*/keywords`: Synthetic example: `["example"]`.
- `/sources/reddit/subreddits/*/sub`: Synthetic example: `"examplesub"`.
- `/sources/cn-feeds/feeds/*/source`: Synthetic example: `"examplefeed"`.
- `/sources/cn-feeds/feeds/*/url`: Synthetic example: `"https://example.com/feed"`.

### `roster`

| Pointer | Type | Default | Scope | Override | Description |
|---|---|---|---|---|---|
| `/entries` | array of object | `[]` | shared |  | Rostered accounts in pull order; handles are unique, ignoring case. |
| `/entries/*/handle` | string | required | shared |  | X handle, 1 to 15 letters, digits or underscores; a leading @ is dropped. |
| `/entries/*/track` | string | required | shared |  | Track the account's posts are filed under. |
| `/entries/*/tier` | integer: `1`, `2` | required | shared |  | 1 is pulled every run; 2 is held in reserve. |
| `/entries/*/enabled` | boolean | required | shared |  | Owner intent to pull this account. The yield engine's reversible prunes live in DATA, never here. |
| `/entries/*/added_at` | string | required | shared |  | When the account was added. |
| `/entries/*/provenance` | string: `"seed"`, `"approved"` | required | shared |  | `seed` for the initial list, `approved` for an accepted proposal. |
| `/entries/*/topic_filter` | string or null | `null` | shared |  | Search filter appended to this account's pull; null pulls everything. |
| `/entries/*/notes` | string or null | `null` | shared |  | Why the account is on the list, or why it was turned off; null for none. |

- `/entries/*/handle`: Synthetic example: `"example_user"`.
- `/entries/*/track`: Synthetic example: `"example-track"`.
- `/entries/*/tier`: Synthetic example: `1`.
- `/entries/*/enabled`: Synthetic example: `true`.
- `/entries/*/added_at`: Synthetic example: `"2000-01-01T00:00:00Z"`.
- `/entries/*/provenance`: Synthetic example: `"seed"`.
<!-- /generated:config-fields -->

## Assets

<!-- generated:config-assets -->
No assets are declared.
<!-- /generated:config-assets -->

## Secrets

<!-- generated:config-secrets -->
Resolved only inside a run, first present source first; never printed.

| Secret | Sources in Order | Description |
|---|---|---|
| `pseudonym_salt` | `env:DAILY_HOTSPOTS_PSEUDONYM_SALT`, `node:pseudonym-salt` | HMAC salt behind author pseudonyms; changing it breaks pseudonym continuity |
| `firecrawl_api_key` | `env:FIRECRAWL_API_KEY` | Firecrawl key the collector uses for the trustpilot lane |
<!-- /generated:config-secrets -->

## Environment

<!-- generated:config-env -->
| Variable | Type | Description |
|---|---|---|
| `DAILY_HOTSPOTS_NOW` | string | Frozen ISO clock for replays and dry runs; wins over SCHEDULE_NOW. |
| `SCHEDULE_NOW` | string | Frozen ISO clock shared with schedule-reminder. |
| `DAILY_HOTSPOTS_DRYRUN` | boolean | Render the push without sending it. |
| `DAILY_HOTSPOTS_RELAY_CMD` | string | Command that delivers a card, replacing the schedule-reminder relay. |
| `SCHEDULE_RELAY_PY` | string | Path of the schedule-reminder relay script. |
| `DAILY_HOTSPOTS_REMINDER_CMD` | string | Command of the schedule-reminder CLI used as the cross-day ledger. |
| `SCHEDULE_DB_PATH` | string | schedule-reminder database the ledger reads. |
| `DAILY_HOTSPOTS_RUN_DIR` | string | Set by the wrapper: this run's workspace (the run-workspace node). |
| `DAILY_HOTSPOTS_HEALTH_REPORT` | string | Set by the wrapper: today's source-health report file. |
| `DAILY_HOTSPOTS_PYTHON` | string | Interpreter the wrappers use when -Python is not passed. |
| `DAILY_HOTSPOTS_RELAY` | string | Relay script the wrappers alert through. |
| `DAILY_HOTSPOTS_STREAM` | string | Agent Center stream the wrappers alert to. |
| `DAILY_HOTSPOTS_SKILLS_DIR` | string | Where sibling skills are installed, for the verify step; default: the skills directory of the Claude Code user configuration. |
| `CLAUDE_MACHINE_ROLE` | string | primary or secondary; only the primary runs the radar. |
| `CLAUDE_MACHINE_ID` | string | This machine's fixed id, stamped on run claims. |
| `SEC_USER_AGENT` | string | Contact User-Agent the collector sends to SEC full-text search. |
<!-- /generated:config-env -->

## Versions

<!-- generated:config-versions -->
- Schema 1 (transform): Adopt config.schema.json: watchlist.json and the roster entries move to config/ as overrides of the schema defaults, the rotation cursor and receipts move to data/roster-state.json, the archive moves under data/, and registry.json is kept as data/legacy/registry.json.
- Schema 2 (layout): Adopt layout.json: the companion follows one tree designed from the skill. Each daily run's source plan, handoff and delivery claims, replay files, log and workspace gather in data/runs/<date>/; monthly ledgers move under data/sources/ and data/roster/; the salt becomes secrets/pseudonym-salt and the task credential map config/task-secrets.json; historical imports join data/legacy/; owner notes move to notes/; locks, the in-flight marker and task logs become machine-local.
- Schema 3 (transform): Move X lane settings to sources.x and select the read provider.
<!-- /generated:config-versions -->
