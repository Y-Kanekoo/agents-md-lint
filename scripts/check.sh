#!/bin/sh
# 段階とコマンドは .local-ci.yml と docs/TESTING.md に合わせる。
set -eu
cd "$(dirname "$0")/.."
export UV_CACHE_DIR="$PWD/.cache/uv"
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy --strict src
uv run --locked python scripts/scan_secrets.py .
uv run --locked pytest --ignore=tests/api
uv run --locked pytest tests/api --no-cov
