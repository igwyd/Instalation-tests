#!/usr/bin/env python3
"""Check the environment variables of the ONLYOFFICE Docs Docker image (dev-Docker-variables workflow).

Every scenario starts the DS container with one set of variables, checks what the variables changed (configs inside
the container and the behaviour over HTTP), restarts the container (the entrypoint applies the variables again on
every start) and checks again. Variables that other workflows already exercise (DB_*, AMQP_*, REDIS_* with TLS,
WOPI_ENABLED, JWT_ENABLED=true + JWT_SECRET) are not the goal here; deprecated aliases are not checked.

Usage: dv.py <command> <scenario> [phase]
  prepare  <S>          network, helper containers (file servers, statsd), certificates
  start    <S>          start DS (and its services) for the scenario
  wait     <S>          local runs only: wait for healthcheck + end of the background generation (CI uses wait-ds-startup)
  check    <S> <phase>  run the checks; phase = first | restart
  restart  <S>          scenario-specific step before the restart (S1: enable example autostart), then docker restart
  report   <S>          table to stdout / GITHUB_STEP_SUMMARY, DV_* to GITHUB_ENV, result JSON
  cleanup  <S>          remove the containers, network and work files
Scenarios: s1 defaults, s2 compose (external services), s3 toggles, s4 own certificates, s5 unauthorized storage.
LETS_ENCRYPT_DOMAIN / LETS_ENCRYPT_MAIL are not checked here: dev-APPS-install case 16 starts DS in Docker with them.

Env: DS_IMAGE (required), HTTP_PORT (80), HTTPS_PORT (443), OUT_DIR (dv-out), NODE_PATH (puppeteer for open-doc.js),
     LOCAL_LISTEN=1 - local debugging on a port other than 80: nginx in the container also listens on HTTP_PORT,
     because the example calls DS by the URL the browser used (see CLAUDE.md, local debugging of dev-SRV-features).
"""
import base64
import hashlib
import hmac
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
FILES = os.path.join(REPO, 'dev-SRV-features', 'files')
OUT = os.path.abspath(os.environ.get('OUT_DIR', 'dv-out'))
IMAGE = os.environ.get('DS_IMAGE', '')
HTTP_PORT = int(os.environ.get('HTTP_PORT', '80'))
HTTPS_PORT = int(os.environ.get('HTTPS_PORT', '443'))
NET = 'dvnet'
DS = 'dv-ds'
CONF = '/etc/onlyoffice/documentserver'
NGINX_DS = f'{CONF}/nginx/ds.conf'
CERTS_DIR = '/usr/share/ca-certificates/ds'   # the entrypoint copies Data/certs here and points nginx at it
DATA = '/var/www/onlyoffice/Data'
TLS_HOST = 'testsrv.local'                     # S4: own CA + certificate for this name
SECRET_JWT_FILE = 'jwt-from-file-0123456789abcdefXYZ'
SECRET_LINK_FILE = 'link-from-file-42'

TITLES = {
    's1': 'Defaults (no variables)',
    's2': 'Compose: external PostgreSQL / RabbitMQ / Redis, JWT header & body, IP filter, metrics',
    's3': 'Toggles: JWT off, private addresses blocked, welcome / admin off, access log off, *_FILE secrets',
    's4': 'Own certificates: SSL_*_PATH, dhparam, NODE_EXTRA_CA_CERTS, HSTS max-age, SSL_VERIFY_CLIENT',
    's5': 'USE_UNAUTHORIZED_STORAGE, auto-detected onlyoffice.crt/key, HSTS off',
}


# ---------------------------------------------------------------- helpers
def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def run(args, check=True, capture=True, timeout=600, input=None):
    r = subprocess.run(args, capture_output=capture, text=True, timeout=timeout, input=input,
                       encoding='utf-8', errors='replace')
    if check and r.returncode != 0:
        raise RuntimeError(f'{" ".join(args)} -> {r.returncode}: {(r.stderr or r.stdout or "").strip()[:500]}')
    return r


def docker(*args, **kw):
    return run(['docker', *args], **kw)


def dexec(cmd, ctr=DS, check=False):
    """bash -c inside the DS container; returns stdout (stripped)."""
    r = docker('exec', ctr, 'bash', '-c', cmd, check=check)
    return (r.stdout or '').strip()


def jget(d, path, default=None):
    for k in path.split('.'):
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def local_json():
    try:
        return json.loads(dexec(f'cat {CONF}/local.json') or '{}')
    except json.JSONDecodeError:
        return {}


def example_json():
    try:
        return json.loads(dexec(f'cat {CONF}-example/local.json') or '{}')
    except json.JSONDecodeError:
        return {}


def supervisor():
    out = dexec('supervisorctl status')
    return {m.group(1): m.group(2) for m in re.finditer(r'^ds:(\S+)\s+(\S+)', out, re.M)}


def http(url, method='GET', body=None, headers=None, timeout=60, insecure=True):
    """(status, headers, text); never raises on HTTP errors; status 0 = no connection."""
    ctx = ssl.create_default_context()
    if insecure:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None

    opener = urllib.request.build_opener(NoRedirect, urllib.request.HTTPSHandler(context=ctx))
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read().decode('utf-8', 'replace')
    except Exception as e:  # noqa: BLE001 - any connection problem is a result here
        return 0, {}, str(e)


