from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils import timezone

from blog.models import Post


class BlogSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.5

    def items(self):
        return Post.objects.filter(
            status=True, published_date__lte=timezone.now(), is_private=False, login_require=False
        )

    def lastmod(self, obj):
        return max(obj.published_date, obj.updated_date)

    def location(self, item):
        return reverse('blog:single', kwargs={'pid': item.id})


class CategorySitemap(Sitemap):
    """Include topic pages only when they lead to public stories."""

    def items(self):
        names = set()
        for name, parent in BlogSitemap().items().values_list(
            'category__name', 'category__parent__name'
        ):
            names.update(n for n in (name, parent) if n and '/' not in n)
        return sorted(names)

    def location(self, item):
        return reverse('blog:category', kwargs={'cat_name': item})
