#!/usr/bin/env bash
# Vulnerability scan of a DS image with AWS ECR (Inspector enhanced scanning, scan on push).
# Pulls IMAGE for PLATFORM, pushes it to ECR as <REGISTRY>/<ECR_REPO>:<TAG>, waits for the scan, reads the findings
# and ALWAYS deletes its own tag (and the local images) at the end. Info-only: the scan result never decides the job.
#
# Env (required): IMAGE (e.g. onlyoffice/4testing-documentserver-ee:10.0.5.48), TAG (e.g. ee-10.0.5.48-x64),
#                 REGISTRY (AWS account id, e.g. the AWS_ECR_REGISTRY variable, or the full <account>.dkr.ecr.<region>.amazonaws.com),
#                 PLATFORM (linux/amd64 | linux/arm64)
# Env (optional): ECR_REPO (documentserver), AWS_REGION (us-east-1), SCAN_TIMEOUT (900 s), SUFFIX (name suffix of the
#                 result variables, e.g. EE -> ECR_EE_*), OUT_FILE (findings JSON is copied there), OUT_LIST (the findings
#                 as a tab-separated list, most severe first, is copied there)
# Result (GITHUB_ENV, if set): ECR_<SUFFIX>_STATUS (ok|failed), ECR_<SUFFIX>_CRITICAL/HIGH/MEDIUM/LOW/OTHER,
#                 ECR_<SUFFIX>_TEXT (one line: "C:0 H:0 M:2 L:1"); a table goes to GITHUB_STEP_SUMMARY
# Exit code: 0 - scan finished and was read; 1 - push/scan/read failed (the cleanup still runs)
set -u

: "${IMAGE:?IMAGE is required}" "${TAG:?TAG is required}" "${REGISTRY:?REGISTRY is required}" "${PLATFORM:?PLATFORM is required}"
ECR_REPO="${ECR_REPO:-documentserver}"
REGION="${AWS_REGION:-us-east-1}"
SCAN_TIMEOUT="${SCAN_TIMEOUT:-900}"
SUFFIX="${SUFFIX:-EE}"
case "$REGISTRY" in *.*) ;; *) REGISTRY="$REGISTRY.dkr.ecr.$REGION.amazonaws.com" ;; esac
REF="$REGISTRY/$ECR_REPO:$TAG"
TMP="$(mktemp -d)"

set_env() { [ -n "${GITHUB_ENV:-}" ] && echo "$1=$2" >> "$GITHUB_ENV"; return 0; }
fail() {
  echo "::warning::ECR scan $TAG: $1"
  set_env "ECR_${SUFFIX}_STATUS" failed
  set_env "ECR_${SUFFIX}_TEXT" "$1"
  [ -n "${GITHUB_STEP_SUMMARY:-}" ] && echo "ECR scan **$TAG**: ❌ $1" >> "$GITHUB_STEP_SUMMARY"
  exit 1
}

cleanup() {
  # only our own tag: the repository may be used by a parallel run (other architecture) or by hand
  echo "-------------cleanup-------------"
  aws ecr batch-delete-image --region "$REGION" --repository-name "$ECR_REPO" --image-ids "imageTag=$TAG" \
    --query 'failures' --output text 2>&1 | sed 's/^/ecr delete: /'
  # the source image is removed only on a CI runner (frees the disk); on a PC it may be needed for other things
  docker rmi "$REF" > /dev/null 2>&1 || true
  [ -n "${GITHUB_ACTIONS:-}" ] && { docker rmi "$IMAGE" > /dev/null 2>&1 || true; }
  rm -rf "$TMP"
}
trap cleanup EXIT

echo "-------------login, pull, push $REF ($PLATFORM)-------------"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "$REGISTRY" > /dev/null \
  || fail "docker login to ECR failed"
docker pull --platform "$PLATFORM" "$IMAGE" > /dev/null || fail "docker pull $IMAGE ($PLATFORM) failed"
docker tag "$IMAGE" "$REF" || fail "docker tag failed"
docker push "$REF" > "$TMP/push.log" 2>&1 || { tail -5 "$TMP/push.log"; fail "docker push to ECR failed"; }
tail -2 "$TMP/push.log"

