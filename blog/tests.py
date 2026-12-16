from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from django.core import mail

from accounts.models import Follow
from blog.models import Category, Comment, CommentReply, Post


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
            'stars': 5,
        })

        self.assertRedirects(response, post.get_absolute_url())
        comment = Comment.objects.get()
        self.assertEqual(comment.post_id, post.id)
        self.assertFalse(comment.approved)
        # a visitor proves the address first
        self.assertFalse(comment.confirmed)
        self.assertTrue(comment.confirm_token)

    def test_a_visitor_has_to_give_a_name(self):
        post = self.make_post()
        response = self.client.post(post.get_absolute_url(), {
            'name': '   ',
            'email': 'anon@example.com',
            'subject': '',
            'message': 'hello',
            'stars': 3,
        })
        # the field is required now, so nothing is staged for a nameless comment
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Comment.objects.exists())

    def test_login_required_post_redirects_anonymous_users(self):
        post = self.make_post(login_require=True)
        response = self.client.get(post.get_absolute_url())
        # the login form remembers the story, so signing in lands back on it
        self.assertRedirects(
            response,
            '{}?next={}'.format(reverse('accounts:login'), post.get_absolute_url()),
        )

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


class PostCoverTests(PostFactoryMixin, TestCase):
    def test_post_without_a_cover_gets_the_placeholder(self):
        post = self.make_post()
        self.assertTrue(post.image_url.endswith('img/blog/placeholder.jpg'))

    def test_post_with_a_cover_uses_the_media_file(self):
        post = self.make_post()
        post.image.name = 'blog/example.jpg'
        self.assertTrue(post.image_url.endswith('media/blog/example.jpg'))

    def test_list_page_does_not_link_to_a_missing_cover(self):
        # the old template used post.image.url and every card was a 404
        self.make_post(title='No cover')
        response = self.client.get(reverse('blog:index'))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('/media/blog/default.jpg', response.content.decode())


class ExcerptTests(TestCase):
    def test_html_tags_are_stripped(self):
        from blog.views import excerpt

        result = excerpt('<p>Hello</p><p>world</p>', word_limit=5)
        self.assertEqual(result, 'Hello world')

    def test_long_text_is_cut(self):
        from blog.views import excerpt

        result = excerpt('one two three four five six', word_limit=3)
        self.assertEqual(result, 'one two three ...')

class CommentReplyTests(PostFactoryMixin, TestCase):
    """The answer the author writes under a comment on their own post."""

    def setUp(self):
        self.post = self.make_post(title='With feedback')
        self.author = self.post.author
        self.author.first_name = 'Maya'
        self.author.last_name = 'Naderi'
        self.author.save()

    def make_comment(self, approved=True, message='a lovely read'):
        return Comment.objects.create(
            post=self.post, name='Ada', email='ada@example.com',
            message=message, approved=approved,
        )

    def test_the_answer_shows_under_the_comment(self):
        comment = self.make_comment()
        CommentReply.objects.create(
            comment=comment, author=self.author, message='Thanks Ada!'
        )

        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, 'Thanks Ada!')
        self.assertContains(response, 'Maya Naderi')

    def test_the_answer_hides_with_an_unapproved_comment(self):
        comment = self.make_comment(approved=False)
        CommentReply.objects.create(
            comment=comment, author=self.author, message='Secret answer'
        )

        response = self.client.get(self.post.get_absolute_url())

        self.assertNotContains(response, 'Secret answer')

    def test_answers_keep_the_order_they_were_written_in(self):
        comment = self.make_comment()
        CommentReply.objects.create(
            comment=comment, author=self.author, message='First answer'
        )
        CommentReply.objects.create(
            comment=comment, author=self.author, message='Second answer'
        )

        html = self.client.get(self.post.get_absolute_url()).content.decode()

        self.assertLess(html.index('First answer'), html.index('Second answer'))

    def test_the_post_page_counts_do_not_include_the_answers(self):
        comment = self.make_comment()
        CommentReply.objects.create(
            comment=comment, author=self.author, message='one'
        )

        response = self.client.get(self.post.get_absolute_url())

        self.assertEqual(len(response.context['comments']), 1)


