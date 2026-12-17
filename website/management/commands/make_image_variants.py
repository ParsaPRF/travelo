"""Draw the small copies of the covers and avatars (see website/images.py).

Run it after `seed_community`/`seed_demo`, after someone uploads a picture, and
on deploy. It is idempotent: a variant that already exists is left alone, and
`--force` redraws it (after the original has been replaced).
"""

from django.core.management.base import BaseCommand

from accounts.models import Profile
from blog.models import Post
from website import images


class Command(BaseCommand):
    help = 'Make the small versions of the blog covers and the avatars.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='Redraw the variants that already exist.',
        )

    def handle(self, *args, **options):
        force = options['force']
        made = 0

        made += self.walk(
            Post.objects.exclude(image='').exclude(image__isnull=True),
            'image',
            images.COVER_WIDTHS,
            force,
        )
        made += self.walk(
            Profile.objects.exclude(avatar='').exclude(avatar__isnull=True),
            'avatar',
            images.AVATAR_WIDTHS,
            force,
        )

        self.stdout.write(self.style.SUCCESS(
            'make_image_variants: {} copies drawn'.format(made)
        ))

    def walk(self, rows, field, widths, force):
        made = 0
        for row in rows.only(field):
            picture = getattr(row, field)
            name = picture.name
            if not name:
                continue
            for width in widths:
                if not force and images.variant_url(name, width):
                    continue
                try:
                    if images.make_variant(name, width):
                        made += 1
                except (FileNotFoundError, ValueError):
                    # the row points at a file that is gone: nothing to draw
                    continue
        return made
