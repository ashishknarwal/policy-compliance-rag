# AGENTS.md - Project 1: Enterprise Policy & SOP Compliance Assistant


## Core Rules
1. Always propose a brief plan and list the exact files you will create or modify BEFORE editing code.
2. Never hardcode API keys, connection strings, or secrets. Use environment variables locally and Azure Managed Identity / Key Vault in the cloud.
3. Keep changes small and scoped strictly to the current milestone. Do not add unrequested UI polish or auth layers.
4. All Python code must use type hints, Pydantic v2 for data validation, and `asyncio` where I/O-bound.
5. After code changes, always provide the exact verification commands (`ruff check`, `pytest`, `terraform validate`) to run.


## Stack Conventions
- Python 3.11+ managed with `uv`
- Backend: FastAPI + Pydantic v2
- IaC: Terraform (Azure `azurerm` provider)
- Testing: `pytest` (unit tests must mock LLM calls; evals run separately)

