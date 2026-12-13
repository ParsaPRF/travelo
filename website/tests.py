import io
import tempfile
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from blog.models import Category, Post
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

class TestimonialTests(TestCase):
    """The home page carousel shows quotes written by real accounts."""

    def setUp(self):
        self.user = User.objects.create_user(
            'elif', 'elif@example.com', 'p4ss!word'
        )
        self.user.first_name = 'Elif'
        self.user.last_name = 'Kaya'
        self.user.save()

    def home(self):
        return self.client.get(reverse('website:index')).content.decode()

    def test_a_published_quote_is_signed_with_the_account_name(self):
        Testimonial.objects.create(
            author=self.user,
            quote='The Brazil write up got the rainy season right.',
            is_published=True,
        )
        html = self.home()
        self.assertIn('The Brazil write up got the rainy season right.', html)
        self.assertIn('- Elif Kaya', html)

    def test_a_quote_that_waits_for_an_editor_is_hidden(self):
        Testimonial.objects.create(
            author=self.user, quote='Not approved yet.', is_published=False
        )
        html = self.home()
        self.assertNotIn('Not approved yet.', html)
        self.assertNotIn('testmonial_active', html)

    def test_the_section_is_gone_without_published_quotes(self):
        self.assertNotIn('testmonial_active', self.home())

    def test_the_picture_comes_from_the_profile(self):
        Testimonial.objects.create(
            author=self.user, quote='A quote.', is_published=True
        )
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                self.user.profile.avatar = SimpleUploadedFile(
                    'face.png',
                    b'\x89PNG\r\n\x1a\n' + b'0' * 64,
                    content_type='image/png',
                )
                self.user.profile.save()
                self.assertEqual(
                    Testimonial.objects.get(author=self.user).avatar_url,
                    self.user.profile.avatar.url,
                )
