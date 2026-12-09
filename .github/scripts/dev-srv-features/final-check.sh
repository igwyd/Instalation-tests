#!/bin/bash
# Final check of dev-SRV-features: DS EE in Docker behind HTTPS + feature checks.
# Fails the job when healthcheck / version / services / TLS / any feature check failed.
# DS log errors are only shown (❌ in the table and on the dashboard), as in every workflow.
# Env: EXPECTED_VERSION, HEALTHCHECK_EE, VERSION_EE_OK, VERSION_EE_ACTUAL, SERVICES_EE_OK, TLS_OK, TLS_TEXT,
#      SW_REG_OK, SW_STATIC_OK, SW_DOCS_OK, SW_FIFO_OK, SW_REOPEN_OK, SW_OK, SW_SUMMARY, DS_LOG_ERRORS_EE
FAILED=0
ROWS=()

row() {  # row <name> <ok:true|false> <detail> [info-only]
  local icon label
  if [ "$2" = "true" ]; then icon="✅"; label="OK"; else icon="❌"; label="FAILED"; [ -z "$4" ] && FAILED=1; fi
  ROWS+=("$1|$icon $label|$3")
}

row "Healthcheck"            "$([ "${HEALTHCHECK_EE}" = "true" ] && echo true || echo false)" "${HEALTHCHECK_EE:-not set}"
row "Version"                "${VERSION_EE_OK:-false}"  "exp: ${EXPECTED_VERSION}, act: ${VERSION_EE_ACTUAL:-not set}"
row "DS services"            "${SERVICES_EE_OK:-false}" "supervisorctl defaults"
row "TLS certificate"        "${TLS_OK:-false}"         "${TLS_TEXT:-not checked}"
row "SW: registered"         "${SW_REG_OK:-false}"      "document_editor_service_worker.js activated"
row "SW: static cached"      "${SW_STATIC_OK:-false}"   "web-apps, sdkjs, fonts, plugins, dictionaries; reopen without network"
row "SW: documents full"     "${SW_DOCS_OK:-false}"     "every file of docx/xlsx/pptx/pdf-form/pdf/vsdx cached"
row "SW: last 3, FIFO"       "${SW_FIFO_OK:-false}"     "4th document evicts the 1st"
row "SW: reopen"             "${SW_REOPEN_OK:-false}"   "cached - no network, evicted - downloaded again"
DS="${DS_LOG_ERRORS_EE:-0}"
row "DS log errors"          "$([ "$DS" -eq 0 ] && echo true || echo false)" "${DS} errors" info-only

{
  echo "## Final Check — dev SRV features"
  echo ""
  echo "**Expected version:** \`${EXPECTED_VERSION}\`"
  echo ""
  echo "| Check | Result | Detail |"
  echo "|-------|--------|--------|"
  for r in "${ROWS[@]}"; do IFS='|' read -r a b c <<< "$r"; echo "| $a | $b | $c |"; done
  echo ""
  [ -n "${SW_SUMMARY:-}" ] && echo "Service Worker: ${SW_SUMMARY}" && echo ""
  if [ "$FAILED" -eq 1 ]; then echo "> ❌ **Final check FAILED**"; else echo "> ✅ **All checks passed**"; fi
} >> "${GITHUB_STEP_SUMMARY:-/dev/null}"

SEP="+----------------------+-----------+------------------------------------------------------------------+"
echo "$SEP"
printf "| %-20s | %-9s | %-64s |\n" "Check" "Result" "Detail"
echo "$SEP"
for r in "${ROWS[@]}"; do
  IFS='|' read -r a b c <<< "$r"
  printf "| %-20s | %-9s | %-64s |\n" "$a" "${b#* }" "${c:0:64}"
done
echo "$SEP"

if [ "$FAILED" -eq 1 ]; then
  echo "FINAL_CONCLUSION=failure" >> "${GITHUB_ENV:-/dev/null}"
  echo "::error::Final check FAILED"
  exit 1
fi
echo "FINAL_CONCLUSION=success" >> "${GITHUB_ENV:-/dev/null}"
