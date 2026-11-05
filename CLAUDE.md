# CLAUDE.md

Server for localtraffic.live: devices (the `local-traffic` edge app on Raspberry Pis) report signed traffic counts,
the website publishes them. Django + Django Ninja + PostgreSQL (Podman), Vue website later.

## Start here
`docs/README.md` is the specification and the source of truth. Read it before changing behaviour. The code must be
rebuildable from `docs/` alone, so every behaviour lives there as a rule with an ID.

## Rules for every change
- **TDD, no exceptions:** failing test first, watch it fail for the right reason, minimal code, whole suite green,
  refactor. Every test names its rule: `@pytest.mark.spec("RPT-BKT-6")`. Details in `docs/development.md`.
- **Docs first:** new or changed behaviour → change the rule in `docs/` (new ID, never renumber), then test, then
  code, in one commit. Decisions with alternatives go to `docs/decisions.md`.
- `scripts/check.sh` must end with `CHECK PASSED` before a commit.
- One branch per task from `main`; commit after the check passes; never push or merge, the user does.
- Ask the user before: non-permissive dependencies, changing `docs/requirements.md`, the report contract in a way
  that is not additive (`docs/report_api_v1.md`), anything touching real devices.

## Commands
```bash
uv sync
scripts/dev.sh start | stop | status | logs | psql   # Postgres in Podman + Django on :8000
scripts/check.sh                                    # ruff, pytest, spec coverage
uv run pytest tests/reporting -q                    # needs the Postgres container (dev.sh start)
uv run python scripts/spec_coverage.py              # rules without a test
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
