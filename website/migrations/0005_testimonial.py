from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


# two of the quotes that used to live in templates/website/index.html, now
# attached to the accounts that already exist in the demo database (the third
# one named a person with no account, so it went with the template)
QUOTES = {
    'sara': (
        "Three days in Rome and I still think about the tiny pasta place near "
        "Campo de' Fiori. The itinerary here matched what we found on the ground."
    ),
    'mamad': (
        'I used the Bali guide for a solo trip and it saved me a lot of guessing. '
        'The beach notes were honest about the crowds, which I appreciated.'
    ),
}


def seed_testimonials(apps, schema_editor):
    Testimonial = apps.get_model('website', 'Testimonial')
    User = apps.get_model(*settings.AUTH_USER_MODEL.split('.'))
    for username, quote in QUOTES.items():
        author = User.objects.filter(username=username).first()
        if author is None:
            continue
        Testimonial.objects.update_or_create(
            author=author,
            defaults={'quote': quote, 'is_published': True},
        )


def unseed_testimonials(apps, schema_editor):
    Testimonial = apps.get_model('website', 'Testimonial')
    Testimonial.objects.filter(
        author__username__in=list(QUOTES)
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('website', '0004_disallow_private_paths'),
    ]

    operations = [
        migrations.CreateModel(
            name='Testimonial',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('quote', models.TextField(max_length=400)),
                ('is_published', models.BooleanField(default=False)),
                ('created_date', models.DateTimeField(auto_now_add=True)),
                ('updated_date', models.DateTimeField(auto_now=True)),
                ('author', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='testimonials',
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                'verbose_name': 'testimonial',
                'verbose_name_plural': 'testimonials',
                'ordering': ('-created_date',),
            },
        ),
        migrations.AddConstraint(
            model_name='testimonial',
            constraint=models.UniqueConstraint(
                fields=('author',), name='one_testimonial_per_author'
            ),
        ),
        migrations.RunPython(seed_testimonials, unseed_testimonials),
    ]
