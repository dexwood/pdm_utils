#!/bin/bash
set -euo pipefail

RUN_ID=$(date +%Y%m%d_%H%M%S)
OUTPUT_FOLDER="${OUTPUT_FOLDER:-${RUN_ID}_phamerate_test}"

RUN_MACHINE="${RUN_MACHINE:-local}" # local or remote
OUTPUT_DIR=$1
CONFIG=$2
DATABASE=$3
NAME=${4:-$DATABASE}
CPUS="${CPUS:-8}"
CDD_DIR="${CDD_DIR:-/opt/Cdd}"

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

WORK_DIR="${OUTPUT_DIR}/${OUTPUT_FOLDER}"

echo "database: $DATABASE"
echo "name: $NAME"
echo "run_machine: $RUN_MACHINE"
echo "cdd_dir: $CDD_DIR"
echo "output: $WORK_DIR"

echo "==========================================================="
echo "Updating database"
echo "==========================================================="

python3 "$SCRIPT_DIR/update.py" -d "$DATABASE" -o "$OUTPUT_DIR" -c "$CONFIG" \
    -m "$OUTPUT_FOLDER" --cpus "$CPUS"

mkdir -p "$WORK_DIR"

echo "==========================================================="
echo "Phamerating phage gene clusters"
echo "==========================================================="

pdm_utils phamerate "$DATABASE" -t "$CPUS" -c "$CONFIG"

echo "==========================================================="
echo "Searching for domains with rpsBLAST"
echo "==========================================================="

pdm_utils find_domains "$DATABASE" --cpus "$CPUS" -o "$WORK_DIR" -c "$CONFIG" \
    --cdd-dir "$CDD_DIR"

echo "==========================================================="
echo "Searching for transmembrane domains with Deep-TMHMM"
echo "==========================================================="

pdm_utils find_transmembrane "$DATABASE" -rm "$RUN_MACHINE" -b 500 -Mb 1000 \
    -v -c "$CONFIG" -o "$WORK_DIR"

echo "==========================================================="
echo "Exporting current schema database"
echo "==========================================================="

pdm_utils export "$DATABASE" sql -o "$WORK_DIR" -m "$DATABASE" -n "$NAME" \
    -pho -np "$CPUS" -c "$CONFIG"