class PostNavTests(PostFactoryMixin, TestCase):
    """The previous/next cards carry the neighbour cover in a fixed box."""

    def test_the_nav_cards_show_the_neighbour_covers(self):
        now = timezone.now()
        older = self.make_post(title='Older trip', image='blog/italy.jpg')
        middle = self.make_post(title='Middle trip', image='blog/iran.jpg')
        newer = self.make_post(title='Newer trip', image='blog/nepal.jpg')
        Post.objects.filter(pk=older.pk).update(created_date=now - timedelta(days=2))
        Post.objects.filter(pk=middle.pk).update(created_date=now - timedelta(days=1))
        Post.objects.filter(pk=newer.pk).update(created_date=now)

        response = self.client.get(middle.get_absolute_url())

        self.assertEqual(response.context['prev_post'], older)
        self.assertEqual(response.context['next_post'], newer)
        self.assertContains(response, 'post_nav_thumb')
        self.assertContains(response, older.image.url)
        self.assertContains(response, newer.image.url)

    def test_a_neighbour_without_a_cover_gets_the_placeholder(self):
        now = timezone.now()
        self.make_post(title='Middle trip')
        bare = self.make_post(title='No cover trip')
        Post.objects.filter(pk=bare.pk).update(created_date=now - timedelta(days=1))

        response = self.client.get(bare.get_absolute_url())

        self.assertContains(response, 'img/blog/placeholder.jpg')


class AuthorProfileTests(PostFactoryMixin, TestCase):
    """The public half of the dashboard profile: the author page."""

    def setUp(self):
        self.post = self.make_post(title='By the author')
        self.author = self.post.author
        self.author.first_name = 'Maya'
        self.author.last_name = 'Naderi'
        self.author.save()
        profile = self.author.profile
        profile.bio = 'Slow trains and long walks.'
        profile.location = 'Tehran'
        profile.website = 'https://maya.example.com'
        profile.save()

    def test_the_author_page_shows_the_profile(self):
        response = self.client.get(
            reverse('blog:author', kwargs={'author_username': 'author'})
        )

        self.assertContains(response, 'Maya Naderi')
        self.assertContains(response, 'Slow trains and long walks.')
        self.assertContains(response, 'Tehran')
        self.assertContains(response, 'maya.example.com')
        self.assertContains(response, 'By the author')

    def test_the_byline_prefers_the_profile_name(self):
        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, 'Maya Naderi')

    def test_an_unknown_author_is_a_404(self):
        response = self.client.get(
            reverse('blog:author', kwargs={'author_username': 'nobody'})
        )

        self.assertEqual(response.status_code, 404)


class ProfilePageTests(PostFactoryMixin, TestCase):
    """The profile is the author page: who it is, the numbers, the follow button."""

    def setUp(self):
        self.post = self.make_post(title='A public story')
        self.author = self.post.author
        self.fan = User.objects.create_user('fan', 'fan@example.com', 'Sup3rSecret!23')
        self.profile_url = reverse(
            'blog:author', kwargs={'author_username': self.author.username}
        )

    def test_only_public_posts_are_on_the_profile(self):
        self.make_post(title='A draft', status=False)
        self.make_post(title='Scheduled', published_date=timezone.now() + timedelta(days=2))
        self.make_post(title='Private', is_private=True)

        response = self.client.get(self.profile_url)

        titles = [post.title for post in response.context['posts']]
        self.assertEqual(titles, ['A public story'])

    def test_the_numbers_are_on_the_profile(self):
        Follow.objects.create(follower=self.fan, following=self.author)
        Follow.objects.create(follower=self.author, following=self.fan)

        response = self.client.get(self.profile_url)

        self.assertContains(response, '1</strong> post')
        self.assertContains(response, '1</strong> follower')
        self.assertContains(response, '1</strong> following')

    def test_a_visitor_is_invited_to_log_in_to_follow(self):
        response = self.client.get(self.profile_url)

        self.assertContains(response, reverse('accounts:login') + '?next=')

    def test_a_logged_in_reader_gets_a_follow_button(self):
        self.client.force_login(self.fan)

        response = self.client.get(self.profile_url)

        self.assertContains(response, 'Follow')
        self.assertContains(response, 'fa-user-plus')
        self.assertNotContains(response, 'Following')

    def test_following_turns_the_button_around(self):
        Follow.objects.create(follower=self.fan, following=self.author)
        self.client.force_login(self.fan)

        response = self.client.get(self.profile_url)

        self.assertContains(response, 'Following')
        self.assertContains(response, 'fa-user-check')

    def test_a_person_sees_an_edit_button_on_their_own_page(self):
        self.client.force_login(self.author)

        response = self.client.get(self.profile_url)

        self.assertContains(response, 'Edit profile')
        self.assertNotContains(response, 'fa-user-plus')

    def test_the_profile_says_when_somebody_follows_you_back(self):
        Follow.objects.create(follower=self.author, following=self.fan)
        self.client.force_login(self.fan)

        response = self.client.get(self.profile_url)

        self.assertContains(response, 'Follows you')

    def test_the_byline_on_a_post_opens_the_profile(self):
        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(
            response,
            f'<a class="post_author_link" href="{self.profile_url}">',
            html=False,
        )

    def test_the_name_on_a_card_opens_the_profile(self):
        response = self.client.get(reverse('blog:index'))

        self.assertContains(
            response,
            f'<a class="post_author_link" href="{self.profile_url}">',
            html=False,
        )

    def test_the_header_name_opens_your_own_profile(self):
        self.client.force_login(self.fan)

        response = self.client.get(reverse('blog:index'))

        self.assertContains(
            response,
            f'<a href="{reverse("blog:author", kwargs={"author_username": "fan"})}">'
            'fan',
            html=False,
        )


