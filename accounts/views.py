from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required

from .forms import (
    CustomUserCreationForm,
    EmailOrUsernameAuthenticationForm,
    ForgotPasswordForm,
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
        username = form.cleaned_data["username"].strip()
        email = form.cleaned_data["email"].strip().lower()
        new_password = form.cleaned_data["new_password"]

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            form.add_error(None, "User not found.")
        else:
            if user.email.lower() != email:
                form.add_error(None, "Username and email do not match.")
            else:
                user.set_password(new_password)
                user.save()
                messages.success(request, "Password changed successfully.")
                return redirect('/')

    return render(request, "accounts/forgot_password.html", {"form": form})
