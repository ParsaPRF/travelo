from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .emails import send_signup_code
from .forms import CustomUserCreationForm, EmailCodeForm, EmailOrUsernameAuthenticationForm
from .models import CODE_TTL, PendingSignup
from .passwords import warnings_for

User = get_user_model()

# Bind the verification code to the pending signup in this session.
PENDING_SESSION_KEY = 'pending_signup_id'


def _pending_signup(request):
    """The pending signup of this browser, or None. Drops a dead id."""
    if not settings.ACCOUNT_EMAIL_VERIFICATION:
        request.session.pop(PENDING_SESSION_KEY, None)
        return None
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

        user_obj = User.objects.filter(email__iexact=identifier).order_by('id').first()
        username = user_obj.username if user_obj else identifier

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('website:index')

        # Someone may have started signing up before the mail policy changed.
        pending = (
            PendingSignup.objects.filter(email__iexact=identifier).first()
            or PendingSignup.objects.filter(username=identifier).first()
        )
        if pending is not None and pending.check_password(password):
            if not settings.ACCOUNT_EMAIL_VERIFICATION:
                return _finish_pending(request, pending)
            request.session[PENDING_SESSION_KEY] = pending.pk
            if pending.can_resend or pending.is_locked:
                code = _new_code(pending)
                _deliver(request, pending, code, resend=True)
            return redirect('accounts:verify_email')

        form.add_error(None, 'Username/email or password is not correct.')

    return render(request, 'accounts/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    return redirect('website:index')


def _start_verification(request, form):
    email = form.cleaned_data['email']
    PendingSignup.purge_stale()
    pending = PendingSignup.objects.filter(email__iexact=email).first()
    if pending is None:
        pending = PendingSignup(email=email)
    pending.username = form.cleaned_data['username']
    pending.set_password(form.cleaned_data['password1'])
    code = _new_code(pending)
    if _deliver(request, pending, code):
        messages.success(
            request,
            f'Your account is not created yet: enter the code we mailed '
            f'to {email} to finish it.',
        )
    return redirect('accounts:verify_email')


def _welcome(request, user):
    request.session.pop(PENDING_SESSION_KEY, None)
    login(request, user)
    messages.success(request, 'Welcome! Your account is ready.')
    return redirect('website:index')


def _finish_pending(request, pending):
    try:
        with transaction.atomic():
            if User.objects.filter(email__iexact=pending.email).exists():
                raise IntegrityError('Email already in use')
            user = pending.create_user()
            pending.delete()
    except IntegrityError:
        request.session.pop(PENDING_SESSION_KEY, None)
        messages.error(request, 'That username or email is already taken. Please sign up again.')
        return redirect('accounts:signup')

    return _welcome(request, user)


@transaction.atomic
def _create_account(form):
    user = form.save()
    PendingSignup.objects.filter(
        Q(username=user.username) | Q(email__iexact=user.email)
    ).delete()
    return user


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('website:index')

    form = CustomUserCreationForm(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        username = form.cleaned_data['username']
        email = form.cleaned_data['email']
        try:
            if settings.ACCOUNT_EMAIL_VERIFICATION:
                response = _start_verification(request, form)
            else:
                response = _welcome(request, _create_account(form))
        except IntegrityError:
            form.add_error(None, 'That username or email is already taken. Please try another.')
        else:
            for line in warnings_for(form.cleaned_data['password1'], username, email):
                messages.warning(request, line)
            return response

    return render(request, 'accounts/signup.html', {
        'form': form,
        'verify_email': settings.ACCOUNT_EMAIL_VERIFICATION,
    })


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
                return _finish_pending(request, pending)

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

    # Locked signups can request a replacement code immediately.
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
