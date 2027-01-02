.PHONY: lint test eval up destroy

lint:
	uv run ruff check .

test:
	uv run pytest

eval:
	@echo "eval: placeholder - implemented in a later milestone"

up:
	terraform -chdir=infra apply

destroy:
	terraform -chdir=infra destroy
