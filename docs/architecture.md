# Architecture

```
browser ── static Vue site (plain files)
   │
   └── JSON over HTTPS ──► Django API ──► PostgreSQL
                              ▲              (reachable from the server machine only)
devices ── signed reports ────┘
```

| component | technology |
|---|---|
| website (`frontend/`) | Vue 3, PrimeVue, Tailwind, Chart.js, MapLibre GL JS with OpenFreeMap tiles |
| API | Python 3.13, Django 5, Django Ninja, django-allauth (headless) |
| database | PostgreSQL 17 |
| reverse proxy (VPS only) | Caddy: HTTPS, serves the built website, proxies `/api`, `/accounts`, `/admin` |

Routes: `api/urls.py`. What each Django app does and why: the design nodes SD-21…28 and decisions DEC-13…24 in
the knowledge graph (`wl outline`, `wl where devices/models.py`).
