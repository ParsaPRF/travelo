"""Forms behind the dashboard pages."""
from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from django_summernote.widgets import SummernoteWidget

from accounts.models import Profile
from blog.models import Category, CommentReply, Post
from website.models import Testimonial

# a face, not a photo dump: the dashboard says no politely instead of
# filling the disk with 40MB uploads
MAX_AVATAR_MB = 3
ALLOWED_AVATAR_TYPES = ('image/jpeg', 'image/png', 'image/webp', 'image/gif')


class ProfileForm(forms.ModelForm):
    """The user row and the profile row edited together."""

    first_name = forms.CharField(label='First name', max_length=150, required=False)
    last_name = forms.CharField(label='Last name', max_length=150, required=False)
    email = forms.EmailField(label='Email', required=True)

    class Meta:
        model = Profile
        fields = ('avatar', 'bio', 'location', 'website')
        widgets = {
            'bio': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'A line or two about you and the way you travel.',
            }),
            'location': forms.TextInput(attrs={'placeholder': 'City or country'}),
            'website': forms.URLInput(attrs={'placeholder': 'https://'}),
        }

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields['first_name'].initial = user.first_name
        self.fields['last_name'].initial = user.last_name
        self.fields['email'].initial = user.email
        self.fields['bio'].widget.attrs.setdefault('maxlength', 500)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        taken = User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists()
        if taken:
            raise ValidationError('This email is already used by another account.')
        return email

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        # False means "remove the current one", None means "nothing chosen"
        if avatar is False or avatar is None:
            return avatar
        if avatar.size > MAX_AVATAR_MB * 1024 * 1024:
            raise ValidationError(f'That image is larger than {MAX_AVATAR_MB} MB.')
        content_type = getattr(avatar, 'content_type', '')
        if content_type and content_type not in ALLOWED_AVATAR_TYPES:
            raise ValidationError('Use a JPEG, PNG, WebP or GIF image.')
        return avatar

    def save(self, commit=True):
        profile = super().save(commit=False)
        if commit:
            profile.save()
            self._save_user()
        return profile

    def _save_user(self):
        user = self.user
        user.first_name = self.cleaned_data['first_name'].strip()
        user.last_name = self.cleaned_data['last_name'].strip()
        user.email = self.cleaned_data['email']
        user.save(update_fields=['first_name', 'last_name', 'email'])


class PostForm(forms.ModelForm):
    """Write and edit a post without the admin site."""

    content = forms.CharField(widget=SummernoteWidget())
    category = forms.ModelMultipleChoiceField(
        queryset=Category.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Categories',
    )
    status = forms.BooleanField(
        label='Published',
        required=False,
        help_text='Off saves it as a draft only you can see.',
    )

    class Meta:
        model = Post
        fields = (
            'title',
            'image',
            'content',
            'category',
            'tags',
            'status',
            'login_require',
        )
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'Where did you go?'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['image'].required = False
        self.fields['login_require'].label = 'Only logged in readers'
        self.fields['login_require'].help_text = (
            'The post is visible on the blog but the body asks for a login.'
        )
        # a new post starts published, the form is behind the login already
        if self.instance.pk is None and not self.is_bound:
            self.fields['status'].initial = True

    def save(self, commit=True):
        post = super().save(commit=False)
        if self.cleaned_data.get('status'):
            # publishing now: first publish stamps the date, a later edit keeps it
            if post.published_date is None:
                post.published_date = timezone.now()
        else:
            post.published_date = None
        if commit:
            post.save()
            self.save_m2m()
        return post


class ReplyForm(forms.ModelForm):
    """The author's answer under a comment."""

    class Meta:
        model = CommentReply
        fields = ('message',)
        widgets = {
            'message': forms.Textarea(attrs={
                'rows': 3,
                'maxlength': 1000,
                'placeholder': 'Write an answer to this comment...',
            }),
        }

    def clean_message(self):
        message = (self.cleaned_data.get('message') or '').strip()
        if not message:
            raise ValidationError('Write something first.')
        return message


class TestimonialForm(forms.ModelForm):
    """The quote that appears in the home page carousel, written by its author."""

    class Meta:
        model = Testimonial
        fields = ('quote',)
        labels = {'quote': 'Your testimonial'}
        widgets = {
            'quote': forms.Textarea(attrs={
                'rows': 4,
                'maxlength': 400,
                'placeholder': 'What did the guide get right on your trip?',
            }),
        }
        help_texts = {
            'quote': 'A sentence or two. An editor reads it before it shows up '
                     'on the home page.',
        }
