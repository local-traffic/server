# Architecture

```
browser ── static Vue site (plain files)
   │
   └── JSON over HTTPS ──► Django API ──► PostgreSQL
                              ▲              (reachable from the server machine only)
devices ── signed reports ────┘
```

## Components
| component | technology | responsibility |
|---|---|---|
| website | Vue 3, PrimeVue, Tailwind, Chart.js, MapLibre GL JS with OpenFreeMap tiles | all pages; built to static files; has no server code and no database access |
| API | Python 3.13, Django 5, Django Ninja, django-allauth (headless) | the only code that touches the database |
| database | PostgreSQL 17 | accounts, devices, zones, buckets |
| reverse proxy (VPS only) | Caddy | HTTPS, serves the built website, proxies `/api`, `/accounts`, `/admin` |

## Endpoint groups
Two groups with separate versions, so the device contract and the website can change on their own schedule:
- `/api/report/v1/...`: devices ([report_api_v1.md](report_api_v1.md), [pairing.md](pairing.md)). Signed requests,
  no session, no CSRF.
- `/api/v1/...`: the website ([website_api.md](website_api.md)). Session cookie from allauth, CSRF protected.
- `/accounts/...`: allauth (OAuth redirects, headless endpoints).
- `/admin/`: Django admin for the operator.

## Django apps
| app | owns |
|---|---|
| `api` | project: settings, root urls, Ninja API instances |
| `accounts` | allauth configuration, account deletion |
| `devices` | `Device`, `PairingCode`, `RevokedDeviceKey`, `Zone`, `CountingPoint`, `ZoneChange`, badges, admin |
| `reporting` | `/api/report/v1`: signature check, pair / unpair, zones, buckets, snapshots; `ReportRequest`, `ZoneSet`, `ZoneSetActivation`, `SceneSnapshot` |
| `measurements` | `CountBucket` and **the only queries that read it**, so moving measurements to another store later stays local to this app |
| `local_views` | `LocalView` |

## Cross-cutting rules
- All times are UTC in storage and on the wire (ISO 8601 with `Z`); the website converts to Europe/Prague.
- Public read endpoints are cached 60 s per URL.
- Snapshots are files outside the static file root, served only through an endpoint that checks owner or staff.
- No PostGIS: point-in-polygon for local views is a ten-line ray casting function over at most a few hundred
  points (`local_views/area_geometry.py`).

## Repository layout
```
server/
├── api/ accounts/ devices/ reporting/ measurements/ local_views/   # Django apps
├── tests/                 # pytest, mirrors the apps; contract/ holds the shared JSON fixtures
├── frontend/              # Vue app (later)
├── docs/                  # this specification
├── scripts/               # check.sh, dev.sh, spec_coverage.py
├── Containerfile          # Django image (gunicorn)
├── manage.py, pyproject.toml, uv.lock
└── CLAUDE.md              # rules for agents
```