def jwt(payload, secret):
    b = lambda x: base64.urlsafe_b64encode(x).rstrip(b'=').decode()  # noqa: E731
    head = b(json.dumps({'alg': 'HS256', 'typ': 'JWT'}).encode()) + '.' + b(json.dumps(payload).encode())
    return head + '.' + b(hmac.new(secret.encode(), head.encode(), hashlib.sha256).digest())


def convert(base, file_url, secret=None, header='Authorization', in_body=False):
    """ConvertService (docx -> pdf, sync). Returns (status, json-or-text)."""
    body = {'async': False, 'filetype': 'docx', 'outputtype': 'pdf', 'key': f'dv{time.time_ns()}', 'url': file_url}
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    if secret:
        tok = jwt(body, secret)
        if in_body:
            body['token'] = tok
        else:
            headers[header] = 'Bearer ' + tok
    st, _, text = http(base + '/converter', 'POST', body, headers, timeout=150)
    try:
        return st, json.loads(text)
    except json.JSONDecodeError:
        return st, text[:200]


def conv_text(res):
    st, j = res
    if isinstance(j, dict):
        return 'converted' if j.get('endConvert') else f'error {j.get("error")}'
    return f'HTTP {st}: {str(j)[:80]}'


def gen_count():
    """How many times the entrypoint generated AllFonts.js (docker logs keeps all starts of the container)."""
    r = docker('logs', DS, check=False)
    return len(re.findall(r'Generating AllFonts\.js', (r.stdout or '') + (r.stderr or '')))


def logs_have(text):
    r = docker('logs', DS, check=False)
    return text in (r.stdout or '') + (r.stderr or '')


