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

### Sign-in providers (OAuth apps)
Sign-in works only for providers whose credentials are in `.env` (WEB-SIGNIN-6). Callback URL pattern:
`<site>/accounts/<provider>/login/callback/`.

- **GitHub**: https://github.com/settings/developers → OAuth Apps → New OAuth App. Homepage `http://localhost:8000`,
  callback `http://localhost:8000/accounts/github/login/callback/` (one callback per app: a second app for the real
  domain). Generate a client secret. `.env`: `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`. Scopes used: `read:user`,
  `user:email`.
- **Google**: https://console.cloud.google.com → new project → APIs & Services → OAuth consent screen (External,
  scopes `openid`, `email`, `profile`; in *Testing* add your account as test user) → Credentials → OAuth client ID,
  type Web application, authorized redirect URIs `http://localhost:8000/accounts/google/login/callback/` (and
  `http://localhost:3000/...` for the Vite dev server). `.env`: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`.

Restart Django after changing `.env`.

## Phase 2: VPS (later, when the domain is chosen)
Same image. Caddy in front (HTTPS, built website, proxy to gunicorn), Django and Postgres as Podman Quadlet units
under systemd, Postgres published on localhost only, nightly `pg_dump` copied off the machine, deployment with
pyinfra. Privacy policy and terms before the site is public.

Behind Caddy, Django sees plain HTTP: it takes the scheme from `X-Forwarded-Proto` (WEB-SIGNIN-7), otherwise
sign-in fails the CSRF origin check and sends `http://` callback URLs. Django also sees the proxy's address: the `pair` rate limit (PAIR-RATE-1) must then use the client
address Caddy forwards (`X-Forwarded-For`, trusted only from the proxy), otherwise all devices share one limit.
