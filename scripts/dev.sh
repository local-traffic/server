#!/usr/bin/env bash
# Development server: PostgreSQL in a Podman container, Django runserver on the host.
#
# usage: scripts/dev.sh start          start Postgres (if needed), migrate, run Django in the background
#        scripts/dev.sh db             start only Postgres (enough for the tests)
#        scripts/dev.sh stop           stop Django and the Postgres container (data stays in the volume)
#        scripts/dev.sh status | logs | psql
#
# environment (from .env, see .env.example):
#   POSTGRES_PASSWORD   password of the localtraffic database user
#   DEV_PORT=8000       Django port
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEV_RUN_DIR="$REPO_ROOT/test_results/dev"
DJANGO_PID_FILE="$DEV_RUN_DIR/django.pid"
DJANGO_LOG_FILE="$DEV_RUN_DIR/django.log"
DB_CONTAINER_NAME="localtraffic-db"
DB_VOLUME_NAME="localtraffic-pgdata"
DB_IMAGE="docker.io/library/postgres:17"
READY_TIMEOUT_SECONDS=30

[[ -f "$REPO_ROOT/.env" ]] && set -a && source "$REPO_ROOT/.env" && set +a
DEV_PORT="${DEV_PORT:-8000}"

print_usage() {
    sed -n '/^# usage:/,/^#$/p' "$0" | sed 's/^# \{0,1\}//'
}

is_db_running() {
    [[ "$(podman inspect -f '{{.State.Running}}' "$DB_CONTAINER_NAME" 2>/dev/null)" == "true" ]]
}

is_django_running() {
    [[ -f "$DJANGO_PID_FILE" ]] && kill -0 "$(cat "$DJANGO_PID_FILE")" 2>/dev/null
}

wait_for_db() {
    local waited_seconds
    for ((waited_seconds = 0; waited_seconds < READY_TIMEOUT_SECONDS; waited_seconds++)); do
        podman exec "$DB_CONTAINER_NAME" pg_isready -U localtraffic -d localtraffic >/dev/null 2>&1 && return 0
        sleep 1
    done
    echo "Postgres did not become ready" >&2
    return 1
}

start_db() {
    if is_db_running; then return 0; fi
    : "${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env (see .env.example)}"
    if podman container exists "$DB_CONTAINER_NAME"; then
        podman start "$DB_CONTAINER_NAME" >/dev/null || return 1
    else
        podman run -d --name "$DB_CONTAINER_NAME" -p 127.0.0.1:5432:5432 \
            -e POSTGRES_DB=localtraffic -e POSTGRES_USER=localtraffic -e POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
            -v "$DB_VOLUME_NAME":/var/lib/postgresql/data "$DB_IMAGE" >/dev/null || return 1
    fi
    wait_for_db
}

start_django() {
    if is_django_running; then echo "already running: http://localhost:$DEV_PORT"; return 0; fi
    mkdir -p "$DEV_RUN_DIR"
    (cd "$REPO_ROOT" && uv run python manage.py migrate --no-input) || return 1
    (cd "$REPO_ROOT" && exec uv run python manage.py runserver "0.0.0.0:$DEV_PORT") >"$DJANGO_LOG_FILE" 2>&1 &
    echo $! >"$DJANGO_PID_FILE"
    echo "Django: http://localhost:$DEV_PORT (log: $DJANGO_LOG_FILE)"
}

stop_all() {
    if is_django_running; then
        pkill -P "$(cat "$DJANGO_PID_FILE")" 2>/dev/null
        kill "$(cat "$DJANGO_PID_FILE")" 2>/dev/null
    fi
    rm -f "$DJANGO_PID_FILE"
    is_db_running && podman stop "$DB_CONTAINER_NAME" >/dev/null
    echo "stopped"
}

print_status() {
    is_db_running && echo "postgres: running" || echo "postgres: stopped"
    is_django_running && echo "django: running on :$DEV_PORT" || echo "django: stopped"
}

case "${1:-}" in
    start) start_db && start_django ;;
    db) start_db ;;
    stop) stop_all ;;
    status) print_status ;;
    logs) tail -n 100 -f "$DJANGO_LOG_FILE" ;;
    psql) podman exec -it "$DB_CONTAINER_NAME" psql -U localtraffic -d localtraffic ;;
    *) print_usage; exit 1 ;;
esac
