#!/usr/bin/env python3
"""One time OAuth flow for the Gmail API mail backend.

Run this on your own machine (it needs a browser), not on the server:

    python3 deploy/gmail_oauth.py CLIENT_ID CLIENT_SECRET

Before that, in https://console.cloud.google.com:

1. create a project, then APIs & Services > Library > enable "Gmail API"
2. APIs & Services > OAuth consent screen, External, add your own Google
   address as a test user
3. Credentials > Create credentials > OAuth client ID > Desktop app, and copy
   the client id and secret into the command above

The script prints the three lines to paste into the server's .env. It asks only
for the gmail.send scope, so it can send as you and nothing else.
"""
import base64
import hashlib
import os
from pathlib import Path
import tempfile
import time
import http.server
import json
import secrets
import sys
import urllib.parse
import urllib.request
import webbrowser

PORT = 8765
REDIRECT_URI = f'http://localhost:{PORT}/'
AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
SCOPE = 'https://www.googleapis.com/auth/gmail.send'


class Catcher(http.server.HTTPServer):
    code = None
    state = None
    error = None


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if not secrets.compare_digest(params.get('state', [''])[0].encode(), self.server.state.encode()):
            self.send_error(400)
            return
        self.server.code = params.get('code', [None])[0]
        self.server.error = params.get('error', [None])[0]
        self.send_response(200)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(b'<h2>Done, go back to the terminal.</h2>')

    def log_message(self, *args):
        pass


def main():
    renew = sys.argv[1:] == ['--renew']
    if renew:
        path = Path(__file__).resolve().parents[1] / '.env'
        original = path.read_text()
        if path.is_symlink() or path.stat().st_uid != os.geteuid():
            sys.exit('Run as the .env owner.')
        config = dict(line.split('=', 1) for line in original.splitlines() if '=' in line)
        client_id, client_secret = (config[k].strip().strip(chr(34)+chr(39))
                                    for k in ('GOOGLE_CLIENT_ID', 'GOOGLE_CLIENT_SECRET'))
    elif len(sys.argv) != 3:
        print(__doc__)
        return 1

    else:
        client_id, client_secret = sys.argv[1], sys.argv[2]
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    state = secrets.token_urlsafe(16)

    url = AUTH_URL + '?' + urllib.parse.urlencode({
        'client_id': client_id,
        'redirect_uri': REDIRECT_URI,
        'response_type': 'code',
        'scope': SCOPE,
        'access_type': 'offline',
        'prompt': 'consent',
        'state': state,
        'code_challenge': challenge,
        'code_challenge_method': 'S256',
    })

    with Catcher(('127.0.0.1', PORT), Handler) as server:
        server.state = state
        server.timeout = 1
        print('Open this URL in your browser:', url, sep=chr(10), flush=True)
        if not renew:
            webbrowser.open(url)
        deadline = time.monotonic() + 600
        while not (server.code or server.error) and time.monotonic() < deadline:
            server.handle_request()
        code, error = server.code, server.error

    if error or not code:
        print(f'google refused: {error or "no code came back"}')
        return 1

    payload = urllib.parse.urlencode({
        'code': code,
        'code_verifier': verifier,
        'client_id': client_id,
        'client_secret': client_secret,
        'redirect_uri': REDIRECT_URI,
        'grant_type': 'authorization_code',
    }).encode()

    with urllib.request.urlopen(TOKEN_URL, payload, timeout=30) as response:
        tokens = json.load(response)

    refresh = tokens.get('refresh_token')
    if not refresh:
        print('no refresh token came back, run it again (the consent screen only '
              'hands one out the first time)')
        return 1

    if renew:
        lines = original.splitlines()
        keys = [i for i, line in enumerate(lines)
                if line.partition('=')[0].strip() == 'GOOGLE_REFRESH_TOKEN']
        if len(keys) != 1 or len(refresh.splitlines()) != 1 or path.read_text() != original:
            sys.exit('Check .env for duplicate, missing or changed settings.')
        lines[keys[0]] = 'GOOGLE_REFRESH_TOKEN=' + refresh
        with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as f:
            f.write(chr(10).join(lines) + chr(10))
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, path)
        print('Refresh token updated. Restart Travelo.')
        return 0

    print('\nPaste these into .env on the server:\n')
    print(f'GOOGLE_CLIENT_ID={client_id}')
    print(f'GOOGLE_CLIENT_SECRET={client_secret}')
    print(f'GOOGLE_REFRESH_TOKEN={refresh}')
    print('DEFAULT_FROM_EMAIL=<the gmail address>')
    return 0


if __name__ == '__main__':
    sys.exit(main())
