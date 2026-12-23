import json
import io
import re
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest import mock

from PIL import Image

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Follow
from blog.models import Category, Comment, Post, PostLike, PostReview
from website import images
from website.management.commands.seed_demo import POSTS
from website.models import Contact, Newsletter, Testimonial
from website.social import SOCIAL_LINKS


class PagesTests(TestCase):
    def test_static_pages_load(self):
        for name in ('website:index', 'website:about', 'website:contact'):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)


@mock.patch('captcha.fields.CaptchaField.clean', return_value='passed')
class ContactFormTests(TestCase):
    def test_valid_message_is_saved(self, _captcha):
        response = self.client.post(reverse('website:contact'), {
            'name': 'Ali',
            'email': 'ali@example.com',
            'subject': 'hi',
            'message': 'hello there',
            'captcha_0': 'x',
            'captcha_1': 'x',
        })
        self.assertRedirects(response, reverse('website:contact'))
        contact = Contact.objects.get()
        self.assertEqual(contact.name, 'Ali')

    def test_missing_email_is_rejected(self, _captcha):
        response = self.client.post(reverse('website:contact'), {
            'name': 'Ali',
            'email': '',
            'subject': 'hi',
            'message': 'hello',
            'captcha_0': 'x',
            'captcha_1': 'x',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Contact.objects.count(), 0)


class NewsletterTests(TestCase):
    def test_subscribe(self):
        response = self.client.post(reverse('website:newsletter'), {'email': 'a@example.com'})
        self.assertRedirects(response, reverse('website:index'))
        self.assertEqual(Newsletter.objects.count(), 1)

    def test_invalid_email_redirects_instead_of_crashing(self):
        response = self.client.post(reverse('website:newsletter'), {'email': 'not-an-email'})
        self.assertRedirects(response, reverse('website:index'))
        self.assertEqual(Newsletter.objects.count(), 0)

    def test_get_does_not_crash(self):
        response = self.client.get(reverse('website:newsletter'))
        self.assertRedirects(response, reverse('website:index'))

    def test_duplicate_email_is_not_saved_twice(self):
        self.client.post(reverse('website:newsletter'), {'email': 'a@example.com'})
        self.client.post(reverse('website:newsletter'), {'email': 'A@example.com'})
        self.assertEqual(Newsletter.objects.count(), 1)


class HomePageTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user('demo', email='demo@example.com', password='1234')
        self.italy = Category.objects.create(name='Italy')
        self.popular = self.make_post('Cinque Terre', views=120)
        self.popular.category.add(self.italy)

    def make_post(self, title, views=0, published_date=None):
        return Post.objects.create(
            title=title,
            author=self.author,
            content='<p>Some text about the trip.</p>',
            status=True,
            counted_views=views,
            published_date=published_date or timezone.now(),
        )

    def test_sections_show_real_posts_and_categories(self):
        response = self.client.get(reverse('website:index'))
        self.assertEqual(response.status_code, 200)

        names = [card['name'] for card in response.context['destinations']]
        self.assertEqual(names, ['Italy'])
        self.assertEqual(response.context['destinations'][0]['count'], 1)

        titles = [post.title for post in response.context['popular_places']]
        self.assertIn('Cinque Terre', titles)
        self.assertIn('Cinque Terre', response.content.decode())

    def test_the_card_shows_the_little_person_without_a_picture(self):
        html = self.client.get(reverse('website:index')).content.decode()
        self.assertIn('<p class="place_author">', html)
        self.assertIn('<i class="fa-regular fa-user"></i>', html)
        self.assertNotIn('place_author_avatar', html)

    def test_the_card_shows_the_author_picture_when_there_is_one(self):
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                self.author.profile.avatar = SimpleUploadedFile(
                    'face.png',
                    b'\x89PNG\r\n\x1a\n' + b'0' * 64,
                    content_type='image/png',
                )
                self.author.profile.save()
                html = self.client.get(reverse('website:index')).content.decode()
                self.assertIn('place_author_avatar', html)
                self.assertIn(self.author.profile.avatar.url, html)

    def test_posts_are_ordered_by_views(self):
        less_read = self.make_post('Less read', views=5)
        response = self.client.get(reverse('website:index'))
        titles = [post.title for post in response.context['popular_places']]
        self.assertEqual(titles[0], 'Cinque Terre')
        self.assertIn(less_read.title, titles)

    def test_recent_trips_are_the_newest_three(self):
        for index in range(4):
            self.make_post('Trip {}'.format(index), published_date=timezone.now())
        response = self.client.get(reverse('website:index'))
        self.assertLessEqual(len(response.context['recent_trips']), 3)

    def test_home_page_without_any_post_still_loads(self):
        Post.objects.all().delete()
        Category.objects.all().delete()

        response = self.client.get(reverse('website:index'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['destinations'], [])
        self.assertEqual(response.context['popular_places'], [])

    def test_the_video_button_opens_youtube_directly(self):
        response = self.client.get(reverse('website:index'))
        html = response.content.decode()
        video_url = response.context['video_url']
        self.assertIn('youtube.com/watch', video_url)
        self.assertTrue(response.context['video_id'])
        self.assertIn(response.context['video_id'], html)
        # the play button is a plain link now: no lightbox class for main.js to
        # turn into a popup, and no second "Watch on YouTube" pill beside it
        self.assertIn('class="video_play_button" href="%s"' % video_url, html)
        self.assertNotIn('popup-video', html)
        self.assertNotIn('video_open_link', html)
        self.assertNotIn('Watch on YouTube', html)

    def test_footer_destinations_are_the_same_categories(self):
        response = self.client.get(reverse('website:index'))
        self.assertIn('href="/blog/category/Italy/"', response.content.decode())

    def test_social_icons_open_travel_pages_not_placeholders(self):
        html = self.client.get(reverse('website:index')).content.decode()
        for network, url in SOCIAL_LINKS.items():
            with self.subTest(network=network):
                self.assertIn('href="%s"' % url, html)
        # the header and the footer both used to point at "#"
        self.assertNotIn('href="#"><i class="fa-brands', html)
        for url in SOCIAL_LINKS.values():
            with self.subTest(url=url):
                self.assertTrue(url.startswith('https://'))


@override_settings(MEDIA_ROOT=tempfile.mkdtemp(prefix='travelo-test-media-'))
class FollowingFeedTests(TestCase):
    """The home page shows a followed people feed to the reader who follows."""

    def setUp(self):
        from accounts.models import Follow
        self.reader = User.objects.create_user('reader', 'reader@example.com', '12345678')
        self.star = User.objects.create_user('star', 'star@example.com', '12345678')
        self.other = User.objects.create_user('other', 'other@example.com', '12345678')
        self.stranger = User.objects.create_user('stranger', 'stranger@example.com', '12345678')
        self.first = Post.objects.create(
            author=self.star, title='A star story', content='<p>star</p>',
            status=True, published_date=timezone.now() - timedelta(days=1),
        )
        self.second = Post.objects.create(
            author=self.other, title='Another story', content='<p>other</p>',
            status=True, published_date=timezone.now(),
        )
        Post.objects.create(
            author=self.stranger, title='Not followed', content='<p>no</p>',
            status=True, published_date=timezone.now(),
        )
        Follow.objects.create(follower=self.reader, following=self.star)
        Follow.objects.create(follower=self.reader, following=self.other)

    def test_a_visitor_does_not_get_the_feed(self):
        html = self.client.get(reverse('website:index')).content.decode()

        self.assertNotIn('From People You Follow', html)

    def test_the_logged_in_reader_gets_the_feed(self):
        self.client.force_login(self.reader)

        response = self.client.get(reverse('website:index'))

        self.assertContains(response, 'From People You Follow')
        titles = [post.title for post in response.context['following_posts']]
        self.assertEqual(titles, ['Another story', 'A star story'])
        self.assertNotIn('Not followed', titles)
        self.assertContains(response, reverse('blog:following'))

    def test_following_somebody_without_posts_shows_no_feed(self):
        from accounts.models import Follow
        quiet = User.objects.create_user('quiet', 'quiet@example.com', '12345678')
        Follow.objects.filter(follower=self.reader).delete()
        Follow.objects.create(follower=self.reader, following=quiet)
        self.client.force_login(self.reader)

        response = self.client.get(reverse('website:index'))

        self.assertNotContains(response, 'From People You Follow')
        self.assertEqual(list(response.context['following_posts']), [])

    def test_the_feed_keeps_drafts_private_and_scheduled_out(self):
        Post.objects.create(
            author=self.star, title='A draft', content='<p>d</p>',
            status=False, published_date=None,
        )
        Post.objects.create(
            author=self.star, title='Private', content='<p>p</p>',
            status=True, published_date=timezone.now(), is_private=True,
        )
        Post.objects.create(
            author=self.star, title='Scheduled', content='<p>s</p>',
            status=True, published_date=timezone.now() + timedelta(days=2),
        )
        self.client.force_login(self.reader)

        response = self.client.get(reverse('website:index'))

        titles = [post.title for post in response.context['following_posts']]
        self.assertEqual(titles, ['Another story', 'A star story'])

    def test_the_feed_stops_at_three_cards(self):
        for index in range(5):
            Post.objects.create(
                author=self.star, title='Extra {}'.format(index),
                content='<p>x</p>', status=True, published_date=timezone.now(),
            )
        self.client.force_login(self.reader)

        response = self.client.get(reverse('website:index'))

        self.assertEqual(len(response.context['following_posts']), 3)

    def test_the_count_in_the_subtitle_is_the_number_of_people(self):
        self.client.force_login(self.reader)

        response = self.client.get(reverse('website:index'))

        self.assertEqual(response.context['following_count'], 2)
        self.assertContains(response, '2 people you follow')


class SeedDemoCommandTests(TestCase):
    def run_seed(self, *args):
        # the command prints a line per post, that is noise inside the tests
        call_command('seed_demo', *args, stdout=io.StringIO(), stderr=io.StringIO())

    def test_it_creates_the_demo_data(self):
        self.run_seed()
        self.assertEqual(Post.objects.filter(status=True).count(), len(POSTS))
        self.assertGreaterEqual(Category.objects.count(), len(POSTS))

    def test_it_creates_a_superuser_called_admin(self):
        self.run_seed()
        admin = User.objects.get(username='admin')
        self.assertTrue(admin.is_superuser)
        self.assertTrue(admin.check_password('1234'))

    def test_running_it_twice_does_not_duplicate_posts(self):
        self.run_seed()
        posts = Post.objects.count()
        self.run_seed()
        self.assertEqual(Post.objects.count(), posts)

    def test_reset_removes_the_previous_posts(self):
        self.run_seed()
        Post.objects.create(
            title='Old leftover',
            author=None,
            content='x',
            status=True,
        )
        self.run_seed('--reset')
        self.assertFalse(Post.objects.filter(title='Old leftover').exists())

    def test_every_post_gets_a_cover_image(self):
        self.run_seed()
        for post in Post.objects.all():
            with self.subTest(post=post.title):
                self.assertTrue(post.image)
                self.assertTrue(post.image.storage.exists(post.image.name))

class SeedCommunityCommandTests(TestCase):
    """A wider cast of demo people: writers, readers, follows and little islands."""

    def setUp(self):
        # the covers are copied into media, keep that inside a temp folder
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)
        self.media_override = override_settings(MEDIA_ROOT=self.media)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)

    def run_seed(self):
        call_command(
            'seed_community', stdout=io.StringIO(), stderr=io.StringIO()
        )

    def test_it_adds_people_with_a_filled_profile(self):
        self.run_seed()

        for name in (
            'neda', 'kian', 'omid', 'leila', 'arash', 'mina', 'sahar',
        ):
            with self.subTest(name=name):
                user = User.objects.get(username=name)
                self.assertTrue(user.profile.bio)
                self.assertTrue(user.profile.location)
        self.assertTrue(User.objects.get(username='neda').check_password('1234'))

    def test_some_people_have_followers_and_some_have_none(self):
        self.run_seed()

        neda = User.objects.get(username='neda')
        arash = User.objects.get(username='arash')
        mina = User.objects.get(username='mina')

        self.assertGreater(neda.followers.count(), 0)
        # an island: nobody follows him and he follows nobody
        self.assertEqual(arash.followers.count(), 0)
        self.assertEqual(arash.following.count(), 0)
        # a pure reader: follows others, has no followers
        self.assertGreater(mina.following.count(), 0)
        self.assertEqual(mina.followers.count(), 0)

    def test_the_stories_are_public_and_look_finished(self):
        self.run_seed()

        self.assertEqual(Post.objects.filter(author__username='neda').count(), 3)
        for post in Post.objects.all():
            with self.subTest(post=post.title):
                self.assertTrue(post.status)
                self.assertFalse(post.is_private)
                self.assertIsNotNone(post.published_date)
                self.assertLessEqual(post.published_date, timezone.now())
                self.assertTrue(post.category.exists())
                self.assertGreater(post.tags.count(), 0)
                self.assertTrue(post.image)
                self.assertTrue(post.image.storage.exists(post.image.name))

    def test_a_reader_can_be_a_person_without_posts(self):
        self.run_seed()

        mina = User.objects.get(username='mina')

        self.assertFalse(Post.objects.filter(author=mina).exists())
        self.assertTrue(mina.profile.bio)

    def test_some_stories_carry_hearts_and_stars_and_some_do_not(self):
        self.run_seed()

        self.assertTrue(PostLike.objects.exists())
        self.assertTrue(PostReview.objects.exists())
        quiet = Post.objects.filter(title='What living in Zurich really costs').get()
        self.assertFalse(quiet.likes.exists())
        self.assertFalse(quiet.reviews.exists())

    def test_every_person_gets_a_drawn_avatar(self):
        self.run_seed()

        for name in ('neda', 'kian', 'omid', 'leila', 'arash', 'mina', 'sahar'):
            with self.subTest(name=name):
                user = User.objects.get(username=name)
                self.assertTrue(user.profile.avatar)
                path = Path(user.profile.avatar.path)
                self.assertTrue(path.exists())
                with Image.open(path) as picture:
                    self.assertEqual(picture.size, (512, 512))
                    self.assertEqual(picture.format, 'PNG')

    def test_the_avatar_of_a_person_is_their_own_colour(self):
        self.run_seed()

        first = Path(User.objects.get(username='neda').profile.avatar.path)
        second = Path(User.objects.get(username='kian').profile.avatar.path)

        self.assertNotEqual(first.read_bytes(), second.read_bytes())

    def test_an_avatar_is_drawn_once(self):
        self.run_seed()
        path = Path(User.objects.get(username='neda').profile.avatar.path)
        before = path.read_bytes()

        self.run_seed()

        self.assertEqual(before, path.read_bytes())

    def test_a_picture_somebody_uploaded_is_not_replaced(self):
        user = User.objects.create_user('neda', 'neda@example.com', 'ownpass')
        user.profile.bio = 'mine'
        user.profile.avatar.name = 'avatars/neda-own.png'
        user.profile.save()

        self.run_seed()

        user.refresh_from_db()
        user.profile.refresh_from_db()
        self.assertEqual(user.profile.avatar.name, 'avatars/neda-own.png')

    def test_the_shipped_face_wins_over_the_initials(self):
        source = Path(settings.BASE_DIR) / 'media' / 'avatars' / 'neda.jpg'
        if not source.exists():
            self.skipTest('the repository ships no faces')
        target = Path(self.media) / 'avatars'
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target / 'neda.jpg')

        self.run_seed()

        user = User.objects.get(username='neda')
        self.assertEqual(user.profile.avatar.name, 'avatars/neda.jpg')
        self.assertTrue((Path(self.media) / user.profile.avatar.name).exists())

    def test_the_old_demo_accounts_get_the_face_too(self):
        for name in ('mamad', 'sara', 'admin'):
            source = Path(settings.BASE_DIR) / 'media' / 'avatars' / '{}.jpg'.format(name)
            if not source.exists():
                self.skipTest('the repository ships no faces')
            target = Path(self.media) / 'avatars'
            target.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, target / '{}.jpg'.format(name))
            User.objects.create_user(name, '{}@example.com'.format(name), 'ownpass')

        self.run_seed()

        for name in ('mamad', 'sara', 'admin'):
            with self.subTest(name=name):
                self.assertEqual(
                    User.objects.get(username=name).profile.avatar.name,
                    'avatars/{}.jpg'.format(name),
                )

    def test_running_it_twice_changes_nothing(self):
        self.run_seed()
        first = (
            User.objects.count(), Post.objects.count(), Follow.objects.count(),
            PostLike.objects.count(), PostReview.objects.count(),
        )

        self.run_seed()

        self.assertEqual(first, (
            User.objects.count(), Post.objects.count(), Follow.objects.count(),
            PostLike.objects.count(), PostReview.objects.count(),
        ))

    def test_an_existing_person_is_not_rewritten(self):
        mamad = User.objects.create_user('mamad', 'mamad@example.com', 'ownpass')
        mamad.profile.bio = 'my own words'
        mamad.profile.save()

        self.run_seed()

        mamad.refresh_from_db()
        mamad.profile.refresh_from_db()
        self.assertEqual(mamad.profile.bio, 'my own words')
        self.assertTrue(mamad.check_password('ownpass'))
        self.assertFalse(Post.objects.filter(author=mamad).exists())


