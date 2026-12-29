.PHONY: lint test eval up destroy

lint:
	@echo "lint: placeholder - implemented in a later milestone"

test:
	@echo "test: placeholder - implemented in a later milestone"

eval:
	@echo "eval: placeholder - implemented in a later milestone"

up:
	terraform -chdir=infra apply

destroy:
	terraform -chdir=infra destroy
