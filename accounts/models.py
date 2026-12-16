"""Models of the accounts app.

Signing up is deliberately two steps. The form only stores a PendingSignup
with a hashed code; the User itself is created when that code comes back from
the mailbox. A half-finished signup is therefore not a User at all, which
keeps `is_active=False` accounts, half-owned usernames and "this email is
already registered" dead ends out of the picture.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.urls import reverse
from django.utils import timezone

CODE_LENGTH = 6
# long enough to switch to the mail and come back, short enough to not be a
# museum piece if the mailbox is read days later
CODE_TTL = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
# a 6 digit code with five tries per code; a new code needs the cooldown, so a
# script gets nowhere near the million possibilities
MAX_ATTEMPTS = 5


class PendingSignup(models.Model):
    """One unconfirmed signup, waiting for the code from its email."""

    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField(unique=True)
    # the password is hashed right away, the clear text never leaves the form
    password_hash = models.CharField(max_length=128)
    code_hash = models.CharField(max_length=128)
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ('-created_at',)
        verbose_name = 'pending signup'
        verbose_name_plural = 'pending signups'

    def __str__(self):
        return f'{self.username} <{self.email}>'

    def set_password(self, raw_password):
        self.password_hash = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password_hash)

    def issue_code(self):
        """Replace the code and return it in clear; it is only ever mailed."""
        code = f'{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}'
        now = timezone.now()
        self.code_hash = make_password(code)
        self.created_at = now
        self.expires_at = now + CODE_TTL
        self.attempts = 0
        return code

    def check_code(self, code):
        """True when `code` is the right one, counting the try either way."""
        self.attempts += 1
        self.save(update_fields=['attempts'])
        if self.is_expired or self.is_locked:
            return False
        return check_password((code or '').strip(), self.code_hash)

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_locked(self):
        return self.attempts >= MAX_ATTEMPTS

    @property
    def can_resend(self):
        return timezone.now() - self.created_at >= RESEND_COOLDOWN

    @property
    def resend_wait(self):
        """Seconds until another code may be sent."""
        wait = (self.created_at + RESEND_COOLDOWN - timezone.now()).total_seconds()
        return max(0, int(wait))

    def create_user(self):
        """Turn the pending row into a real, active account."""
        User = get_user_model()
        user = User(username=self.username, email=self.email, is_active=True)
        # the hash was made by set_password(), hashing it again would only
        # cost one more round of pbkdf2
        user.password = self.password_hash
        user.save()
        return user

    @classmethod
    def purge_stale(cls, after=timedelta(days=1)):
        """Drop abandoned signups, their codes expired long ago."""
        cls.objects.filter(created_at__lt=timezone.now() - after).delete()

def initials_for(user):
    """The two letters that stand in when someone has no profile picture."""
    first = (user.first_name or user.username or '?').strip()[:1]
    last = (user.last_name or '').strip()[:1]
    return (first + last).upper()


class Profile(models.Model):
    """The optional half of an account: how the person presents themselves.

    Kept apart from User so the signup stays short; the dashboard fills it in
    and the blog card can show a face next to the name.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile'
    )
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    bio = models.TextField(blank=True, max_length=500)
    location = models.CharField(max_length=120, blank=True)
    website = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'profile'
        verbose_name_plural = 'profiles'

    def __str__(self):
        return f'profile of {self.user.username}'

    @property
    def display_name(self):
        """The name a post or a reply is signed with."""
        return self.user.get_full_name() or self.user.username

    def get_absolute_url(self):
        """The public half of this profile: what a reader sees."""
        return reverse('blog:author', kwargs={'author_username': self.user.username})

    @property
    def initials(self):
        """Two letters for the round placeholder instead of a stock photo."""
        return initials_for(self.user)

    @property
    def completion(self):
        """Percentage of the fields that make a profile look finished."""
        parts = (
            self.user.first_name,
            self.user.last_name,
            self.user.email,
            self.avatar,
            self.bio,
            self.location,
            self.website,
        )
        return round(100 * sum(1 for part in parts if part) / len(parts))


class Follow(models.Model):
    """One person following another.

    A row is the whole follow, so unfollowing is deleting it; the unique
    constraint keeps a double click from making two.
    """

    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='following'
    )
    following = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='followers'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)
        constraints = [
            models.UniqueConstraint(
                fields=('follower', 'following'), name='unique_follow'
            )
        ]

    def __str__(self):
        return f'{self.follower.username} follows {self.following.username}'