class TestimonialTests(TestCase):
    """The home page carousel shows quotes written by real accounts."""

    def setUp(self):
        self.user = User.objects.create_user(
            'elif', 'elif@example.com', 'p4ss!word'
        )
        self.user.first_name = 'Elif'
        self.user.last_name = 'Kaya'
        self.user.save()
        # a story that is new, so the carousel has something to react to
        self.post = Post.objects.create(
            author=self.user,
            title='A week in Lisbon',
            content='<p>trams and tiles</p>',
            status=True,
            published_date=timezone.now() - timedelta(days=1),
        )

    def home(self):
        return self.client.get(reverse('website:index')).content.decode()

    def quote(self, user, text, published=True):
        return Testimonial.objects.create(
            author=user, quote=text, is_published=published
        )

    def test_a_published_quote_is_signed_with_the_account_name(self):
        self.quote(self.user, 'The Brazil write up got the rainy season right.')
        html = self.home()
        self.assertIn('The Brazil write up got the rainy season right.', html)
        self.assertIn('- Elif Kaya', html)

    def test_a_quote_that_waits_for_an_editor_is_hidden(self):
        self.quote(self.user, 'Not approved yet.', published=False)
        html = self.home()
        self.assertNotIn('Not approved yet.', html)
        self.assertNotIn('testmonial_active', html)

    def test_the_section_is_gone_without_published_quotes(self):
        self.assertNotIn('testmonial_active', self.home())

    def test_a_person_without_a_picture_gets_a_generic_person(self):
        self.quote(self.user, 'A quote.')
        html = self.home()
        # the neutral person, not one of the stock portraits
        self.assertIn('author_thumb_blank', html)
        self.assertIn('fa-regular fa-user', html)
        self.assertNotIn('img/testmonial/author', html)

    def test_the_profile_picture_replaces_the_template_portrait(self):
        self.quote(self.user, 'A quote.')
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                self.user.profile.avatar = SimpleUploadedFile(
                    'face.png',
                    b'\x89PNG\r\n\x1a\n' + b'0' * 64,
                    content_type='image/png',
                )
                self.user.profile.save()
                avatar_url = self.user.profile.avatar.url
                html = self.home()
        self.assertIn(avatar_url, html)
        self.assertNotIn('img/testmonial/author', html)

    def test_the_carousel_stops_at_the_number_of_live_stories(self):
        for name in ('sara', 'mamad'):
            other = User.objects.create_user(name, f'{name}@example.com', 'x!Pass123')
            self.quote(other, f'Quote by {name}.')
        html = self.home()
        # one live story, so at most one quote is rendered even though three exist
        self.assertEqual(html.count('single_carousel'), 1)

    def test_no_live_story_means_no_carousel(self):
        self.post.delete()
        self.quote(self.user, 'Still a nice quote.')
        html = self.home()
        self.assertNotIn('Still a nice quote.', html)
        self.assertNotIn('testmonial_active', html)

    def test_an_old_post_without_feedback_is_not_a_story(self):
        self.post.published_date = timezone.now() - timedelta(days=90)
        self.post.save()
        self.quote(self.user, 'Still a nice quote.')
        self.assertNotIn('testmonial_active', self.home())

    def test_an_old_post_with_one_approved_comment_still_counts(self):
        self.post.published_date = timezone.now() - timedelta(days=90)
        self.post.save()
        Comment.objects.create(
            post=self.post, name='Dana', email='dana@example.com',
            message='Is the food good?', approved=True,
        )
        self.quote(self.user, 'Still a nice quote.')
        self.assertIn('testmonial_active', self.home())


