from django import forms

from blog.models import Comment


class CommentForm(forms.ModelForm):
    # both are optional in the template, name defaults to "unknown"
    name = forms.CharField(max_length=255, required=False)
    subject = forms.CharField(max_length=255, required=False)

    class Meta:
        model = Comment
        fields = ['name', 'email', 'subject', 'message']

    def __init__(self, *args, **kwargs):
        # the post comes from the view, it is not a form field
        self.post = kwargs.pop('post', None)
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        return name or 'unknown'

    def clean_subject(self):
        return (self.cleaned_data.get('subject') or '').strip()