# terralens — alvos locais do núcleo carcore
# No Windows sem GNU make: use `bash scripts/make.sh <alvo>` (Git Bash).

SHELL := /bin/bash
ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
SNAP_ID ?= 2026-11-18
SNAP := $(ROOT)/data/snapshots/$(SNAP_ID)
# Opcional: CAMPO_ID=2026-11-23 make ingest
CAMPO_ID ?=
# Opcional: MAPBIOMAS_ID=2026-12-02 make ingest
MAPBIOMAS_ID ?=
PY ?= python3
BASH ?= bash

.PHONY: test lint snapshot-verificar ingest textos

snapshot-verificar:
	$(BASH) $(ROOT)/scripts/verificar_snapshot.sh $(SNAP_ID)

ingest:
	cd $(ROOT)/packages/carcore && $(PY) -m carcore.cli ingest $(SNAP) --saida $(ROOT)/data/duckdb $(if $(CAMPO_ID),--campo $(ROOT)/data/snapshots/$(CAMPO_ID),) $(if $(MAPBIOMAS_ID),--mapbiomas $(ROOT)/data/snapshots/$(MAPBIOMAS_ID),)

textos:
	cd $(ROOT) && $(PY) -m carcore.cli textos build

test:
	cd $(ROOT)/packages/carcore && $(PY) -m pytest -q

lint:
	cd $(ROOT)/packages/carcore && $(PY) -m ruff check carcore tests
