.PHONY: all build test lint format typing check clean docs-build docs-deploy

all: build

build:
	uv sync --reinstall-package pest-speedups

test:
	uv run pytest

lint:
	uv run ruff check .

format:
	uv run ruff format .

typing:
	uv run mypy

check: lint test typing

clean:
	rm -rf .pytest_cache .ruff_cache .venv

docs-build:
	uv run sphinx-build -d .doctrees -b html docs site --fail-on-warning

docs-deploy: docs-build
	uv run ghp-import --push --force site
