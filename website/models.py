from django.conf import settings
from django.db import models


class Contact(models.Model):
    name = models.CharField(max_length=255, blank=True)
    email = models.EmailField()
    subject = models.CharField(max_length=255, null=True, blank=True)
    message = models.TextField()
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_date']

    def __str__(self):
        return '{} - {}'.format(self.name or 'unknown', self.email)


class Newsletter(models.Model):
    email = models.EmailField(unique=True)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return self.email

class Testimonial(models.Model):
    """One traveller's line in the carousel on the home page.

    The person is an account, not a string in the template: the name and the
    face come from that account's profile, and the text is written (and later
    edited) from the dashboard.  ``is_published`` is the moderation switch the
    comments already use - a fresh quote waits for an editor before it shows up.
    """

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='testimonials',
    )
    quote = models.TextField(max_length=400)
    is_published = models.BooleanField(default=False)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_date',)
        constraints = [
            # one story per person keeps the carousel from showing the same
            # face three times
            models.UniqueConstraint(
                fields=('author',), name='one_testimonial_per_author'
            ),
        ]
        verbose_name = 'testimonial'
        verbose_name_plural = 'testimonials'

    def __str__(self):
        return '{}: {}'.format(self.author_name, self.quote[:60])

    @property
    def author_name(self):
        """The name the quote is signed with, taken from the account."""
        return self.author.get_full_name() or self.author.username

    @property
    def avatar_url(self):
        """The author's profile picture, empty when they have not uploaded one."""
        profile = getattr(self.author, 'profile', None)
        if profile and profile.avatar:
            return profile.avatar.url
        return ''
