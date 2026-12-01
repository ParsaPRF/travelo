from django.contrib import messages
from django.shortcuts import redirect, render

from website.forms import ContactForm, NewsletterForm


def index_view(request):
    return render(request, 'website/index.html')


def about_view(request):
    return render(request, 'website/about.html')


def contact_view(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your message was sent, thanks!')
            return redirect('website:contact')
        messages.error(request, 'Your message was not sent, please check the form.')
    else:
        form = ContactForm()

    return render(request, 'website/contact.html', {'form': form})


def newsletter_view(request):
    if request.method == 'POST':
        form = NewsletterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'You are subscribed now.')
        else:
            messages.error(request, 'That email could not be subscribed.')

    # a plain GET (or a direct visit) just goes back home instead of crashing
    return redirect('website:index')