# shreve.ca reading journal

A leisurely reading journal: annual illustrated bookshelves, proportional reading ribbons, and the original unfiltered cover gallery.

- [Production — Recently Read](https://www.shreve.ca/books-i-read/)
- [Test — Reading Journal Test](https://www.shreve.ca/reading-journal-test/)
- [Published metadata](https://shreve-la.github.io/shreve-reading-journal/reading-data.json)
- [Sync workflow](https://github.com/Shreve-La/shreve-reading-journal/actions/workflows/sync.yml)

## Routine use

Record a finished book and its completion date in Epilogue or Micro.blog Bookshelves. No separate tracking is necessary. The GitHub Actions workflow runs daily at 09:17 UTC to archive the public reading records, enrich edition metadata, and deploy the static assets. New books can appear from live Micro.blog data before the next sync. No paid plan, API token, or continuously running computer is required.

## Development and deployment

The source of truth is the main branch on GitHub. Read [METADATA.md](METADATA.md) for the data contract and failure modes.

    python3 -m unittest discover -s tests
    node tests/test_renderer.cjs
    python3 scripts/build_integration.py https://shreve-la.github.io/shreve-reading-journal --output integration.md

Edit the renderer in web/reading-journal.js and its stylesheet in web/reading-journal.css. Edition-specific verified page counts belong in data/corrections.json, with the source URL, not in the renderer. The workflow automatically deploys relevant changes. To deploy Micro.blog markup, paste the generated integration.md into the test page, publish, verify, and only then replace production. Keep the built-in finishedreading gallery and calendar shortcodes intact.

The old inline page sources (books-i-read.md, page.template.md, build.py) are historical rollback material, not the current development workflow. Git commit 0968faf preserves the old implementation.

## Maintenance checkpoint — 2026-12-28

- [x] GitHub repository, Actions and Pages configured; real sync and deployment verified.
- [x] Test page integrated with published JS, CSS and JSON; 21 covers retained, 2026 defaults to 15 read, 2025 has 6 read, no Undated option.
- [x] Publisher verification for five edition conflicts committed in 885e069; corrected archive totals: 2026 5,690 pages, 2025 2,208 pages; no conflicts in published manifest.
- [x] Node 24-compatible official Actions upgraded in 9cc2282; run 52412282666 succeeded without dependency warnings.
- [x] Complete updated regression tests and verify CI (11 Python tests and renderer regression suite; run 52412908527).
- [x] Move conflict diagnostics out of public presentation, revalidate cached metadata on load, and retain the last-good/local-data fallback (runs 52413356253 and 52413536842).
- [x] Promote accepted test implementation to Recently Read and verify synchronization against production (run 52413885169: 21 dated records, 18 verified and 3 reported page counts, zero conflicts/unresolved).
- [x] Retain legacy rollback material; confirmed books-i-read.md matches the previous production markup apart from editor whitespace.
- [ ] Bring local checkout up to date with remote main (local network access was unavailable; no local changes made).

This checkpoint records deployment state, not a permanent reading target. The dated baseline is for regression tests; new reading years and records are dynamic.
