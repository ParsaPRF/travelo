"""Template values shared by every page."""

from django.conf import settings

from website.social import SOCIAL_LINKS


def social_links(request):
    """Expose the social URLs to base.html without hardcoding them there."""
    return {'social_links': SOCIAL_LINKS}


def seo(request):
    """The pieces every page needs for a search engine and for a share card.

    Views can override any of these by putting `seo_title`, `seo_description`,
    `seo_image`, `og_type`, `seo_canonical` or `robots` in their context.
    """
    site_url = request.build_absolute_uri('/')
    # the canonical url drops the query string: ?utm=... and ?page=2 are the
    # same page to a crawler, and the page itself says so
    canonical = request.build_absolute_uri(request.path)
    share = '{}blog/italy.jpg'.format(settings.MEDIA_URL)
    return {
        'seo': {
            'site_name': settings.SITE_NAME.title() if settings.SITE_NAME else 'Travelo',
            'site_url': site_url,
            'canonical': canonical,
            'description': settings.SITE_DESCRIPTION,
            'image': request.build_absolute_uri(share),
            'image_width': 1600,
            'image_height': 900,
        },
        'ga_id': settings.GOOGLE_ANALYTICS_ID,
        'has_ga': bool(settings.GOOGLE_ANALYTICS_ID),
    }
