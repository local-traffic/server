# CLAUDE.md

Server for localtraffic.live: devices (the `local-traffic` edge app on Raspberry Pis) report traffic counts,
the website publishes them. Django + Django Ninja + PostgreSQL (Podman), Vue website in `frontend/`.

## Start here
Requirements, designs and decisions live in the knowledge graph of the umbrella repo `local-traffic/` (`../knowledge_graph/`,
`wl outline`, `wl where <file>`); the code is the source of truth for how things work. `docs/` still holds the
detailed rules (`website_api.md` here; `report_api_v1.md`, `pairing.md`, `zone_lifecycle.md` in the umbrella's `../docs/`) that the SR nodes cite by
rule ID, and the runbook `operations.md`. Read `docs/README.md` before changing behaviour.

## Rules for every change
- **TDD, no exceptions:** failing test first, watch it fail for the right reason, minimal code, whole suite green,
  refactor. A bug gets a failing test before the fix. Every test names the SR it proves:
  `@pytest.mark.spec("SR-90")`.
- **Requirement first:** new or changed behaviour → add or change the SR node in the knowledge graph (or the rule
  in `docs/` it cites), then test, then code; the graph change is committed in the umbrella repo on a branch of the same name. Decisions with rejected alternatives are DEC nodes.
- `scripts/check.sh` must end with `CHECK PASSED` before a commit.
- One branch per task from `main`; commit after the check passes; never push or merge, the user does.
- Ask the user before: non-permissive dependencies, changing `author: user` nodes in the knowledge graph, the report contract in a way
  that is not additive (`../docs/report_api_v1.md`), anything touching real devices.

## Commands
```bash
uv sync
scripts/dev.sh start | stop | status | logs | psql   # Postgres in Podman + Django on :8000
scripts/check.sh                                    # ruff, pytest, website lint and build
uv run pytest tests/reporting -q                    # needs the Postgres container (dev.sh start)
scripts/check.sh --ui                               # + Playwright tests in tests/ui/
npm --prefix frontend ci && npm --prefix frontend run dev   # Vite on :3000, proxies to Django on :8000
```
`npm --prefix frontend run build` makes Django serve `frontend/dist` on :8000. Playwright needs a Chromium:
`uv run playwright install chromium`, or a system one via `CHROMIUM_EXECUTABLE`.

## Tests
- `tests/` mirrors the apps (`tests/reporting/test_buckets.py`, …); pytest-django against the Postgres container.
- Test through the HTTP API with Django's test client wherever the rule is seen from outside; model-level tests
  only for rules without an endpoint (cascades, lifecycle internals).
- Devices send real bearer tokens whose hash is stored on the device row (`tests/device_tokens.py`); never mock
  the token check.
- "Now" comes from `django.utils.timezone.now`, frozen in tests with `time-machine`.
- `tests/contract/*.json` are example bodies of `pair`, `zones` and `buckets`; the edge copies them into its own
  tests (SR-68), so change them only together with the edge.
- UI tests (`tests/ui/`, marker `ui`): pytest-django's live server, the built site, map tiles answered offline with
  an empty style, cache cleared per test.

## Naming (strict)
- Domain-specific names. Never alone: `Manager`, `Handler`, `Helper`, `Service`, `Controller`, `Data`, `Info`,
  `Item`, `Object`, `Value`, `Element`, `Broadcaster`, `Listener`, `Observer`.
- Variables: `incoming_bucket_payload`, not `data` / `res` / `payload`. Booleans answer a question
  (`is_device_public`, `has_code_expired`). Collections are plural and descriptive (`accepted_buckets`).

## Code style
- Simplest working solution; no abstractions for single use; no speculative features; no TODOs or mock logic.
- Type hints on new code. Functions short (< 20 lines), early returns, named constants instead of magic numbers.
- Comments only where the logic is not obvious; no docstrings restating the name.
- Minimal state: pass values as parameters.
