#!/usr/bin/env bash
set -euo pipefail

docker compose -f compose.yaml -f compose.deeptmhmm.yaml run --rm \
	           -e RUN_MACHINE=local \
	           -e CPUS=8 \
	           --entrypoint bash \
           pdm-utils \
           /work/scripts/process_database_test.sh \
           /work/output \
           /work/docker/pdm_utils-compose.config \
           Actino_Draft \
           Actino_Draft
