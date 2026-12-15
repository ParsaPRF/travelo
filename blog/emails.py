"""The one mail the blog sends: prove the address before the comment is kept."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.urls import reverse

logger = logging.getLogger(__name__)


def send_comment_confirmation(request, comment):
    """Mail the confirmation link. Returns True when the backend took it."""
    link = request.build_absolute_uri(
        reverse('blog:comment_confirm', kwargs={'token': comment.confirm_token})
    )
    context = {
        'name': comment.display_name,
        'post_title': comment.post.title,
        'post_url': request.build_absolute_uri(comment.post.get_absolute_url()),
        'message': comment.message,
        'link': link,
        'site_name': settings.SITE_NAME,
    }
    subject = render_to_string('blog/comment_confirm_subject.txt', context).strip()
    body = render_to_string('blog/comment_confirm_email.txt', context)

    try:
        send_mail(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            [comment.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception('could not mail the comment confirmation to %s', comment.email)
        return False
    return True
