#!/usr/bin/env bash
# Rebuilds the dev-SRV-features test files (../sample.docx, sample.xlsx, sample.pptx, form.pdf, sample.pdf, sample.vsdx):
# make.js writes pictures, DS docbuilder scripts and sample.vsdx into a work dir; docbuilder and x2t from the DS image
# (a throwaway container, no services started) build the office files; x2t turns form.docxf into a PDF form.
# Usage: bash make.sh [image]   (default onlyoffice/documentserver-ee:latest; needs docker and node)
set -euo pipefail
IMAGE=${1:-onlyoffice/documentserver-ee:latest}
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$(dirname "$HERE")
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

node "$HERE/make.js" "$WORK"
# Git Bash on Windows: docker needs a Windows path for the bind mount and no MSYS path conversion
MOUNT=$WORK; command -v cygpath >/dev/null && MOUNT=$(cygpath -w "$WORK")
MSYS_NO_PATHCONV=1 docker run --rm -v "$MOUNT:/work" --entrypoint bash "$IMAGE" -c '
  set -e
  cd /var/www/onlyoffice/documentserver/server/FileConverter/bin
  for s in docx xlsx pptx pdf form; do ./docbuilder /work/$s.js; done
  ./x2t /work/form.docxf /work/form.pdf
  grep -aq ONLYOFFICEFORM /work/form.pdf || { echo "form.pdf is not a PDF form (no ONLYOFFICEFORM)"; exit 1; }
'
for f in sample.docx sample.xlsx sample.pptx sample.pdf form.pdf sample.vsdx; do
  [ -s "$WORK/$f" ] || { echo "$f was not built"; exit 1; }
  cp "$WORK/$f" "$OUT/$f"
done
ls -la "$OUT"
