"""Every User gets a Profile the moment it is created.

Old rows get theirs from the data migration, so `user.profile` is safe to
read in templates without a get_or_create dance on every page.
"""
from django.db.models.signals import post_save
from django.dispatch import receiver

from django.contrib.auth import get_user_model

from .models import Profile

User = get_user_model()


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)
