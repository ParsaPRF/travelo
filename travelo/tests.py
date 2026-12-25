"""Tests for the Gmail API mail backend.

The point of this backend is that it talks https instead of smtp, so the tests
fake the two calls it makes and check what would have gone over the wire. No
network, no credentials.
"""
import base64
import json
import urllib.parse
from unittest import mock

from django.core.mail import EmailMessage
from django.test import SimpleTestCase, override_settings

from travelo import email_backend


class FakeResponse:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode()

    def read(self):
        return self.body

    def json(self):
        return json.loads(self.body)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@override_settings(
    EMAIL_BACKEND='travelo.email_backend.GmailApiBackend',
    EMAIL_TIMEOUT=15,
    GOOGLE_CLIENT_ID='client-id',
    GOOGLE_CLIENT_SECRET='client-secret',
    GOOGLE_REFRESH_TOKEN='refresh-token',
    GMAIL_SENDER='',
)
class GmailApiBackendTests(SimpleTestCase):
    def setUp(self):
        self.requests = []

        def fake_open(request):
            self.requests.append(request)
            if request.full_url == email_backend.TOKEN_URL:
                return FakeResponse({'access_token': 'access-token'})
            return FakeResponse({'id': 'message-id'})

        self.original_open = email_backend._open
        patcher = mock.patch.object(email_backend, '_open', fake_open)
        patcher.start()
        self.addCleanup(patcher.stop)

    def sent_message(self, message):
        """The MIME bytes of the message that reached the send endpoint."""
        send = [r for r in self.requests if r.full_url == email_backend.SEND_URL][0]
        raw = json.loads(send.data)['raw']
        return base64.urlsafe_b64decode(raw).decode()

    def test_refresh_token_is_exchanged_for_an_access_token(self):
        email_backend.access_token()

        token_request = self.requests[0]
        form = urllib.parse.parse_qs(token_request.data.decode())
        self.assertEqual(token_request.full_url, email_backend.TOKEN_URL)
        self.assertEqual(form['grant_type'], ['refresh_token'])
        self.assertEqual(form['refresh_token'], ['refresh-token'])
        self.assertEqual(form['client_id'], ['client-id'])

    def test_message_goes_to_the_send_endpoint_with_a_bearer_token(self):
        backend = email_backend.GmailApiBackend()
        sent = backend.send_messages([
            EmailMessage('Reset your password', 'open this link', 'no-reply@localhost', ['sara@example.com']),
        ])

        self.assertEqual(sent, 1)
        send = [r for r in self.requests if r.full_url == email_backend.SEND_URL][0]
        self.assertEqual(send.get_header('Authorization'), 'Bearer access-token')
        self.assertEqual(send.get_header('Content-type'), 'application/json')

        raw = self.sent_message(None)
        self.assertIn('To: sara@example.com', raw)
        self.assertIn('Subject: Reset your password', raw)

    @override_settings(GMAIL_SENDER='no-reply@theparsafatholahi.ir')
    def test_sender_alias_replaces_the_from_header(self):
        email_backend.GmailApiBackend().send_messages([
            EmailMessage('Hi', 'body', 'whatever@localhost', ['sara@example.com']),
        ])

        self.assertIn('From: no-reply@theparsafatholahi.ir', self.sent_message(None))
        self.assertNotIn('whatever@localhost', self.sent_message(None))

    def test_a_failure_is_raised_unless_fail_silently(self):
        def broken(request):
            return FakeResponse({'access_token': 'access-token'}) if 'oauth2' in request.full_url \
                else (_ for _ in ()).throw(email_backend.GmailApiError('boom'))

        with mock.patch.object(email_backend, '_open', broken):
            with self.assertRaises(email_backend.GmailApiError):
                email_backend.GmailApiBackend().send_messages([
                    EmailMessage('Hi', 'body', 'a@b.c', ['sara@example.com']),
                ])

            quiet = email_backend.GmailApiBackend(fail_silently=True)
            self.assertEqual(quiet.send_messages([
                EmailMessage('Hi', 'body', 'a@b.c', ['sara@example.com']),
            ]), 0)

    def test_nothing_to_send_makes_no_request(self):
        self.assertEqual(email_backend.GmailApiBackend().send_messages([]), 0)
        self.assertEqual(self.requests, [])

    def test_revoked_grant_has_actionable_error_without_provider_response(self):
        import io
        from urllib.error import HTTPError

        error = HTTPError(email_backend.TOKEN_URL, 400, 'Bad Request', {},
                          io.BytesIO(b'{"error":"invalid_grant","detail":"private"}'))
        with mock.patch.object(email_backend, '_open', self.original_open), \
                mock.patch('urllib.request.urlopen', side_effect=error):
            with self.assertRaisesRegex(email_backend.GmailApiError, 'invalid_grant') as caught:
                email_backend.access_token()
        self.assertNotIn('private', str(caught.exception))

    def test_silent_failure_during_token_refresh(self):
        with mock.patch.object(email_backend, 'access_token',
                               side_effect=email_backend.GmailApiError('invalid_grant')):
            backend = email_backend.GmailApiBackend(fail_silently=True)
            self.assertEqual(backend.send_messages([EmailMessage('Hi')]), 0)
