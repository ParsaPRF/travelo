from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import CustomUserCreationForm, EmailOrUsernameAuthenticationForm

User = get_user_model()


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
            user = form.save()
            login(request, user)
            messages.success(request, 'Welcome! Your account is ready.')
            return redirect('website:index')
    else:
        form = CustomUserCreationForm()

    return render(request, 'accounts/signup.html', {'form': form})