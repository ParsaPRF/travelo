from django.contrib.syndication.views import Feed
from django.urls import reverse
from django.utils import timezone

from blog.models import Post


class LatestEntriesFeed(Feed):
    title = 'travelo blog'
    description = 'The newest posts.'

    def link(self):
        return reverse('blog:index')

    def items(self):
        return Post.objects.filter(
            status=True, published_date__lte=timezone.now(), is_private=False
        ).order_by('-published_date')[:20]

    def item_title(self, item):
        return item.title

    def item_description(self, item):
        return item.content[:200]

    def item_link(self, item):
        return reverse('blog:single', kwargs={'pid': item.id})

    def item_pubdate(self, item):
        return item.published_date