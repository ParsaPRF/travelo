"""Send mail through the Gmail API instead of SMTP.

Some hosts block the outgoing SMTP ports, this VPS does, so 587 and 465 are not
an option. The API runs over https and works everywhere.

The credentials come from a Google Cloud OAuth client plus a refresh token
obtained once for the sending account. Set these in the environment (or `.env`)
and the backend switches on by itself, see the bottom of `travelo/settings.py`:

    GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN
    GMAIL_SENDER            optional, the From address when it is not the
                            account itself

Requests use urllib on purpose, adding a dependency for three POSTs is not worth
it.
"""
import base64
import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

TOKEN_URL = 'https://oauth2.googleapis.com/token'
SEND_URL = 'https://gmail.googleapis.com/gmail/v1/users/me/messages/send'


class GmailApiError(Exception):
    """The API answered with something other than a sent message."""


def access_token():
    """Trade the stored refresh token for a short lived access token."""
    payload = urllib.parse.urlencode({
        'client_id': settings.GOOGLE_CLIENT_ID,
        'client_secret': settings.GOOGLE_CLIENT_SECRET,
        'refresh_token': settings.GOOGLE_REFRESH_TOKEN,
        'grant_type': 'refresh_token',
    }).encode()

    request = urllib.request.Request(TOKEN_URL, data=payload, method='POST')
    with _open(request) as response:
        return json.load(response)['access_token']


def _open(request):
    try:
        return urllib.request.urlopen(request, timeout=settings.EMAIL_TIMEOUT)
    except urllib.error.HTTPError as error:
        try:
            reason = json.loads(error.read()).get('error')
        except (ValueError, AttributeError):
            reason = None
        if reason == 'invalid_grant':
            raise GmailApiError(
                'Gmail invalid_grant: renew consent with deploy/gmail_oauth.py --renew'
            ) from error
        raise GmailApiError(f'Mail API returned HTTP {error.code}') from error
    except urllib.error.URLError as error:
        raise GmailApiError(f'the mail API is unreachable: {error.reason}') from error


class GmailApiBackend(BaseEmailBackend):
    """A Django email backend, `send_messages` is all Django needs."""

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        sender = getattr(settings, 'GMAIL_SENDER', '') or None
        try:
            token = access_token()
        except GmailApiError:
            if self.fail_silently:
                return 0
            raise
        sent = 0

        for message in email_messages:
            if sender:
                message.from_email = sender
            raw = base64.urlsafe_b64encode(message.message().as_bytes()).decode()
            body = json.dumps({'raw': raw}).encode()

            request = urllib.request.Request(SEND_URL, data=body, method='POST')
            request.add_header('Authorization', f'Bearer {token}')
            request.add_header('Content-Type', 'application/json')

            try:
                with _open(request) as response:
                    json.load(response)
                sent += 1
            except GmailApiError:
                if not self.fail_silently:
                    raise

        return sent
