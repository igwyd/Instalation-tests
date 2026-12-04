#!/usr/bin/env bash
# Wait until DS stops writing its logs, before they are printed / checked for errors.
# Why: some errors come after the load ends - e.g. MSSQL deadlocks / sqlQuery errors are written by the converter
# while it assembles documents of closed sessions, 7-25 s after k6 finishes, and the logs are silent before that.
# So "quiet" is counted from the later of the last write and the start of this call: the first call always
# watches the logs for at least QUIET seconds. A check run right after k6 missed those errors.
#
# Runs where the logs are (host or container), as root, script on stdin:
#   ssh host "sudo bash -s -- 30 180" < wait-ds-logs-quiet.sh
#   docker exec -i <container> bash -s -- 30 180 < wait-ds-logs-quiet.sh
# Args: QUIET - seconds without any write to the log files (default 30); TIMEOUT - max wait (default 180).
# A confirmed quiet period is stamped in $STAMP: a call within STAMP_TTL seconds with no write since (check-ds-logs
# right after ds-logs) returns at once. Never fails (always exit 0).
QUIET="${1:-30}"
TIMEOUT="${2:-180}"
STAMP=/tmp/.ds-logs-quiet
STAMP_TTL=60
LOG_FILES=(
  /var/log/onlyoffice/documentserver/converter/out.log
  /var/log/onlyoffice/documentserver/converter/err.log
  /var/log/onlyoffice/documentserver/docservice/out.log
  /var/log/onlyoffice/documentserver/docservice/err.log
  /var/log/onlyoffice/documentserver/metrics/out.log
  /var/log/onlyoffice/documentserver/metrics/err.log
  /var/log/onlyoffice/documentserver/nginx.error.log
  /var/log/onlyoffice/documentserver-example/out.log
  /var/log/onlyoffice/documentserver/adminpanel/out.log
  /var/log/onlyoffice/documentserver/adminpanel/err.log
)
last_write() { stat -c %Y "${LOG_FILES[@]}" 2>/dev/null | sort -n | tail -n 1; }

start=$(date +%s)
last=$(last_write)
if [ -z "$last" ]; then
  echo "DS logs: no log files found, nothing to wait for"
  exit 0
fi
stamp=$(cat "$STAMP" 2>/dev/null)
if [ -n "$stamp" ] && [ $(( start - stamp )) -le "$STAMP_TTL" ] && [ "$last" -le "$stamp" ]; then
  echo "DS logs quiet: confirmed $(( start - stamp ))s ago, no writes since"
  exit 0
fi

while :; do
  now=$(date +%s)
  last=$(last_write)
  ref=$(( last > start ? last : start ))
  idle=$(( now - ref ))
  waited=$(( now - start ))
  if [ "$idle" -ge "$QUIET" ]; then
    echo "DS logs quiet: no writes for ${idle}s (waited ${waited}s, last write $(( now - last ))s ago)"
    echo "$now" > "$STAMP" 2>/dev/null
    exit 0
  fi
  if [ "$waited" -ge "$TIMEOUT" ]; then
    echo "DS logs still being written after ${TIMEOUT}s (last write $(( now - last ))s ago) - going on"
    exit 0
  fi
  sleep 5
done
