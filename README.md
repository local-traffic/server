# localtraffic.live server

Receives signed 5-minute traffic counts from `local-traffic` edge devices and publishes them on a map.

- Specification: [docs/README.md](docs/README.md)
- Running it: [docs/operations.md](docs/operations.md)
- Developing (TDD, checks): [docs/development.md](docs/development.md)

```bash
uv sync
scripts/dev.sh start     # Postgres (Podman) + Django on http://localhost:8000
scripts/check.sh
```
