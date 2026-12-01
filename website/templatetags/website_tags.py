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
    posts = Post.objects.filter(status=True)
    categories = Category.objects.all()
    cat_dict = {}
    for name in categories:
        cat_dict[name] = posts.filter(category=name).count()
    return {'categories': cat_dict}