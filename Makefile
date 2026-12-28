# Every command for this project. Run "make" to see the list.

PYTHON := .venv/bin/python
# How often "make evaluate" asks each question.
TIMES := 3

.DEFAULT_GOAL := help
.PHONY: help settings check deploy chat play-engineer play-security test evaluate score review reset destroy

help: ## Show this list
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "  make %-16s %s\n", $$1, $$2 }' Makefile

settings: ## Create your .env file, if you don't have one
	@if [ -f .env ]; then echo "You already have a .env file."; \
	else cp .env.example .env && echo "Created .env. Open it to change a setting, such as the region."; fi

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
