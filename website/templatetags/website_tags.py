from django import template
from blog.models import Post, Category
from django.utils import timezone

register = template.Library()


@register.inclusion_tag('website/latest-posts.html')
def latest_posts(arg=6):
    posts = Post.objects.filter(status=1, published_date__lte=timezone.now()).order_by('-published_date')[:arg]
    for post in posts:
        words = post.content.split()
        post.excerpt_text = ' '.join(words[:20]) + ' ...' if len(words) > 20 else post.content
    return {'posts': posts}


@register.inclusion_tag('website/latest-posts.html')
def postcategories():
    posts = Post.objects.filter(status=1)
    categories = Category.objects.all()
    cat_dict = {}
    for name in categories:
        cat_dict[name] = posts.filter(category=name).count()
    return {'categories': cat_dict}
