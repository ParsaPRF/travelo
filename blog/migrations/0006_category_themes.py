"""Countries become a corner of the blog, not the whole of it.

The categories were just place names, so a reader could sort by country and
nothing else. A story about a visa, a rent, a first month somewhere or a
weekend by the sea is what the site is actually about, so the categories get
themes on top, and the countries move under "Destinations" as their children.
"""

from django.db import migrations

# parent: the broad theme, children: what a writer really picks
THEMES = {
    'Destinations': [],
    'Moving abroad': [
        'Visas & residency',
        'Cost of living',
        'First 90 days',
        'Moving with family',
    ],
    'Study & work': [
        'Study abroad',
        'Work abroad',
        'Remote work',
    ],
    'Travel styles': [
        'City breaks',
        'Beach escapes',
        'Mountain treks',
        'Food & culture',
        'Budget travel',
    ],
}

COUNTRIES = (
    'America', 'Australia', 'Brazil', 'Iceland', 'Indonesia', 'Iran',
    'Italy', 'Maldives', 'Nepal', 'Switzerland',
)

# the flat categories that already existed and now belong to a theme: their
# posts move, then the old row goes, so nothing is orphaned
MERGE = {
    'beach': 'Beach escapes',
    'Food': 'Food & culture',
    'Slow travel': 'Travel styles',
}


def forwards(apps, schema_editor):
    Category = apps.get_model('blog', 'Category')

    parents = {}
    for name, children in THEMES.items():
        parent, _ = Category.objects.get_or_create(name=name, parent=None)
        parents[name] = parent
        for child_name in children:
            Category.objects.get_or_create(name=child_name, parent=parent)

    destinations = parents['Destinations']
    for name in COUNTRIES:
        # only the flat, existing rows move; a country someone already nested
        # somewhere else is left alone
        Category.objects.filter(name=name, parent__isnull=True).update(
            parent=destinations
        )

    Post = apps.get_model('blog', 'Post')
    through = Post._meta.get_field('category').remote_field.through
    for source_name, target_name in MERGE.items():
        source = Category.objects.filter(name=source_name, parent__isnull=True).first()
        target = Category.objects.filter(name=target_name).first()
        if source is None or target is None:
            continue
        for link in through.objects.filter(category=source):
            through.objects.get_or_create(post_id=link.post_id, category=target)
        through.objects.filter(category=source).delete()
        source.delete()


def backwards(apps, schema_editor):
    Category = apps.get_model('blog', 'Category')
    # put the countries back at the top and drop the themes we invented
    Category.objects.filter(parent__name='Destinations').update(parent=None)
    # the merged categories get their old, empty rows back
    for source_name in MERGE:
        Category.objects.get_or_create(name=source_name, parent=None)
    for name in THEMES:
        Category.objects.filter(name=name, parent__isnull=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('blog', '0005_alter_category_options_category_parent_and_more'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
