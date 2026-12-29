# Reading journal metadata architecture

Deployed on GitHub Pages at https://shreve-la.github.io/shreve-reading-journal/. Both Micro.blog pages are connected: the test page and production Recently Read. Production promotion and post-promotion synchronization were verified on December 28, 2026 (run 52413885169).

## Data contract

- Micro.blog/Epilogue is authoritative for finished shelf membership, completion dates, edition ISBN, title, author, cover and links. The sync adapter reads the already-public production page, including the official calendar JSON, finished cover gallery and annual groups. It needs no Micro.blog token.
- data/reading-history.json is a persistent archive of read events keyed by calendar ID. It retains exact ISO dates when available, normalizes ISBN-10 to ISBN-13 and can recover year membership from annual lists without fabricating dates. Historic records survive rolling calendar expiry; records for books removed from the finished shelf are omitted from the published manifest.
- data/book-metadata.json is an edition cache keyed by ISBN-13. It stores page counts, sources, status and colors. A changed ISBN is a different edition. A changed cover can trigger resampling.
- data/corrections.json contains researched exact-ISBN page counts and their source URLs. A verified publisher-reported count in this file takes precedence. These are data records, not hard-coded renderer cases. Persian Fire is 448 pages, and all five discrepancies researched on December 28 are recorded here (including The Five-Star Weekend at 384 pages).
- For new or unresolved editions, the sync attempts an exact ISBN lookup in Open Library; it never substitutes a work-level or different-edition count. Plausible Micro.blog counts take precedence when an unverified lookup disagrees, with a conflict flag for review in synchronization logs rather than in the public reading experience. Missing page counts are still identified on the ribbon so partial totals are not misleading. Counts below 16 are treated as suspicious unless independently verified. Network attempts are rate-limited; the lookup cache is refreshed after 30 days when applicable.
- Cover colors prefer Micro.blog metadata, then cached/sample-derived colors (Pillow, 24x24 RGBA). A deterministic palette is the final renderer fallback.
- web/reading-data.json publishes schema version 1, last_successful_sync, dated records and current edition cache. It contains only finished gallery entries. Previously public reading records may remain in Git history.
- The renderer uses a cached manifest if available and merges it with live calendar/annual data. The current year is chosen from the browser clock. Keep the Micro.blog gallery shortcode intact; the original covers never get filtered. If JS or the manifest is unavailable, the original cover gallery survives; page totals may be incomplete and older exact dates unavailable to the renderer.

## Daily synchronization and deployment

GitHub Settings → Pages uses GitHub Actions. The Synchronize reading journal workflow runs at 09:17 UTC daily, on relevant pushes to main, or via manual dispatch. It runs Python and Node regression checks before fetching data and publishing Pages. It stores last_successful_sync in the manifest and preserves previous files if fetching/parsing the source fails. The standard Linux runner and Pages hosting are free for the public repository. GitHub may disable inactive public scheduled workflows after 60 days; monitor freshness and re-enable if needed. A change to public Micro.blog markup could require adapter maintenance or migration to the official authenticated Books API.

The workflow uses Node 24-compatible checkout v7, setup-python v7, upload-pages-artifact v5 and deploy-pages v5, verified in run 52412282666. Do not add paid runners or external services without an explicit decision.

## Tests and baseline

    python3 -m unittest discover -s tests
    node tests/test_renderer.cjs

Tests use frozen December 28, 2026 fixtures, not a mutable live page. The original fixture totals were 5,673 pages (2026) and 2,208 (2025); the publisher-verified corrected baseline is 5,690 and 2,208 (15 and 6 books respectively), total 7,898. The deployed manifest after 885e069 contained 21 read records and zero conflicts. The 2025 ribbon is approximately 38.8% of the 2026 width. Never hard-code these year totals in production rendering.

## Deploying the Micro.blog page

1. Generate integration markup with python3 scripts/build_integration.py https://shreve-la.github.io/shreve-reading-journal --output integration.md.
2. Paste into the test page, update and publish. Verify current-year default, last-year selection, count, order, colors, titles, bar proportion, complete gallery and responsive layout. Confirm that Undated appears only when entries lack a known year. Verify the external JS/CSS and manifest links.
3. Replace production only after test acceptance, preserving the finishedreading gallery, calendar and annual bookgoals groups. The current year is calculated dynamically through 2100's annual fallback horizon; the archive itself has no year cap.
4. Run a fresh manual sync against production after promotion; confirm 21 known historical records remain, then verify the page. New editions and future years should be included automatically.

GitHub Pages/CDN and browser caching can briefly serve an older manifest after deployment. Check the published JSON and its last_successful_sync before assuming a sync failed. The browser caches the last successful manifest for fallback; it revalidates the normal URL with HTTP cache mode no-cache on page load; the last-good snapshot can be visible briefly while the fresh response arrives. Do not hard-code a per-deployment revision in Micro.blog or make manually calculated totals authoritative.

## Rollback

Git history retains the former inline implementation in 0968faf; the old page files are retained as rollback material and are not deployed by the workflow. The tracked books-i-read.md matches the pre-promotion live markup apart from editor whitespace. Revert a problematic renderer or workflow commit in GitHub; rerun the sync. If the integration itself fails, the original Micro.blog page markup can be republished while repairs are made. Do not overwrite historical archive files with a stale local copy. Pull remote main into the existing local metadata-architecture branch with a fast-forward-only merge before local development.
