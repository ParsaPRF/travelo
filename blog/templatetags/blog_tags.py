from django import template
from django.utils import timezone

from blog.models import Category, Comment, Post

register = template.Library()


@register.simple_tag(name='totalposts')
def total_posts():
    return Post.objects.filter(status=True, published_date__lte=timezone.now()).count()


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
    posts = Post.objects.filter(
        status=True, published_date__lte=timezone.now()
    ).order_by('-published_date')[:arg]
    return {'posts': posts}


@register.inclusion_tag('blog/blog-post-categories.html')
def postcategories():
    posts = Post.objects.filter(status=True, published_date__lte=timezone.now())
    cat_dict = {}
    for category in Category.objects.all():
        count = posts.filter(category=category).count()
        # a category nobody wrote about yet is just noise in the sidebar
        if count:
            cat_dict[category] = count
    ordered = dict(sorted(cat_dict.items(), key=lambda item: (-item[1], item[0].name)))
    return {'categories': ordered}