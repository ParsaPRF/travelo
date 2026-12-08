from django import forms
from captcha.fields import CaptchaField, CaptchaTextInput

from website.models import Contact, Newsletter


class ContactForm(forms.ModelForm):
    # the captcha input is rendered by the widget, so it needs the class here
    captcha = CaptchaField(
        # friendlier than the default "Invalid CAPTCHA"
        error_messages={'invalid': 'That code did not match the image, please try again.'},
        widget=CaptchaTextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Code',
        })
    )

    class Meta:
        model = Contact
        # created_date and updated_date are filled in by the model
        fields = ['name', 'email', 'subject', 'message']
        # the template prints {{ form.field }} directly, so the attrs live here
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Your full name',
                'autocomplete': 'name',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'you@example.com',
                'autocomplete': 'email',
            }),
            'subject': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'What is this about?',
            }),
            'message': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Tell us a bit more about your trip or your question',
                'rows': 5,
            }),
        }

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