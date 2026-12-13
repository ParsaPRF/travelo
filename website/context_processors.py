"""Template values shared by every page."""

from website.social import SOCIAL_LINKS


def social_links(request):
    """Expose the social URLs to base.html without hardcoding them there."""
    return {'social_links': SOCIAL_LINKS}
