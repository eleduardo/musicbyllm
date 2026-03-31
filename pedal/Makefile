.PHONY: install install-dev lint format typecheck test test-cov clean help

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install package
	$(PIP) install .

install-dev: ## Install package with dev dependencies
	$(PIP) install -e ".[dev]"
	$(PIP) install ruff mypy

lint: ## Run ruff linter
	$(VENV)/bin/ruff check src/ tests/

format: ## Auto-format code with ruff
	$(VENV)/bin/ruff format src/ tests/
	$(VENV)/bin/ruff check --fix src/ tests/

typecheck: ## Run mypy type checking
	$(VENV)/bin/mypy src/

test: ## Run unit tests
	$(VENV)/bin/pytest tests/

test-cov: ## Run tests with coverage
	$(PIP) install pytest-cov
	$(VENV)/bin/pytest tests/ --cov=katana_bass --cov-report=term-missing

check: lint typecheck test ## Run lint, typecheck, and tests

clean: ## Remove build artifacts
	rm -rf build/ dist/ *.egg-info src/*.egg-info
	find . -maxdepth 4 -type d -name __pycache__ -exec rm -rf {} +
	find . -maxdepth 4 -type f -name '*.pyc' -delete
