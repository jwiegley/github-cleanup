.PHONY: help install test coverage lint clean run-dry-run

help:
	@echo "Available commands:"
	@echo "  make install     - Install dependencies"
	@echo "  make test        - Run test suite"
	@echo "  make coverage    - Run tests with coverage report"
	@echo "  make lint        - Run linting checks"
	@echo "  make clean       - Remove generated files"
	@echo "  make run-dry-run - Run a dry-run example (requires env vars)"

install:
	pip install -r requirements.txt

test:
	pytest test_github_cleanup.py -v

coverage:
	pytest test_github_cleanup.py -v --cov=github_cleanup --cov-report=html --cov-report=term
	@echo "Coverage report generated in htmlcov/index.html"

lint:
	@echo "Running flake8..."
	-flake8 github_cleanup.py --max-line-length=100
	@echo "Running mypy..."
	-mypy github_cleanup.py --ignore-missing-imports
	@echo "Running pylint..."
	-pylint github_cleanup.py --max-line-length=100 --disable=C0103,R0913,R0914,R0912

clean:
	rm -rf __pycache__
	rm -rf .pytest_cache
	rm -rf htmlcov
	rm -rf .coverage
	rm -rf *.egg-info
	rm -rf dist build
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete

run-dry-run:
	@if [ -z "$(ORG)" ]; then \
		echo "Error: ORG environment variable not set"; \
		echo "Usage: make run-dry-run ORG=myorg ALLOWED_FILE=allowed_users.txt"; \
		exit 1; \
	fi
	@if [ -z "$(ALLOWED_FILE)" ]; then \
		echo "Error: ALLOWED_FILE environment variable not set"; \
		echo "Usage: make run-dry-run ORG=myorg ALLOWED_FILE=allowed_users.txt"; \
		exit 1; \
	fi
	python github_cleanup.py --org $(ORG) --allowed-file $(ALLOWED_FILE) --verbose
