# Every command for this project. Run "make" to see the list.

PYTHON := .venv/bin/python
ENGINEER_FOLDER := $(HOME)/.azure-larkfield-engineer
# How often "make evaluate" asks each question.
TIMES := 3

.DEFAULT_GOAL := help
.PHONY: help settings check deploy login-engineer chat chat-engineer test evaluate score review reset destroy

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "  make %-16s %s\n", $$1, $$2 }' Makefile

settings: ## Create your .env file, if you don't have one
	@if [ -f .env ]; then echo "You already have a .env file."; \
	else cp .env.example .env && echo "Created .env. Open it and set ENGINEER_UPN."; fi

check: ## Check that Azure will accept the deployment
	@pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly

deploy: ## Create or update everything in Azure
	@pwsh -NoProfile -File scripts/deploy.ps1

login-engineer: ## Sign in as the test user, next to your own sign-in
	@tenant=$$(az account show --query tenantId --output tsv) && \
	AZURE_CONFIG_DIR="$(ENGINEER_FOLDER)" az login --tenant "$$tenant" --allow-no-subscriptions --output none

chat: ## Chat with the agent as yourself
	@$(PYTHON) src/client/chat.py

chat-engineer: ## Chat with the agent as the test user
	@$(PYTHON) src/client/chat.py --as engineer

test: ## Prove that the restricted guides stay hidden, and tokens stay out of traces
	@$(PYTHON) -m pytest tests

evaluate: ## Score the agent, and compare it with the version before
	@$(PYTHON) evals/run.py --times $(TIMES)

score: ## Score the latest answers again, without asking the agent
	@$(PYTHON) evals/run.py --score-only

review: ## Mark a sample of answers yourself, to check the judge
	@$(PYTHON) evals/review.py

reset: ## Load the original documents again
	@pwsh -NoProfile -File scripts/reset.ps1

destroy: ## Delete everything in Azure, after asking you
	@pwsh -NoProfile -File scripts/destroy.ps1