class ImageVariantsTests(TestCase):
    """A cover gets small copies, and the page offers them to the browser."""

    def setUp(self):
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)
        media_override = override_settings(MEDIA_ROOT=self.media)
        media_override.enable()
        self.addCleanup(media_override.disable)

        self.author = User.objects.create_user('writer', email='writer@example.com', password='1234')
        self.post = Post.objects.create(
            title='Cinque Terre',
            author=self.author,
            content='<p>Five villages on the cliffs.</p>',
            status=True,
            published_date=timezone.now(),
        )

    def attach_picture(self, width=1600, height=900, name='cover.jpg'):
        buffer = io.BytesIO()
        Image.new('RGB', (width, height), '#336699').save(buffer, format='JPEG')
        return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/jpeg')

    def run_variants(self):
        out = io.StringIO()
        call_command('make_image_variants', stdout=out, stderr=io.StringIO())
        return out.getvalue()

    def test_it_draws_every_width_of_a_cover(self):
        self.post.image = self.attach_picture()
        self.post.save()

        self.run_variants()

        for width in (400, 800, 1200):
            with self.subTest(width=width):
                path = Path(self.media) / 'blog' / 'cover.w{}.jpg'.format(width)
                self.assertTrue(path.exists())
                with Image.open(path) as picture:
                    self.assertEqual(picture.width, width)
                    # the cover is 16:9, the copies keep the shape
                    self.assertEqual(picture.height, round(width * 9 / 16))

    def test_the_srcset_lists_the_copies_that_exist(self):
        self.post.image = self.attach_picture()
        self.post.save()

        self.run_variants()

        srcset = images.srcset_for(self.post.image.name, images.COVER_WIDTHS)
        self.assertEqual(
            srcset,
            '/media/blog/cover.w400.jpg 400w, '
            '/media/blog/cover.w800.jpg 800w, '
            '/media/blog/cover.w1200.jpg 1200w',
        )

    def test_a_picture_without_copies_returns_an_empty_srcset(self):
        self.post.image = self.attach_picture()
        self.post.save()

        self.assertEqual(images.srcset_for(self.post.image.name, images.COVER_WIDTHS), '')
        html = self.client.get(self.post.get_absolute_url()).content.decode()
        self.assertIn('srcset=""', html)

    def test_a_small_picture_is_not_enlarged(self):
        self.post.image = self.attach_picture(width=300, height=169)
        self.post.save()

        self.run_variants()

        self.assertFalse((Path(self.media) / 'blog' / 'cover.w400.jpg').exists())

    def test_running_it_twice_draws_nothing_the_second_time(self):
        self.post.image = self.attach_picture()
        self.post.save()

        self.assertIn('3 copies drawn', self.run_variants())
        self.assertIn('0 copies drawn', self.run_variants())

    def test_the_filter_reads_a_url_as_well_as_a_picture(self):
        self.post.image = self.attach_picture()
        self.post.save()
        self.run_variants()

        from website.templatetags.website_tags import srcset
        self.assertEqual(srcset(self.post.image), srcset(self.post.image.url))
        self.assertEqual(srcset(settings.STATIC_URL + 'img/logo.png'), '')

    def test_the_avatars_get_their_own_small_widths(self):
        self.author.profile.avatar = self.attach_picture(512, 512, 'face.jpg')
        self.author.profile.save()

        self.run_variants()

        for width in (96, 192):
            self.assertTrue((Path(self.media) / 'avatars' / 'face.w{}.jpg'.format(width)).exists())


