import random
import string

from django.contrib import messages
from django.conf import settings
from django.contrib.auth import get_user_model
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail

from .forms import (
    CustomUserCreationForm,
    EmailOrUsernameAuthenticationForm,
    ForgotPasswordForm,
    VerifyCodeForm,
)

User = get_user_model()


def login_view(request):
    if request.user.is_authenticated:
        return redirect('/')

    form = EmailOrUsernameAuthenticationForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        identifier = form.cleaned_data["identifier"].strip()
        password = form.cleaned_data["password"]

        user_obj = User.objects.filter(email__iexact=identifier).first()
        username = user_obj.username if user_obj else identifier

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('/')

        form.add_error(None, "your information isn't correct")

    return render(request, "accounts/login.html", {"form": form})


@login_required
def logout_view(request):
    logout(request)
    return redirect('/')


def signup_view(request):
    if request.user.is_authenticated:
        return redirect('/')
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('/')
    else:
        form = CustomUserCreationForm()
    return render(request, 'accounts/signup.html', {'form': form})


def forgot_password_view(request):
    if request.user.is_authenticated:
        return redirect('/')

    form = ForgotPasswordForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            form.add_error(None, "No account found with this email.")
        else:
            code = ''.join(random.choices(string.digits, k=6))
            request.session['reset_code'] = code
            request.session['reset_user_id'] = user.id

            send_mail(
                subject='Password Reset Code - Travelo',
                message=f'Your verification code is: {code}\n\nThis code expires in 10 minutes.',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )

            messages.success(request, f"Verification code sent to {user.email}")
            return redirect('accounts:verify_code')

    return render(request, "accounts/forgot_password.html", {"form": form})


def verify_code_view(request):
    if request.user.is_authenticated:
        return redirect('/')

    if 'reset_code' not in request.session:
        return redirect('accounts:forgot_password')

    form = VerifyCodeForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        code = form.cleaned_data["code"].strip()
        new_password = form.cleaned_data["new_password"]

        session_code = request.session.get('reset_code')
        user_id = request.session.get('reset_user_id')

        if code == session_code:
            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                form.add_error(None, "User not found.")
            else:
                user.set_password(new_password)
                user.save()

                del request.session['reset_code']
                del request.session['reset_user_id']

                messages.success(request, "Password changed successfully. Please login.")
                return redirect('accounts:login')
        else:
            form.add_error(None, "Invalid verification code.")

    return render(request, "accounts/verify_code.html", {"form": form})
