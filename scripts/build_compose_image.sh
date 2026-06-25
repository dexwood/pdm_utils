#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $0 {regular|deeptmhmm|all} [docker compose build args...]"
}

if [[ $# -lt 1 ]]; then
    usage
    exit 2
fi

mode="$1"
shift

build_regular() {
    docker compose -f compose.yaml build "$@" pdm-utils
}

build_deeptmhmm() {
    docker compose -f compose.yaml -f compose.deeptmhmm.yaml build "$@" pdm-utils
}

case "$mode" in
    regular)
        build_regular "$@"
        ;;
    deeptmhmm)
        build_deeptmhmm "$@"
        ;;
    all)
        build_regular "$@"
        build_deeptmhmm "$@"
        ;;
    -h|--help)
        usage
        ;;
    *)
        usage
        exit 2
        ;;
esac
