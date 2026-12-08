from django import forms
from captcha.fields import CaptchaField, CaptchaTextInput

from website.models import Contact, Newsletter


class ContactForm(forms.ModelForm):
    # the captcha widget draws the image and a plain text input, so the input
    # needs the bootstrap class itself or it shows up unstyled next to the image
    captcha = CaptchaField(
        # the default message is a bare "Invalid CAPTCHA", this one tells the
        # visitor what to do next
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
        # placeholders and autocomplete are set here so the template can just
        # print {{ form.field }} and still keep the value after a failed submit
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