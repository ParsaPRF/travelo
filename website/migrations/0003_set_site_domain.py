from django.conf import settings
from django.db import migrations


def set_site(apps, schema_editor):
    """Put the real domain in django_site.

    sitemap.xml, robots.txt and the password reset mail all read the domain
    from there, so example.com would send people to a link that goes nowhere.
    """
    Site = apps.get_model('sites', 'Site')
    site, _ = Site.objects.get_or_create(id=settings.SITE_ID)
    site.domain = settings.SITE_DOMAIN
    site.name = settings.SITE_NAME
    site.save()


def leave_alone(apps, schema_editor):
    # the row came from django.contrib.sites, nothing to undo here
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('website', '0002_newsletter_created_date'),
        ('sites', '0002_alter_domain_unique'),
    ]

    operations = [
        migrations.RunPython(set_site, leave_alone),
    ]