#!/usr/bin/env bash
# Wait until DS stops writing its logs, before they are printed / checked for errors.
# Why: some errors come after the load ends - e.g. MSSQL deadlocks / sqlQuery errors are written by the converter
# while it assembles documents of closed sessions, 7-25 s after k6 finishes. A check run right after k6 missed them.
#
# Runs where the logs are (host or container), as root, script on stdin:
#   ssh host "sudo bash -s -- 30 180" < wait-ds-logs-quiet.sh
#   docker exec -i <container> bash -s -- 30 180 < wait-ds-logs-quiet.sh
# Args: QUIET - seconds without any write to the log files (default 30); TIMEOUT - max wait (default 180).
# Uses file mtimes, so a second call right after the first returns at once. Never fails (always exit 0).
QUIET="${1:-30}"
TIMEOUT="${2:-180}"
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

start=$(date +%s)
while :; do
  now=$(date +%s)
  last=$(stat -c %Y "${LOG_FILES[@]}" 2>/dev/null | sort -n | tail -n 1)
  if [ -z "$last" ]; then
    echo "DS logs: no log files found, nothing to wait for"
    exit 0
  fi
  idle=$(( now - last ))
  waited=$(( now - start ))
  if [ "$idle" -ge "$QUIET" ]; then
    echo "DS logs quiet: last write ${idle}s ago (waited ${waited}s)"
    exit 0
  fi
  if [ "$waited" -ge "$TIMEOUT" ]; then
    echo "DS logs still being written after ${TIMEOUT}s (last write ${idle}s ago) - going on"
    exit 0
  fi
  sleep 5
done
