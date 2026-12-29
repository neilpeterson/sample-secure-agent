# The everyday commands. Run "make" to see the list. The README lists the scripts you need less often.

PYTHON := .venv/bin/python
# How often "make evaluate" asks each question.
TIMES := 3

# Which settings file to use. "make deploy TENANT=lab" uses .env.lab instead of .env.
ifdef TENANT
ENV_FILE := .env.$(TENANT)
endif
ENV_FILE ?= .env
export ENV_FILE

.DEFAULT_GOAL := help
.PHONY: help deploy chat play approve test evaluate reset destroy

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "  make %-17s %s\n", $$1, $$2 }' Makefile

deploy: ## Create or update everything in Azure
	@pwsh -NoProfile -File scripts/deploy.ps1

chat: ## Chat with the agent
	@$(PYTHON) src/client/chat.py

play: ## Switch who you are: AS=engineer or AS=security
	@$(if $(filter engineer security,$(AS)),$(PYTHON) src/client/switch.py $(AS),echo "Say who to play: make play AS=engineer, or make play AS=security" >&2; exit 2)

test: ## Prove the security rules: access, approvals, and no tokens in traces
	@$(PYTHON) -m pytest tests

evaluate: ## Score the agent, and compare it with the version before
	@$(PYTHON) evals/run.py --times $(TIMES)

approve: ## Decide on other people's requests, as an approver
	@$(PYTHON) src/client/approve.py

reset: ## Load the original documents, findings and logs again, and clear all requests
	@pwsh -NoProfile -File scripts/reset.ps1

destroy: ## Delete everything in Azure, after asking you
	@pwsh -NoProfile -File scripts/destroy.ps1
