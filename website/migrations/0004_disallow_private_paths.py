"""Keep robots out of the parts of the site that are only for people.

robots.txt is not security, it is a polite request, but the logins and the
admin are the addresses every scanner tries first. Asking the good crawlers to
skip them keeps them out of search results and out of the access log noise.
"""
from django.conf import settings
from django.db import migrations

# django-robots keeps the exclusions in the database; it renders them under the
# `User-agent: *` rule that already holds the empty "Disallow:" the site had.
PRIVATE_PATHS = [
    '/admin/',
    '/accounts/',
    '/summernote/',
    '/captcha/',
]


def add(apps, schema_editor):
    Url = apps.get_model('robots', 'Url')
    Rule = apps.get_model('robots', 'Rule')
    Site = apps.get_model('sites', 'Site')

    rule = Rule.objects.filter(robot='*').first()
    if rule is None:
        rule = Rule.objects.create(robot='*')
        site = Site.objects.filter(pk=settings.SITE_ID).first() or Site.objects.first()
        if site is not None:
            rule.sites.add(site)

    for path in PRIVATE_PATHS:
        url, _ = Url.objects.get_or_create(pattern=path)
        rule.disallowed.add(url)


def remove(apps, schema_editor):
    Url = apps.get_model('robots', 'Url')
    Rule = apps.get_model('robots', 'Rule')
    Url.objects.filter(pattern__in=PRIVATE_PATHS).delete()
    Rule.objects.filter(robot='*', disallowed__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0003_set_site_domain'),
        ('robots', '0002_alter_id_fields'),
        ('sites', '0002_alter_domain_unique'),
    ]

    operations = [
        migrations.RunPython(add, remove),
    ]
