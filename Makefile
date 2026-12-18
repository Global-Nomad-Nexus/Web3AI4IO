PYTHON ?= $(firstword $(wildcard .venv/bin/python) python3)
REPO := $(abspath .)
PAPER ?= $(if $(WEB3AI4IO_PAPER_DIR),$(WEB3AI4IO_PAPER_DIR),$(if $(wildcard paper/neurips_2026.tex),paper,../paper))
export PYTHONPATH := $(REPO)/reproduction:$(PYTHONPATH)
export MPLCONFIGDIR := $(REPO)/reproduction/.mplconfig
.DEFAULT_GOAL := reproduce
export SOURCE_DATE_EPOCH ?= 0

.PHONY: verify-paper teaser archive tables figures manifest verify check-release identity tests reproduce paper all \
	agentic-v2-dry-run agentic-v2-smoke agentic-v2-run agentic-v2-score agentic-v2-verify \
	agentic-v2-all agentic-v2-configure agentic-v2-clear-credentials \
	telegram-audit-dry-run telegram-audit-run telegram-audit-score telegram-audit-verify \
	agentic-v2-matched

verify: identity tests check-release

check-release:
	$(PYTHON) reproduction/verify.py
ifeq ($(wildcard PACKAGE_MANIFEST.sha256),)
	$(PYTHON) -m unittest discover -s dataset/tests -p 'test_sync_huggingface.py'
endif

tests:
	$(PYTHON) -m pytest -q reproduction/tests

identity:
	$(PYTHON) reproduction/identity_audit.py

tables:
	$(PYTHON) reproduction/generate_tables.py

figures:
	$(PYTHON) reproduction/generate_figures.py

reproduce: verify
	$(MAKE) tables figures
	$(PYTHON) reproduction/verify.py --built

teaser:
	$(PYTHON) reproduction/build_teaser.py

verify-paper:
	WEB3AI4IO_PAPER_DIR="$(PAPER)" $(PYTHON) reproduction/verify.py --paper

paper:
	cd "$(PAPER)" && latexmk -pdf -interaction=nonstopmode neurips_2026.tex

all:
	@test -f "$(PAPER)/neurips_2026.tex" || { echo 'Set PAPER to the manuscript folder.'; exit 1; }
	WEB3AI4IO_PAPER_DIR="$(PAPER)" $(MAKE) reproduce
	WEB3AI4IO_PAPER_DIR="$(PAPER)" $(MAKE) teaser
	$(MAKE) verify-paper
	$(MAKE) paper

# Maintainer targets update the reference files.
archive:
	$(PYTHON) reproduction/archive_summaries.py

manifest:
	$(PYTHON) reproduction/generate_tables.py --refresh-reference
	$(PYTHON) reproduction/generate_manifest.py

agentic-v2-dry-run:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/run_agentic_v2.py \
		--dry-run --conditions all --output-dir application/artifacts/agentic_v2/dry_run

agentic-v2-smoke:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/run_agentic_v2.py \
		--model-panel qwen3_14b --conditions canonical --runs-per-cell 1 \
		--max-cells 1 --timeout 900 --output-dir application/artifacts/agentic_v2/smoke

agentic-v2-run:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/run_agentic_v2.py \
		--conditions all --resume

agentic-v2-score:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/score_agentic_v2.py

agentic-v2-verify:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/verify_agentic_v2.py

agentic-v2-all:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/run_agentic_v2_all.py

agentic-v2-configure:
	$(PYTHON) application/scripts/configure_agentic_v2_keychain.py \
		--openai-base-url "$(OPENAI_BASE_URL)"

agentic-v2-clear-credentials:
	$(PYTHON) application/scripts/configure_agentic_v2_keychain.py --delete

agentic-v2-matched:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/reanalyze_agentic_v2_matched.py

telegram-audit-dry-run:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/run_telegram_replication.py \
		--dry-run --output-dir application/artifacts/telegram_replication/dry_run

telegram-audit-run:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/run_telegram_replication.py --resume

telegram-audit-score:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/score_telegram_replication.py

telegram-audit-verify:
	PYTHONPATH=$(REPO)/application/src $(PYTHON) application/scripts/verify_telegram_replication.py
