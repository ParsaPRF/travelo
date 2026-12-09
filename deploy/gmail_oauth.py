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
    error = None


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        params = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        self.server.code = params.get('code', [None])[0]
        self.server.error = params.get('error', [None])[0]
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(b'<h2>Done, go back to the terminal.</h2>')

    def log_message(self, *args):
        pass


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 1

    client_id, client_secret = sys.argv[1], sys.argv[2]
    state = secrets.token_urlsafe(16)

    url = AUTH_URL + '?' + urllib.parse.urlencode({
        'client_id': client_id,
        'redirect_uri': REDIRECT_URI,
        'response_type': 'code',
        'scope': SCOPE,
        'access_type': 'offline',
        'prompt': 'consent',
        'state': state,
    })

    print('\nOpen this url if the browser does not open by itself:\n')
    print(url + '\n')
    try:
        webbrowser.open(url)
    except Exception:
        pass

    with Catcher(('localhost', PORT), Handler) as server:
        print(f'waiting for the redirect on {REDIRECT_URI} ...')
        server.handle_request()
        code, error = server.code, server.error

    if error or not code:
        print(f'google refused: {error or "no code came back"}')
        return 1

    payload = urllib.parse.urlencode({
        'code': code,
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

    print('\nPaste these into .env on the server:\n')
    print(f'GOOGLE_CLIENT_ID={client_id}')
    print(f'GOOGLE_CLIENT_SECRET={client_secret}')
    print(f'GOOGLE_REFRESH_TOKEN={refresh}')
    print('DEFAULT_FROM_EMAIL=<the gmail address>')
    return 0


if __name__ == '__main__':
    sys.exit(main())
