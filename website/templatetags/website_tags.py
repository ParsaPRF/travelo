from django import template
from django.conf import settings

from website import images

register = template.Library()


@register.simple_tag
def footer_destinations(limit=6):
    # same categories the home page shows
    from website.views import destination_cards
    return destination_cards(limit)


@register.filter
def srcset(picture, widths=''):
    """The srcset of a picture, listing only the variants that were made.

    `picture` is an ImageFieldFile or the url the templates already print
    (`post.image_url`); a picture without variants returns '' and the browser
    keeps the plain `src`.

    `widths` is optional, e.g. `srcset:"400,800"` on a picture that is always
    shown small.
    """
    name = getattr(picture, 'name', '')
    url = picture if isinstance(picture, str) else ''
    if url:
        prefix = settings.MEDIA_URL
        if not url.startswith(prefix):
            return ''
        name = url[len(prefix):]
    if not name:
        return ''
    if widths:
        chosen = [int(width) for width in str(widths).split(',') if width.strip().isdigit()]
    else:
        chosen = images.known_widths_for(name)
    return images.srcset_for(name, chosen)
