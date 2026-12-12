from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils import timezone
from taggit.managers import TaggableManager


class Category(models.Model):
    name = models.CharField(max_length=255)

    class Meta:
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name


class Post(models.Model):
    image = models.ImageField(upload_to='blog/', blank=True, null=True)
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    title = models.CharField(max_length=255)
    content = models.TextField()
    tags = TaggableManager(blank=True)
    category = models.ManyToManyField(Category)
    counted_views = models.IntegerField(default=0)
    status = models.BooleanField(default=False)
    login_require = models.BooleanField(default=False)
    published_date = models.DateTimeField(null=True, blank=True)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return '{} - {}'.format(self.title, self.id)

    def get_absolute_url(self):
        return reverse('blog:single', kwargs={'pid': self.id})

    @property
    def is_published(self):
        # a post without a publish date never shows up on the site
        if not self.status or not self.published_date:
            return False
        return self.published_date <= timezone.now()

    @property
    def image_url(self):
        # fall back to the placeholder cover
        if self.image:
            return self.image.url
        return '{}img/blog/placeholder.jpg'.format(settings.STATIC_URL)

    def snippets(self):
        return self.content[:100] + '...'


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    email = models.EmailField()
    subject = models.CharField(max_length=255, blank=True)
    message = models.TextField()
    approved = models.BooleanField(default=False)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return '{} on {}'.format(self.name, self.post.title)


class CommentReply(models.Model):
    """The answer the post author gives to a comment on their own post."""

    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='replies')
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField(max_length=1000)
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_date']
        verbose_name_plural = 'comment replies'

    def __str__(self):
        return 'reply by {} on {}'.format(self.author.username, self.comment_id)
