"""Request and response handling for Travelo."""

from django.conf import settings
from django.http import Http404, HttpResponsePermanentRedirect
from django.views.defaults import page_not_found


class CanonicalHostMiddleware:
    """Send www.<host> to <host>, keeping the path and the query string."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.get_host()
        bare = host[4:] if host.startswith('www.') else ''
        if bare:
            target = '{}://{}{}'.format(request.scheme, bare, request.get_full_path())
            return HttpResponsePermanentRedirect(target)
        return self.get_response(request)


def development_404(get_response):
    """Show the site's 404 on runserver, where Django normally lists URL patterns."""
    def middleware(request):
        response = get_response(request)
        if (
            settings.DEBUG and response.status_code == 404
            and response.get('Content-Type', '').startswith('text/html')
            and not request.path_info.startswith((settings.STATIC_URL, settings.MEDIA_URL))
        ):
            return page_not_found(request, Http404())
        return response

    return middleware
