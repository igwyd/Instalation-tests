#!/usr/bin/env python3
"""Generate multi-page dashboard from workflow result JSON files."""

import json
import os
from datetime import datetime, timezone
from html import escape

REPO = "https://github.com/igwyd/Instalation-tests"
WORKFLOW_BASE = f"{REPO}/actions/workflows"
RESULTS_DIR = ".github/workflow-results"
OUTPUT_DIR = "_site"

DBS = [
    ("MySQL latest",          "mysql"),
    ("PostgreSQL latest",     "postgres"),
    ("PostgreSQL 14",         "postgres14"),
    ("PostgreSQL 15",         "postgres15"),
    ("PostgreSQL 16",         "postgres16"),
    ("PostgreSQL 17",         "postgres17"),
    ("MSSQL 2025 latest",     "mssql"),
    ("Oracle latest",         "oracle"),
    ("Oracle thick latest",   "oracle-thick"),
    ("Dameng 8.1.3 (custom)", "dameng"),
    ("MariaDB latest",        "mariadb"),
]

OS_ENTRIES = [
    ("Ubuntu 26.04", "ubuntu2604", ("x64", "arm64")),
    ("Debian 12",    "debian12",   ("x64", "arm64")),
    ("Debian 13",    "debian13",   ("x64", "arm64")),
    ("CentOS 10",    "centos10",   ("x64", "arm64")),
    ("RHEL 8",       "rhel8",      ("x64", "arm64")),
    ("RHEL 9",       "rhel9",      ("x64", "arm64")),
    ("RHEL 10",      "rhel10",     ("x64", "arm64")),
]

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; font-size: 14px; color: #24292f; background: #f6f8fa; }
header { background: #0969da; color: white; padding: 20px 32px; }
header h1 { font-size: 20px; font-weight: 600; }
header p { margin-top: 6px; font-size: 13px; opacity: 0.85; }
header a { color: #cae8ff; text-decoration: none; }
header a:hover { text-decoration: underline; }
nav.breadcrumb { background: #0550ae; padding: 8px 32px; font-size: 13px; }
nav.breadcrumb a { color: #cae8ff; text-decoration: none; }
nav.breadcrumb a:hover { text-decoration: underline; }
nav.breadcrumb span { color: #cae8ff; opacity: 0.6; margin: 0 6px; }
main { max-width: 1100px; margin: 24px auto; padding: 0 16px; }
main:has(.apps-table) { max-width: 1560px; }
.apps-table th, .apps-table td { padding: 6px 7px; }
.apps-table th[title] { cursor: help; text-decoration: underline dotted #8c959f; text-underline-offset: 3px; }
.apps-table td.date { white-space: nowrap; }
section { background: white; border: 1px solid #d0d7de; border-radius: 6px; margin-bottom: 24px; }
.section-header { padding: 12px 16px; border-bottom: 1px solid #d0d7de; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.section-header h2 { font-size: 16px; font-weight: 600; }
.section-body { padding: 16px; }
h3 { font-size: 13px; font-weight: 600; margin: 16px 0 6px; color: #57606a; text-transform: uppercase; letter-spacing: 0.04em; }
h3:first-child { margin-top: 0; }
.date { font-weight: normal; text-transform: none; letter-spacing: 0; }
table { width: 100%; border-collapse: collapse; font-size: 13px; margin-bottom: 4px; }
th { background: #f6f8fa; text-align: left; padding: 6px 12px; font-weight: 600; border-bottom: 1px solid #d0d7de; white-space: nowrap; }
td { padding: 6px 12px; border-bottom: 1px solid #eaecef; }
tr:last-child td { border-bottom: none; }
tr:hover td { background: #f6f8fa; }
td.ok { color: #1a7f37; }
td.fail { color: #cf222e; }
td.na { color: #8c959f; }
td.warn { color: #9a6700; }
/* hover popup with a real table instead of a plain title tooltip */
.tip { position: relative; cursor: help; }
.tip .tipbox { display: none; position: absolute; right: 0; top: 100%; z-index: 30; background: #fff; color: #1f2328;
  border: 1px solid #d0d7de; border-radius: 6px; box-shadow: 0 4px 14px rgba(0,0,0,0.18); padding: 6px 8px;
  white-space: nowrap; font-weight: normal; text-align: left; }
.tip:hover .tipbox { display: block; }
.tipbox { width: max-content; max-width: 80vw; }
.tipbox th, .tipbox td { white-space: nowrap; }
.tipbox.wide { width: 620px; }
.tipbox.wide td:first-child { font-weight: 600; }
.tipbox.wide td:not(:first-child) { white-space: normal; }
.tip.tip-l .tipbox { left: 0; right: auto; }
.apps-table th.tip { cursor: help; }
.apps-table th.tip .th-label { text-decoration: underline dotted #8c959f; text-underline-offset: 3px; }
.tipbox table { width: auto; margin: 0; font-size: 12px; }
.tipbox th { background: #f6f8fa; font-weight: 600; }
.tipbox th, .tipbox td { padding: 3px 9px; border-bottom: 1px solid #eaecef; }
.tipbox tr:last-child td { border-bottom: none; }
.cards { display: flex; gap: 20px; flex-wrap: wrap; margin: 32px 0; }
.card { flex: 1; min-width: 260px; background: white; border: 1px solid #d0d7de; border-radius: 8px; padding: 28px 24px; text-decoration: none; color: inherit; display: flex; flex-direction: column; transition: border-color 0.15s, box-shadow 0.15s; }
.card:hover { box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
.card-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 10px; }
.card-title { font-size: 32px; font-weight: 700; margin-bottom: 12px; }
.card-desc { color: #57606a; font-size: 13px; line-height: 1.6; }
.card-arrow { margin-top: auto; padding-top: 20px; font-size: 13px; font-weight: 600; }
.card-dev .card-label, .card-dev .card-arrow { color: #0969da; }
.card-dev:hover { border-color: #0969da; }
.card-release .card-label, .card-release .card-arrow { color: #1a7f37; }
.card-release:hover { border-color: #1a7f37; }
.card-common .card-label, .card-common .card-arrow { color: #9a6700; }
.card-common:hover { border-color: #9a6700; }
.placeholder { text-align: center; padding: 64px 16px; color: #8c959f; }
.placeholder p { font-size: 15px; }
footer { text-align: center; padding: 20px 16px; color: #8c959f; font-size: 12px; }
footer a { color: #8c959f; }
.header-inner { display: flex; align-items: flex-start; gap: 16px; }
.snap-picker select { font-size: 11px; padding: 4px 8px; border-radius: 4px; border: 1px solid rgba(255,255,255,0.35); background: rgba(0,0,0,0.25); color: white; cursor: pointer; margin-top: 3px; max-width: 230px; }
.snap-picker select option { background: #24292f; color: white; }
.k6-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 4px; }
.k6-chart-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: #57606a; margin-bottom: 6px; }
.k6-bar-row { display: flex; align-items: center; gap: 6px; margin: 3px 0; font-size: 11px; }
.k6-bar-label { width: 82px; text-align: right; flex-shrink: 0; color: #57606a; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.k6-bar-track { flex: 1; background: #eaecef; border-radius: 2px; height: 13px; overflow: hidden; min-width: 40px; }
.k6-bar-fill { height: 100%; border-radius: 2px; }
.k6-bar-val { width: 52px; text-align: right; flex-shrink: 0; color: #24292f; font-weight: 500; }
td details { position: relative; }
td summary { cursor: pointer; text-decoration: underline dotted; }
.dslog { position: absolute; right: 0; top: calc(100% + 4px); z-index: 20; width: 820px; max-width: 80vw; max-height: 50vh; overflow: auto; white-space: pre-wrap; word-break: break-word; text-align: left; font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 11px; line-height: 1.5; color: #24292f; background: white; border: 1px solid #d0d7de; border-radius: 6px; box-shadow: 0 8px 24px rgba(0,0,0,0.18); padding: 10px 12px; }
.shot { position: absolute; right: 0; top: calc(100% + 4px); z-index: 20; width: 900px; max-width: 80vw; border: 1px solid #d0d7de; border-radius: 6px; box-shadow: 0 8px 24px rgba(0,0,0,0.18); background: white; }
.k6-bar-p90 { width: 76px; text-align: right; flex-shrink: 0; color: #8c959f; }
"""


def load(filename):
    path = os.path.join(RESULTS_DIR, filename)
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def status(ok):
    return "ok" if ok else "fail"


# port = real TCP port curl connected to in the workflow's "Check healthcheck" step (hc_port in JSON);
# missing (old results) or 0/-1 (no connection) → no port shown
def td_hc(v, port=None):
    port = str(port or "")
    suffix = f' <span class="date">:{port}</span>' if port.isdigit() and int(port) > 0 else ""
    return f'<td class="{status(v)}">{"✅ OK" if v else "❌ FAILED"}{suffix}</td>'


def td_version(data):
    if data is None:
        return '<td class="na">—</td>'
    v_ok = data.get("version_ok", False)
    actual = data.get("version_actual", "?") or "?"
    if actual in ("not set", "not-found"):
        actual = "?"
    icon = "✅" if v_ok else "❌"
    return f'<td class="{status(v_ok)}">{icon} {escape(actual)}</td>'


def td_ppt_simple(failed, threshold=0):
    is_ok = failed <= threshold
    icon = "✅" if is_ok else "❌"
    label = "OK" if is_ok else "FAILED"
    return f'<td class="{status(is_ok)}">{icon} {label} ({failed})</td>'


def td_ppt_breakdown(data, threshold=0):
    if data is None:
        return '<td class="na">—</td>'
    failed = data.get("puppeteer_total_failed", data.get("puppeteer_failed", 0))
    # puppeteer_total present only on newer results; fall back to failed-only display
    total = data.get("puppeteer_total")
    if total is None:
        is_ok = failed <= threshold
        icon  = "✅" if is_ok else "❌"
        return f'<td class="{status(is_ok)}">{icon} {failed}</td>'
    passed = data.get("puppeteer_ok", total - failed)
    # green only when nothing failed (within threshold) AND something actually ran
    is_ok = failed <= threshold and total > 0
    icon  = "✅" if is_ok else "❌"
    return f'<td class="{status(is_ok)}">{icon} {passed}/{total}</td>'


def os_err_text(docker, native):
    parts = []
    for label, d in (("docker", docker), ("native", native)):
        t = ((d or {}).get("ds_log_errors_text") or "").strip()
        if t:
            parts.append(f"--- {label} ---\n{t}")
    return "\n".join(parts)


def td_ds_errors(data):
    if data is None:
        return '<td class="na">—</td>'
    n = data.get("ds_log_errors", 0)
    cls = f' class="{status(n == 0)}"'
    label = f'{"✅" if n == 0 else "❌"} {n}'
    text = (data.get("ds_log_errors_text") or "").strip()
    if not text:
        return f'<td{cls}>{label}</td>'
    return (f'<td{cls}><details><summary>{label}</summary>'
            f'<pre class="dslog">{escape(text)}</pre></details></td>')


def pkg_table(data, arch_label, upgrade=True, node=False):
    run_date = (data or {}).get("run_date", "")
    date_part = f' <span class="date">· {escape(run_date)}</span>' if run_date else ""

    rows = []
    if data is None:
        for label in ["EE", "DE", "CE"]:
            rows.append(f'<tr><td>{label}</td>'
                        + '<td class="na">—</td>' * (6 if node else 5) + '</tr>')
        if upgrade:
            rows.append('<tr><td>EE Release</td>' + '<td class="na">—</td>' * (6 if node else 5) + '</tr>')
            rows.append('<tr><td>EE Upgrade</td>' + '<td class="na">—</td>' * (6 if node else 5) + '</tr>')
    else:
        for key, label in [("ee", "EE"), ("de", "DE"), ("ce", "CE")]:
            ed = data.get(key, {})
            svc_cell = td_svc(ed)
            rows.append(
                f'<tr><td>{label}</td>'
                + td_hc(ed.get("healthy", False), ed.get("hc_port"))
                + td_version(ed)
                + svc_cell
                + (td_node(ed) if node else '')
                + td_ppt_breakdown(ed)
                + td_ds_errors(ed)
                + '</tr>'
            )

        ug = data.get("ee_upgrade", {}) if upgrade else None

        if upgrade:
            ver_rel = ug.get("version_release_actual", "?") or "?"
            if ver_rel in ("not set", "not-found"):
                ver_rel = "?"
            jwt_rel = ug.get("jwt_ee_release_exists", False)
            hc_rel  = ug.get("healthy_release", False)
            rows.append(
                f'<tr><td>EE Release</td>'
                + td_hc(hc_rel, ug.get("hc_port_release"))
                + f'<td>{escape(ver_rel)}</td>'
                + f'<td class="{status(jwt_rel)}">JWT: {"✅ YES" if jwt_rel else "❌ FAIL"}</td>'
                + ('<td class="na">—</td>' if node else '')
                + '<td class="na">—</td>'
                + '<td class="na">—</td>'
                + '</tr>'
            )

            hc_upg   = ug.get("healthy_upgrade", False)
            jwt_match = ug.get("jwt_match", False)
            rows.append(
                f'<tr><td>EE Upgrade</td>'
                + td_hc(hc_upg, ug.get("hc_port_upgrade"))
                + td_version(ug)
                + f'<td class="{status(jwt_match)}">JWT: {"✅ MATCH" if jwt_match else "❌ FAIL"}</td>'
                + (td_node(ug) if node else '')
                + td_ppt_breakdown(ug)
                + td_ds_errors(ug)
                + '</tr>'
            )

    thead = ('<thead><tr>'
             '<th>Edition</th><th>Healthcheck</th><th>Version</th>'
             f'<th>{"SVC/JWT" if upgrade else "SVC"}</th>' + ('<th>Node.js</th>' if node else '') +
             '<th>Puppeteer (=0)</th><th>DS Log Errors</th>'
             '</tr></thead>')
    return (f'<h3>{arch_label}{date_part}</h3>\n'
            f'<table>{thead}<tbody>' + '\n'.join(rows) + '</tbody></table>\n')


def docker_table(data, arch_label, tags=False, node=False, ecr=False):
    run_date = (data or {}).get("run_date", "")
    date_part = f' <span class="date">· {escape(run_date)}</span>' if run_date else ""

    rows = []
    if data is None:
        for label in ["EE", "DE", "CE"]:
            rows.append(f'<tr><td>{label}</td>'
                        + '<td class="na">—</td>' * ((6 if node else 5) + (1 if ecr else 0)) + '</tr>')
    else:
        for key, label in [("ee", "EE"), ("de", "DE"), ("ce", "CE")]:
            ed = data.get(key, {})
            svc_cell = td_svc(ed)
            rows.append(
                f'<tr><td>{label}</td>'
                + td_hc(ed.get("healthy", False), ed.get("hc_port"))
                + td_version(ed)
                + svc_cell
                + (td_node(ed) if node else '')
                + td_ppt_breakdown(ed)
                + td_ds_errors(ed)
                + (td_tags(ed) if tags else '')
                + (td_ecr(ed) if ecr else '')
                + '</tr>'
            )

    thead = ('<thead><tr>'
             '<th>Edition</th><th>Healthcheck</th><th>Version</th>'
             '<th>SVC</th>' + ('<th>Node.js</th>' if node else '') +
             '<th>Puppeteer (=0)</th><th>DS Log Errors</th>'
             + ('<th>Hub tags</th>' if tags else '')
             + ('<th>ECR scan</th>' if ecr else '') +
             '</tr></thead>')
    return (f'<h3>{arch_label}{date_part}</h3>\n'
            f'<table>{thead}<tbody>' + '\n'.join(rows) + '</tbody></table>\n')


def td_ecr(data):
    # AWS ECR (Inspector) vulnerability scan of the EE image: info only, never a pass/fail; DE/CE and old JSON without the key — «—»
    st = data.get("ecr_status")
    if not st:
        return '<td class="na">—</td>'
    if st != "ok":
        return f'<td class="na" title="{escape(data.get("ecr_text") or "", quote=True)}">⚠ scan failed</td>'
    crit = data.get("ecr_critical", 0) + data.get("ecr_high", 0)
    label = f'{"✅" if crit == 0 else "❌"} {escape(data.get("ecr_text") or "")}'
    items = data.get("ecr_list") or []
    cls = f' class="{status(crit == 0)}"'
    if not items:
        return f'<td{cls}>{label}</td>'
    return (f'<td{cls}><details><summary>{label}</summary>'
            f'<pre class="dslog">{escape(chr(10).join(items))}</pre></details></td>')


def td_tags(data):
    # Docker Hub: latest / X.Y / X.Y.Z / X.Y.Z.BUILD point to one image (check-docker-tags.sh); old JSON without the key -> "—"
    if "tags_ok" not in data:
        return '<td class="na">—</td>'
    v = data["tags_ok"]
    text = (data.get("tags_text") or "").strip()
    tip = f' title="{escape(text, quote=True)}"' if text else ""
    return f'<td class="{status(v)}"{tip}>{"✅ OK" if v else "❌ FAILED"}</td>'


def td_node(data):
    # Node.js versions embedded in DS binaries (check-ds-node.sh, bug 84664); old JSON without the key — «—»
    if "node_ok" not in data:
        return '<td class="na">—</td>'
    v = data["node_ok"]
    vers = escape(data.get("node_versions") or "?")
    text = (data.get("node_text") or "").strip()
    tip = f' title="{escape(text, quote=True)}"' if text and text != "not set" else ""
    return f'<td class="{status(v)}"{tip}>{"✅" if v else "❌"} {vers}</td>'


def td_oracle_mode(key, data):
    # dev-DB-check: Oracle thin/thick confirmed by v$session_connect_info; other DBs and old JSON without the key — «—»
    if not key.startswith("oracle") or "oracle_mode_ok" not in data:
        return '<td class="na">—</td>'
    v = data["oracle_mode_ok"] == "true"
    mode = data.get("oracle_mode") or ("thick" if key == "oracle-thick" else "thin")
    drv = (data.get("oracle_drivers") or "").replace(";", "\n")
    tip = f' title="{escape("DS sessions: " + (drv or "none"), quote=True)}"'
    return f'<td class="{status(v)}"{tip}>{"✅" if v else "❌"} {mode}</td>'


def td_svc(data):
    if data is None:
        return '<td class="na">—</td>'
    v = data.get("services_ok", False)
    # per-service states (see check-ds-services.sh) as a hover tooltip
    text = (data.get("services_text") or "").strip()
    tip = f' title="{escape(text, quote=True)}"' if text and text != "not set" else ""
    return f'<td class="{status(v)}"{tip}>SVC: {"✅ OK" if v else "❌ FAILED"}</td>'


def badge_link(workflow_file, label):
    url = f"{WORKFLOW_BASE}/{workflow_file}"
    return (f'<a href="{url}">'
            f'<img src="{url}/badge.svg?branch=main" alt="{escape(label)}"></a>')


def section(title, workflow_file, badge_label, body_html, run_date=""):
    date_part = (f' <span class="date" style="font-size:12px;color:#8c959f">'
                 f'· {escape(run_date)}</span>') if run_date else ""
    return (f'<section>\n'
            f'<div class="section-header">'
            f'<h2>{escape(title)}</h2>'
            f'{badge_link(workflow_file, badge_label)}'
            f'{date_part}'
            f'</div>\n'
            f'<div class="section-body">\n{body_html}</div>\n'
            f'</section>\n')


SNAPSHOT_JS = """<script>
(function(){
  var sel = document.getElementById('snap-sel');
  if (!sel) return;
  var path = window.location.pathname;
  fetch('/snapshots/manifest.json')
    .then(function(r){ return r.json(); })
    .then(function(d){
      (d.snapshots || []).forEach(function(s){
        var o = document.createElement('option');
        o.value = s.url;
        o.textContent = s.label;
        if (path.indexOf(s.id) !== -1) o.selected = true;
        sel.appendChild(o);
      });
      if (path.indexOf('/snapshots/') === -1) sel.value = '/';
    })
    .catch(function(){});
})();
</script>"""


def page_html(title, body, nav_html=""):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<header>
  <div class="header-inner">
    <div class="snap-picker">
      <select id="snap-sel" onchange="if(this.value) window.location.href=this.value">
        <option value="/">⬤ Latest</option>
      </select>
    </div>
    <div>
      <h1>ONLYOFFICE Docs — Test Results</h1>
      <p>Generated: <time>{now}</time> &nbsp;·&nbsp; <a href="{REPO}">GitHub Repository</a></p>
    </div>
  </div>
</header>
{nav_html}<main>
{body}</main>
<footer>Generated automatically · <a href="{REPO}/actions">GitHub Actions</a></footer>
{SNAPSHOT_JS}
</body>
</html>
"""


def breadcrumb(page_title):
    return (f'<nav class="breadcrumb">'
            f'<a href="index.html">← Main</a>'
            f'<span>/</span>'
            f'{escape(page_title)}'
            f'</nav>\n')


def write(filename, html):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, filename)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Generated: {out_path}")


def k6_section(db_data):
    TRENDS = [
        ("auth",        "Auth",        "#0969da"),
        ("connect",     "Connect",     "#2da44e"),
        ("convert",     "Convert",     "#bf8700"),
        ("isSaveLock",  "isSaveLock",  "#8250df"),
        ("open",        "Open",        "#cf222e"),
        ("saveChanges", "SaveChanges", "#0a3069"),
    ]
    EXCEPTION_KEYS = ["auth", "connect", "convert", "isSaveLock", "open", "saveChanges"]

    # --- Exceptions table ---
    exc_rows = []
    for label, key in DBS:
        d = db_data.get(key)
        k6 = (d or {}).get("k6")
        if k6 is None:
            exc_rows.append(
                f'<tr><td>{escape(label)}</td>'
                + '<td class="na" colspan="8">—</td></tr>'
            )
            continue
        exc = k6.get("exceptions", {})
        total = exc.get("all", 0)
        exc_ok = total == 0
        row = (f'<tr><td>{escape(label)}</td>'
               + f'<td class="{status(exc_ok)}">{"✅" if exc_ok else "❌"} {total}</td>')
        for ek in EXCEPTION_KEYS:
            row += f'<td>{exc.get(ek, 0)}</td>'
        row += f'<td>{exc.get("manual_close", "—")}</td></tr>'
        exc_rows.append(row)

    exc_html = (
        '<table><thead><tr>'
        '<th>DB</th><th>All Exceptions</th>'
        '<th>Auth</th><th>Connect</th><th>Convert</th>'
        '<th>isSaveLock</th><th>Open</th><th>SaveChanges</th>'
        '<th>Manual Close</th>'
        '</tr></thead><tbody>'
        + '\n'.join(exc_rows)
        + '</tbody></table>\n'
    )

    # --- Bar charts (one per trend metric) ---
    charts_html = '<div class="k6-grid">\n'
    for trend_key, trend_label, color in TRENDS:
        vals = []
        for db_label, db_key in DBS:
            d = db_data.get(db_key)
            k6 = (d or {}).get("k6") or {}
            t = k6.get("trends", {}).get(trend_key, {})
            avg = t.get("avg") if t else None
            p90 = t.get("p90") if t else None
            vals.append((db_label, avg, p90))

        max_val = max((v[1] for v in vals if v[1] is not None and v[1] > 0), default=1) or 1

        chart = f'<div>\n<div class="k6-chart-title">{escape(trend_label)} avg (ms)</div>\n'
        for db_label, avg, p90 in vals:
            chart += '<div class="k6-bar-row">'
            chart += f'<span class="k6-bar-label">{escape(db_label)}</span>'
            if avg is None:
                chart += '<div class="k6-bar-track"></div>'
                chart += '<span class="k6-bar-val">—</span>'
                chart += '<span class="k6-bar-p90"></span>'
            else:
                pct = min(avg / max_val * 100, 100)
                chart += (f'<div class="k6-bar-track">'
                          f'<div class="k6-bar-fill" style="width:{pct:.1f}%;background-color:{color}"></div>'
                          f'</div>')
                chart += f'<span class="k6-bar-val">{avg:.2f}ms</span>'
                p90_str = f'p90: {p90:.2f}ms' if p90 is not None else ''
                chart += f'<span class="k6-bar-p90">{p90_str}</span>'
            chart += '</div>\n'
        chart += '</div>\n'
        charts_html += chart
    charts_html += '</div>\n'

    return (
        '<h3>k6 Load Test — Exceptions</h3>\n'
        + exc_html
        + '<h3>k6 Load Test — Response Times</h3>\n'
        + charts_html
    )


def generate_main():
    cards_html = (
        '<div class="cards">\n'
        '<a class="card card-dev" href="dev.html">\n'
        '  <div class="card-label">Pre-release builds</div>\n'
        '  <div class="card-title">DEV</div>\n'
        '  <div class="card-desc">DEB, RPM, Docker, OS (OneClickInstall),<br>Database, SRV Storage, SRV Dependances,<br>SRV Features, Docker variables, Apps install</div>\n'
        '  <div class="card-arrow">Open →</div>\n'
        '</a>\n'
        '<a class="card card-release" href="release.html">\n'
        '  <div class="card-label">Official releases</div>\n'
        '  <div class="card-title">RELEASE</div>\n'
        '  <div class="card-desc">DEB, RPM, Docker DEB</div>\n'
        '  <div class="card-arrow">Open →</div>\n'
        '</a>\n'
        '<a class="card card-common" href="common.html">\n'
        '  <div class="card-label">Other tests</div>\n'
        '  <div class="card-title">COMMON</div>\n'
        '  <div class="card-desc">Compile from source, OneClickInstall,<br>k6 load tests, Puppeteer smoke tests</div>\n'
        '  <div class="card-arrow">Open →</div>\n'
        '</a>\n'
        '</div>\n'
    )
    write("index.html", page_html("ONLYOFFICE Docs — Test Results", cards_html))


def generate_dev():
    # OS section body
    os_run_date = ""
    os_rows = []
    for os_label, os_key, archs in OS_ENTRIES:
        for arch in archs:
            tag = f"dev-{os_key}-{arch}"
            d = load(f"{tag}.json")
            if not os_run_date and d:
                os_run_date = d.get("run_date", "")
            docker = (d or {}).get("docker")
            native = (d or {}).get("native")
            if d is None:
                os_rows.append(
                    f'<tr><td>{escape(os_label)}</td><td>{arch}</td>'
                    + '<td class="na">—</td>' * 7 + '</tr>'
                )
            else:
                d_hc   = (docker or {}).get("healthy", False)
                d_ver  = (docker or {}).get("version_actual", "?") or "?"
                d_vok  = (docker or {}).get("version_ok", False)
                n_hc   = (native or {}).get("healthy", False)
                n_ver  = (native or {}).get("version_actual", "?") or "?"
                n_vok  = (native or {}).get("version_ok", False)
                d_err  = (docker or {}).get("ds_log_errors", 0)
                n_err  = (native or {}).get("ds_log_errors", 0)
                os_rows.append(
                    f'<tr>'
                    f'<td>{escape(os_label)}</td>'
                    f'<td>{arch}</td>'
                    + td_hc(d_hc, (docker or {}).get("hc_port"))
                    + f'<td class="{status(d_vok)}">{"✅" if d_vok else "❌"} {escape(d_ver)}</td>'
                    + td_hc(n_hc, (native or {}).get("hc_port"))
                    + f'<td class="{status(n_vok)}">{"✅" if n_vok else "❌"} {escape(n_ver)}</td>'
                    + td_ppt_breakdown(docker, threshold=0)
                    + td_ppt_breakdown(native, threshold=0)
                    + td_ds_errors({"ds_log_errors": d_err + n_err,
                                    "ds_log_errors_text": os_err_text(docker, native)})
                    + '</tr>'
                )
    os_body = (
        '<table><thead><tr>'
        '<th>OS</th><th>Arch</th>'
        '<th>Docker HC</th><th>Docker Ver</th>'
        '<th>Native HC</th><th>Native Ver</th>'
        '<th>Docker Puppeteer (=0)</th><th>Native Puppeteer (=0)</th><th>DS Log Errors</th>'
        '</tr></thead><tbody>'
        + '\n'.join(os_rows)
        + '</tbody></table>\n'
    )

    deb_x64        = load("dev-deb-x64.json")
    deb_arm64      = load("dev-deb-arm64.json")
    rpm_x64        = load("dev-rpm-x64.json")
    rpm_arm64      = load("dev-rpm-arm64.json")
    docker_deb_x64   = load("dev-docker-deb-x64.json")
    docker_deb_arm64 = load("dev-docker-deb-arm64.json")
    db_data        = {key: load(f"dev-db-{key}.json") for _, key in DBS}
    server_checks  = load("dev-srv-storage.json")
    dep_checks     = load("dev-srv-dependances.json")
    tls_deps       = load("dev-tls-dependencies.json")
    srv_features   = load("dev-srv-features.json")
    docker_vars    = {s: load(f"dev-docker-variables-{s}.json") for s in DOCKER_VARS_SCENARIOS}

    deb_body        = pkg_table(deb_x64, "x64", node=True) + pkg_table(deb_arm64, "arm64", node=True)
    rpm_body        = pkg_table(rpm_x64, "x64", node=True) + pkg_table(rpm_arm64, "arm64", node=True)
    docker_deb_body = docker_table(docker_deb_x64, "x64", node=True, ecr=True) + docker_table(docker_deb_arm64, "arm64", node=True, ecr=True)

    # DB section body
    db_run_date = next((db_data[k].get("run_date", "") for _, k in DBS if db_data.get(k)), "")
    db_rows = []
    for label, key in DBS:
        d = db_data[key]
        if d is None:
            db_rows.append(f'<tr><td>{escape(label)}</td>'
                           + '<td class="na">—</td>' * 6 + '</tr>')
        else:
            db_rows.append(
                f'<tr><td>{escape(label)}</td>'
                + f'<td>{escape(d.get("db_version") or "—")}</td>'
                + td_hc(d.get("healthy", False), d.get("hc_port"))
                + td_version(d)
                + td_oracle_mode(key, d)
                + td_ppt_breakdown(d)
                + td_ds_errors(d)
                + '</tr>'
            )
    db_body = ('<table><thead><tr>'
               '<th>Database</th><th>DB version</th><th>Healthcheck</th><th>Version</th>'
               '<th>Oracle driver</th><th>Puppeteer (=0)</th><th>DS Log Errors</th>'
               '</tr></thead><tbody>'
               + '\n'.join(db_rows)
               + '</tbody></table>\n'
               + k6_section(db_data))

    # SRV storage section body
    server_run_date = (server_checks or {}).get("run_date", "")
    server_date_part = f' <span class="date">· {escape(server_run_date)}</span>' if server_run_date else ""
    server_rows = []
    # RELEASE.2026-09-22T19-25-18Z -> 2026-09-22 (full tag in the tooltip)
    minio_full = (server_checks or {}).get("minio_version", "")
    minio_short = minio_full.removeprefix("RELEASE.").split("T")[0]
    minio_tag = (f' <span class="date" title="{escape(minio_full)}">· {escape(minio_short)}</span>'
                 if minio_short else "")
    for label, key in [("S3 useDirectStorageUrls=false", "s3_false"), ("S3 useDirectStorageUrls=true", "s3_true"), ("S3 s3ForcePathStyle=true", "s3_path_style"), ("S3 AWS KMS", "s3_kms"), ("MinIO HTTP useDirectStorageUrls=false", "minio_http_false"), ("MinIO HTTP useDirectStorageUrls=true", "minio_http_true"), ("MinIO HTTP s3ForcePathStyle=true", "minio_http_path_style"), ("Azure Blob Storage useDirectStorageUrls=false", "az_false"), ("Azure Blob Storage useDirectStorageUrls=true", "az_true"), ("Azure Blob Storage encryptionScope", "az_encryption_scope")]:
        d = (server_checks or {}).get(key)
        if key.startswith("minio_"):
            label += minio_tag
        if d is None:
            server_rows.append(f'<tr><td>{label}</td>'
                               + '<td class="na">—</td>' * 4 + '</tr>')
        else:
            hc     = d.get("healthy", False)
            ver_ok = d.get("version_ok", False)
            ver    = d.get("version_actual", "?") or "?"
            server_rows.append(
                f'<tr>'
                f'<td>{label}</td>'
                + td_hc(hc, d.get("hc_port"))
                + f'<td class="{status(ver_ok)}">{"✅" if ver_ok else "❌"} {escape(ver)}</td>'
                + td_ppt_breakdown(d, threshold=0)
                + td_ds_errors(d)
                + '</tr>'
            )
    server_body = (
        f'<h3>EE{server_date_part}</h3>\n'
        '<table><thead><tr>'
        '<th>Cycle</th><th>Healthcheck</th><th>Version</th>'
        '<th>Puppeteer (=0)</th><th>DS Log Errors</th>'
        '</tr></thead><tbody>'
        + '\n'.join(server_rows)
        + '</tbody></table>\n'
    )

    # SRV dependances section body
    dep_run_date = (dep_checks or {}).get("run_date", "")
    dep_date_part = f' <span class="date">· {escape(dep_run_date)}</span>' if dep_run_date else ""
    dep_rows = []
    for label, key in [("Virtual Path", "vpath"), ("ActiveMQ Artemis", "amqp_artemis"), ("ActiveMQ Classic", "amqp_classic")]:
        d = (dep_checks or {}).get(key)
        if d is None:
            dep_rows.append(f'<tr><td>{label}</td>'
                            + '<td class="na">—</td>' * 4 + '</tr>')
        else:
            hc     = d.get("healthy", False)
            ver_ok = d.get("version_ok", False)
            ver    = d.get("version_actual", "?") or "?"
            dep_rows.append(
                f'<tr>'
                f'<td>{label}</td>'
                + td_hc(hc, d.get("hc_port"))
                + f'<td class="{status(ver_ok)}">{"✅" if ver_ok else "❌"} {escape(ver)}</td>'
                + td_ppt_breakdown(d, threshold=0)
                + td_ds_errors(d)
                + '</tr>'
            )
    redis_dep_rows = []
    for label, key in [("redis", "redis_redis"), ("ioredis", "redis_ioredis")]:
        d = (dep_checks or {}).get(key)
        if d is None:
            redis_dep_rows.append(f'<tr><td>{label}</td>' + '<td class="na">—</td>' * 6 + '</tr>')
        else:
            hc     = d.get("healthy", False)
            ver_ok = d.get("version_ok", False)
            ver    = d.get("version_actual", "?") or "?"
            sock   = d.get("redis_sock_ok", False)
            port   = d.get("port_6379_closed", False)
            redis_dep_rows.append(
                f'<tr>'
                f'<td>{label}</td>'
                + td_hc(hc, d.get("hc_port"))
                + f'<td class="{status(ver_ok)}">{"✅" if ver_ok else "❌"} {escape(ver)}</td>'
                + f'<td class="{status(sock)}">{"✅ OK" if sock else "❌ FAILED"}</td>'
                + f'<td class="{status(port)}">{"✅ OK" if port else "❌ FAILED"}</td>'
                + td_ppt_breakdown(d, threshold=0)
                + td_ds_errors(d)
                + '</tr>'
            )

    cluster_dep_rows = []
    for label, key in [("redis", "redis_cluster_redis"), ("ioredis", "redis_cluster_ioredis")]:
        d = (dep_checks or {}).get(key)
        if d is None:
            cluster_dep_rows.append(f'<tr><td>{label}</td>' + '<td class="na">—</td>' * 6 + '</tr>')
        else:
            hc     = d.get("healthy", False)
            ver_ok = d.get("version_ok", False)
            ver    = d.get("version_actual", "?") or "?"
            cl_ok  = d.get("cluster_ok", False)
            loc_ok = d.get("redis_local_stopped", False)
            cluster_dep_rows.append(
                f'<tr>'
                f'<td>{label}</td>'
                + td_hc(hc, d.get("hc_port"))
                + f'<td class="{status(ver_ok)}">{"✅" if ver_ok else "❌"} {escape(ver)}</td>'
                + f'<td class="{status(cl_ok)}">{"✅ OK" if cl_ok else "❌ FAILED"}</td>'
                + f'<td class="{status(loc_ok)}">{"✅ OK" if loc_ok else "❌ FAILED"}</td>'
                + td_ppt_breakdown(d, threshold=0)
                + td_ds_errors(d)
                + '</tr>'
            )

    dep_body = (
        f'<h3>EE{dep_date_part}</h3>\n'
        '<table><thead><tr>'
        '<th>Cycle</th><th>Healthcheck</th><th>Version</th>'
        '<th>Puppeteer (=0)</th><th>DS Log Errors</th>'
        '</tr></thead><tbody>'
        + '\n'.join(dep_rows)
        + '</tbody></table>\n'
        + '<h3>EE — Redis unix.sock</h3>\n'
        '<table><thead><tr>'
        '<th>Driver</th><th>Healthcheck</th><th>Version</th>'
        '<th>Redis sock ping</th><th>Port 6379 closed</th>'
        '<th>Puppeteer (=0)</th><th>DS Log Errors</th>'
        '</tr></thead><tbody>'
        + '\n'.join(redis_dep_rows)
        + '</tbody></table>\n'
        + '<h3>EE — Redis cluster</h3>\n'
        '<table><thead><tr>'
        '<th>Driver</th><th>Healthcheck</th><th>Version</th>'
        '<th>Cluster connection</th><th>Built-in redis stopped</th>'
        '<th>Puppeteer (=0)</th><th>DS Log Errors</th>'
        '</tr></thead><tbody>'
        + '\n'.join(cluster_dep_rows)
        + '</tbody></table>\n'
    )

    body = (
        section("DEB Packages (Ubuntu 24.04)", "dev-DEB-x64-arm64.yml", "dev-DEB-x64-arm64", deb_body)
        + section("RPM Packages (CentOS 9)", "dev-RPM-x64-arm64.yml", "dev-RPM-x64-arm64", rpm_body)
        + section("Docker DEB (Ubuntu 24.04)", "dev-Docker-DEB-x64-arm64.yml", "dev-Docker-DEB-x64-arm64", docker_deb_body)
        + section("OS Tests (OneClickInstall)", "dev-OS-x64-arm64.yml", "dev-OS-x64-arm64", os_body, os_run_date)
        + section("Database Tests", "dev-DB-check.yml", "dev-DB-check", db_body, db_run_date)
        + section("SRV Storage (S3, MinIO, Azure)", "dev-SRV-storage.yml", "dev SRV storage", server_body)
        + section("SRV Dependances (Virtual Path, ActiveMQ, Redis)", "dev-SRV-dependances.yml", "dev SRV dependances", dep_body)
        + section("TLS Dependencies", "dev-TLS-dependencies.yml", "dev TLS dependencies", tls_body(tls_deps))
        + section("SRV Features (Service Worker)", "dev-SRV-features.yml", "dev SRV features", srv_features_body(srv_features))
        + section("Docker variables", "dev-Docker-variables.yml", "dev Docker variables", docker_vars_body(docker_vars))
        + section("Apps install (on top of Docs)", "dev-APPS-install.yml", "dev APPS install", apps_body())
        + section("Apps install (published Apps on dev Docs)", "dev-APPS-published-install.yml", "dev APPS published install", apps_body("dev-published-apps-"))
    )
    write("dev.html", page_html("DEV — ONLYOFFICE Docs Test Results", body, breadcrumb("DEV")))


def generate_release():
    def rel(f):
        return load(f"release-{f}.json")
    deb_body        = pkg_table(rel("deb-x64"), "x64", False, node=True) + pkg_table(rel("deb-arm64"), "arm64", False, node=True)
    rpm_body        = pkg_table(rel("rpm-x64"), "x64", False, node=True) + pkg_table(rel("rpm-arm64"), "arm64", False, node=True)
    docker_deb_body = (docker_table(rel("docker-deb-x64"), "x64", True, node=True)
                       + docker_table(rel("docker-deb-arm64"), "arm64", True, node=True))

    body = (section("DEB Packages (Ubuntu 24.04)", "release-DEB-x64-arm64.yml", "release-DEB-x64-arm64", deb_body)
            + section("RPM Packages (CentOS 9)", "release-RPM-x64-arm64.yml", "release-RPM-x64-arm64", rpm_body)
            + section("Docker DEB (Ubuntu 24.04)", "release-Docker-DEB-x64-arm64.yml", "release-Docker-DEB-x64-arm64", docker_deb_body)
            + section("Apps install (on top of Docs)", "release-APPS-install.yml", "release-APPS-install", apps_body("release-apps-")))
    write("release.html", page_html("RELEASE — ONLYOFFICE Docs Test Results", body, breadcrumb("RELEASE")))


def td_https(d):
    ssl = d.get("ssl", "none")
    if ssl == "none":
        return '<td class="na">—</td>'
    v = d.get("https_ok", False)
    return (f'<td class="{status(v)}" title="{escape(d.get("https_info", ""))}">'
            f'{"✅" if v else "❌"} {escape(ssl)}</td>')


def td_uninstall(d):
    # mode: deps-kept / deps-removed (package, Docs stays), docker-restore-docs (dev: Docs container restored)
    # or docker-clean / docker-keep-* (release: the older installer asks what to remove)
    if "uninstall_ok" not in d:  # results from before the uninstall steps existed
        return '<td class="na">—</td>'
    v = d["uninstall_ok"]
    # release package: Apps is removed fine, but Docs is not put back as it was (the published Apps 4.0.2 has no such
    # feature, it comes with 4.1.0) - a warning, not a failure
    if v and d.get("uninstall_restore_ok") is False:
        return (f'<td class="warn" title="{escape(d.get("uninstall_info", ""))}">'
                f'⚠️ {escape(d.get("uninstall_mode", ""))}</td>')
    return (f'<td class="{status(v)}" title="{escape(d.get("uninstall_info", ""))}">'
            f'{"✅" if v else "❌"} {escape(d.get("uninstall_mode", ""))}</td>')


# «Docs installed»: the installed Docs version instead of ✅. Green — the version the workflow tests
# (X.Y.Z for release, X.Y.Z.BUILD for dev); CE in yellow when it differs - the CE release may lag behind DE/EE
# by decision, that is not a failure; DE/EE in red. ❌ — Docs did not answer /healthcheck before Apps.
# Results from before docs_version existed keep the plain ✅.
def td_docs_version(d, alive, ver, extra=""):
    if not alive:
        return '<td class="fail">❌</td>'
    exp = d.get("docs_version_expected", "")
    if not ver:
        return '<td class="ok">✅</td>'
    match = not exp or ver == exp or ver.startswith(exp + ".")
    if match:
        cls, tip = "ok", f"Docs {ver} = tested version {exp}"
    elif d.get("edition") == "ce":
        cls, tip = "warn", f"CE release {ver} lags behind the tested version {exp} (allowed: the CE release may lag behind DE/EE)"
    else:
        cls, tip = "fail", f"Docs {ver}, expected {exp}"
    return f'<td class="{cls}" title="{escape(tip + extra)}">{escape(ver)}</td>'


def td_docs_installed(d):
    return td_docs_version(d, d.get("docs_before_ok"), d.get("docs_version", ""))


# «Docs alive»: after the Apps install Docs (1) answers /healthcheck, (2) is the very same Docs Apps was put on top
# of - JWT secret unchanged, for docker also the same image - and (3) is still the expected version. The version is
# shown instead of ✅: green = tested version, yellow = lagging CE, red = other version of DE/EE or a replaced Docs;
# ❌ - Docs does not answer. Results from before docs_same_ok was merged here keep their own flag.
def td_docs_alive(d):
    ver, before = d.get("docs_version_after", ""), d.get("docs_version", "")
    same = d.get("docs_same_ok", True)
    alive = d.get("docs_after_ok")
    exp = d.get("docs_version_expected", "")
    ver_ok = not exp or (ver and (ver == exp or ver.startswith(exp + ".")))
    mark = lambda v: "✅" if v else "❌"
    if not alive:
        cls, text = "fail", "❌"
    elif not same:
        # Docs answers but is not the one Apps was installed on (JWT changed / image replaced): red, whatever its version
        cls, text = "fail", escape(ver) if ver else "❌"
    else:
        cell = td_docs_version(d, alive, ver)
        cls = cell.split('class="', 1)[1].split('"', 1)[0]
        text = escape(ver) if ver else "✅"
    ver_state = ("matches" if ver_ok else ("lags (CE, allowed)" if d.get("edition") == "ce" else "differs")) if ver else "not recorded"
    rows = [("/healthcheck after Apps", "true", "true" if alive else "not true", mark(alive)),
            ("Same Docs kept", "same JWT (docker: same image)", (d.get("docs_same_info", "") or ("same" if same else "changed")), mark(same)),
            ("Docs version", exp or "—", (ver or "not recorded") + (f' (before Apps: {before})' if before and ver and before != ver else ""),
             "✅" if ver_ok else ("⚠️" if d.get("edition") == "ce" and ver else "❌"))]
    return f'<td class="tip {cls}">{text}' + tipbox_table(("Check", "Expected", "Actual", ""), rows) + '</td>'


# hover popup with a real table (cell and column-header tooltips); rows are (text, text, ...) tuples
def tipbox_table(headers, rows, wide=False):
    head = ''.join(f'<th>{escape(h)}</th>' for h in headers)
    body = ''.join('<tr>' + ''.join(f'<td>{escape(str(c))}</td>' for c in r) + '</tr>' for r in rows)
    return (f'<span class="tipbox{" wide" if wide else ""}"><table><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></span>')


# «Edition»: Docs and Apps are of the edition the case asks for. The cell tooltip is a table: what was checked,
# expected, actual, result. Results from before edition_data existed keep the plain text tooltip.
def td_apps_edition(d):
    ok = d.get("apps_edition_ok")
    e = d.get("edition_data")
    mark = lambda v: "✅" if v else "❌"
    if not e:
        return (f'<td class="{status(ok)}" title="{escape(d.get("apps_edition_info", ""))}">{mark(ok)}</td>')
    rows = []  # (check, expected, actual, ok)
    exp_pkg = str(e.get("expected_pkgtype", ""))
    names = {"0": "CE", "1": "EE", "2": "DE"}
    pk = lambda v: f'{v} ({names[str(v)]})' if str(v) in names else str(v)
    for label, key in (("Docs before Apps: packageType", "pkgtype_before"), ("Docs after Apps: packageType", "pkgtype_after")):
        rows.append((label, pk(exp_pkg), pk(e.get(key, "")), str(e.get(key, "")) == exp_pkg))
    lic = str(e.get("license_required", "")).lower()
    if d.get("edition") == "ce":
        rows.append(("Apps wizard asks for a license", "no", {"true": "yes", "false": "no"}.get(lic, lic or "not set"), lic == "false"))
    else:
        exp_ui, ui = str(e.get("expected_apps_ui", "")), str(e.get("apps_ui", ""))
        rows.append(("Apps edition (Settings → Payments)", exp_ui, ui, ui.lower() == exp_ui))
    if d.get("method") == "docker":
        t, et = str(e.get("install_type", "")), str(e.get("expected_install_type", ""))
        rows.append((".env INSTALLATION_TYPE", et, t, t.lower() == et.lower()))
    if e.get("docs_license", "none") != "none":
        rows.append((f'Docs license ({e["docs_license"].upper()}) added beforehand: wizard asks for one', "no",
                     {"true": "yes", "false": "no"}.get(lic, lic or "not set"), lic == "false"))
    box = tipbox_table(("Check", "Expected", "Actual", ""), [(c, x, a, mark(o)) for c, x, a, o in rows])
    return f'<td class="tip {status(ok)}">{mark(ok)}{box}</td>'


# «Apps install» - one column for everything about getting Apps onto the server: ✅ only when the installer exited
# with 0, Apps is really on the server (packages / image: the installer may exit 0 without installing anything,
# e.g. on an unsupported architecture) and its API answers. Next to the mark - the Apps version installed
# (packages: onlyoffice-apps* version, docker: Apps image tag). Results from before apps_installed existed are
# judged by the installer and the API only.
def td_apps_install(d):
    inst, up = d.get("apps_install_ok"), d.get("apps_up")
    installed = d.get("apps_installed", True)
    ok = bool(inst and up and installed)
    ver = d.get("apps_version", "")
    rc = d.get("apps_install_rc", "")
    code = d.get("apps_up_code", "")
    mark = lambda v: "✅" if v else "❌"
    rows = [("Installer exit code", "0", (rc if rc != "" else ("0" if inst else "not 0")), mark(inst)),
            ("Apps on the server", "packages / Apps image", ver if installed and ver else ("yes" if installed else "not found"), mark(installed)),
            ("API /api/2.0/settings", "answers 200", ("200" if up else (code or "no answer")), mark(up))]
    return (f'<td class="tip {status(ok)}">{mark(ok)}{" " + escape(ver) if ver else ""}'
            + tipbox_table(("Check", "Expected", "Actual", ""), rows) + '</td>')


def apps_body(prefix="dev-apps-"):
    # one JSON per case (<prefix><case>.json): the workflow is manual and may run only some cases
    n = len(prefix)
    files = sorted((f for f in os.listdir(RESULTS_DIR) if f.startswith(prefix) and f.endswith(".json")),
                   key=lambda f: int(f[n:-5]) if f[n:-5].isdigit() else 0) if os.path.isdir(RESULTS_DIR) else []
    rows = []
    for f in files:
        d = load(f)
        if not d:
            continue
        ok = lambda k: f'<td class="{status(d.get(k))}">{"✅" if d.get(k) else "❌"}</td>'
        smoke = d.get("smoke_ok", False)
        label = f'{"✅" if smoke else "❌"} {"OK" if smoke else "FAILED"}'
        info = escape(d.get("smoke_info", ""))
        shot = d.get("screenshot", "")
        smoke_td = (f'<td class="{status(smoke)}" title="{info}"><details><summary>{label}</summary>'
                    f'<img class="shot" loading="lazy" src="{escape(shot)}" alt="editor screenshot"></details></td>'
                    if shot else f'<td class="{status(smoke)}" title="{info}">{label}</td>')
        rows.append(
            f'<tr><td>{d.get("case")}</td><td>{escape(d.get("method", ""))}</td>'
            f'<td>{escape(d.get("os_name", ""))}</td><td>{escape(d.get("arch", ""))}</td>'
            # Docs installed by hand per the manual: SELinux has to stay strict and Apps has to label the moved port
            + (f'<td class="{status(d.get("selinux_ok"))}" title="{escape(d.get("selinux_info", ""))}">'
               if d.get("docs_install") == "manual" else '<td>')
            + f'{escape(str(d.get("edition", "")).upper())}'
            f'{" + " + escape(d["docs_license"].upper()) + " lic" if d.get("docs_license", "none") != "none" else ""}'
            f'{" · manual, SELinux " + ("✅" if d.get("selinux_ok") else "❌") if d.get("docs_install") == "manual" else ""}</td>'
            f'<td>{escape(str(d.get("docs_port", "")))} → {escape(str(d.get("docs_port_after", "")))}'
            f'{" → " + escape(str(d["docs_port_restored"])) if d.get("docs_port_restored") else ""}</td>'
            + td_docs_installed(d)
            + f'<td class="{status(d.get("welcome_ok"))}" title="{escape("In the dialog: " + d.get("welcome_cmd", "") + chr(10) + "Expected: " + d.get("welcome_expected", ""))}">'
            f'{"✅" if d.get("welcome_ok") else "❌"}</td>' + td_apps_install(d)
            + td_docs_alive(d)
            # the port Docs was moved to; docker is not checked ("—"): it keeps its published port or goes under
            # /ds-vpath/ ("none")
            + (f'<td class="na">—' if d.get("method") == "docker" else
               f'<td class="{status(d.get("docs_port_ok"))}">{"✅" if d.get("docs_port_ok") else "❌"}')
            + f'{" " + escape(str(d["docs_port_after"])) if d.get("docs_port_after") else ""}</td>'
            + td_apps_edition(d) + td_https(d) + smoke_td
            + td_uninstall(d)
            + (f'<td class="{status(d.get("cleanup_ok"))}" title="{escape(d.get("cleanup_info", ""))}">'
               f'{"✅" if d.get("cleanup_ok") else "❌"}</td>' if "cleanup_ok" in d else '<td class="na">—</td>')
            + f'<td class="date">{escape(d.get("run_date", "").replace(" UTC", ""))}</td></tr>'
        )
    if not rows:
        return '<div class="placeholder"><p>No data yet</p></div>\n'
    # (header, [(check, what exactly is verified)]) — the hover popup of every column is a table
    cols = [
        ("#", [("Case number", "number from the table in README")]),
        ("Method", [("package", "Docs and Apps are installed as packages (apt/dnf)"),
                    ("docker", "Docs and Apps are installed as containers")]),
        ("OS", [("OS", "OS of the AWS EC2 test instance")]),
        ("Arch", [("x64", "instance t3.xlarge"), ("arm64", "instance t4g.xlarge")]),
        ("Docs", [("Edition", "Docs edition (CE/DE/EE) installed first; Apps must pick the same one"),
                  ("manual", "Docs installed by hand following the helpcenter manual, without OneClickInstall-Docs (it makes SELinux httpd_t permissive)"),
                  ("manual: SELinux ✅", "Enforcing mode, httpd_t not permissive; after the Apps install the Docs port is labeled http_port_t and nginx has no bind denials (bug 84646); details in the cell tooltip")]),
        ("Docs port", [("Before → after", "for packages Apps moves Docs from 80 and 8888 to 8083 (frees 80 for its openresty), other ports (8083, 7070) stay"),
                       ("Third value (package only)", "Docs port after the Apps uninstall (from the restored ds.conf), must match the first one; whether Docs answered on it — see the Uninstall column")]),
        ("Docs installed", [("Installed", "Docs installed via OneClickInstall-Docs (or by hand for «manual») with the requested edition and port"),
                            ("/healthcheck", "Docs answers true BEFORE the Apps install; ❌ when it does not"),
                            ("Version, green", "the tested version (release: ONLYOFFICE_RELEASE_VERSION, dev: VERSION.BUILD)"),
                            ("Version, yellow", "CE with another version: the CE release may lag behind DE/EE, that is allowed; the smoke then checks Apps against the CE version installed"),
                            ("Version, red", "DE/EE with another version")]),
        ("Welcome", [("data-platform", "linux or docker, as expected for the method"),
                     ("Placeholders", "no unsubstituted {{...}} in the /welcome/ page"),
                     ("Install command", "the HTML has the Apps install command with the right script for the edition: CE apps-install.sh, DE apps-developer-install.sh, EE apps-enterprise-install.sh")]),
        ("Apps install", [("Installer exit code", "the Apps installer exited with 0 (dev: apps-install.sh from the branch, 4testing build; release: the command from the /welcome pop-up)"),
                          ("Apps on the server", "onlyoffice-apps* packages / the Apps image are there (the installer may exit 0 without installing anything, e.g. on an unsupported architecture)"),
                          ("API", "/api/2.0/settings answers (the installer may print «Thank you» while Apps is not working)"),
                          ("Result", "✅ only when all three hold; next to the mark — the Apps version: packages — onlyoffice-apps* version (deb 4.0.2.599, rpm 4.0.2-644), docker — tag of the Apps image")]),
        ("Docs alive", [("/healthcheck", "Docs answers true after the Apps install (packages — on the port from ds.conf; docker — on the published port or via /ds-vpath/)"),
                        ("Same Docs", "Apps adopted the same Docs instead of installing a second one or replacing it: sha256 of the JWT secret matches before and after; docker — the Docs container image also stayed the same"),
                        ("Version", "the Docs version after Apps (info.json) is shown: green — the tested version, yellow — CE with another version (allowed), red — DE/EE with another version or a Docs that is not the same as before"),
                        ("❌", "Docs does not answer /healthcheck")]),
        ("Port moved", [("Package only", "the Docs port after the Apps install is the expected one: 80 → 8083, 8888 → 8083, otherwise unchanged"),
                        ("Next to the mark", "the port Docs ended up on"),
                        ("docker", "not checked («—»): the port is the published port of the Docs container, or none if Apps removed the publishing and serves Docs via /ds-vpath/")]),
        ("Edition", [("Docs packageType", "/info/info.json before and after the Apps install: 0 CE, 1 EE, 2 DE"),
                     ("Apps edition (DE/EE)", "Settings → Payments says «You are using ONLYOFFICE … <edition>»"),
                     ("CE", "the Apps wizard does not ask for a license (same for cases where the license is added to Docs beforehand, e.g. 19)"),
                     ("docker", "INSTALLATION_TYPE in .env matches the Docs edition"),
                     ("Cell tooltip", "a table of expected / actual values")]),
        ("HTTPS takeover", [("Certificate", "HTTPS cases only (13–18): Apps found Docs on HTTPS and took over its certificate (same fingerprint on 443)"),
                            ("Redirect", "http → https works"),
                            ("Docs", "moved to HTTP behind Apps"),
                            ("Let's Encrypt", "renewal handed over (certbot --dry-run + weekly cron)"),
                            ("Right of the mark", "the certificate type; details in the cell tooltip")]),
        ("Editor + typing", [("Docs version", "Apps reports the Docs version it talks to (/api/2.0/files/docservice): the tested one, for CE the installed one"),
                             ("Wizard → login", "Apps wizard (license, if asked) and login in Chromium"),
                             ("Document", "create smoke.docx → the editor opened (onDocumentReady, iframe from the same host)"),
                             ("Typing", "the word «test» is typed; clicking OK expands the editor screenshot")]),
        ("Uninstall", [("Command", "after the e2e: apps-install.sh <package|docker> --uninstall true; package modes: deps-kept (keep dependencies, keep Docs), deps-removed (remove dependencies, keep Docs; cases 2, 6, 14, 17)"),
                       ("package, must hold", "exit code 0, no Apps packages, openresty stopped, nginx running, same JWT"),
                       ("package, Docs restored", "Docs answers on the original address, ds.conf byte for byte (from ds.conf.apps.bak), HTTPS — the original certificate on 443. ⚠️ in release: Apps 4.0.2 does not restore Docs (a 4.1.0 feature, dev tests it) — a warning, not a failure"),
                       ("docker-restore-docs (dev)", "no questions, the original Docs container comes back: exit code 0, Docs answers on the original address, no other containers, same image and JWT, published on the original port, all onlyoffice_* volumes and /app/onlyoffice/.env kept, HTTPS — the original certificate"),
                       ("docker (release)", "the older installer asks two questions (remove volumes? / keep configuration and Docs data?), 4 variants: docker-clean y/n (7, 12, 16), docker-keep-all n/y (8, 15), docker-keep-config y/y (9, 18), docker-keep-volumes n/n (10, 11); checked: exit code 0, no onlyoffice containers, volumes and /app/onlyoffice/.env + DocumentServer/data present/absent according to the answers"),
                       ("Cell tooltip", "details and the list of remaining dependencies")]),
        ("Server clean", [("package", "no onlyoffice-documentserver* packages (apt purge / dnf remove) and /healthcheck does not answer true"),
                          ("docker, dev", "the workflow removes all containers, volumes and /app/onlyoffice: none is left, /healthcheck does not answer true"),
                          ("docker, release", "no onlyoffice containers and /healthcheck does not answer true")]),
        ("Run", [("Date", "date and time the run finished (UTC)")]),
    ]
    half = len(cols) // 2
    thead = ''.join(
        f'<th class="tip {"tip-l" if i < half else "tip-r"}"><span class="th-label">{h}</span>'
        + tipbox_table(("Check", "What is verified"), rows, wide=True) + '</th>'
        for i, (h, rows) in enumerate(cols))
    return (f'<table class="apps-table"><thead><tr>{thead}</tr></thead><tbody>'
            + '\n'.join(rows) + '</tbody></table>\n')


def tls_body(data):
    run_date = (data or {}).get("run_date", "")
    date_part = f' <span class="date">· {escape(run_date)}</span>' if run_date else ""

    rows = []
    for label, key in [("PostgreSQL", "postgres"), ("MySQL", "mysql"), ("MariaDB", "mariadb"), ("MSSQL", "mssql"), ("Redis", "redis"), ("RabbitMQ", "rabbitmq"), ("All (PG+Redis+RMQ)", "all")]:
        d = (data or {}).get(key)
        if d is None:
            rows.append(f'<tr><td>{label}</td>' + '<td class="na">—</td>' * 4 + '</tr>')
        else:
            tls_ok = d.get("tls_connection_ok", False)
            rows.append(
                f'<tr><td>{label}</td>'
                + td_hc(d.get("healthy", False), d.get("hc_port"))
                + td_version(d)
                + f'<td class="{status(tls_ok)}">{"✅ OK" if tls_ok else "❌ FAILED"}</td>'
                + td_ppt_breakdown(d, threshold=0)
                + td_ds_errors(d)
                + '</tr>'
            )

    thead = ('<thead><tr>'
             '<th>Dependency</th><th>Healthcheck</th><th>Version</th>'
             '<th>TLS connection</th><th>Puppeteer (=0)</th><th>DS Log Errors</th>'
             '</tr></thead>')
    return (f'<h3>EE{date_part}</h3>\n'
            f'<table>{thead}<tbody>{"".join(rows)}</tbody></table>\n')


def td_flag(v):
    return f'<td class="{status(v)}">{"✅ OK" if v else "❌ FAILED"}</td>'


# dev-Docker-variables.yml: one JSON per scenario (dv.py report + Save results)
DOCKER_VARS_SCENARIOS = ["s1", "s2", "s3", "s4", "s5"]


def docker_vars_body(by_scenario):
    rows = []
    for s in DOCKER_VARS_SCENARIOS:
        d = by_scenario.get(s)
        if d is None:
            rows.append(f'<tr><td>{s.upper()}</td>' + '<td class="na">—</td>' * 4 + '</tr>')
            continue
        total, failed = d.get("total", 0), d.get("failed", 0)
        ok = total > 0 and failed == 0
        checks = d.get("checks") or []
        bad = [c for c in checks if not c.get("ok")]
        label = f'{"✅" if ok else "❌"} {total - failed}/{total}'
        if bad:
            lines = "\n".join(f'[{c.get("phase")}] {c.get("var")}: {c.get("check")} — expected {c.get("expected")}, '
                               f'got {c.get("actual")}' for c in bad)
            cell = (f'<td class="{status(ok)}"><details><summary>{label}</summary>'
                    f'<pre class="dslog">{escape(lines)}</pre></details></td>')
        else:
            cell = f'<td class="{status(ok)}">{label}</td>'
        rows.append(f'<tr><td>{s.upper()}</td><td>{escape(d.get("title", ""))}</td>{cell}'
                    + td_ds_errors(d)
                    + f'<td class="date">{escape(d.get("run_date", ""))}</td></tr>')
    return ('<table><thead><tr><th>Scenario</th><th>Variables</th><th>Checks</th><th>DS Log Errors</th>'
            '<th>Run</th></tr></thead><tbody>' + '\n'.join(rows) + '</tbody></table>\n')


def srv_features_body(data):
    # dev-SRV-features.yml: DS EE in Docker behind HTTPS (wildcard cert) + feature checks
    run_date = (data or {}).get("run_date", "")
    date_part = f' <span class="date">· {escape(run_date)}</span>' if run_date else ""
    ee = (data or {}).get("ee")
    if ee is None:
        server = '<tr>' + '<td class="na">—</td>' * 5 + '</tr>'
    else:
        tls_text = (ee.get("tls_text") or "").strip()
        tls_tip = f' title="{escape(tls_text, quote=True)}"' if tls_text else ""
        tls_ok = ee.get("tls_ok", False)
        server = ('<tr>'
                  + td_hc(ee.get("healthy", False), ee.get("hc_port"))
                  + td_version(ee)
                  + td_svc(ee)
                  + f'<td class="{status(tls_ok)}"{tls_tip}>{"✅ OK" if tls_ok else "❌ FAILED"}</td>'
                  + td_ds_errors(ee)
                  + '</tr>')

    sw = (data or {}).get("service_worker")
    if sw is None:
        sw_row = '<tr><td>Service Worker cache</td>' + '<td class="na">—</td>' * 5 + '</tr>'
        steps_html = ""
    else:
        sw_row = ('<tr><td>Service Worker cache</td>'
                  + td_flag(sw.get("reg_ok", False))
                  + td_flag(sw.get("static_ok", False))
                  + td_flag(sw.get("docs_ok", False))
                  + td_flag(sw.get("fifo_ok", False))
                  + td_flag(sw.get("reopen_ok", False))
                  + '</tr>')
        steps = sw.get("steps") or []
        rows = []
        for s in steps:
            ok = s.get("ok", False)
            rows.append(
                f'<tr><td>{escape(s.get("label", ""))}</td><td>{escape(s.get("file", ""))}</td>'
                f'<td>{escape(s.get("parts", ""))}</td>'
                f'<td>{escape(" → ".join(s.get("cache") or []))}</td>'
                f'<td>{s.get("sw_network_doc", 0)} / {s.get("sw_network_static", 0)}</td>'
                f'<td class="{status(ok)}">{"✅" if ok else "❌"}</td></tr>')
        steps_html = ('<details><summary>Service Worker steps'
                      f' ({escape(sw.get("summary", ""))}, static cache: {sw.get("static_total", 0)} entries)</summary>'
                      '<table><thead><tr><th>Step</th><th>File</th><th>Parts cached</th>'
                      '<th>Doc cache (FIFO, oldest first)</th><th>SW→network doc / static</th><th>Result</th>'
                      '</tr></thead><tbody>' + '\n'.join(rows) + '</tbody></table></details>\n') if rows else ""

    return (f'<h3>EE — Docker, HTTPS{date_part}</h3>\n'
            '<table><thead><tr><th>Healthcheck</th><th>Version</th><th>SVC</th>'
            '<th>TLS certificate</th><th>DS Log Errors</th></tr></thead>'
            f'<tbody>{server}</tbody></table>\n'
            '<h3>Features</h3>\n'
            '<table><thead><tr><th>Feature</th><th>SW registered</th><th>Static cached</th>'
            '<th>Documents cached in full</th><th>Last 3 docs (FIFO)</th><th>Reopen cached / evicted</th>'
            f'</tr></thead><tbody>{sw_row}</tbody></table>\n'
            + steps_html)


def generate_common():
    body = '<div class="placeholder"><p>No data yet — coming soon</p></div>\n'
    write("common.html", page_html("COMMON — ONLYOFFICE Docs Test Results", body, breadcrumb("COMMON")))


if __name__ == "__main__":
    generate_main()
    generate_dev()
    generate_release()
    generate_common()