class SeoHeadTests(TestCase):
    """The head of every page says what the page is, once and clearly."""

    def setUp(self):
        self.author = User.objects.create_user('writer', email='writer@example.com', password='1234')
        self.author.profile.bio = 'Writes about the sea.'
        self.author.profile.save()
        self.post = Post.objects.create(
            title='Cinque Terre',
            author=self.author,
            content='<p>Five villages stacked on the cliffs.</p>',
            status=True,
            published_date=timezone.now(),
        )

    def head(self, url, **params):
        response = self.client.get(url, **params)
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_archive_canonical_retains_only_the_page(self):
        for i in range(3):
            Post.objects.create(author=self.author, title=f'Trip {i}', content='Trip',
                                status=True, published_date=timezone.now())
        html = self.head('/blog/', data={'page': '2', 'utm_source': 'mail'})
        self.assertIn('rel="canonical" href="http://testserver/blog/?page=2"', html)
        self.assertIn('property="og:url" content="http://testserver/blog/?page=2"', html)
        self.assertIn('Page 2 - Travelo</title>', html)
        self.assertNotIn('?page=1"', self.head('/blog/?page=1').split('</head>')[0])

    def test_public_page_headings_and_empty_archive(self):
        for path in ['/', '/about/', '/contact/', '/blog/']:
            self.assertEqual(self.head(path).count('<h1'), 1, path)
        self.assertIn('noindex, follow', self.head('/blog/tag/missing/'))
        self.assertIn('/blog/</loc>', self.head('/sitemap.xml'))

    def test_the_home_page_names_the_site_and_the_places(self):
        html = self.head(reverse('website:index'))

        self.assertIn('<link rel="canonical"', html)
        self.assertIn('<meta property="og:title"', html)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', html)
        self.assertIn('<meta name="robots" content="index, follow">', html)
        self.assertIn('"@type": "WebSite"', html)
        self.assertIn('"@type": "Organization"', html)

    def test_the_canonical_url_drops_the_query_string(self):
        html = self.head(reverse('website:index'), data={'utm_source': 'mail'})

        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1)
        self.assertNotIn('utm_source', canonical)
        self.assertTrue(canonical.endswith('/'))

    def test_a_post_carries_the_article_schema_and_its_own_picture(self):
        html = self.head(self.post.get_absolute_url())

        self.assertIn('"@type": "BlogPosting"', html)
        self.assertIn('"headline": "Cinque Terre"', html)
        self.assertIn('"@id": "http://testserver/blog/{}/"'.format(self.post.pk), html)
        self.assertIn('<meta property="article:published_time"', html)
        self.assertIn('<meta property="og:type" content="article">', html)

    def test_article_breadcrumbs(self):
        self.post.title = 'A "trip" & a walk'
        self.post.save()
        page = self.head(self.post.get_absolute_url())
        scripts = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
        trail = next(x for x in map(json.loads, scripts) if x.get('@type') == 'BreadcrumbList')
        items = trail['itemListElement']
        self.assertEqual(items[1]['item'], 'http://testserver/blog/')
        self.assertEqual(items[2]['name'], self.post.title)

    def test_sitemap_includes_only_public_stories_and_their_topics(self):
        from blog.models import Category
        parent = Category.objects.create(name='Destinations')
        self.post.category.add(Category.objects.create(name='Italy', parent=parent))
        xml = self.head('/sitemap.xml')
        for path in ['/blog/category/Italy/', '/blog/category/Destinations/', self.post.get_absolute_url()]:
            self.assertIn(path, xml)
        self.post.login_require = True
        self.post.save()
        xml = self.head('/sitemap.xml')
        self.assertNotIn(self.post.get_absolute_url(), xml)
        self.assertNotIn('/blog/category/', xml)

    def test_a_profile_is_a_person_page(self):
        html = self.head(self.author.profile.get_absolute_url())

        self.assertIn('"@type": "ProfilePage"', html)
        self.assertIn('"@type": "Person"', html)
        self.assertIn('"description": "Writes about the sea."', html)
        self.assertIn('<meta property="og:type" content="profile">', html)

    def test_a_search_result_is_not_indexed(self):
        html = self.head(reverse('blog:search'), data={'s': 'Cinque'})

        self.assertIn('<meta name="robots" content="noindex, follow">', html)

    def test_wwww_is_redirected_to_the_bare_host(self):
        with override_settings(ALLOWED_HOSTS=['testserver', 'www.testserver']):
            response = self.client.get('/', HTTP_HOST='www.testserver')

        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], 'http://testserver/')

    def test_the_bare_host_is_not_redirected(self):
        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)

    def test_analytics_is_absent_until_an_id_is_configured(self):
        self.assertNotIn('googletagmanager', self.head(reverse('website:index')))

        with override_settings(GOOGLE_ANALYTICS_ID='G-TEST123'):
            html = self.head(reverse('website:index'))

        self.assertIn('googletagmanager.com/gtag/js?id=G-TEST123', html)

    def test_the_fonts_are_not_loaded_from_google(self):
        html = self.head(reverse('website:index'))

        self.assertNotIn('fonts.googleapis.com', html)
        self.assertNotIn('fonts.googleapis.com', Path('statics/css/style.css').read_text())
        self.assertIn('webfonts/rubik-latin.woff2', html)