class FollowingFeedPageTests(PostFactoryMixin, TestCase):
    """/blog/following/ is the whole feed behind the home page block."""

    def setUp(self):
        self.reader = User.objects.create_user('reader', 'reader@example.com', '12345678')
        self.star = User.objects.create_user('star', 'star@example.com', '12345678')
        self.stranger = User.objects.create_user('stranger', 's@example.com', '12345678')
        self.post = self.make_post(title='A star story')
        self.post.author = self.star
        self.post.save()
        self.stranger_post = self.make_post(title='Not followed')
        self.stranger_post.author = self.stranger
        self.stranger_post.save()
        Follow.objects.create(follower=self.reader, following=self.star)

    def test_the_feed_needs_a_login(self):
        response = self.client.get(reverse('blog:following'))

        self.assertRedirects(
            response,
            f'{reverse("accounts:login")}?next={reverse("blog:following")}',
            fetch_redirect_response=False,
        )

    def test_only_the_followed_people_are_listed(self):
        self.client.force_login(self.reader)

        response = self.client.get(reverse('blog:following'))

        titles = [post.title for post in response.context['posts']]
        self.assertEqual(titles, ['A star story'])
        self.assertTrue(response.context['following'])

    def test_a_draft_of_a_followed_person_is_not_listed(self):
        draft = self.make_post(title='A draft', status=False)
        draft.author = self.star
        draft.save()
        self.client.force_login(self.reader)

        response = self.client.get(reverse('blog:following'))

        titles = [post.title for post in response.context['posts']]
        self.assertEqual(titles, ['A star story'])

    def test_an_empty_feed_says_so(self):
        Follow.objects.all().delete()
        self.client.force_login(self.reader)

        response = self.client.get(reverse('blog:following'))

        self.assertContains(response, 'have not published anything yet')

    def test_the_blog_list_offers_the_feed_to_logged_in_readers(self):
        self.client.force_login(self.reader)

        response = self.client.get(reverse('blog:index'))

        self.assertContains(response, reverse('blog:following'))


