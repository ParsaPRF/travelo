from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils import timezone
from taggit.managers import TaggableManager


# the star scale, used by a comment and by the review it becomes
STAR_CHOICES = ((1, '1 star'), (2, '2 stars'), (3, '3 stars'), (4, '4 stars'), (5, '5 stars'))


class Category(models.Model):
    """A theme, with the countries of that theme under it.

    The blog is organised by what kind of trip or move a story is about
    ("Moving abroad", "Travel styles"), and a country is a sub-category of
    "Destinations" - a country alone says nothing about what the post is.
    """

    name = models.CharField(max_length=255)
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
    )

    class Meta:
        ordering = ('name',)
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name

    @property
    def is_parent(self):
        """A theme like "Destinations" that groups the countries under it."""
        return self.parent_id is None and self.children.exists()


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
    # a private post is live but only its author can open it
    is_private = models.BooleanField(default=False)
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
    def is_scheduled(self):
        """Published flag set, but the date in the future: it waits."""
        if not self.status or not self.published_date:
            return False
        return self.published_date > timezone.now()

    @property
    def is_live(self):
        """On the blog for readers: published, dated, and not private."""
        return self.is_published and not self.is_private

    @property
    def state_label(self):
        """One word for the dashboard tables."""
        if self.is_scheduled:
            return 'Scheduled'
        if self.is_published:
            return 'Private' if self.is_private else 'Live'
        return 'Draft'

    @property
    def image_url(self):
        # fall back to the placeholder cover
        if self.image:
            return self.image.url
        return '{}img/blog/placeholder.jpg'.format(settings.STATIC_URL)

    def snippets(self):
        return self.content[:100] + '...'


class Comment(models.Model):
    """A comment on a post.

    A signed in reader only writes the text: the name and the face come from
    the account (``user``). A visitor types a name and an email, and that
    comment is held back until the link in the confirmation mail is opened -
    which also proves the address, so if it belongs to an account the comment
    is attached to it and that account's name is the one shown.

    Every comment carries the stars its author gave the post, and the reader
    sees them next to the name.
    """

    post = models.ForeignKey(Post, on_delete=models.CASCADE)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='comments',
    )
    name = models.CharField(max_length=255, blank=True)
    email = models.EmailField(blank=True)
    subject = models.CharField(max_length=255, blank=True)
    message = models.TextField()
    stars = models.PositiveSmallIntegerField(null=True, blank=True, choices=STAR_CHOICES)
    # signed in comments are confirmed by definition; old rows are already shown
    confirmed = models.BooleanField(default=True)
    confirm_token = models.CharField(max_length=64, blank=True, db_index=True)
    confirmed_date = models.DateTimeField(null=True, blank=True)
    approved = models.BooleanField(default=False)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_date']

    def __str__(self):
        return '{} on {}'.format(self.display_name, self.post.title)

    @property
    def display_name(self):
        if self.user_id:
            profile = getattr(self.user, 'profile', None)
            return profile.display_name if profile else (
                self.user.get_full_name() or self.user.username
            )
        return self.name or 'unknown'

    @property
    def avatar_url(self):
        if self.user_id:
            profile = getattr(self.user, 'profile', None)
            if profile and profile.avatar:
                return profile.avatar.url
        return ''

    def confirm(self):
        """The address answered: show the comment and attach a real account."""
        self.confirmed = True
        self.confirmed_date = timezone.now()
        if not self.user_id and self.email:
            owner = User.objects.filter(email__iexact=self.email).first()
            if owner:
                self.user = owner
                self.name = self.display_name
        self.save(update_fields=['confirmed', 'confirmed_date', 'user', 'name'])
        if self.user_id and self.stars:
            PostReview.objects.update_or_create(
                post=self.post, user=self.user, defaults={'stars': self.stars},
            )
        return self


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


class PostLike(models.Model):
    """One heart per person per post."""

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='likes')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='post_likes')
    created_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_date']
        constraints = [
            models.UniqueConstraint(fields=('post', 'user'), name='one_like_per_person')
        ]

    def __str__(self):
        return '{} likes {}'.format(self.user.username, self.post_id)


class PostReview(models.Model):
    """The stars a reader gives a post: one review per person, 1 to 5."""

    STARS = STAR_CHOICES

    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='reviews')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='post_reviews')
    stars = models.PositiveSmallIntegerField(choices=STARS)
    created_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_date']
        constraints = [
            models.UniqueConstraint(fields=('post', 'user'), name='one_review_per_person')
        ]

    def __str__(self):
        return '{}: {} star(s) on {}'.format(self.user.username, self.stars, self.post_id)
