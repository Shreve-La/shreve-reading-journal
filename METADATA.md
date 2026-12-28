# Reading journal metadata architecture

Status: local implementation prepared; remote repository, GitHub Actions/Pages deployment and Micro.blog integration have not been configured yet. Existing `main` is the deployed bookshelf source. This work is on `metadata-architecture`.

## Design

- Micro.blog/Epilogue remains the authoritative finished shelf and calendar. The first adapter reads the already-public production page, so no account token is needed. It parses the official calendar JSON, cover gallery and annual year groups. The official authenticated Books API can replace this adapter if needed, without changing the archive or renderer.
- `data/reading-history.json`: permanent read-event records, keyed by calendar ID, retaining ISO finish date and normalized edition ISBN. The annual shortcode can recover year membership if exact dates have already expired.
- `data/book-metadata.json`: one record per normalized ISBN; title, author, cover, cover color, page count and provenance. A changed cover is re-sampled; a changed ISBN resolves a different edition.
- `data/corrections.json`: eight researched, exact-ISBN page counts with sources, including the corrected Persian Fire print edition (448 pages rather than the stale five pages). These are data, not renderer exceptions.
- `web/reading-data.json`: versioned, public manifest, limited to the finished gallery. Includes a last successful synchronization date.
- `web/reading-journal.js` and CSS: independent presentation assets. Browser makes one manifest request, uses cached manifest if available, and merges live calendar/annual data so new titles can appear before the next synchronization. With no manifest available, visible covers remain and totals can be partial.
- An exact-edition Open Library lookup is attempted for new or unresolved ISBNs; retries are rate-limited and cached for 30 days. A collision in plausible page counts is labelled conflict rather than silently overriding a prior verified count. For covers without Micro.blog metadata, Pillow samples a 24x24 image. Network failure does not prevent preservation of existing data.
- No secrets, database, paid API or user computer uptime required. Source availability is still a dependency: new completed books must reach the public blog before synchronization can see them. If public markup changes, the parser fails on missing calendar/gallery and keeps the last archive; update the adapter or use the official Books API.
- Previously public reading records remain in Git history; current manifest omits books removed from the finished shelf. No unpublished or in-progress titles included. Completion-date corrections use Micro.blog's record ID. Annual fallback is never assigned a fabricated exact date.

## Local validation

```sh
python3 -m unittest discover -s tests
node tests/test_renderer.cjs
```

All eight Python tests and renderer regression checks passed against the frozen December 28, 2026 snapshot (21 books, 15 in 2026 and six in 2025). 2026: 5,673 pages; 2025: 2,208 pages. The 2025 ribbon occupies about 38.9% of the 2026 width. Source URLs for seven missing page counts and the paperback Persian Fire are in corrections.json. Other counts are reported by Micro.blog until independently resolved.

Offline testing is intentional: the local shell cannot access the internet. The production fetch, Open Library lookups, Pages deployment, cross-origin manifest fetch, and real Micro.blog browser integration must still be tested once GitHub access is available.

## GitHub setup (free)

1. Sign into GitHub and create public repository `shreve-reading-journal` with no generated README. Push the reviewed metadata architecture branch as the remote main branch (retain local prior production commit/branch).
2. Repository Settings → Pages → Source: GitHub Actions. Standard Ubuntu runner and Pages are free for public repos.
3. In Actions, run **Synchronize reading journal** manually. Confirm source parsing, archive commit, and Pages deployment succeed. Scheduled job runs daily at 09:17 UTC and can be triggered manually. Its successful daily date stamp is useful for freshness; public scheduled workflows can still be disabled after 60 days without activity, so monitor the last sync date.
4. Visit the generated Pages URL and verify `reading-data.json`, `reading-journal.js` and CSS are served. Verify cross-origin manifest fetch in the Micro.blog test page.
5. Run `python3 scripts/build_integration.py https://OWNER.github.io/shreve-reading-journal` to generate integration.md. Paste into the test page only. Verify current and historical years, counts, colors, keyboard access, full gallery, and fallback if manifest is unavailable.
6. Replace production page only after visual acceptance. The original source remains in the original commit and backup.

The sync workflow runs regression tests and fetches public data before replacing the public artifact. A failed or unexpectedly empty source prevents deployment. The current source adapter requires the public gallery and calendar to remain present in both test and production pages.