echo "-------------wait for the scan (up to $SCAN_TIMEOUT s)-------------"
read_findings() {
  aws ecr describe-image-scan-findings --region "$REGION" --repository-name "$ECR_REPO" \
    --image-id "imageTag=$TAG" --output json > "$TMP/findings.json" 2> "$TMP/findings.err"
}
START=$(date +%s)
STATUS=""
while :; do
  if read_findings; then
    STATUS=$(jq -r '.imageScanStatus.status' "$TMP/findings.json")
  else
    # ScanNotFoundException right after the push = the scan has not started yet
    STATUS=$(grep -q ScanNotFoundException "$TMP/findings.err" && echo NOT_STARTED || echo "ERROR: $(head -c 200 "$TMP/findings.err")")
  fi
  echo "[$(( $(date +%s) - START )) s] scan: $STATUS"
  case "$STATUS" in
    COMPLETE) break ;;
    PENDING | IN_PROGRESS | NOT_STARTED) ;;
    *) fail "scan status $STATUS" ;;
  esac
  [ $(( $(date +%s) - START )) -ge "$SCAN_TIMEOUT" ] && fail "scan did not finish in $SCAN_TIMEOUT s (last status: $STATUS)"
  sleep 15
done

# after COMPLETE the findings can still arrive with a delay (Inspector): read until two reads in a row give the same counts
counts() { jq -c '.imageScanFindings.findingSeverityCounts // {}' "$TMP/findings.json"; }
PREV=$(counts)
for _ in 1 2 3 4 5 6; do
  sleep 20
  read_findings || fail "cannot read findings: $(head -c 200 "$TMP/findings.err")"
  CUR=$(counts)
  echo "findings: $CUR"
  [ "$CUR" = "$PREV" ] && break
  PREV="$CUR"
done

n() { jq -r --arg s "$1" '.imageScanFindings.findingSeverityCounts[$s] // 0' "$TMP/findings.json"; }
C=$(n CRITICAL); H=$(n HIGH); M=$(n MEDIUM); L=$(n LOW)
TOTAL=$(jq -r '[.imageScanFindings.findingSeverityCounts // {} | to_entries[].value] | add // 0' "$TMP/findings.json")
OTHER=$(( TOTAL - C - H - M - L ))
TEXT="C:$C H:$H M:$M L:$L"
[ "$OTHER" -gt 0 ] && TEXT="$TEXT other:$OTHER"
echo "-------------result $TAG: $TEXT-------------"

# the findings: most severe first (enhanced findings; the basic scan format is not used by this registry)
jq -r '
  def rank: {"CRITICAL":0,"HIGH":1,"MEDIUM":2,"LOW":3}[.] // 4;
  .imageScanFindings.enhancedFindings // [] | sort_by(.severity | rank)
  | .[] | [.severity, (.title // "-"), (.fixAvailable // "-"), ((.packageVulnerabilityDetails.vulnerablePackages // []) | map(.name + " " + .version) | join(", "))]
  | @tsv' "$TMP/findings.json" > "$TMP/list.tsv"
column -t -s "$(printf '\t')" "$TMP/list.tsv" 2>/dev/null | head -40 || head -40 "$TMP/list.tsv"

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### ECR scan $TAG: $TEXT"
    if [ -s "$TMP/list.tsv" ]; then
      echo "| Severity | Finding | Fix | Package |"
      echo "|---|---|---|---|"
      head -40 "$TMP/list.tsv" | awk -F'\t' '{printf "| %s | %s | %s | %s |\n", $1, $2, $3, $4}'
    else
      echo "No vulnerabilities found"
    fi
  } >> "$GITHUB_STEP_SUMMARY"
fi

[ -n "${OUT_FILE:-}" ] && cp "$TMP/findings.json" "$OUT_FILE"
[ -n "${OUT_LIST:-}" ] && cp "$TMP/list.tsv" "$OUT_LIST"
set_env "ECR_${SUFFIX}_STATUS" ok
set_env "ECR_${SUFFIX}_CRITICAL" "$C"
set_env "ECR_${SUFFIX}_HIGH" "$H"
set_env "ECR_${SUFFIX}_MEDIUM" "$M"
set_env "ECR_${SUFFIX}_LOW" "$L"
set_env "ECR_${SUFFIX}_OTHER" "$OTHER"
set_env "ECR_${SUFFIX}_TEXT" "$TEXT"
exit 0
