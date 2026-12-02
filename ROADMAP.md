# Roadmap

Committed public work. Each item closes in the release that ships it.

- **R1** Persist each evidence item's engagement count through the archive writer so the pre-viral prune guard can spare a rostered handle; today the weekly yield pass reports it as `pre_viral_guard.state == "inert"`. Done when: a weekly yield pass over real archive data reports `pre_viral_guard.state == "live"`.
- **R2** Split CJK clauses into word-level tokens in `lib`'s tokenizer, so the known same-story pair with disjoint curated entities merges without lowering the character n-gram threshold. Done when: that pair merges in a real dedup run and no unrelated pair merges in the same run.
- **R3** Add reviewed collection surfaces for the `hardware-iot` track (video and vertical hardware forums) beside the X roster. Done when: a real daily run collects `hardware-iot` candidates from one of the new surfaces.
- **R4** Move the linux.do and V2EX source definitions from `reference/collect.md` into `market-intel`'s CN discovery reference as their single home, in one change. Done when: `collect.md` links to the `market-intel` definitions and a real daily run still pulls both lanes.