class HeroPhotoTests(TestCase):
    """The home page preloads a hero photo, and the stylesheet has to paint it.

    The two drifted apart once: the preload asked for img/hero/italy-900.jpg
    while travelo-custom.css repainted .slider_bg_1 with the 500 KB
    img/banner/hero1.jpg, so a phone downloaded both and the photo the page did
    show arrived last.
    """

    def test_the_last_stylesheet_paints_the_photo_the_page_preloads(self):
        css = ''
        for name in ('style.css', 'travelo-custom.css'):
            css += Path('statics/css', name).read_text()

        urls = re.findall(r'\.slider_bg_1\s*\{\s*background-image:\s*url\(([^)]+)\)', css)

        self.assertTrue(urls, 'no .slider_bg_1 background found')
        self.assertIn('img/hero/italy', urls[-1])

    def test_the_preload_covers_a_phone_and_a_desktop(self):
        html = self.client.get(reverse('website:index')).content.decode()

        self.assertIn('rel="preload"', html)
        self.assertIn('hero/italy-900', html)
        self.assertIn('hero/italy.jpg', html)
        self.assertIn('fetchpriority="high"', html)


class FaviconTests(TestCase):
    def test_browser_icon_redirects_to_static_asset(self):
        self.assertRedirects(self.client.get('/favicon.ico'),
                             settings.STATIC_URL + 'img/favicon.ico',
                             fetch_redirect_response=False)


@override_settings(INTERNAL_IPS=[])
class NotFoundPageTests(TestCase):
    def test_missing_route_and_missing_post_use_the_site_template(self):
        for debug in (True, False):
            for url in ('/off-the-map/', '/blog/999999/'):
                with self.subTest(debug=debug, url=url), override_settings(DEBUG=debug):
                    response = self.client.get(url)
                    self.assertEqual(response.status_code, 404)
                    self.assertTemplateUsed(response, '404.html')
                    self.assertTemplateUsed(response, 'base.html')
                    self.assertContains(response, 'noindex, follow', status_code=404)
                    for name in ('website:index', 'blog:index'):
                        self.assertContains(response, f'href="{reverse(name)}"', status_code=404)
                    self.assertNotContains(response, 'URLconf', status_code=404)

    @override_settings(DEBUG=True)
    def test_missing_slash_still_redirects(self):
        self.assertRedirects(self.client.get('/accounts/signup'), '/accounts/signup/', status_code=301)
