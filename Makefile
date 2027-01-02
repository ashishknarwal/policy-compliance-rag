.PHONY: lint test api ui eval up destroy

lint:
	uv run ruff check .

test:
	uv run pytest

api:
	uv run uvicorn src.api.app:app --reload --port 8000

ui:
	uv run streamlit run src/ui/app.py

eval:
	@echo "eval: placeholder - implemented in a later milestone"

up:
	terraform -chdir=infra apply

destroy:
	terraform -chdir=infra destroy