# ---------------------------------------------------------------- results
class Results:
    def __init__(self, scenario):
        self.path = os.path.join(OUT, f'{scenario}-results.json')
        self.items = json.load(open(self.path, encoding='utf-8')) if os.path.exists(self.path) else []
        self.phase = ''

    def add(self, var, what, expected, actual, ok=None):
        if ok is None:
            ok = str(actual) == str(expected)
        self.items.append({'phase': self.phase, 'var': var, 'check': what,
                           'expected': str(expected), 'actual': str(actual), 'ok': bool(ok)})
        log(('OK  ' if ok else 'FAIL'), f'[{self.phase}] {var}: {what}: expected {expected}, got {actual}')

    def save(self):
        os.makedirs(OUT, exist_ok=True)
        json.dump(self.items, open(self.path, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


def memo(scenario):
    """Values remembered between the phases (e.g. generated secrets must survive the restart)."""
    p = os.path.join(OUT, f'{scenario}-memo.json')
    return p, (json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {})


# ---------------------------------------------------------------- prepare
def make_certs():
    """CA + testsrv.local certificate (S4), self-signed onlyoffice.crt (S5), self-signed storage certificate."""
    certs = os.path.join(OUT, 'certs')
    if os.path.exists(os.path.join(certs, 'done')):
        return
    os.makedirs(certs, exist_ok=True)
    script = f'''set -e; cd /w
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=TEST-LTD DV Root CA" -keyout ca.key -out ca.crt 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj "/CN={TLS_HOST}" -keyout srv.key -out srv.csr 2>/dev/null
printf "subjectAltName=DNS:{TLS_HOST}\\nbasicConstraints=CA:FALSE\\n" > srv.ext
openssl x509 -req -in srv.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 30 -extfile srv.ext -out srv.crt 2>/dev/null
openssl dhparam -dsaparam -out dh.pem 2048 2>/dev/null   # >= 2048: OpenSSL in the image refuses smaller ones (dh key too small)
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=localhost" -keyout selfsigned.key -out selfsigned.crt 2>/dev/null
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=dv-files-tls" -addext "subjectAltName=DNS:dv-files-tls" -keyout storage.key -out storage.crt 2>/dev/null
chmod 644 *.key; touch done'''
    docker('run', '--rm', '-v', f'{certs}:/w', '--entrypoint', 'bash', IMAGE, '-c', script)
    log('certificates are ready in', certs)


def prepare(s):
    os.makedirs(OUT, exist_ok=True)
    docker('network', 'create', NET, check=False)
    make_certs()
    # plain HTTP file server (private address on the docker network) and an HTTPS one with a self-signed certificate
    certs = os.path.join(OUT, 'certs')
    tls_conf = os.path.join(OUT, 'files-tls.conf')
    with open(tls_conf, 'w', newline='\n') as f:
        f.write('server { listen 443 ssl; ssl_certificate /c/storage.crt; ssl_certificate_key /c/storage.key;\n'
                '  root /usr/share/nginx/html; }\n')
    docker('rm', '-f', 'dv-files', 'dv-files-tls', 'dv-files-denied', check=False)
    docker('run', '-d', '--name', 'dv-files', '--network', NET, '-v', f'{FILES}:/usr/share/nginx/html:ro', 'nginx:alpine')
    # the same files on a host that S2 denies with IP_FILTER_RULES
    docker('run', '-d', '--name', 'dv-files-denied', '--network', NET, '-v', f'{FILES}:/usr/share/nginx/html:ro',
           'nginx:alpine')
    docker('run', '-d', '--name', 'dv-files-tls', '--network', NET, '-v', f'{FILES}:/usr/share/nginx/html:ro',
           '-v', f'{certs}:/c:ro', '-v', f'{tls_conf}:/etc/nginx/conf.d/tls.conf:ro', 'nginx:alpine')
    log('file servers: http://dv-files, http://dv-files-denied, https://dv-files-tls (self-signed)')


# ---------------------------------------------------------------- start
def ds_run(env, extra=None, https=False):
    args = ['run', '-d', '--name', DS, '--network', NET, '-p', f'{HTTP_PORT}:80']
    if https:
        args += ['-p', f'{HTTPS_PORT}:443']
    for k, v in env.items():
        args += ['-e', f'{k}={v}']
    docker('rm', '-fv', DS, check=False)
    docker(*args, *(extra or []), IMAGE)


def data_dir(s):
    d = os.path.join(OUT, f'{s}-data')
    os.makedirs(os.path.join(d, 'certs'), exist_ok=True)
    return d


def copy(src, dst):
    with open(src, 'rb') as a, open(dst, 'wb') as b:
        b.write(a.read())


def start(s):
    certs = os.path.join(OUT, 'certs')
    if s == 's1':
        ds_run({})
    elif s == 's2':
        env = dict(os.environ, DS_IMAGE=IMAGE, HTTP_PORT=str(HTTP_PORT))
        compose = os.path.join(REPO, 'dev-Docker-variables', 's2-compose.yml')
        subprocess.run(['docker', 'compose', '-p', 'dv', '-f', compose, 'up', '-d'], env=env, check=True)
    elif s == 's3':
        sec = os.path.join(OUT, 's3-secrets')
        os.makedirs(sec, exist_ok=True)
        open(os.path.join(sec, 'jwt'), 'w', newline='\n').write(SECRET_JWT_FILE + '\n')
        open(os.path.join(sec, 'link'), 'w', newline='\n').write(SECRET_LINK_FILE)
        ds_run({'JWT_ENABLED': 'false', 'JWT_SECRET_FILE': '/run/dv/jwt', 'SECURE_LINK_SECRET_FILE': '/run/dv/link',
                'WELCOME_PAGE_ENABLED': 'false',
                'ADMINPANEL_ENABLED': 'false', 'NGINX_ACCESS_LOG': 'false', 'NGINX_WORKER_PROCESSES': 'auto',
                'RABBIT_CONNECTIONS': '4096', 'DS_LOG_LEVEL': 'DEBUG'},
               ['-v', f'{sec}:/run/dv:ro'])
    elif s == 's4':
        d = data_dir(s)
        custom = os.path.join(d, 'certs', 'custom')
        os.makedirs(custom, exist_ok=True)
        for a, b in (('srv.crt', 'server.pem'), ('srv.key', 'server-key.pem'), ('dh.pem', 'dh-custom.pem'),
                     ('ca.crt', 'ca-chain.pem')):
            copy(os.path.join(certs, a), os.path.join(custom, b))
        c = f'{DATA}/certs/custom'
        ds_run({'SSL_CERTIFICATE_PATH': f'{c}/server.pem', 'SSL_KEY_PATH': f'{c}/server-key.pem',
                'SSL_DHPARAM_PATH': f'{c}/dh-custom.pem', 'NODE_EXTRA_CA_CERTS': f'{c}/ca-chain.pem',
                'ONLYOFFICE_HTTPS_HSTS_MAXAGE': '600', 'SSL_VERIFY_CLIENT': 'optional_no_ca',
                'EXAMPLE_ENABLED': 'true', 'WOPI_ENABLED': 'true', 'JWT_ENABLED': 'true',
                'JWT_SECRET': 'JWTsecret123', 'JWT_HEADER': 'AuthorizationJwt'},
               ['-v', f'{d}:{DATA}', f'--add-host={TLS_HOST}:127.0.0.1'], https=True)
    elif s == 's5':
        d = data_dir(s)
        copy(os.path.join(certs, 'selfsigned.crt'), os.path.join(d, 'certs', 'onlyoffice.crt'))
        copy(os.path.join(certs, 'selfsigned.key'), os.path.join(d, 'certs', 'onlyoffice.key'))
        copy(os.path.join(certs, 'dh.pem'), os.path.join(d, 'certs', 'dhparam.pem'))
        ds_run({'USE_UNAUTHORIZED_STORAGE': 'true', 'ONLYOFFICE_HTTPS_HSTS_ENABLED': 'false',
                'WOPI_ENABLED': 'true', 'JWT_SECRET': 'secret111', 'JWT_HEADER': 'Authorization111'},
               ['-v', f'{d}:{DATA}'], https=True)
    else:
        raise SystemExit(f'unknown scenario {s}')
    log('started', s, TITLES[s])


def local_listen():
    """Local debugging only: nginx in the container also listens on HTTP_PORT (see the module docstring)."""
    if os.environ.get('LOCAL_LISTEN') != '1' or HTTP_PORT == 80:
        return
    dexec(f"grep -q 'listen 0.0.0.0:{HTTP_PORT};' {NGINX_DS} || "
          f"sed -i '0,/listen 0.0.0.0:80;/s//listen 0.0.0.0:80; listen 0.0.0.0:{HTTP_PORT};/' {NGINX_DS} && "
          "nginx -s reload")


def wait(s, timeout=900):
    """Local runs: healthcheck true and the background generation (fonts, themes, js caches) finished."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        hc = http(f'http://localhost:{HTTP_PORT}/healthcheck', timeout=10)[2] if s not in ('s4', 's5') \
            else http(f'https://localhost:{HTTPS_PORT}/healthcheck', timeout=10)[2]
        gen = docker('exec', DS, 'pgrep', '-f', 'documentserver-generate-allfonts', check=False).returncode
        if hc == 'true' and gen == 1:
            log(f'DS ready after {int(time.time() - t0)} s')
            local_listen()
            return
        time.sleep(10)
    log(f'::warning::DS not ready after {timeout} s')


# ---------------------------------------------------------------- checks
def base_url(s):
    return f'https://localhost:{HTTPS_PORT}' if s in ('s4', 's5') else f'http://localhost:{HTTP_PORT}'


def chk_supervisor(R, expect):
    st = supervisor()
    for prog, (var, state) in expect.items():
        R.add(var, f'ds:{prog}', state, st.get(prog, 'missing'))


def secure_link_nginx():
    m = re.search(r'set \$secure_link_secret "?([^";]+)"?;', dexec(f'cat {NGINX_DS}'))
    return m.group(1) if m else ''


def plugins_count():
    return int(dexec("ls -d /var/www/onlyoffice/documentserver/sdkjs-plugins/{*} 2>/dev/null | wc -l") or 0)


def open_doc(R, s, url, host_rules=''):
    out = os.path.join(OUT, f'{s}-{R.phase}-open-doc.json')
    env = dict(os.environ, DS_URL=url, OUT_FILE=out)
    if host_rules:
        env['HOST_RULES'] = host_rules
    r = subprocess.run(['node', os.path.join(HERE, 'open-doc.js')], env=env, capture_output=True, text=True,
                       timeout=400, encoding='utf-8', errors='replace')
    try:
        res = json.loads((r.stdout or '').strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        res = {'ready': False, 'error': (r.stderr or r.stdout or '')[-300:]}
    R.add('(all of the above)', 'document opens in the editor (example, onDocumentReady)', 'opened',
          'opened' if res.get('ready') else f'NOT opened: {res.get("error")}')


def check_s1(R, phase, m):
    lj = local_json()
    chk_supervisor(R, {'docservice': ('-', 'RUNNING'), 'converter': ('-', 'RUNNING'),
                       'adminpanel': ('ADMINPANEL_ENABLED', 'RUNNING'), 'metrics': ('METRICS_ENABLED', 'STOPPED'),
                       'example': ('EXAMPLE_ENABLED', 'STOPPED' if phase == 'first' else 'RUNNING')})
    R.add('NGINX_WORKER_PROCESSES', 'nginx.conf worker_processes', '1',
          dexec("grep -oP '^worker_processes \\K[^;]+' /etc/nginx/nginx.conf"))
    R.add('NGINX_ACCESS_LOG', 'ds-common.conf access_log on', 'on',
          'off' if 'access_log off' in dexec(f'grep access_log {CONF}/nginx/includes/ds-common.conf') else 'on')
    sec = dexec(f'cat {DATA}/.private/jwt_secret')
    R.add('JWT_ENABLED', 'token.enable browser/inbox/outbox', 'True/True/True',
          f'{jget(lj, "services.CoAuthoring.token.enable.browser")}/'
          f'{jget(lj, "services.CoAuthoring.token.enable.request.inbox")}/'
          f'{jget(lj, "services.CoAuthoring.token.enable.request.outbox")}')
    R.add('JWT_SECRET', 'generated 32 chars, the same in local.json and Data/.private/jwt_secret', '32 / same',
          f'{len(sec)} / {"same" if sec and jget(lj, "services.CoAuthoring.secret.inbox.string") == sec else "differs"}')
    R.add('JWT_HEADER', 'token.inbox.header', 'Authorization', jget(lj, 'services.CoAuthoring.token.inbox.header'))
    R.add('JWT_IN_BODY', 'token.inbox.inBody', 'False', jget(lj, 'services.CoAuthoring.token.inbox.inBody'))
    sl = dexec(f'cat {DATA}/.private/secure_link_secret')
    R.add('SECURE_LINK_SECRET', 'generated 20 chars, the same in local.json, ds.conf and Data/.private', '20 / same',
          f'{len(sl)} / {"same" if sl and jget(lj, "storage.fs.secretString") == sl == secure_link_nginx() else "differs"}')
    R.add('WOPI_ENABLED', 'wopi.enable', 'False', jget(lj, 'wopi.enable'))
    R.add('ALLOW_*_IP_ADDRESS', 'no request-filtering-agent override in local.json', 'absent',
          'present' if jget(lj, 'services.CoAuthoring.request-filtering-agent') else 'absent')
    R.add('USE_UNAUTHORIZED_STORAGE', 'no requestDefaults.rejectUnauthorized override', 'absent',
          'present' if jget(lj, 'services.CoAuthoring.requestDefaults') else 'absent')
    R.add('IP_FILTER_RULES', 'no ipfilter in local.json', 'absent',
          'present' if jget(lj, 'services.CoAuthoring.ipfilter') else 'absent')
    R.add('DS_LOG_LEVEL', 'log4js categories.default.level', 'WARN',
          dexec(f"grep -oP '\"level\": *\"\\K[^\"]+' {CONF}/log4js/production.json | head -1"))
    R.add('METRICS_ENABLED', 'no statsd in local.json', 'absent', 'present' if lj.get('statsd') else 'absent')
    R.add('PLUGINS_ENABLED', 'plugins installed ({GUID} dirs in sdkjs-plugins)', '>= 5', plugins_count(),
          plugins_count() >= 5)
    R.add('PLUGINS_ENABLED', 'docker logs: [pluginsmanager] Plugins initialization finished', 'yes',
          'yes' if logs_have('Plugins initialization finished') else 'no')
    R.add('GENERATE_FONTS', 'AllFonts.js generated on every start (docker logs)', 1 if phase == 'first' else 2,
          gen_count())
    R.add('SSL_*', 'no HTTPS without certificates (ds.conf has no ssl_certificate)', 'no',
          'yes' if 'ssl_certificate' in dexec(f'cat {NGINX_DS}') else 'no')
    base = base_url('s1')
    R.add('WELCOME_PAGE_ENABLED', 'GET /welcome/', 200, http(base + '/welcome/')[0])
    R.add('ADMINPANEL_ENABLED', 'GET /admin/', 200, http(base + '/admin/')[0])
    if phase == 'restart':
        R.add('EXAMPLE_ENABLED', 'GET /example/ (autostart set by hand survives docker restart)', 200,
              http(base + '/example/')[0])
        R.add('JWT_SECRET', 'generated secret survives the restart', m.get('jwt'), sec)
        R.add('SECURE_LINK_SECRET', 'generated secret survives the restart', m.get('link'), sl)
    else:
        m['jwt'], m['link'] = sec, sl
    lj_secret = jget(lj, 'services.CoAuthoring.secret.inbox.string')
    R.add('JWT_ENABLED', 'ConvertService without a token', 'error -8', conv_text(convert(base, 'http://dv-files/sample.docx')))
    R.add('JWT_SECRET', 'ConvertService with a token signed by the generated secret', 'converted',
          conv_text(convert(base, 'http://dv-files/sample.docx', lj_secret)))
    R.add('USE_UNAUTHORIZED_STORAGE', 'default false: download from a self-signed https storage fails', 'error',
          conv_text(convert(base, 'https://dv-files-tls/sample.docx', lj_secret)),
          conv_text(convert(base, 'https://dv-files-tls/sample.docx', lj_secret)).startswith('error'))


def check_s2(R, phase, m):
    lj = local_json()
    ej = example_json()
    chk_supervisor(R, {'docservice': ('-', 'RUNNING'), 'converter': ('-', 'RUNNING'),
                       'adminpanel': ('ADMINPANEL_ENABLED', 'RUNNING'), 'example': ('EXAMPLE_ENABLED', 'RUNNING'),
                       'metrics': ('METRICS_ENABLED', 'RUNNING')})
    R.add('NGINX_WORKER_PROCESSES', 'nginx.conf worker_processes', '2',
          dexec("grep -oP '^worker_processes \\K[^;]+' /etc/nginx/nginx.conf"))
    R.add('NGINX_WORKER_CONNECTIONS', 'nginx.conf worker_connections', '100',
          dexec("grep -oP 'worker_connections \\K[^;]+' /etc/nginx/nginx.conf"))
    R.add('DB_TYPE/HOST/PORT/NAME/USER/PWD', 'local.json sql', 'postgres onlyoffice-postgresql 5432 onlyofficeTEST onlyofficeTEST onlyofficeTEST',
          ' '.join(str(jget(lj, f'services.CoAuthoring.sql.{k}')) for k in ('type', 'dbHost', 'dbPort', 'dbName', 'dbUser', 'dbPass')))
    R.add('DB_SCHEMA', 'pgPoolExtraOptions.options', '-c search_path=dsschema',
          jget(lj, 'services.CoAuthoring.sql.pgPoolExtraOptions.options'))
    tables = run(['docker', 'exec', 'onlyoffice-postgresql', 'psql', '-U', 'onlyofficeTEST', '-d', 'onlyofficeTEST',
                  '-tAc', "select count(*) from information_schema.tables where table_schema='dsschema' and table_name='doc_changes'"],
                 check=False).stdout.strip()
    R.add('DB_SCHEMA', 'table doc_changes created in schema dsschema', '1', tables)
    R.add('AMQP_URI/AMQP_TYPE', 'rabbitmq.url, queue.type', 'amqp://guest:guest@onlyoffice-rabbitmq rabbitmq',
          f'{jget(lj, "rabbitmq.url")} {jget(lj, "queue.type")}')
    R.add('REDIS_SERVER_HOST/PORT', 'redis host:port', 'onlyoffice-redis:6379',
          f'{jget(lj, "services.CoAuthoring.redis.host")}:{jget(lj, "services.CoAuthoring.redis.port")}')
    R.add('REDIS_SERVER_USER/PASS/DB', 'redis.options username/password/database', 'dsuser/dspass/2',
          '/'.join(str(jget(lj, f'services.CoAuthoring.redis.options.{k}')) for k in ('username', 'password', 'database')))
    R.add('JWT_ENABLED', 'token.enable browser/inbox/outbox', 'False/False/False',
          f'{jget(lj, "services.CoAuthoring.token.enable.browser")}/'
          f'{jget(lj, "services.CoAuthoring.token.enable.request.inbox")}/'
          f'{jget(lj, "services.CoAuthoring.token.enable.request.outbox")}')
    # secret.browser removed from DS config (Bug 84814); Docker image may still write it (Bug 85950) - not checked
    R.add('JWT_SECRET', 'secret inbox/outbox/session', 'secretTEST x3',
          'secretTEST x3' if all(jget(lj, f'services.CoAuthoring.secret.{k}.string') == 'secretTEST'
                                 for k in ('inbox', 'outbox', 'session'))
          else 'differs: ' + ', '.join(f'{k}={jget(lj, f"services.CoAuthoring.secret.{k}.string")!r}'
                                       for k in ('inbox', 'outbox', 'session')))
    R.add('JWT_HEADER', 'token.inbox/outbox.header, example authorizationHeader', 'AuthorizationTEST x3',
          'AuthorizationTEST x3' if (jget(lj, 'services.CoAuthoring.token.inbox.header') ==
                                     jget(lj, 'services.CoAuthoring.token.outbox.header') ==
                                     jget(ej, 'server.token.authorizationHeader') == 'AuthorizationTEST') else 'differs')
    R.add('JWT_IN_BODY', 'token.inbox/outbox.inBody', 'True/True',
          f'{jget(lj, "services.CoAuthoring.token.inbox.inBody")}/{jget(lj, "services.CoAuthoring.token.outbox.inBody")}')
    R.add('SECURE_LINK_SECRET', 'local.json storage.fs.secretString and ds.conf', 'test123 / test123',
          f'{jget(lj, "storage.fs.secretString")} / {secure_link_nginx()}')
    R.add('WOPI_ENABLED', 'wopi.enable', 'True', jget(lj, 'wopi.enable'))
    R.add('ALLOW_META_IP_ADDRESS', 'request-filtering-agent.allowMetaIPAddress', 'True',
          jget(lj, 'services.CoAuthoring.request-filtering-agent.allowMetaIPAddress'))
    R.add('ALLOW_PRIVATE_IP_ADDRESS', 'request-filtering-agent.allowPrivateIPAddress', 'True',
          jget(lj, 'services.CoAuthoring.request-filtering-agent.allowPrivateIPAddress'))
    R.add('USE_UNAUTHORIZED_STORAGE', 'requestDefaults.rejectUnauthorized', 'False',
          jget(lj, 'services.CoAuthoring.requestDefaults.rejectUnauthorized'))
    R.add('METRICS_*', 'statsd useMetrics/host/port/prefix', 'true/dv-statsd/8126/ds-test',
          '/'.join(str(jget(lj, f'statsd.{k}')) for k in ('useMetrics', 'host', 'port', 'prefix')))
    R.add('PLUGINS_ENABLED', 'no pluginsmanager run (no "Plugins initialization finished" in docker logs)', 'no',
          'yes' if logs_have('Plugins initialization finished') else 'no')
    R.add('GENERATE_FONTS', 'AllFonts.js generated only on the first start (bug 69903)', 1, gen_count())
    R.add('GENERATE_FONTS', 'AllFonts.js is not empty', 'yes',
          'yes' if dexec('[ -s /var/www/onlyoffice/documentserver/sdkjs/common/AllFonts.js ] && echo yes') else 'no')
    base = base_url('s2')
    # JWT is off: the URL is not "passed in a JWT", so it goes through the request-filtering agent
    R.add('ALLOW_PRIVATE_IP_ADDRESS', 'ConvertService without a token from a private address (http://dv-files)',
          'converted', conv_text(convert(base, 'http://dv-files/sample.docx')))
    R.add('USE_UNAUTHORIZED_STORAGE', 'download from a self-signed https storage', 'converted',
          conv_text(convert(base, 'https://dv-files-tls/sample.docx')))
    # IP_FILTER_RULES are the hosts DS may connect to (WOPI hosts, downloads), not a filter of incoming requests:
    # that one works only with ipfilter.useforrequest=true, which the variable does not set
    R.add('IP_FILTER_RULES', 'ipfilter.rules', 'dv-files-denied=deny, *=allow',
          ', '.join(f'{r.get("address")}={"allow" if r.get("allowed") else "deny"}'
                    for r in jget(lj, 'services.CoAuthoring.ipfilter.rules', [])))
    txt = conv_text(convert(base, 'http://dv-files-denied/sample.docx'))
    R.add('IP_FILTER_RULES', 'download from the denied host (http://dv-files-denied) is refused', 'error', txt,
          txt.startswith('error'))
    open_doc(R, 's2', base)
    keys = run(['docker', 'exec', 'onlyoffice-redis', 'redis-cli', '--user', 'dsuser', '--pass', 'dspass',
                '--no-auth-warning', '-n', '2', 'dbsize'], check=False).stdout.strip()
    R.add('REDIS_SERVER_DB', 'keys in Redis db 2 after the document was opened', '> 0', keys,
          keys.isdigit() and int(keys) > 0)
    stats = docker('exec', 'dv-statsd', 'cat', '/tmp/statsd.log', check=False).stdout or ''
    R.add('METRICS_HOST/PORT/PREFIX', 'statsd listener received metrics with the prefix ds-test (e.g. ds-testcoauth.)',
          'yes', 'yes' if re.search(r'ds-test(coauth|conv)\.', stats) else f'no ({len(stats)} bytes)')


def check_s3(R, phase, m):
    lj = local_json()
    chk_supervisor(R, {'docservice': ('-', 'RUNNING'), 'converter': ('-', 'RUNNING'),
                       'adminpanel': ('ADMINPANEL_ENABLED', 'STOPPED')})
    base = base_url('s3')
    R.add('ADMINPANEL_ENABLED', 'GET /admin/ is not served', 'not 200', http(base + '/admin/')[0],
          http(base + '/admin/')[0] != 200)
    R.add('WELCOME_PAGE_ENABLED', 'GET /welcome/', 404, http(base + '/welcome/')[0])
    R.add('NGINX_ACCESS_LOG', 'ds-common.conf access_log off', 'off',
          'off' if 'access_log off' in dexec(f'grep access_log {CONF}/nginx/includes/ds-common.conf') else 'on')
    R.add('NGINX_WORKER_PROCESSES', 'nginx.conf worker_processes', 'auto',
          dexec("grep -oP '^worker_processes \\K[^;]+' /etc/nginx/nginx.conf"))
    R.add('RABBIT_CONNECTIONS', '/etc/default/rabbitmq-server ulimit -n', '4096',
          dexec("grep -oP '^ulimit -n \\K\\d+' /etc/default/rabbitmq-server"))
    R.add('DS_LOG_LEVEL', 'log4js categories.default.level', 'DEBUG',
          dexec(f"grep -oP '\"level\": *\"\\K[^\"]+' {CONF}/log4js/production.json | head -1"))
    R.add('JWT_ENABLED', 'token.enable browser/inbox/outbox', 'False/False/False',
          f'{jget(lj, "services.CoAuthoring.token.enable.browser")}/'
          f'{jget(lj, "services.CoAuthoring.token.enable.request.inbox")}/'
          f'{jget(lj, "services.CoAuthoring.token.enable.request.outbox")}')
    R.add('JWT_SECRET_FILE', 'secret read from the file', SECRET_JWT_FILE,
          jget(lj, 'services.CoAuthoring.secret.inbox.string'))
    R.add('SECURE_LINK_SECRET_FILE', 'secret from the file in local.json / ds.conf',
          f'{SECRET_LINK_FILE} / {SECRET_LINK_FILE}', f'{jget(lj, "storage.fs.secretString")} / {secure_link_nginx()}')
    R.add('IP_FILTER_RULES', 'not set: no ipfilter in local.json', 'absent',
          'present' if jget(lj, 'services.CoAuthoring.ipfilter') else 'absent')
    # JWT is off, so the URL is not "passed in a JWT" and goes through the request-filtering agent;
    # ALLOW_PRIVATE_IP_ADDRESS is false by default -> a private address (the docker network) is refused
    txt = conv_text(convert(base, 'http://dv-files/sample.docx'))
    R.add('ALLOW_PRIVATE_IP_ADDRESS', 'default false: download from a private address (http://dv-files) is refused',
          'error', txt, txt.startswith('error'))


def check_tls(R, s, expect_cert, expect_dh, hsts):
    conf = dexec(f'cat {NGINX_DS}')
    cert = re.search(r'ssl_certificate (\S+);', conf)
    key = re.search(r'ssl_certificate_key (\S+);', conf)
    dh = re.search(r'^\s*ssl_dhparam (\S+);', conf, re.M)
    R.add('SSL_CERTIFICATE_PATH / SSL_KEY_PATH', 'ds.conf ssl_certificate / ssl_certificate_key', expect_cert,
          f'{cert.group(1) if cert else "none"} {key.group(1) if key else "none"}')
    R.add('SSL_DHPARAM_PATH', 'ds.conf ssl_dhparam', expect_dh, dh.group(1) if dh else 'none')
    st, hdr, _ = http(base_url(s) + '/healthcheck')
    R.add('HTTPS', 'GET https://.../healthcheck', 200, st)
    hs = {k.lower(): v for k, v in hdr.items()}.get('strict-transport-security', 'none')
    R.add('ONLYOFFICE_HTTPS_HSTS_*', 'Strict-Transport-Security header', hsts, hs)
    st, hdr, _ = http(f'http://localhost:{HTTP_PORT}/healthcheck')
    R.add('HTTPS', 'http -> https redirect', 301, st)


def served_cert(name=TLS_HOST, fmt='-subject -issuer'):
    """Fields of the certificate nginx serves (openssl from the DS image, on the docker network)."""
    return run(['docker', 'run', '--rm', '--network', NET, '--entrypoint', 'bash', IMAGE, '-c',
                f'echo | openssl s_client -connect {DS}:443 -servername {name} 2>/dev/null | '
                f'openssl x509 -noout {fmt}'], check=False).stdout.strip().replace('\n', ' | ')


def check_s4(R, phase, m):
    c = f'{DATA}/certs/custom'
    check_tls(R, 's4', f'{c}/server.pem {c}/server-key.pem', f'{c}/dh-custom.pem', 'max-age=600')
    cert = served_cert()
    R.add('SSL_CERTIFICATE_PATH', 'served certificate', f'CN={TLS_HOST}, issuer TEST-LTD DV Root CA', cert,
          TLS_HOST in cert and 'TEST-LTD DV Root CA' in cert)
    conf = dexec(f'cat {NGINX_DS}')
    vc = re.search(r'ssl_verify_client (\S+);', conf)
    R.add('SSL_VERIFY_CLIENT', 'ds.conf ssl_verify_client', 'optional_no_ca', vc.group(1) if vc else 'none')
    sup = dexec('grep -h "^environment=" /etc/supervisor/conf.d/ds-docservice.conf /etc/supervisor/conf.d/ds-converter.conf')
    R.add('NODE_EXTRA_CA_CERTS', 'supervisor environment of docservice + converter',
          f'NODE_EXTRA_CA_CERTS={c}/ca-chain.pem x2', f'NODE_EXTRA_CA_CERTS={c}/ca-chain.pem x2'
          if sup.count(f'NODE_EXTRA_CA_CERTS={c}/ca-chain.pem') == 2 else sup[:200])
    lj = local_json()
    R.add('JWT_HEADER', 'token.inbox.header', 'AuthorizationJwt', jget(lj, 'services.CoAuthoring.token.inbox.header'))
    R.add('JWT_SECRET', 'secret.inbox', 'JWTsecret123', jget(lj, 'services.CoAuthoring.secret.inbox.string'))
    # the browser opens https://testsrv.local (mapped to localhost); DS downloads the document from the example at the
    # same name over https - only NODE_EXTRA_CA_CERTS makes Node.js trust the test CA
    port = '' if HTTPS_PORT == 443 else f':{HTTPS_PORT}'
    open_doc(R, 's4', f'https://{TLS_HOST}{port}', f'MAP {TLS_HOST} 127.0.0.1')


def check_s5(R, phase, m):
    check_tls(R, 's5', f'{CERTS_DIR}/onlyoffice.crt {CERTS_DIR}/onlyoffice.key', f'{CERTS_DIR}/dhparam.pem', 'none')
    sup = dexec('grep -h "^environment=" /etc/supervisor/conf.d/ds-docservice.conf')
    R.add('NODE_EXTRA_CA_CERTS', 'self-signed onlyoffice.crt is added to Node.js CAs automatically',
          f'NODE_EXTRA_CA_CERTS={CERTS_DIR}/onlyoffice.crt',
          f'NODE_EXTRA_CA_CERTS={CERTS_DIR}/onlyoffice.crt' if f'NODE_EXTRA_CA_CERTS={CERTS_DIR}/onlyoffice.crt' in sup
          else sup[-120:])
    lj = local_json()
    R.add('USE_UNAUTHORIZED_STORAGE', 'requestDefaults.rejectUnauthorized', 'False',
          jget(lj, 'services.CoAuthoring.requestDefaults.rejectUnauthorized'))
    R.add('JWT_HEADER', 'token.inbox.header', 'Authorization111', jget(lj, 'services.CoAuthoring.token.inbox.header'))
    R.add('USE_UNAUTHORIZED_STORAGE', 'download from another self-signed https storage (dv-files-tls)', 'converted',
          conv_text(convert(base_url('s5'), 'https://dv-files-tls/sample.docx', 'secret111', 'Authorization111')))


CHECKS = {'s1': check_s1, 's2': check_s2, 's3': check_s3, 's4': check_s4, 's5': check_s5}


def check(s, phase):
    R = Results(s)
    R.phase = phase
    mp, m = memo(s)
    R.add('-', 'healthcheck', 'true', http(base_url(s) + '/healthcheck')[2])
    try:
        CHECKS[s](R, phase, m)
    except Exception as e:  # noqa: BLE001 - a broken check is a failed check, the report must still be written
        R.add('-', 'check script', 'no exception', f'{type(e).__name__}: {e}', False)
    R.save()
    json.dump(m, open(mp, 'w', encoding='utf-8'))


def restart(s):
    if s == 's1':
        # case "enable the example, add it to autostart, restart -> the example must be running"
        dexec("sed -i 's,^autostart=false,autostart=true,' /etc/supervisor/conf.d/ds-example.conf && "
              "supervisorctl update >/dev/null; supervisorctl start ds:example")
        log('s1: ds:example started and set to autostart by hand')
    docker('restart', '-t', '60', DS)
    log('restarted', DS)


def report(s):
    R = Results(s)
    items = R.items
    failed = [i for i in items if not i['ok']]
    total, nfail = len(items), len(failed)
    lines = [f'### {s.upper()}: {TITLES[s]} — {total - nfail}/{total} OK', '',
             '| Phase | Variable | Check | Expected | Actual | |', '|---|---|---|---|---|---|']
    for i in items:
        cell = lambda t: str(t).replace('|', '\\|')[:160]  # noqa: E731
        lines.append(f'| {i["phase"]} | {cell(i["var"])} | {cell(i["check"])} | {cell(i["expected"])} | '
                     f'{cell(i["actual"])} | {"✅" if i["ok"] else "❌"} |')
    text = '\n'.join(lines)
    print(text)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write(text + '\n\n')
    if os.environ.get('GITHUB_ENV'):
        with open(os.environ['GITHUB_ENV'], 'a', encoding='utf-8') as f:
            f.write(f'DV_TOTAL={total}\nDV_FAILED={nfail}\n')
            f.write('DV_FAILED_TEXT=' + '; '.join(f'[{i["phase"]}] {i["var"]}: {i["check"]}' for i in failed)[:1500] + '\n')
    json.dump({'scenario': s, 'title': TITLES[s], 'total': total, 'failed': nfail, 'checks': items},
              open(os.path.join(OUT, f'{s}-report.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    return 0 if total and not nfail else 1


def cleanup(s):
    if s == 's2':
        compose = os.path.join(REPO, 'dev-Docker-variables', 's2-compose.yml')
        subprocess.run(['docker', 'compose', '-p', 'dv', '-f', compose, 'down', '-v'],
                       env=dict(os.environ, DS_IMAGE=IMAGE or 'x', HTTP_PORT=str(HTTP_PORT)), check=False)
    docker('rm', '-fv', DS, 'dv-files', 'dv-files-tls', 'dv-files-denied', check=False)
    docker('network', 'rm', NET, check=False)


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    cmd, s = sys.argv[1], sys.argv[2]
    if s not in TITLES:
        raise SystemExit(f'unknown scenario {s}')
    if cmd not in ('cleanup', 'report') and not IMAGE:
        raise SystemExit('DS_IMAGE is not set')
    if cmd == 'prepare':
        prepare(s)
    elif cmd == 'start':
        start(s)
    elif cmd == 'wait':
        wait(s)
    elif cmd == 'check':
        check(s, sys.argv[3] if len(sys.argv) > 3 else 'first')
    elif cmd == 'restart':
        restart(s)
    elif cmd == 'report':
        sys.exit(report(s))
    elif cmd == 'cleanup':
        cleanup(s)
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
