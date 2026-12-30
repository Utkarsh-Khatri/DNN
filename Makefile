#################################################################################
# GLOBALS                                                                       #
#################################################################################

PROJECT_NAME = crashnews
PYTHON_VERSION = 3.12

#################################################################################
# COMMANDS                                                                      #
#################################################################################

## Install or update all dependencies into .venv
.PHONY: requirements
requirements:
	uv sync

## Delete all compiled Python files
.PHONY: clean
clean:
	find . -type f -name "*.py[co]" -delete
	find . -type d -name "__pycache__" -delete

## Check formatting and lint with ruff
.PHONY: lint
lint:
	uv run ruff format --check
	uv run ruff check

## Format source code with ruff
.PHONY: format
format:
	uv run ruff check --fix
	uv run ruff format

## Run the test suite
.PHONY: test
test:
	uv run pytest

## Collect, normalise and filter all articles from 2021 to 2026
.PHONY: data
data:
	uv run python -m crashnews.dataset collect --outlet all --start 2021-01 --end 2026-12
	uv run python -m crashnews.dataset normalise
	uv run python -m crashnews.dataset filter

#################################################################################
# Self Documenting Commands                                                     #
#################################################################################

.DEFAULT_GOAL := help

define PRINT_HELP_PYSCRIPT
import re, sys; \
lines = '\n'.join([line for line in sys.stdin]); \
matches = re.findall(r'\n## (.*)\n[\s\S]+?\n([a-zA-Z_-]+):', lines); \
print('Available rules:\n'); \
print('\n'.join(['{:25}{}'.format(*reversed(match)) for match in matches]))
endef
export PRINT_HELP_PYSCRIPT

help:
	@python -c "${PRINT_HELP_PYSCRIPT}" < $(MAKEFILE_LIST)
