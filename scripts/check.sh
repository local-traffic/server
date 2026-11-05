#!/usr/bin/env bash
# Checks before every commit: lint, format, tests, spec coverage, website build. Exit 0 and CHECK PASSED = done.
# Tests that touch the database need Postgres: scripts/dev.sh db
#
# usage: scripts/check.sh          fast checks
#        scripts/check.sh --ui     + Playwright tests of the built website (CHROMIUM_EXECUTABLE=<path> to use a
#                                    system browser instead of Playwright's own)
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CHECK_LOG_DIR="$REPO_ROOT/test_results/check"
mkdir -p "$CHECK_LOG_DIR"
cd "$REPO_ROOT" || exit 1

failed_step_names=()

run_step() {
    local step_name="$1"; shift
    local step_log="$CHECK_LOG_DIR/$step_name.log"
    if "$@" >"$step_log" 2>&1; then
        echo "ok    $step_name"
    else
        echo "FAIL  $step_name ($step_log)"
        tail -n 20 "$step_log" | sed 's/^/      /'
        failed_step_names+=("$step_name")
    fi
}

run_step ruff-check uv run ruff check .
run_step ruff-format uv run ruff format --check .
run_step pytest uv run pytest
run_step spec-coverage uv run python scripts/spec_coverage.py
run_step website-lint npm --prefix frontend run lint
run_step website-build npm --prefix frontend run build
[[ "${1:-}" == "--ui" ]] && run_step website-ui uv run pytest tests/ui -m ui -p no:cacheprovider
head -n 1 "$CHECK_LOG_DIR/spec-coverage.log" | sed 's/^/      /'

if ((${#failed_step_names[@]})); then
    echo "CHECK FAILED: ${failed_step_names[*]}"
    exit 1
fi
echo "CHECK PASSED"
