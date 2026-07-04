# Temporal x Google ADK durable-agent demos.

UV ?= uv

.PHONY: install server worker run approve crash-demo test lint fmt clean

install:
	$(UV) sync

server:
	temporal server start-dev

worker:
	$(UV) run python -m src.worker.run

# make run DEMO=weather PROMPT="weather in Glasgow"
run:
	$(UV) run python -m src.cli run $(DEMO) "$(PROMPT)"

# make approve ID=approval-xxxxxxxx
approve:
	$(UV) run python -m src.cli approve $(ID)

crash-demo:
	$(UV) run python scripts/crash_and_resume.py

test:
	$(UV) run pytest --no-header -q

lint:
	$(UV) run ruff check src tests scripts
	$(UV) run ruff format --check src tests scripts
	$(UV) run mypy

fmt:
	$(UV) run ruff check --fix src tests scripts
	$(UV) run ruff format src tests scripts

clean:
	rm -rf .venv .pytest_cache .mypy_cache .ruff_cache dist build
	find . -type d -name __pycache__ -exec rm -rf {} +