class PrivateAndScheduledPostTests(PostFactoryMixin, TestCase):
    """A private post belongs to its author, a scheduled one belongs to nobody."""

    def setUp(self):
        self.author = User.objects.get_or_create(
            username='author', defaults={'email': 'author@example.com'}
        )[0]
        self.reader = User.objects.create_user('reader', 'reader@example.com', 'p4ss!word')

    def test_a_private_post_is_404_for_everyone_else(self):
        post = self.make_post(is_private=True)

        self.assertEqual(self.client.get(post.get_absolute_url()).status_code, 404)

        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(post.get_absolute_url()).status_code, 404)

    def test_the_author_can_open_a_private_post(self):
        post = self.make_post(is_private=True)
        self.client.force_login(self.author)

        response = self.client.get(post.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, post.title)

    def test_a_private_post_is_kept_out_of_the_lists(self):
        self.make_post(title='Hidden story', is_private=True)

        for url in (reverse('blog:index'), reverse('blog:search')):
            with self.subTest(url=url):
                self.assertNotContains(self.client.get(url), 'Hidden story')

    def test_a_scheduled_post_waits_for_its_date(self):
        post = self.make_post(
            title='Not yet', published_date=timezone.now() + timedelta(days=3)
        )

        self.assertEqual(self.client.get(post.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse('blog:index')), 'Not yet')

    def test_a_scheduled_post_appears_once_the_date_passes(self):
        post = self.make_post(
            title='Due now', published_date=timezone.now() - timedelta(minutes=1)
        )

        self.assertEqual(self.client.get(post.get_absolute_url()).status_code, 200)

    def test_the_feed_and_the_sitemap_keep_the_private_post_out(self):
        self.make_post(title='Hidden story', is_private=True)

        self.assertNotContains(self.client.get(reverse('blog:feed')), 'Hidden story')
        self.assertNotContains(self.client.get('/sitemap.xml'), 'Hidden story')


class CategoryTreePageTests(PostFactoryMixin, TestCase):
    """A theme page brings the countries under it, a country page does not."""

    def setUp(self):
        # the migration already made the real tree, so these rows have their
        # own names and cannot be confused with it
        self.destinations = Category.objects.create(name='Places (test)')
        self.italy = Category.objects.create(name='Italy (test)', parent=self.destinations)
        self.visas = Category.objects.create(name='Visas (test)')

    def test_a_theme_page_lists_the_posts_of_its_countries(self):
        post = self.make_post(title='Cinque Terre in the rain')
        post.category.add(self.italy)

        response = self.client.get(reverse('blog:category', args=['Places (test)']))

        self.assertContains(response, 'Cinque Terre in the rain')

    def test_a_country_page_does_not_bring_its_sibling_countries(self):
        italy_post = self.make_post(title='Rome notes')
        italy_post.category.add(self.italy)
        other = Category.objects.create(name='Brazil (test)', parent=self.destinations)
        brazil_post = self.make_post(title='Rio notes')
        brazil_post.category.add(other)

        response = self.client.get(reverse('blog:category', args=['Italy (test)']))

        # the sidebar may show other recent posts, the list under the heading
        # is what this page filters
        self.assertEqual([post.title for post in response.context['posts']], ['Rome notes'])


class SidebarThemeTests(PostFactoryMixin, TestCase):
    """The category widget counts a theme's countries, and skips private posts."""

    def setUp(self):
        self.destinations = Category.objects.create(name='Places (aside)')
        self.italy = Category.objects.create(
            name='Italy (aside)', parent=self.destinations
        )

    def test_the_widget_rolls_the_countries_into_the_theme(self):
        first = self.make_post(title='One')
        first.category.add(self.italy)
        second = self.make_post(title='Two')
        second.category.add(self.italy)

        from blog.templatetags.blog_tags import postcategories
        groups = postcategories()['categories']

        theme = next(g for g in groups if g['category'] == self.destinations)
        self.assertEqual(theme['count'], 2)
        self.assertTrue(theme['is_theme'])
        # the country is folded into its theme, not listed beside it
        self.assertNotIn(self.italy, [g['category'] for g in groups])

    def test_a_private_post_is_not_counted(self):
        post = self.make_post(title='Secret', is_private=True)
        post.category.add(self.italy)

        from blog.templatetags.blog_tags import postcategories
        groups = postcategories()['categories']

        self.assertEqual(groups, [])


