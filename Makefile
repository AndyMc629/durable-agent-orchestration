# PhysicsX Agent Runtime — developer shortcuts
# No external services needed for `make test` or `make demo`
# Override Python: make install PYTHON_CMD=python3.11

PYTHON_CMD ?= python3.12
VENV        := .venv
PYTHON      := $(VENV)/bin/python
PIP         := $(VENV)/bin/pip

.PHONY: install test test-verbose demo lint lint-fix format clean

$(VENV)/bin/activate:
	$(PYTHON_CMD) -m venv $(VENV)
	$(PIP) install --upgrade pip

install: $(VENV)/bin/activate
	$(PIP) install -e ".[dev]"

run-temporal-local: install
	temporal server start-dev

run-worker:
	$(PYTHON) -m src.workers._run

run-workflow:
	$(PYTHON) -m src.workflows._run

test: install
	$(VENV)/bin/pytest tests/ --no-header -q

test-verbose: install
	$(VENV)/bin/pytest tests/ -v

lint: install
	$(VENV)/bin/ruff check src/ tests/

lint-fix: install
	$(VENV)/bin/ruff check --fix src/ tests/

format: install
	$(VENV)/bin/ruff format src/ tests/

# demo: install
# 	OTEL_SDK_DISABLED=true SECRETS_BACKEND=env $(PYTHON) examples/registry_demo.py

clean:
	rm -rf $(VENV)
	find . -type d -name __pycache__ | xargs rm -rf
	find . -type d -name "*.egg-info" | xargs rm -rf
	rm -rf .pytest_cache dist build