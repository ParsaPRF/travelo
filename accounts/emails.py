"""The mail the accounts app sends, kept out of the views so the views stay
readable and the templates are the only place with the wording."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from .models import CODE_TTL

logger = logging.getLogger(__name__)


def send_signup_code(pending, code):
    """Mail `code` to the address of an unconfirmed signup.

    Returns True when the backend accepted it. A broken mail setup must not
    turn into a 500 on the signup page, the caller shows a message instead and
    the person can ask for another code.
    """
    context = {
        'username': pending.username,
        'code': code,
        'site_name': settings.SITE_NAME,
        'expires_minutes': int(CODE_TTL.total_seconds() // 60),
    }
    subject = render_to_string('accounts/signup_code_subject.txt', context).strip()
    body = render_to_string('accounts/signup_code_email.txt', context)

    try:
        send_mail(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [pending.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception('could not mail the signup code to %s', pending.email)
        return False
    return True