class LikeTests(PostFactoryMixin, TestCase):
    """One heart per person, and the count is on the page and in the lists."""

    def setUp(self):
        self.author = User.objects.get_or_create(
            username='author', defaults={'email': 'author@example.com'}
        )[0]
        self.reader = User.objects.create_user('reader', 'reader@example.com', 'p4ss!word')
        self.post = self.make_post(title='Likeable')

    def test_the_heart_needs_a_login(self):
        response = self.client.post(reverse('blog:like', args=[self.post.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response['Location'])
        self.assertEqual(self.post.likes.count(), 0)

    def test_a_heart_is_added_and_taken_back(self):
        self.client.force_login(self.reader)
        url = reverse('blog:like', args=[self.post.pk])

        self.client.post(url)
        self.assertEqual(self.post.likes.count(), 1)
        self.assertTrue(self.post.likes.filter(user=self.reader).exists())

        self.client.post(url)
        self.assertEqual(self.post.likes.count(), 0)

    def test_the_page_shows_the_count_and_the_liked_state(self):
        self.client.force_login(self.reader)
        self.client.post(reverse('blog:like', args=[self.post.pk]))

        response = self.client.get(self.post.get_absolute_url())

        self.assertEqual(response.context['likes_count'], 1)
        self.assertTrue(response.context['liked'])
        self.assertContains(response, 'is_liked')

    def test_a_private_post_cannot_be_liked_by_a_stranger(self):
        secret = self.make_post(title='Secret', is_private=True)
        self.client.force_login(self.reader)

        response = self.client.post(reverse('blog:like', args=[secret.pk]))

        self.assertEqual(response.status_code, 404)
        self.assertEqual(secret.likes.count(), 0)


class ReviewTests(PostFactoryMixin, TestCase):
    """Stars: one review per reader, the average and the count follow."""

    def setUp(self):
        self.author = User.objects.get_or_create(
            username='author', defaults={'email': 'author@example.com'}
        )[0]
        self.reader = User.objects.create_user('reader', 'reader@example.com', 'p4ss!word')
        self.other = User.objects.create_user('other', 'other@example.com', '0ther!pass')
        self.post = self.make_post(title='Rateable')

    def test_a_star_needs_a_login(self):
        response = self.client.post(reverse('blog:review', args=[self.post.pk]), {'stars': 4})
        self.assertIn(reverse('accounts:login'), response['Location'])
        self.assertEqual(self.post.reviews.count(), 0)

    def test_a_review_is_saved_and_counted(self):
        self.client.force_login(self.reader)

        self.client.post(reverse('blog:review', args=[self.post.pk]), {'stars': 4})

        review = self.post.reviews.get(user=self.reader)
        self.assertEqual(review.stars, 4)
        page = self.client.get(self.post.get_absolute_url())
        self.assertEqual(page.context['reviews_count'], 1)
        self.assertEqual(page.context['average_rating'], 4)

    def test_a_second_review_updates_the_first(self):
        self.client.force_login(self.reader)
        url = reverse('blog:review', args=[self.post.pk])

        self.client.post(url, {'stars': 2})
        self.client.post(url, {'stars': 5})

        self.assertEqual(self.post.reviews.count(), 1)
        self.assertEqual(self.post.reviews.get().stars, 5)

    def test_the_average_is_over_everyone(self):
        self.client.force_login(self.reader)
        self.client.post(reverse('blog:review', args=[self.post.pk]), {'stars': 4})
        self.client.force_login(self.other)
        self.client.post(reverse('blog:review', args=[self.post.pk]), {'stars': 2})

        response = self.client.get(self.post.get_absolute_url())

        self.assertEqual(response.context['reviews_count'], 2)
        self.assertEqual(response.context['average_rating'], 3)

    def test_a_rating_outside_one_to_five_is_turned_down(self):
        self.client.force_login(self.reader)
        url = reverse('blog:review', args=[self.post.pk])

        for stars in ('0', '6', 'abc', ''):
            with self.subTest(stars=stars):
                self.client.post(url, {'stars': stars})
                self.assertEqual(self.post.reviews.count(), 0)

    def test_the_author_cannot_review_their_own_story(self):
        self.client.force_login(self.author)

        self.client.post(reverse('blog:review', args=[self.post.pk]), {'stars': 5})

        self.assertEqual(self.post.reviews.count(), 0)

    def test_the_stars_are_on_the_cards_too(self):
        self.client.force_login(self.reader)
        self.client.post(reverse('blog:review', args=[self.post.pk]), {'stars': 5})
        self.client.logout()

        blog_list = self.client.get(reverse('blog:index'))
        home = self.client.get(reverse('website:index'))

        for response in (blog_list, home):
            with self.subTest(page=response.request['PATH_INFO']):
                self.assertContains(response, 'rating_stars')
                self.assertContains(response, 'Review')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class CommentIdentityTests(PostFactoryMixin, TestCase):
    """Signed in: the account is the identity. Visitor: the mail is."""

    def setUp(self):
        mail.outbox.clear()
        self.author = User.objects.get_or_create(
            username='author', defaults={'email': 'author@example.com'}
        )[0]
        self.reader = User.objects.create_user(
            'reader', 'reader@example.com', 'p4ss!word', first_name='Negar', last_name='Rahimi',
        )
        self.post = self.make_post(title='Talking point')

    def post_comment(self, **data):
        payload = {'message': 'A good read.', 'stars': 5}
        payload.update(data)
        return self.client.post(self.post.get_absolute_url(), payload)

    def test_a_signed_in_reader_only_writes_the_text(self):
        self.client.force_login(self.reader)

        html = self.client.get(self.post.get_absolute_url()).content.decode()

        self.assertNotIn('name="name"', html)
        self.assertNotIn('name="email"', html)
        self.assertIn('Commenting as', html)
        self.assertIn('Negar Rahimi', html)

    def test_a_signed_in_comment_uses_the_account(self):
        self.client.force_login(self.reader)

        self.post_comment()

        comment = Comment.objects.get()
        self.assertEqual(comment.user, self.reader)
        self.assertEqual(comment.display_name, 'Negar Rahimi')
        self.assertEqual(comment.email, 'reader@example.com')
        self.assertTrue(comment.confirmed)
        self.assertFalse(comment.approved)

    def test_the_stars_of_a_signed_in_comment_count_for_the_post(self):
        self.client.force_login(self.reader)

        self.post_comment(stars=4)

        self.assertEqual(self.post.reviews.get(user=self.reader).stars, 4)

    def test_a_visitor_comment_waits_for_the_mail(self):
        response = self.post_comment(name='Ali', email='ali@example.com')

        self.assertRedirects(response, self.post.get_absolute_url())
        comment = Comment.objects.get()
        self.assertFalse(comment.confirmed)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(comment.confirm_token, mail.outbox[0].body)

        # hidden on the page until confirmed, even if an editor approves it
        comment.approved = True
        comment.save(update_fields=['approved'])
        page = self.client.get(self.post.get_absolute_url())
        self.assertNotContains(page, 'A good read.')

    def test_the_link_in_the_mail_confirms_the_comment(self):
        self.client.post(self.post.get_absolute_url(), {
            'name': 'Ali', 'email': 'ali@example.com',
            'message': 'Confirmed one.', 'stars': 4,
        })
        comment = Comment.objects.get()

        response = self.client.get(
            reverse('blog:comment_confirm', args=[comment.confirm_token])
        )

        self.assertRedirects(response, self.post.get_absolute_url() + '#comments')
        comment.refresh_from_db()
        self.assertTrue(comment.confirmed)
        self.assertIsNotNone(comment.confirmed_date)

    def test_confirming_with_a_known_email_attaches_the_account(self):
        self.client.post(self.post.get_absolute_url(), {
            'name': 'Typed Name', 'email': 'reader@example.com',
            'message': 'I am Negar.', 'stars': 5,
        })
        comment = Comment.objects.get()

        self.client.get(reverse('blog:comment_confirm', args=[comment.confirm_token]))

        comment.refresh_from_db()
        self.assertEqual(comment.user, self.reader)
        self.assertEqual(comment.display_name, 'Negar Rahimi')
        # the stars of a proven account reach the post rating too
        self.assertEqual(self.post.reviews.get(user=self.reader).stars, 5)

    def test_a_confirmed_and_approved_comment_shows_with_its_stars(self):
        self.client.post(self.post.get_absolute_url(), {
            'name': 'Ali', 'email': 'ali@example.com',
            'message': 'Worth reading twice.', 'stars': 3,
        })
        comment = Comment.objects.get()
        comment.confirmed = True
        comment.approved = True
        comment.save(update_fields=['confirmed', 'approved'])

        page = self.client.get(self.post.get_absolute_url())

        self.assertContains(page, 'Worth reading twice.')
        self.assertContains(page, 'comment_stars')

    def test_a_comment_without_stars_is_turned_down(self):
        response = self.post_comment(stars='')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Comment.objects.exists())
