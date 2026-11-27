.PHONY: setup verify-data verify-observability verify-board inspect-run board lint test verify

setup:
	uv sync

verify-data:
	uv run python src/data/lint_data.py
	uv run pytest -q src/data/test_schema.py

verify-observability:
	uv run python src/observability/lint_observability.py
	uv run pytest -q src/observability/test_observability.py

inspect-run:
	uv run python src/observability/inspect_run.py $(RUN_ID)

verify-board:
	uv run python src/board/lint_board.py
	uv run pytest -q src/board/test_board.py

board:
	uv run python src/board/generate_board.py

lint:
	uv run python src/data/lint_data.py
	uv run python src/observability/lint_observability.py
	uv run python src/board/lint_board.py
	uv run python scripts/lint_no_pandas.py

test:
	uv run pytest -q

verify: lint test

