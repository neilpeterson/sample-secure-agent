# Every command for this project. Run "make" to see the list.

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
.PHONY: help settings check deploy chat play-engineer play-security approve made-up-approval test evaluate score review reset destroy

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "  make %-17s %s\n", $$1, $$2 }' Makefile

settings: ## Create your settings file, .env, if you don't have one
	@if [ -f $(ENV_FILE) ]; then echo "You already have a $(ENV_FILE) file."; \
	else cp .env.example $(ENV_FILE) && echo "Created $(ENV_FILE). Open it to change a setting, such as the region."; fi

check: ## Install the Python packages, and check that Azure will accept the deployment
	@pwsh -NoProfile -File scripts/deploy.ps1 -CheckOnly

deploy: ## Create or update everything in Azure
	@pwsh -NoProfile -File scripts/deploy.ps1

chat: ## Chat with the agent
	@$(PYTHON) src/client/chat.py

play-engineer: ## Play an engineer: take away your access to the restricted guides
	@$(PYTHON) src/client/switch.py engineer

play-security: ## Play the security team: give yourself that access back
	@$(PYTHON) src/client/switch.py security

test: ## Prove the security rules: access, approvals, and no tokens in traces
	@$(PYTHON) -m pytest tests

evaluate: ## Score the agent, and compare it with the version before
	@$(PYTHON) evals/run.py --times $(TIMES)

score: ## Score the latest answers again, without asking the agent
	@$(PYTHON) evals/run.py --score-only

review: ## Mark a sample of answers yourself, to check the judge
	@$(PYTHON) evals/review.py

approve: ## Decide on other people's requests, as an approver
	@$(PYTHON) src/client/approve.py

made-up-approval: ## Have a made-up approver approve your own requests
	@$(PYTHON) scripts/made_up_approver.py

reset: ## Load the original documents, findings and logs again, and clear all requests
	@pwsh -NoProfile -File scripts/reset.ps1

destroy: ## Delete everything in Azure, after asking you
	@pwsh -NoProfile -File scripts/destroy.ps1
