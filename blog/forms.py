from django import forms

from blog.models import Comment


class CommentForm(forms.ModelForm):
    # the template lets people leave these two empty, the model has no blank
    # on name so it is filled with "unknown" in clean_name
    name = forms.CharField(max_length=255, required=False)
    subject = forms.CharField(max_length=255, required=False)

    class Meta:
        model = Comment
        fields = ['name', 'email', 'subject', 'message']

    def __init__(self, *args, **kwargs):
        # the post is not a form field, the view takes it from the url
        self.post = kwargs.pop('post', None)
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        return name or 'unknown'

    def clean_subject(self):
        return (self.cleaned_data.get('subject') or '').strip()