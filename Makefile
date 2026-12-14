PY ?= python3

.DEFAULT_GOAL := help

help:  ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

install:  ## Install the package
	$(PY) -m pip install -e .

dev:  ## Install editable with dev/test dependencies
	$(PY) -m pip install -e ".[dev]"

test:  ## Run the offline test suite
	$(PY) -m pytest -q

demo:  ## Run the six-domain demo (offline)
	$(PY) -m commander demo --scenario all --no-push

tick:  ## Ask one question: make tick PROFILE=market QUESTION="..."
	$(PY) -m commander tick --profile $(or $(PROFILE),market) \
		--question "$(or $(QUESTION),本季度该不该追加投放？)" --no-push

brief:  ## Print the daily/weekly brief: make brief PROFILE=market
	$(PY) -m commander brief --profile $(or $(PROFILE),market)

push:  ## Deliver due pushes (for cron)
	$(PY) -m commander push --profile $(or $(PROFILE),market)

mcp:  ## Start the MCP stdio server
	$(PY) -m commander mcp

graph:  ## Print the cognitive-loop Mermaid diagram
	$(PY) -m commander graph

build:  ## Build sdist and wheel
	$(PY) -m build

clean:  ## Remove caches and local build artifacts (not state/)
	rm -rf .pytest_cache __pycache__ */__pycache__ */*/__pycache__
	rm -rf build dist *.egg-info
	find . -name '*.pyc' -delete 2>/dev/null || true

.PHONY: help install dev test demo tick brief push mcp graph build clean
