.PHONY: help install test test-parallel lint format typecheck check check-fast check-config check-regresion clean

PYTEST_ARGS ?= -q
TESTS ?= tests/test_check_linea_base.py

help:
	@echo "Targets: install | test | test-parallel | lint | format | typecheck | check | check-fast | check-config | check-regresion | clean"

install:
	@echo "Recuerda: conda activate rpg"
	pip install -e ".[dev]"

test:
	pytest $(PYTEST_ARGS)

test-parallel:
	pytest -n auto -q

lint:
	ruff check .

format:
	ruff format src tests scripts

typecheck:
	mypy src/dm_agent

check-fast:
	ruff check src tests scripts
	mypy src/dm_agent
	pytest $(TESTS) -q --tb=short

check-config:
	python scripts/check_perfil.py

check-regresion:
	python scripts/check_linea_base.py

check: lint test check-config check-regresion

clean:
	rm -rf build dist *.egg-info .pytest_cache .ruff_cache .mypy_cache
	find . -type d -name __pycache__ -exec rm -rf {} +
