from django import template
from django.utils import timezone

from blog.models import Category, Post
from blog.views import excerpt

register = template.Library()


@register.inclusion_tag('website/latest-posts.html')
def latest_posts(arg=6):
    posts = Post.objects.filter(
        status=True, published_date__lte=timezone.now()
    ).order_by('-published_date')[:arg]
    for post in posts:
        post.excerpt_text = excerpt(post.content, 20)
    return {'posts': posts}


@register.inclusion_tag('blog/blog-post-categories.html')
def postcategories():
    posts = Post.objects.filter(status=True, published_date__lte=timezone.now())
    cat_dict = {}
    for category in Category.objects.all():
        count = posts.filter(category=category).count()
        # empty categories are left out, same as in the blog app
        if count:
            cat_dict[category] = count
    ordered = dict(sorted(cat_dict.items(), key=lambda item: (-item[1], item[0].name)))
    return {'categories': ordered}


@register.simple_tag
def footer_destinations(limit=6):
    # the footer menu used to be a hardcoded list of countries, now it shows the
    # same categories the home page uses
    from website.views import destination_cards
    return destination_cards(limit)