#!/usr/bin/env bash
set -euo pipefail
PDF_URL="${PDF_URL:-https://files.openpowerfoundation.org/s/XXmXr7pARZcLJ2n/download/PowerISA_public.v3.1c.pdf}"
WORKDIR="${1:-/tmp/power-rag-openpower}"
mkdir -p "$WORKDIR"
PDF="$WORKDIR/PowerISA_public.v3.1c.pdf"
if [ ! -s "$PDF" ]; then
  curl -L --fail "$PDF_URL" -o "$PDF"
fi
python -m power_rag.cli "$PDF" "What are prefixed instructions in Power ISA?" --top-k 3 --no-images
