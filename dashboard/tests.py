"""Tests for the logged in pages: profile, posts and the feedback on them."""
import io
import shutil
import tempfile
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from blog.models import Category, Comment, CommentReply, Post
from website.models import Testimonial


def png_upload(name='face.png', size=(80, 80), color=(30, 200, 180)):
    buffer = io.BytesIO()
    Image.new('RGB', size, color).save(buffer, 'PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


class DashboardTestCase(TestCase):
    """Two people with one post each; urls carry ids, not owners."""

    password = 'Wr1ter!secret'

    def setUp(self):
        self.user = User.objects.create_user(
            'writer', 'writer@example.com', self.password
        )
        self.other = User.objects.create_user(
            'other', 'other@example.com', '0ther!secret'
        )
        self.post = Post.objects.create(
            author=self.user, title='Mine', content='<p>mine</p>',
            status=True, published_date=timezone.now(),
        )
        self.foreign = Post.objects.create(
            author=self.other, title='Theirs', content='<p>theirs</p>',
            status=True, published_date=timezone.now(),
        )

    def login(self, user=None, password=None):
        user = user or self.user
        self.assertTrue(self.client.login(
            username=user.username, password=password or self.password
        ))


class AccessTests(DashboardTestCase):
    def test_anonymous_visitor_is_sent_to_the_login_form(self):
        url = reverse('dashboard:overview')

        response = self.client.get(url)

        self.assertRedirects(
            response, f'{reverse("accounts:login")}?next={url}'
        )

    def test_another_persons_post_is_a_404(self):
        self.login(self.other, '0ther!secret')

        for name in ('dashboard:post_detail', 'dashboard:post_edit',
                     'dashboard:post_delete'):
            with self.subTest(name=name):
                response = self.client.get(reverse(name, args=[self.post.pk]))
                self.assertEqual(response.status_code, 404)

    def test_another_person_cannot_touch_a_comment(self):
        comment = Comment.objects.create(
            post=self.foreign, name='Gina', email='gina@example.com',
            message='hello', approved=False,
        )
        self.login()

        approve = reverse(
            'dashboard:comment_approve', args=[self.foreign.pk, comment.pk]
        )
        reply = reverse(
            'dashboard:comment_reply', args=[self.foreign.pk, comment.pk]
        )

        self.assertEqual(self.client.post(approve).status_code, 404)
        self.assertEqual(
            self.client.post(reply, {'message': 'hi'}).status_code, 404
        )
        comment.refresh_from_db()
        self.assertFalse(comment.approved)
        self.assertFalse(CommentReply.objects.exists())

    def test_post_list_only_shows_my_posts(self):
        self.login()

        response = self.client.get(reverse('dashboard:post_list'))

        self.assertEqual(list(response.context['posts']), [self.post])

    def test_protected_actions_need_post(self):
        self.login()

        for name in ('dashboard:comment_approve', 'dashboard:comment_reply'):
            with self.subTest(name=name):
                url = reverse(name, args=[self.post.pk, 1])
                self.assertEqual(self.client.get(url).status_code, 405)


class OverviewTests(DashboardTestCase):
    def test_stats_are_scoped_to_the_logged_in_person(self):
        self.post.counted_views = 12
        self.post.save(update_fields=['counted_views'])
        Post.objects.create(
            author=self.user, title='Draft', content='<p>later</p>',
            status=False, published_date=None,
        )
        Comment.objects.create(
            post=self.post, name='Ada', email='ada@example.com',
            message='live one', approved=True,
        )
        Comment.objects.create(
            post=self.post, name='Bea', email='bea@example.com',
            message='waiting', approved=False,
        )
        Comment.objects.create(
            post=self.foreign, name='Cid', email='cid@example.com',
            message='not mine', approved=False,
        )
        self.login()

        response = self.client.get(reverse('dashboard:overview'))
        counts = response.context['counts']

        self.assertEqual(counts['total'], 2)
        self.assertEqual(counts['published'], 1)
        self.assertEqual(counts['drafts'], 1)
        self.assertEqual(response.context['total_views'], 12)
        self.assertEqual(response.context['total_comments'], 2)
        self.assertEqual(response.context['pending_comments'], 1)

    def test_a_published_status_without_a_date_still_counts_as_a_draft(self):
        Post.objects.create(
            author=self.user, title='No date', content='<p>?</p>',
            status=True, published_date=None,
        )
        self.login()

        counts = self.client.get(reverse('dashboard:overview')).context['counts']

        self.assertEqual(counts['total'], 2)
        self.assertEqual(counts['published'], 1)
        self.assertEqual(counts['drafts'], 1)


class ProfileEditTests(DashboardTestCase):
    """The profile form edits the User row and the Profile row together."""

    @classmethod
    def setUpClass(cls):
        cls._media_root = tempfile.mkdtemp(prefix='travelo-test-media-')
        cls._override = override_settings(MEDIA_ROOT=cls._media_root)
        cls._override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._override.disable()
        shutil.rmtree(cls._media_root, ignore_errors=True)

    def fill_profile(self, **overrides):
        data = {
            'first_name': 'Roya',
            'last_name': 'Karimi',
            'email': 'roya@example.com',
            'bio': 'Slow trains and long walks.',
            'location': 'Tehran',
            'website': 'https://roya.example.com',
        }
        data.update(overrides)
        return data

    def test_profile_page_opens(self):
        self.login()

        response = self.client.get(reverse('dashboard:profile'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Your profile')
        self.assertContains(response, 'Save profile')

    def test_names_email_and_profile_fields_are_saved(self):
        self.login()

        response = self.client.post(
            reverse('dashboard:profile'), self.fill_profile()
        )

        self.assertRedirects(response, reverse('dashboard:profile'))
        self.user.refresh_from_db()
        profile = self.user.profile
        profile.refresh_from_db()
        self.assertEqual(self.user.first_name, 'Roya')
        self.assertEqual(self.user.last_name, 'Karimi')
        self.assertEqual(self.user.email, 'roya@example.com')
        self.assertEqual(profile.bio, 'Slow trains and long walks.')
        self.assertEqual(profile.location, 'Tehran')
        self.assertEqual(profile.website, 'https://roya.example.com')
        self.assertEqual(profile.display_name, 'Roya Karimi')

    def test_an_email_used_by_someone_else_is_rejected(self):
        self.login()

        response = self.client.post(
            reverse('dashboard:profile'), self.fill_profile(email='other@example.com')
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('email', response.context['form'].errors)
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.email, 'other@example.com')

    def test_avatar_upload_is_stored_and_raises_completion(self):
        self.login()
        self.assertLess(self.user.profile.completion, 100)

        response = self.client.post(
            reverse('dashboard:profile'),
            self.fill_profile(avatar=png_upload()),
        )

        self.assertRedirects(response, reverse('dashboard:profile'))
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.avatar)
        self.assertTrue(self.user.profile.avatar.name.startswith('avatars/'))
        self.assertEqual(self.user.profile.completion, 100)

    def test_a_big_avatar_is_turned_down(self):
        self.login()

        with mock.patch('dashboard.forms.MAX_AVATAR_MB', 0):
            response = self.client.post(
                reverse('dashboard:profile'),
                self.fill_profile(avatar=png_upload()),
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn('avatar', response.context['form'].errors)
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.avatar)

    def test_a_non_image_avatar_is_turned_down(self):
        self.login()
        upload = SimpleUploadedFile('notes.txt', b'not an image', content_type='text/plain')

        response = self.client.post(
            reverse('dashboard:profile'), self.fill_profile(avatar=upload)
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('avatar', response.context['form'].errors)


class PasswordChangeTests(DashboardTestCase):
    def test_wrong_current_password_leaves_everything_alone(self):
        self.login()

        response = self.client.post(reverse('dashboard:password'), {
            'old_password': 'not-the-password',
            'new_password1': 'N3w!password',
            'new_password2': 'N3w!password',
        })

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

    def test_a_short_new_password_is_rejected(self):
        self.login()

        response = self.client.post(reverse('dashboard:password'), {
            'old_password': self.password,
            'new_password1': 'Ab1',
            'new_password2': 'Ab1',
        })

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.password))

    def test_new_password_is_saved_and_the_session_stays_logged_in(self):
        self.login()

        response = self.client.post(reverse('dashboard:password'), {
            'old_password': self.password,
            'new_password1': 'N3w!password',
            'new_password2': 'N3w!password',
        })

        self.assertRedirects(response, reverse('dashboard:profile'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('N3w!password'))
        self.assertEqual(
            self.client.get(reverse('dashboard:overview')).status_code, 200
        )


class PostWritingTests(DashboardTestCase):
    def post_data(self, **overrides):
        data = {
            'title': 'A new place',
            'content': '<p>We went there and it was good.</p>',
            'category': [],
            'tags': '',
            'login_require': '',
        }
        data.update(overrides)
        return data

    def test_the_form_starts_published(self):
        self.login()

        form = self.client.get(reverse('dashboard:post_create')).context['form']

        self.assertTrue(form.fields['status'].initial)

    def test_create_publishes_and_stamps_the_date(self):
        self.login()

        response = self.client.post(
            reverse('dashboard:post_create'),
            self.post_data(status='on'),
        )

        post = Post.objects.get(title='A new place')
        self.assertRedirects(
            response, reverse('dashboard:post_detail', args=[post.pk])
        )
        self.assertEqual(post.author, self.user)
        self.assertTrue(post.status)
        self.assertIsNotNone(post.published_date)

    def test_create_without_the_flag_is_a_draft(self):
        self.login()

        self.client.post(reverse('dashboard:post_create'), self.post_data())

        post = Post.objects.get(title='A new place')
        self.assertFalse(post.status)
        self.assertIsNone(post.published_date)

    def test_categories_and_tags_are_saved(self):
        self.login()
        category = Category.objects.create(name='trains')

        self.client.post(
            reverse('dashboard:post_create'),
            self.post_data(status='on', category=[category.pk], tags='slow, food'),
        )

        post = Post.objects.get(title='A new place')
        self.assertEqual(list(post.category.all()), [category])
        self.assertEqual(sorted(tag.name for tag in post.tags.all()), ['food', 'slow'])

    def test_editing_keeps_the_original_publish_date(self):
        self.login()
        original = self.post.published_date

        self.client.post(
            reverse('dashboard:post_edit', args=[self.post.pk]),
            self.post_data(title='Mine, edited', status='on'),
        )

        self.post.refresh_from_db()
        self.assertEqual(self.post.title, 'Mine, edited')
        self.assertEqual(self.post.published_date, original)

    def test_editing_can_unpublish_and_publish_again(self):
        self.login()

        self.client.post(
            reverse('dashboard:post_edit', args=[self.post.pk]),
            self.post_data(title='Mine', status=''),
        )
        self.post.refresh_from_db()
        self.assertIsNone(self.post.published_date)

        self.client.post(
            reverse('dashboard:post_edit', args=[self.post.pk]),
            self.post_data(title='Mine', status='on'),
        )
        self.post.refresh_from_db()
        self.assertIsNotNone(self.post.published_date)

    def test_delete_needs_the_confirmation_page(self):
        self.login()
        url = reverse('dashboard:post_delete', args=[self.post.pk])

        self.assertContains(self.client.get(url), 'cannot be undone')
        response = self.client.post(url)

        self.assertRedirects(response, reverse('dashboard:post_list'))
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())


class PostListTests(DashboardTestCase):
    def test_the_tabs_split_live_posts_from_drafts(self):
        draft = Post.objects.create(
            author=self.user, title='Later', content='<p>x</p>',
            status=False, published_date=None,
        )
        self.login()
        url = reverse('dashboard:post_list')

        def titles(tab):
            context = self.client.get(url, {'tab': tab}).context
            return [post.title for post in context['posts']]

        self.assertEqual(sorted(titles('all')), ['Later', 'Mine'])
        self.assertEqual(titles('published'), ['Mine'])
        self.assertEqual(titles('drafts'), [draft.title])

    def test_search_looks_at_title_and_body(self):
        Post.objects.create(
            author=self.user, title='Tehran notes', content='<p>about the bazaar</p>',
            status=True, published_date=timezone.now(),
        )
        self.login()
        url = reverse('dashboard:post_list')

        by_title = self.client.get(url, {'q': 'tehran'})
        by_body = self.client.get(url, {'q': 'bazaar'})

        self.assertEqual([p.title for p in by_title.context['posts']], ['Tehran notes'])
        self.assertEqual([p.title for p in by_body.context['posts']], ['Tehran notes'])

    def test_an_unknown_tab_falls_back_to_all(self):
        self.login()

        response = self.client.get(reverse('dashboard:post_list'), {'tab': 'nope'})

        self.assertEqual(response.context['tab'], 'all')


class CommentModerationTests(DashboardTestCase):
    def setUp(self):
        super().setUp()
        self.comment = Comment.objects.create(
            post=self.post, name='Ada', email='ada@example.com',
            message='a lovely read', approved=False,
        )

    def test_approve_toggles_the_comment(self):
        self.login()
        url = reverse(
            'dashboard:comment_approve', args=[self.post.pk, self.comment.pk]
        )

        self.client.post(url)
        self.comment.refresh_from_db()
        self.assertTrue(self.comment.approved)

        self.client.post(url)
        self.comment.refresh_from_db()
        self.assertFalse(self.comment.approved)

    def test_reply_is_signed_with_the_author(self):
        self.login()

        self.client.post(
            reverse('dashboard:comment_reply', args=[self.post.pk, self.comment.pk]),
            {'message': 'Thanks Ada, glad you liked it.'},
        )

        reply = CommentReply.objects.get()
        self.assertEqual(reply.comment, self.comment)
        self.assertEqual(reply.author, self.user)
        self.assertEqual(reply.message, 'Thanks Ada, glad you liked it.')

    def test_an_empty_reply_publishes_nothing(self):
        self.login()
        url = reverse('dashboard:comment_reply', args=[self.post.pk, self.comment.pk])

        response = self.client.post(url, {'message': '   '}, follow=True)

        self.assertFalse(CommentReply.objects.exists())
        self.assertContains(response, 'was empty')

    def test_the_post_page_lists_the_feedback(self):
        self.login()

        response = self.client.get(
            reverse('dashboard:post_detail', args=[self.post.pk])
        )

        self.assertContains(response, 'a lovely read')
        self.assertEqual(response.context['approved_comments'], 0)
        self.assertEqual(response.context['pending_comments'], 1)


class TestimonialDashboardTests(TestCase):
    """A logged in traveller writes the quote shown in the home page carousel."""

    password = 'Wr1ter!secret'
    url = None

    def setUp(self):
        self.url = reverse('dashboard:testimonial')
        self.user = User.objects.create_user(
            'elif', 'elif@example.com', self.password
        )
        self.client.login(username='elif', password=self.password)

    def test_the_page_needs_a_login(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('accounts:login'), response['Location'])

    def test_a_new_quote_is_saved_but_waits_for_an_editor(self):
        response = self.client.post(self.url, {'quote': 'The rainy season note was right.'})
        self.assertRedirects(response, self.url)
        entry = Testimonial.objects.get(author=self.user)
        self.assertFalse(entry.is_published)
        self.assertEqual(entry.quote, 'The rainy season note was right.')

    def test_saving_twice_updates_the_same_quote(self):
        self.client.post(self.url, {'quote': 'First thought.'})
        self.client.post(self.url, {'quote': 'Second thought.'})
        entries = Testimonial.objects.filter(author=self.user)
        self.assertEqual(entries.count(), 1)
        self.assertEqual(entries.first().quote, 'Second thought.')

    def test_an_edited_published_quote_stays_published(self):
        entry = Testimonial.objects.create(
            author=self.user, quote='Old text.', is_published=True
        )
        self.client.post(self.url, {'quote': 'New text.'})
        entry.refresh_from_db()
        self.assertTrue(entry.is_published)
        self.assertEqual(entry.quote, 'New text.')

    def test_an_empty_quote_is_turned_down(self):
        self.client.post(self.url, {'quote': ''})
        self.assertFalse(Testimonial.objects.filter(author=self.user).exists())

    def test_the_quote_length_has_a_cap(self):
        self.client.post(self.url, {'quote': 'x' * 401})
        self.assertFalse(Testimonial.objects.filter(author=self.user).exists())
