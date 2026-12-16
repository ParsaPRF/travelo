"""Forms behind the dashboard pages."""
import os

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

# the cover of a post is a picture, not a place to park a PDF or a script
MAX_COVER_MB = 5
ALLOWED_COVER_TYPES = ('image/jpeg', 'image/png', 'image/webp', 'image/gif')
ALLOWED_COVER_FORMATS = ('JPEG', 'PNG', 'WEBP', 'GIF')
ALLOWED_COVER_SUFFIXES = ('.jpg', '.jpeg', '.png', '.webp', '.gif')
# what the file picker offers, and what a drag and drop accepts
COVER_ACCEPT = ','.join(ALLOWED_COVER_TYPES)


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


def category_groups():
    """The category checkboxes, grouped under their parent.

    Countries live under "Destinations", the rest are themes of their own, so
    the writer picks "what happened" first and the place second.
    """
    groups = []
    parents = (
        # distinct() because filtering on the children join repeats the parent
        Category.objects.filter(parent__isnull=True, children__isnull=False)
        .distinct()
        .prefetch_related('children')
        .order_by('name')
    )
    for parent in parents:
        groups.append({
            'name': parent.name,
            'parent': parent,
            'items': [
                {'pk': child.pk, 'name': child.name}
                for child in parent.children.all().order_by('name')
            ],
        })
    # a category that is nobody's child and has no children of its own
    loose = [
        {'pk': category.pk, 'name': category.name}
        for category in Category.objects.filter(
            parent__isnull=True, children__isnull=True
        ).order_by('name')
    ]
    if loose:
        groups.append({'name': 'Other', 'parent': None, 'items': loose})
    return groups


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
    is_private = forms.BooleanField(
        label='Private',
        required=False,
        help_text='Live, but only you can open it. Readers get a 404.',
    )
    publish_at = forms.DateTimeField(
        label='Publish at',
        required=False,
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(
            attrs={'type': 'datetime-local'},
            format='%Y-%m-%dT%H:%M',
        ),
        help_text='Leave empty to publish now. A future date keeps it scheduled.',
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
            'is_private',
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
        # show the stored publish time in the browser's clock, not in UTC
        if self.instance.pk and self.instance.published_date:
            stored = timezone.localtime(self.instance.published_date).strftime(
                '%Y-%m-%dT%H:%M'
            )
            self.fields['publish_at'].initial = stored
            self.initial['publish_at'] = stored
        self.category_groups = category_groups()

    def tag_names(self):
        """The tags as plain names: the chip box keeps the real field hidden."""
        if self.is_bound:
            raw = self.data.get(self.add_prefix('tags')) or ''
            names = str(raw).split(',')
        else:
            # an edit brings a list of Tag objects, a new post brings nothing
            value = self['tags'].value() or []
            names = [getattr(tag, 'name', tag) for tag in value]
        return [str(name).strip() for name in names if str(name).strip()]

    def tags_csv(self):
        """The hidden field's value: the tags the way taggit reads them back."""
        return ', '.join(self.tag_names())

    def clean_tags(self):
        """'Red Sea' and 'red sea' are one tag, the way the box treats them."""
        # keep the order they were typed in, taggit's parse sorts them
        names = self.tag_names() if self.is_bound else (
            self.cleaned_data.get('tags') or []
        )
        seen = set()
        kept = []
        for name in names:
            name = str(name).strip()
            key = name.casefold()
            if not name or key in seen:
                continue
            seen.add(key)
            kept.append(name)
        return kept

    def clean_image(self):
        """Only a real picture, in one of the four formats the site shows."""
        image = self.cleaned_data.get('image')
        # False means "drop the current cover", None means nothing chosen
        if not image or image is False:
            return image
        if image.size > MAX_COVER_MB * 1024 * 1024:
            raise ValidationError(
                f'That picture is larger than {MAX_COVER_MB} MB.'
            )
        content_type = getattr(image, 'content_type', '')
        if content_type and content_type not in ALLOWED_COVER_TYPES:
            raise ValidationError('Use a JPEG, PNG, WebP or GIF picture.')
        suffix = os.path.splitext(image.name)[1].lower()
        if suffix not in ALLOWED_COVER_SUFFIXES:
            raise ValidationError('The file has to end in .jpg, .png, .webp or .gif.')
        # the form's ImageField already opened it with Pillow; this is the
        # format it actually found, which the browser can lie about
        picture = getattr(image, 'image', None)
        picture_format = getattr(picture, 'format', None)
        if picture_format and picture_format.upper() not in ALLOWED_COVER_FORMATS:
            raise ValidationError('Use a JPEG, PNG, WebP or GIF picture.')
        return image

    def save(self, commit=True):
        post = super().save(commit=False)
        when = self.cleaned_data.get('publish_at')
        if self.cleaned_data.get('status'):
            if when is not None:
                # an explicit time wins: it can be now, or a schedule for later
                post.published_date = when
            elif post.published_date is None:
                # first publish: stamp the date, a later edit keeps it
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
