from django import forms
from captcha.fields import CaptchaField

from website.models import Contact, Newsletter


class ContactForm(forms.ModelForm):
    captcha = CaptchaField()

    class Meta:
        model = Contact
        # created_date and updated_date are filled in by the model
        fields = ['name', 'email', 'subject', 'message']

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        return name or 'unknown'


class NewsletterForm(forms.ModelForm):
    class Meta:
        model = Newsletter
        fields = ['email']

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if Newsletter.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('This email is already subscribed.')
        return email