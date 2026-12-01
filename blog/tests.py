from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from blog.models import Category, Comment, Post


NO_DATE = object()  # a real None means "no published_date"


class PostFactoryMixin:
    def make_post(self, title='Post', status=True, published_date=NO_DATE, **kwargs):
        author, _ = User.objects.get_or_create(
            username='author', defaults={'email': 'author@example.com'}
        )
        if published_date is NO_DATE:
            published_date = timezone.now()
        return Post.objects.create(
            title=title,
            author=author,
            content='content ' * 30,
            status=status,
            published_date=published_date,
            **kwargs
        )


class BlogListTests(PostFactoryMixin, TestCase):
    def test_only_published_posts_are_listed(self):
        self.make_post(title='Visible')
        self.make_post(title='Draft', status=False)
        self.make_post(title='NoDate', published_date=None)

        response = self.client.get(reverse('blog:index'))
        titles = [post.title for post in response.context['posts']]
        self.assertEqual(titles, ['Visible'])

    def test_category_page_does_not_duplicate_posts(self):
        post = self.make_post(title='Multi')
        cat = Category.objects.create(name='tech')
        post.category.add(cat, Category.objects.create(name='news'))

        response = self.client.get(reverse('blog:category', kwargs={'cat_name': 'tech'}))
        self.assertEqual(list(response.context['posts']), [post])

    def test_search_returns_matching_posts(self):
        self.make_post(title='Django tips')
        self.make_post(title='Something else')

        response = self.client.get(reverse('blog:search'), {'s': 'Django'})
        titles = [post.title for post in response.context['posts']]
        self.assertEqual(titles, ['Django tips'])

    def test_empty_search_page_still_works(self):
        response = self.client.get(reverse('blog:search'))
        self.assertEqual(response.status_code, 200)


class BlogSingleTests(PostFactoryMixin, TestCase):
    def test_view_counter_counts_once_per_session(self):
        post = self.make_post()
        url = post.get_absolute_url()

        self.client.get(url)
        self.client.get(url)

        post.refresh_from_db()
        self.assertEqual(post.counted_views, 1)

    def test_comment_is_attached_to_the_post_from_the_url(self):
        post = self.make_post()
        other = self.make_post(title='other')

        response = self.client.post(post.get_absolute_url(), {
            'post': other.id,  # a tampered hidden field must be ignored
            'name': 'Ali',
            'email': 'ali@example.com',
            'subject': '',
            'message': 'nice post',
        })

        self.assertRedirects(response, post.get_absolute_url())
        comment = Comment.objects.get()
        self.assertEqual(comment.post_id, post.id)
        self.assertFalse(comment.approved)

    def test_empty_name_becomes_unknown(self):
        post = self.make_post()
        self.client.post(post.get_absolute_url(), {
            'name': '   ',
            'email': 'anon@example.com',
            'subject': '',
            'message': 'hello',
        })
        self.assertEqual(Comment.objects.get().name, 'unknown')

    def test_login_required_post_redirects_anonymous_users(self):
        post = self.make_post(login_require=True)
        response = self.client.get(post.get_absolute_url())
        self.assertRedirects(response, reverse('accounts:login'))

    def test_unpublished_post_is_404(self):
        post = self.make_post(status=False)
        response = self.client.get(post.get_absolute_url())
        self.assertEqual(response.status_code, 404)


class FeedTests(PostFactoryMixin, TestCase):
    def test_feed_has_absolute_links(self):
        post = self.make_post(title='Feed post')
        response = self.client.get('/blog/rss/feed/')

        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn(post.get_absolute_url(), body)
        self.assertIn('/blog/rss/feed/', body)