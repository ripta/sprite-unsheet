.PHONY: fmt lint test build

fmt:
	uv run ruff format .
	bin/rumdl fmt

lint:
	uv run ruff check .

test:
	uv run pytest

build:
	uv build
