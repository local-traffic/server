# Operations

## Phase 1: development PC
| part | how |
|---|---|
| PostgreSQL 17 | Podman container `localtraffic-db`, port `127.0.0.1:5432`, data in volume `localtraffic-pgdata`, started by `scripts/dev.sh` |
| Django | on the host: `uv run python manage.py runserver 0.0.0.0:8000` (reload, debugger) |
| Django image | `Containerfile` (python slim + uv + gunicorn); `scripts/dev.sh start --container` runs it instead of runserver |
| Website | Vite dev server on port 3000, proxies `/api`, `/accounts`, `/admin` to Django |
| Tests | pytest-django creates and drops `test_localtraffic` in the same Postgres container |

```bash
scripts/dev.sh start            # Postgres container if needed, migrations, Django on :8000
scripts/dev.sh stop | logs | psql | status
scripts/check.sh                # ruff, tests, spec coverage report
```

Configuration from environment (`.env`, never committed): `DATABASE_URL`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`,
`ALLOWED_HOSTS`, OAuth client ids and secrets (`GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`,
`GITHUB_CLIENT_SECRET`), `PUBLIC_BASE_URL` (used in pairing links). `.env.example` lists them.

Devices reach the PC at `http://<pc-lan-ip>:8000` (edge flag `--server_insecure`), or over Tailscale with
`tailscale serve` giving an HTTPS URL. The server code does not depend on which.

OAuth locally: GitHub OAuth app and Google OAuth client with redirect URIs on `http://localhost:3000`.

## Phase 2: VPS (later, when the domain is chosen)
Same image. Caddy in front (HTTPS, built website, proxy to gunicorn), Django and Postgres as Podman Quadlet units
under systemd, Postgres published on localhost only, nightly `pg_dump` copied off the machine, deployment with
pyinfra. Privacy policy and terms before the site is public.

Behind Caddy, Django sees the proxy's address: the `pair` rate limit (PAIR-RATE-1) must then use the client
address Caddy forwards (`X-Forwarded-For`, trusted only from the proxy), otherwise all devices share one limit.
