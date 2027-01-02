.PHONY: lint test api ui eval eval-retrieval up destroy

lint:
	uv run ruff check .

test:
	uv run pytest

api:
	uv run uvicorn src.api.app:app --reload --port 8000

ui:
	uv run streamlit run src/ui/app.py

eval-retrieval:
	uv run python -m evals.runner --mode retrieval

eval:
	uv run python -m evals.runner --mode e2e

up:
	terraform -chdir=infra apply

destroy:
	terraform -chdir=infra destroy
