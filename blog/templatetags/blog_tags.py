from django import template
from django.db.models import Q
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
    """The themes, with the posts of the countries under them counted in.

    A theme without a story of its own still counts the stories of its
    countries, which is what a reader means by "Moving abroad" anyway.
    """
    posts = public_posts()
    groups = []
    parents = (
        Category.objects.filter(parent__isnull=True, children__isnull=False)
        .distinct()
        .prefetch_related('children')
        .order_by('name')
    )
    for parent in parents:
        children = list(parent.children.all())
        count = posts.filter(
            Q(category=parent) | Q(category__in=children)
        ).distinct().count()
        if count:
            groups.append({'category': parent, 'count': count, 'is_theme': True})
    for category in Category.objects.filter(
        parent__isnull=True, children__isnull=True
    ).order_by('name'):
        count = posts.filter(category=category).count()
        if count:
            groups.append({'category': category, 'count': count, 'is_theme': False})
    groups.sort(key=lambda group: (-group['count'], group['category'].name))
    return {'categories': groups}