"""Advice about a weak password that must not block a signup.

Django's validators raise, and a person who picked a password that only
resembles their username is not helped by a form that says no. The signup
keeps a hard rule for the length and mails the rest as warnings, which the
next page shows as alerts at the top right.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    NumericPasswordValidator,
    UserAttributeSimilarityValidator,
)
from django.core.exceptions import ValidationError

# The order matters: the similarity one is the case people run into, it
# should read first when more than one matches.
WARNINGS = (
    (
        UserAttributeSimilarityValidator(),
        'Your password looks a lot like your username or email. It works, '
        'but a longer one that has nothing to do with your name is safer.',
    ),
    (
        NumericPasswordValidator(),
        'Your password is only digits. It is easy to guess, mixing in a few '
        'letters makes it stronger.',
    ),
    (
        CommonPasswordValidator(),
        'Your password is a common one that shows up in leaked lists. It is '
        'saved, but consider changing it later from your dashboard.',
    ),
)


def warnings_for(password, username='', email=''):
    """Return a line per weak spot in `password`, never an error."""
    if not password:
        return []

    # a real (unsaved) user, because the similarity validator reads
    # `user._meta` to name the field it complained about
    candidate = get_user_model()(username=username or '', email=email or '')

    lines = []
    for validator, line in WARNINGS:
        try:
            validator.validate(password, candidate)
        except ValidationError:
            lines.append(line)
    return lines
