import logging

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .emails import send_signup_code
from .forms import CustomUserCreationForm, EmailCodeForm, EmailOrUsernameAuthenticationForm
from .models import CODE_TTL, PendingSignup
from .passwords import warnings_for

User = get_user_model()

# Which pending signup this browser is in the middle of. The code alone does
# not say whose it is, and signing up in two tabs must not confuse the two.
PENDING_SESSION_KEY = 'pending_signup_id'

logger = logging.getLogger(__name__)


def _pending_signup(request):
    """The pending signup of this browser, or None. Drops a dead id."""
    pk = request.session.get(PENDING_SESSION_KEY)
    if not pk:
        return None
    pending = PendingSignup.objects.filter(pk=pk).first()
    if pending is None:
        request.session.pop(PENDING_SESSION_KEY, None)
    return pending


def _new_code(pending):
    """Put a fresh code on the row and save it."""
    code = pending.issue_code()
    pending.save()
    return code


def _deliver(request, pending, code, *, resend=False):
    """Remember the row in the session and mail the code; True when sent."""
    request.session[PENDING_SESSION_KEY] = pending.pk
    sent = send_signup_code(pending, code)
    if sent and resend:
        messages.success(request, f'A new code is on its way to {pending.email}.')
    elif not sent:
        messages.error(
            request,
            f'We could not send mail to {pending.email}. Check the address and '
            'ask for another code in a minute.',
        )
    return sent


def login_view(request):
    if request.user.is_authenticated:
        return redirect('website:index')

    form = EmailOrUsernameAuthenticationForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        identifier = form.cleaned_data['identifier'].strip()
        password = form.cleaned_data['password']

        # people can log in with either their username or their email address
        user_obj = User.objects.filter(email__iexact=identifier).order_by('id').first()
        username = user_obj.username if user_obj else identifier

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('website:index')

        # An unconfirmed signup has no User row yet, so authenticate() says no.
        # If this is that person and the password is right, take them back to
        # the code instead of leaving them with a dead signup.
        pending = (
            PendingSignup.objects.filter(email__iexact=identifier).first()
            or PendingSignup.objects.filter(username=identifier).first()
        )
        if pending is not None and pending.check_password(password):
            request.session[PENDING_SESSION_KEY] = pending.pk
            if pending.can_resend or pending.is_locked:
                code = _new_code(pending)
                _deliver(request, pending, code, resend=True)
            else:
                messages.success(
                    request,
                    f'A code was mailed to {pending.email} a moment ago, it is '
                    'still valid.',
                )
            return redirect('accounts:verify_email')

        form.add_error(None, 'Username/email or password is not correct.')

    return render(request, 'accounts/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    return redirect('website:index')


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('website:index')

    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            email = form.cleaned_data['email']
            PendingSignup.purge_stale()

            # same address signed up before but never confirmed: update that
            # row instead of piling up a second one, the old code dies with it
            pending = PendingSignup.objects.filter(email__iexact=email).first()
            if pending is None:
                pending = PendingSignup(username=username, email=email)
            else:
                pending.username = username
            pending.set_password(form.cleaned_data['password1'])

            try:
                code = _new_code(pending)
            except IntegrityError:
                form.add_error(
                    'username', 'That username was taken a moment ago, pick another one.'
                )
                return render(request, 'accounts/signup.html', {'form': form})

            if _deliver(request, pending, code):
                messages.success(
                    request,
                    f'Your account is not created yet: enter the code we mailed '
                    f'to {email} to finish it.',
                )

            # a weak pick is advice, not a rejection; the code page shows it
            for line in warnings_for(form.cleaned_data['password1'], username, email):
                messages.warning(request, line)

            return redirect('accounts:verify_email')
    else:
        form = CustomUserCreationForm()

    return render(request, 'accounts/signup.html', {'form': form})


def verify_email_view(request):
    if request.user.is_authenticated:
        return redirect('website:index')

    pending = _pending_signup(request)
    if pending is None:
        messages.error(request, 'Start with the sign up form, there is no code to confirm.')
        return redirect('accounts:signup')

    if request.method == 'POST':
        form = EmailCodeForm(request.POST)
        if form.is_valid():
            if pending.check_code(form.cleaned_data['code']):
                try:
                    user = pending.create_user()
                except IntegrityError:
                    # the username or address was taken while they were away
                    pending.delete()
                    request.session.pop(PENDING_SESSION_KEY, None)
                    messages.error(
                        request,
                        'That username or email was taken in the meantime. Sign up '
                        'again with another one.',
                    )
                    return redirect('accounts:signup')

                pending.delete()
                request.session.pop(PENDING_SESSION_KEY, None)
                login(request, user)
                messages.success(
                    request, 'Welcome! Your email is confirmed and the account is ready.'
                )
                return redirect('website:index')

            if pending.is_expired:
                form.add_error('code', 'That code has expired, send a new one below.')
            elif pending.is_locked:
                form.add_error('code', 'Too many wrong codes, send a new one below.')
            else:
                form.add_error('code', 'That code is not right, check the mail again.')
    else:
        form = EmailCodeForm()

    return render(
        request,
        'accounts/verify_email.html',
        {
            'form': form,
            'pending': pending,
            'code_minutes': int(CODE_TTL.total_seconds() // 60),
        },
    )


@require_POST
def resend_code_view(request):
    if request.user.is_authenticated:
        return redirect('website:index')

    pending = _pending_signup(request)
    if pending is None:
        messages.error(request, 'Start with the sign up form, there is no code to resend.')
        return redirect('accounts:signup')

    # a locked row needs a new code right away, otherwise the person is stuck
    if not (pending.can_resend or pending.is_locked):
        messages.error(
            request,
            f'Wait {pending.resend_wait} seconds before asking for another code.',
        )
        return redirect('accounts:verify_email')

    code = _new_code(pending)
    _deliver(request, pending, code, resend=True)
    return redirect('accounts:verify_email')


@login_required
@require_POST
def follow_toggle(request, username):
    """Follow or unfollow the person behind a profile page.

    The page is a plain form post, so it also works with the keyboard and
    without JavaScript; the button says "Following" when the row exists.
    """
    from .models import Follow

    target = get_object_or_404(User, username=username)
    if target == request.user:
        messages.info(request, 'You cannot follow yourself.')
        return redirect(target.profile.get_absolute_url())

    follow = Follow.objects.filter(follower=request.user, following=target).first()
    if follow:
        follow.delete()
        messages.success(
            request, f'You stopped following {target.profile.display_name}.'
        )
    else:
        Follow.objects.create(follower=request.user, following=target)
        messages.success(
            request, f'You now follow {target.profile.display_name}.'
        )
    return redirect(target.profile.get_absolute_url())
