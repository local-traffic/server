# CLAUDE.md

Server for localtraffic.live: devices (the `local-traffic` edge app on Raspberry Pis) report signed traffic counts,
the website publishes them. Django + Django Ninja + PostgreSQL (Podman), Vue website later.

## Start here
Requirements, designs and decisions live in the knowledge graph of the edge repository (`../knowledge_graph/`,
`wl outline`, `wl where <file>`); the code is the source of truth for how things work. `docs/` still holds the
rule-ID specs (`report_api_v1.md`, `pairing.md`, `zone_lifecycle.md`, `website_api.md`) until they move into SR
nodes, and the runbooks. Read `docs/README.md` before changing behaviour.

## Rules for every change
- **TDD, no exceptions:** failing test first, watch it fail for the right reason, minimal code, whole suite green,
  refactor. Every test names its requirement: `@pytest.mark.spec("SR-90")`, or a rule still in `docs/`
  (`"RPT-BKT-6"`). Details in `docs/development.md`.
- **Requirement first:** new or changed behaviour → add or change the SR node in the knowledge graph (or the rule
  still in `docs/`), then test, then code. Decisions with rejected alternatives are DEC nodes in the graph.
- `scripts/check.sh` must end with `CHECK PASSED` before a commit.
- One branch per task from `main`; commit after the check passes; never push or merge, the user does.
- Ask the user before: non-permissive dependencies, changing `author: user` nodes in the knowledge graph, the report contract in a way
  that is not additive (`docs/report_api_v1.md`), anything touching real devices.

## Commands
```bash
uv sync
scripts/dev.sh start | stop | status | logs | psql   # Postgres in Podman + Django on :8000
scripts/check.sh                                    # ruff, pytest, website lint and build
uv run pytest tests/reporting -q                    # needs the Postgres container (dev.sh start)
```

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
