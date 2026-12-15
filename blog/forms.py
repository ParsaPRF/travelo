"""The comment form has two shapes.

A signed in reader writes the text and picks the stars - the name and the face
of the comment come from the account, like the comment box on YouTube. A
visitor still writes a name and an email, and has to prove the address before
the comment is stored as a real one; if that email belongs to an account, the
comment ends up attached to it and shows the account's name instead.
"""
from django import forms

from blog.models import Comment, STAR_CHOICES


class CommentForm(forms.ModelForm):
    stars = forms.TypedChoiceField(
        label='Your rating',
        choices=STAR_CHOICES,
        coerce=int,
        required=True,
        error_messages={'required': 'Pick a rating from one to five stars.'},
    )

    class Meta:
        model = Comment
        # stars is declared above, and still has to be listed here:
        # construct_instance only copies the fields named in Meta.fields
        fields = ['name', 'email', 'subject', 'message', 'stars']

    def __init__(self, *args, **kwargs):
        self.post = kwargs.pop('post', None)
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user and self.user.is_authenticated:
            # only a comment and the stars: everything else is on the account
            for field in ('name', 'email', 'subject'):
                self.fields.pop(field)
            self.fields['message'].label = 'Your comment'
            self.fields['message'].widget.attrs.update({
                'rows': 4,
                'placeholder': 'Share what you think about this story',
            })
        else:
            self.fields['email'].required = True
            self.fields['name'].required = True
            self.fields['name'].label = 'Your name'
            self.fields['email'].label = 'Email'
            self.fields['message'].label = 'Message'

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        return name or 'unknown'

    def clean_subject(self):
        return (self.cleaned_data.get('subject') or '').strip()

    def clean_message(self):
        message = (self.cleaned_data.get('message') or '').strip()
        if not message:
            raise forms.ValidationError('Write something first.')
        return message

    @property
    def is_signed_in(self):
        return bool(self.user and self.user.is_authenticated)
