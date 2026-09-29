#!/bin/bash
set -euo pipefail

usage() {
    cat <<EOF
Usage: $(basename "$0") [--no-upload] [--no-email] OUTPUT_DIR CONFIG PEM_FILE DATABASE NAME

Update, phamerate, and export DATABASE, then upload the exports.

Options (must come before the positional arguments):
  --no-upload  skip uploading; PEM_FILE is not read, so pass - for it
  --no-email   skip emailing genome submitters

Environment:
  CPUS         CPUs for the update and phamerate steps (default: 8)
  RUN_MACHINE  where DeepTMHMM runs, local or remote (default: local)
  CDD_DIR      NCBI Cdd directory for find_domains (default: the
               find_domains default)
EOF
}

UPLOAD=true
EMAIL=true
while [[ $# -gt 0 ]]; do
    case "$1" in
        --no-upload) UPLOAD=false; shift ;;
        --no-email) EMAIL=false; shift ;;
        -h|--help) usage; exit 0 ;;
        --*) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
        *) break ;;
    esac
done

if [[ $# -ne 5 ]]; then
    usage >&2
    exit 2
fi

DATE=$(date +%Y%m%d)
OUTPUT_FOLDER="${DATE}_phamerate"

CPUS="${CPUS:-8}"
RUN_MACHINE="${RUN_MACHINE:-local}" # local or remote
OUTPUT_DIR=$1
CONFIG=$2
PEM_FILE=$3
DATABASE=$4
NAME=$5

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
WORK_DIR="${OUTPUT_DIR}/${OUTPUT_FOLDER}"

echo "database: $DATABASE"
echo "name: $NAME"
echo "upload: $UPLOAD"
echo "email: $EMAIL"

echo "==========================================================="
echo "Updating database"
echo "==========================================================="

UPDATE_ARGS=(-d "$DATABASE" -o "$OUTPUT_DIR" -c "$CONFIG" -m "$OUTPUT_FOLDER"
             --cpus "$CPUS")
if $EMAIL; then
    UPDATE_ARGS+=(-e)
fi
python3 "$SCRIPT_DIR/update.py" "${UPDATE_ARGS[@]}"

echo "==========================================================="
echo "Phamerating database"
echo "==========================================================="

PHAMERATE_ARGS=(-d "$DATABASE" -n "$NAME" -c "$CONFIG" -o "$WORK_DIR"
                --cpus "$CPUS" --run_machine "$RUN_MACHINE")
if [[ -n "${CDD_DIR:-}" ]]; then
    PHAMERATE_ARGS+=(--cdd_dir "$CDD_DIR")
fi
python3 "$SCRIPT_DIR/phamerate.py" "${PHAMERATE_ARGS[@]}"

if ! $UPLOAD; then
    echo "Skipping upload; exports are in ${WORK_DIR}"
    exit 0
fi

echo "==========================================================="
echo "Uploading databases"
echo "==========================================================="

python3 "$SCRIPT_DIR/upload.py" -i "${WORK_DIR}/${DATABASE}" -n "$NAME" \
     -c "$CONFIG" -k "$PEM_FILE"

python3 "$SCRIPT_DIR/upload.py" -i "${WORK_DIR}/${DATABASE}_v6" -n "$DATABASE" \
     -c "$CONFIG" -k "$PEM_FILE"
