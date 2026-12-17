"""One host, one URL: everything else is a redirect.

The site answers on both `theparsafatholahi.ir` and `www.theparsafatholahi.ir`
because nginx serves the same server block for both. Two hosts for the same
pages split the ranking signals and make the canonical tag a suggestion instead
of a fact, so the app puts a 301 in front of the second one.
"""

from django.http import HttpResponsePermanentRedirect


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
