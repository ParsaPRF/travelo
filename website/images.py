"""Small variants of the pictures people upload.

A cover photo arrives at 1600px wide and a phone draws it inside a card of
400px: sending the whole file costs the reader three times the bytes for a
picture they cannot see in more detail. The same is true of an avatar drawn at
22px.

So every picture gets a few widths next to the original, named
`<stem>.w<width>.jpg`, made once by `manage.py make_image_variants` and reused
after that. The templates ask for a `srcset` and the browser picks the one it
needs; a browser that does not understand `srcset` still gets the original.
"""

import os

from django.conf import settings
from django.core.files.storage import default_storage
from PIL import Image

# what a cover is shown at: a card, a wide card, a reading column
COVER_WIDTHS = (400, 800, 1200)
# what an avatar is shown at: a name next to a comment, a header, a big circle
AVATAR_WIDTHS = (96, 192)

# the widths a template may ask for, used to keep the filter honest
KNOWN_WIDTHS = COVER_WIDTHS + AVATAR_WIDTHS


def variant_name(name, width):
    """`blog/italy.jpg` + 400 -> `blog/italy_400.jpg`."""
    stem, extension = os.path.splitext(name)
    return '{}.w{}{}'.format(stem, width, extension or '.jpg')


def variant_url(name, width):
    """The url of a variant, or '' when it has not been made."""
    candidate = variant_name(name, width)
    if not default_storage.exists(candidate):
        return ''
    return default_storage.url(candidate)


def make_variant(name, width, quality=82):
    """Draw one resized copy next to the original. Returns True when it exists.

    The picture is never enlarged: asking for a width wider than the original
    would spend bytes on interpolation.
    """
    source_path = default_storage.path(name)
    with Image.open(source_path) as picture:
        if picture.width <= width:
            return False
        if picture.mode not in ('RGB', 'L'):
            picture = picture.convert('RGB')
        height = round(picture.height * width / picture.width)
        resized = picture.resize((width, height), Image.LANCZOS)
        resized.save(
            default_storage.path(variant_name(name, width)),
            format='JPEG',
            quality=quality,
            optimize=True,
            progressive=True,
        )
    return True


def srcset_for(name, widths):
    """`blog/italy.jpg` -> '/media/blog/italy_400.jpg 400w, ... 800w'.

    Only the variants that exist are listed, so a picture uploaded a minute ago
    still renders; a browser then falls back to the `src` of the tag.
    """
    parts = []
    for width in widths:
        url = variant_url(name, width)
        if url:
            parts.append('{} {}w'.format(url, width))
    return ', '.join(parts)


def known_widths_for(name):
    """The widths that make sense for this picture, by the folder it is in."""
    if os.path.dirname(name) == 'avatars':
        return AVATAR_WIDTHS
    return COVER_WIDTHS
