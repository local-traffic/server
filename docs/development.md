# Development

## Test-driven, always
1. Pick the next rule ID from the order of work below.
2. **Red:** write one test that proves the rule, marked `@pytest.mark.spec("RPT-BKT-6")`. Run it, watch it fail
   for the expected reason (missing behaviour, not a typo or import error).
3. **Green:** write the least code that makes it pass. Run the whole suite.
4. **Refactor** with the suite green.
5. Repeat until every rule of the step has a passing test.

- **DEV-SPEC-1** *withdrawn*: `scripts/spec_coverage.py` was removed; traceability between requirements, rules and
  tests is kept in the knowledge graph of the edge repository (`knowledge_graph/`, `wl coverage`).
- **DEV-SPEC-2** *withdrawn* together with `requirements.md`; requirements are system requirements (SR) in the
  knowledge graph.

No production code without a failing test first. A bug gets a failing test before the fix. When a rule turns out
wrong or incomplete, change the doc first, then the test, then the code, in the same commit.

## Tests
- `tests/` mirrors the apps (`tests/reporting/test_buckets.py`, …). pytest + pytest-django against the Postgres
  container (`scripts/dev.sh start` first).
- Tests use the HTTP API through Django's test client wherever the rule is about behaviour seen from outside;
  model-level tests only for rules that have no endpoint (cascades, lifecycle internals).
- Devices in tests sign real Ed25519 signatures with keys generated in the test (`tests/device_signing.py`); no
  mocking of verification.
- Time: rules depending on "now" take the clock from `django.utils.timezone.now`, frozen in tests with
  `time-machine`.
- **DEV-CONTRACT-1** `tests/contract/*.json`: one example request body per report endpoint (`pair`, `zones`,
  `buckets`); a server test posts them in that order and all are accepted. The edge copies them into its own tests,
  so both sides agree on the wire format.

## Website
`frontend/`: Vue 3, PrimeVue (Aura, amber primary, dark), MapLibre GL JS with OpenFreeMap tiles, Chart.js, fonts
Space Grotesk / IBM Plex Sans bundled (no Google Fonts). `npm --prefix frontend ci`, then either
`npm --prefix frontend run dev` (Vite on :3000, proxies to Django on :8000) or `npm --prefix frontend run build`
(Django serves `frontend/dist` on :8000, WEB-FILES-1).

Website tests are Playwright tests in `tests/ui/` (marker `ui`, `scripts/check.sh --ui`): pytest-django's live
server, the built site, map tiles answered offline with an empty style, cache cleared per test. They need a Chromium:
Playwright's own (`uv run playwright install chromium`) or a system one via `CHROMIUM_EXECUTABLE`.

## Checks
```bash
scripts/check.sh      # ruff check, ruff format --check, pytest, spec coverage report; exit 0 = CHECK PASSED
```

## Order of work
| step | rules | result |
|---|---|---|
| 1 | skeleton: `GET /api/v1/health` | Django, Ninja, Postgres in Podman, check.sh, dev.sh |
| 2 | RPT-SIG-*, RPT-ENC-*, RPT-ENV-*, RPT-ERR-*, PAIR-CODE-*, PAIR-REQ-*, PAIR-RATE-1 | devices can pair |
| 3 | RPT-ZON-*, ZONE-NEW/END/TYPE/SAME/CHG/GEO-* | zone sets and lifecycle |
| 4 | RPT-BKT-*, ZONE-RES-1, RPT-LOG-* | buckets stored; the edge can report end to end |
| 5 | RPT-SNP-*, PAIR-UNP-*, PAIR-DEL-1, PAIR-BLK-1, PAIR-RPL-*, SR-76, SR-81, SR-90 | snapshots, removal, cascades |
| 6 | accounts (allauth headless), `me/devices`, pairing codes, placement, merge (ZONE-PLC/MRG/VIS-*, WEB-AUTH-*) | owner API |
| 7 | public API: map, counts, sparklines (WEB-CNT-1, WEB-CACHE-1, ZONE-RES-2) | public data |
| 8 | local views (WEB-VIEW-*) | |
| 9 | Django admin for the operator | verification |
| 10 | website (Vue): front page WEB-HOME-*, WEB-SESSION-1, WEB-FILES-1, tested with Playwright | map and camera statistics |
| 11 | device registration: WEB-PAIR-2, WEB-ME-3, WEB-MENU-*, WEB-GUARD-*, WEB-ACC-*, WEB-MYDEV-*, WEB-ADD-*, WEB-PAIRPG-1, WEB-DEVPG-* | owners add, see and remove devices |
| 12 | placement editor, merge and split on the device page: WEB-DEVPG-8…12 | owners publish counting points |
| 13 | device statistics page `/d/<device_id>`: WEB-STAT-* | owners and visitors see every counting point's counts over time |
| 14 | speed and noise histograms: RPT-BKT-10…11 (in `report/1.0`), WEB-DIST-*, WEB-STAT-8 | how fast and how loud traffic is |
| 15 | speed and noise histograms in the camera panel under the map: WEB-HOME-5 | visitors see speed and noise without leaving the map |
| 11 | website: owner pages (`/me`, pairing, placement, merge), device page, local views | |

## Conventions
Python 3.13, `uv`, ruff (line length 120). Naming rules in `CLAUDE.md`: domain-specific names, no generic
`Manager`/`Handler`/`data`/`result`, booleans as questions, plural collections.
