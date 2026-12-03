#!/usr/bin/env bash
# EPEL prerequisites diagnostics for a DS RPM host (CentOS/RHEL). Informational only, always exits 0.
# Why: OneClickInstall-Docs (install-RedHat/install-preq.sh, install_epel_release) installs epel-release only if
# the EPEL GPG key fingerprint (read with `gpg ... 2>/dev/null`) equals the pinned one. Without `gpg` on the host
# the fingerprint is empty, EPEL is silently skipped ("the EPEL release package could not be verified and
# installed") and the DS package fails with "nothing provides certbot / python3-certbot-nginx".
# Run BEFORE the native install, after OneClickInstall-Docs is downloaded to ~/OneClickInstall-Docs.
#
# Usage (runs on the remote host, stdin = this script):
#   ssh ec2-user@HOST 'bash -s' < .github/scripts/rpm-epel-diag.sh
# Last line is always "VERDICT: <OK|WILL FAIL|UNKNOWN> - <reason>" (the workflow turns WILL FAIL into ::warning::).

section() { echo; echo "------------- $1 -------------"; }

PREQ="$HOME/OneClickInstall-Docs/install-RedHat/install-preq.sh"
REV=$(. /etc/os-release; echo "${VERSION_ID%%.*}")
VERDICT="UNKNOWN - not evaluated"

section "OS / rpm"
(. /etc/os-release; echo "$PRETTY_NAME") 2>&1
rpm --version 2>&1

section "gpg availability (used by install_epel_release, stderr hidden there)"
if command -v gpg >/dev/null 2>&1; then
  echo "gpg: $(command -v gpg)"; gpg --version 2>&1 | head -n 1
else
  echo "gpg: NOT installed (command not found)"
fi
rpm -q gnupg2 gnupg2-minimal gnupg 2>&1 | grep -v 'is not installed' || echo "no gnupg2 / gnupg package installed"

section "epel-release state"
rpm -q epel-release 2>&1

section "EPEL key fingerprint check as install_epel_release does it (REV=${REV})"
PIN=$(sed -n -E "s/^[[:space:]]*${REV}\)[[:space:]]*EPEL_KEY_FINGERPRINT=\"([0-9A-Fa-f]+)\".*/\1/p" "$PREQ" 2>/dev/null | head -n 1)
echo "pinned in ${PREQ}: ${PIN:-<not found>}"
D=$(mktemp -d)
if curl -fsSL --retry 3 "https://dl.fedoraproject.org/pub/epel/RPM-GPG-KEY-EPEL-${REV}" -o "$D/key"; then
  echo "key download: ok"
  if command -v gpg >/dev/null 2>&1; then
    ACT=$(GNUPGHOME="$D" gpg --with-colons --with-fingerprint "$D/key" 2>/dev/null | awk -F: '$1 == "fpr" {print $10; exit}')
  else
    ACT=""
  fi
  echo "actual fingerprint: ${ACT:-<empty>}"
  if [ -z "$PIN" ]; then
    VERDICT="UNKNOWN - pinned fingerprint for el${REV} not found in install-preq.sh"
  elif [ "$ACT" = "$PIN" ]; then
    VERDICT="OK - fingerprint matches, EPEL can be installed"
  elif ! command -v gpg >/dev/null 2>&1; then
    VERDICT="WILL FAIL - gpg is not installed, fingerprint is empty, EPEL is skipped, certbot will not be found"
  else
    VERDICT="WILL FAIL - fingerprint mismatch (actual ${ACT:-empty} != pinned ${PIN})"
  fi
else
  echo "key download: FAILED"
  VERDICT="WILL FAIL - EPEL key download failed"
fi
rm -rf "$D"

section "certbot reachable from enabled repos right now"
# </dev/null: the script itself arrives on stdin (`bash -s`), dnf must not read (and swallow) the rest of it or
# answer repo key-import prompts (an unanswered prompt just aborts that repo)
timeout 120 dnf -q list --available certbot python3-certbot-nginx </dev/null 2>&1 | tail -n 3 || true

echo
echo "VERDICT: ${VERDICT}"
exit 0
