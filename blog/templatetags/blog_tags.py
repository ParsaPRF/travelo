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
    posts = Post.objects.filter(status=True)
    categories = Category.objects.all()
    cat_dict = {}
    for name in categories:
        cat_dict[name] = posts.filter(category=name).count()
    return {'categories': cat_dict}