from django import template
from django.utils import timezone

from blog.models import Category, Comment, Post

register = template.Library()


def public_posts():
    """The posts a reader may see: the same rule as the blog views."""
    return Post.objects.filter(
        status=True, published_date__lte=timezone.now(), is_private=False
    )


@register.simple_tag(name='totalposts')
def total_posts():
    return public_posts().count()


@register.simple_tag(name='comments_count')
def comments_count(pid):
    return Comment.objects.filter(post=pid, approved=True).count()


@register.filter
def snippet(value, arg=20):
    text = str(value)
    if len(text) <= arg:
        return text
    return text[:arg] + '...'


@register.inclusion_tag('blog/blog-popular-posts.html')
def latestposts(arg=3):
    posts = public_posts().order_by('-published_date')[:arg]
    return {'posts': posts}


@register.inclusion_tag('blog/blog-post-categories.html')
def postcategories():
    posts = public_posts()
    cat_dict = {}
    for category in Category.objects.all():
        count = posts.filter(category=category).count()
        # skip categories with no posts
        if count:
            cat_dict[category] = count
    ordered = dict(sorted(cat_dict.items(), key=lambda item: (-item[1], item[0].name)))
    return {'categories': ordered}