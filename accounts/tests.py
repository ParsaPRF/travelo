import re
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.forms import CustomUserCreationForm, EmailCodeForm
from accounts.models import MAX_ATTEMPTS, RESEND_COOLDOWN, PendingSignup

SIGNUP_DATA = {
    'username': 'newbie',
    'email': 'newbie@example.com',
    'password1': 'Sup3rSecret!23',
    'password2': 'Sup3rSecret!23',
}


def code_from_last_mail():
    return re.search(r'\b\d{6}\b', mail.outbox[-1].body).group(0)


def wrong_code(code):
    """A six digit code that is not `code`."""
    return f'{(int(code) + 1) % 1000000:06d}'


@override_settings(ACCOUNT_EMAIL_VERIFICATION=False)
class SignupTests(TestCase):
    def test_signup_to_dashboard_without_mail(self):
        signup = reverse('accounts:signup')
        self.assertNotContains(self.client.get(signup), 'six-digit code')
        with patch('accounts.views.send_signup_code') as send:
            response = self.client.post(signup, {**SIGNUP_DATA, 'email': 'Newbie@Example.com'})
            send.assert_not_called()
        self.assertRedirects(response, reverse('website:index'))
        user = User.objects.get(username='newbie')
        self.assertTrue(user.is_active)
        self.assertTrue(user.check_password(SIGNUP_DATA['password1']))
        self.assertEqual(user.email, SIGNUP_DATA['email'])
        self.assertEqual(user.profile.user_id, user.pk)
        self.assertFalse(PendingSignup.objects.exists())
        self.assertNotIn('pending_signup_id', self.client.session)
        self.assertEqual(self.client.get(reverse('dashboard:overview')).status_code, 200)
        for identifier in ('newbie', 'NEWBIE@example.com'):
            self.client.post(reverse('accounts:logout'))
            self.assertNotIn('_auth_user_id', self.client.session)
            response = self.client.post(reverse('accounts:login'), {
                'identifier': identifier, 'password': SIGNUP_DATA['password1'],
            })
            self.assertRedirects(response, reverse('website:index'))
            self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_password_spaces_survive_signup_and_login(self):
        password = '  winter sunrise!  '
        self.client.post(reverse('accounts:signup'), {
            **SIGNUP_DATA, 'password1': password, 'password2': password,
        })
        self.client.logout()
        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'newbie', 'password': password,
        })
        self.assertRedirects(response, reverse('website:index'))

    def test_invalid_signup_does_not_open_a_session(self):
        User.objects.create_user(username='other', email='newbie@example.com')
        for change in ({'email': 'NEWBIE@example.com'}, {'username': 'other', 'email': 'a@b.co'},
                       {'password2': 'different', 'email': 'a@b.co'}):
            response = self.client.post(reverse('accounts:signup'), {**SIGNUP_DATA, **change})
            self.assertTrue(response.context['form'].errors)
            self.assertNotIn('_auth_user_id', self.client.session)
        self.assertEqual(User.objects.count(), 1)

    def test_old_pending_signup_requires_the_original_password(self):
        with override_settings(ACCOUNT_EMAIL_VERIFICATION=True):
            self.client.post(reverse('accounts:signup'), SIGNUP_DATA)
        self.client.post(reverse('accounts:resend_code'))
        self.assertEqual(len(mail.outbox), 1)
        credentials = {'identifier': 'newbie', 'password': 'wrong'}
        self.client.post(reverse('accounts:login'), credentials)
        self.assertFalse(User.objects.exists())
        credentials['password'] = SIGNUP_DATA['password1']
        self.client.post(reverse('accounts:login'), credentials)
        self.assertTrue(User.objects.get(username='newbie').is_active)
        self.assertFalse(PendingSignup.objects.exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.client.get(reverse('dashboard:overview')).status_code, 200)

    def test_pending_signup_cannot_take_over_an_existing_account(self):
        with override_settings(ACCOUNT_EMAIL_VERIFICATION=True):
            self.client.post(reverse('accounts:signup'), SIGNUP_DATA)
        User.objects.create_user('other', 'NEWBIE@example.com', is_active=False)
        self.client.post(reverse('accounts:login'), {
            'identifier': 'newbie', 'password': SIGNUP_DATA['password1'],
        })
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertFalse(User.objects.get().is_active)


@override_settings(ACCOUNT_EMAIL_VERIFICATION=True)
class VerifiedSignupTests(TestCase):
    """The account must not exist until the code from the mail comes back."""

    def sign_up(self, **overrides):
        return self.client.post(reverse('accounts:signup'), {**SIGNUP_DATA, **overrides})

    def verify(self, code, **kwargs):
        return self.client.post(reverse('accounts:verify_email'), {'code': code}, **kwargs)

    def backdate_code(self):
        """Pretend the code in flight was sent long ago."""
        PendingSignup.objects.update(
            created_at=timezone.now() - RESEND_COOLDOWN - timedelta(seconds=1)
        )

    @patch('accounts.emails.send_mail', return_value=0)
    def test_failed_delivery_does_not_claim_success_or_bypass_verification(self, send):
        response = self.client.post(reverse('accounts:signup'), SIGNUP_DATA, follow=True)
        self.assertContains(response, 'We could not send mail')
        self.assertNotContains(response, 'enter the code we mailed')
        self.assertFalse(User.objects.exists())

    def test_signup_only_stores_a_pending_signup(self):
        response = self.sign_up()

        self.assertRedirects(response, reverse('accounts:verify_email'))
        self.assertFalse(User.objects.exists())
        self.assertEqual(PendingSignup.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn('_auth_user_id', self.client.session)

        pending = PendingSignup.objects.get()
        self.assertEqual(pending.email, 'newbie@example.com')
        self.assertEqual(self.client.session['pending_signup_id'], pending.pk)

    def test_mail_carries_the_code_but_the_row_does_not(self):
        self.sign_up()
        code = code_from_last_mail()

        self.assertRegex(code, r'^\d{6}$')
        pending = PendingSignup.objects.get()
        self.assertNotIn(code, pending.code_hash)
        self.assertTrue(pending.check_password('Sup3rSecret!23'))

    def test_wrong_code_creates_nothing(self):
        self.sign_up()
        response = self.verify(wrong_code(code_from_last_mail()))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.exists())
        self.assertContains(response, 'not right')
        pending = PendingSignup.objects.get()
        self.assertEqual(pending.attempts, 1)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_right_code_creates_an_active_user_and_logs_in(self):
        self.sign_up()
        response = self.verify(code_from_last_mail())

        self.assertRedirects(response, reverse('website:index'))
        user = User.objects.get(username='newbie')
        self.assertTrue(user.is_active)
        self.assertEqual(user.email, 'newbie@example.com')
        self.assertTrue(user.check_password('Sup3rSecret!23'))
        self.assertFalse(PendingSignup.objects.exists())
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_code_works_only_once(self):
        self.sign_up()
        self.verify(code_from_last_mail())
        self.client.logout()

        response = self.client.get(reverse('accounts:verify_email'))
        self.assertRedirects(response, reverse('accounts:signup'))

    def test_expired_code_is_rejected(self):
        self.sign_up()
        PendingSignup.objects.update(expires_at=timezone.now() - timedelta(seconds=1))

        response = self.verify(code_from_last_mail())

        self.assertContains(response, 'expired')
        self.assertFalse(User.objects.exists())

    def test_correct_code_on_last_attempt_works(self):
        self.sign_up()
        code = code_from_last_mail()
        PendingSignup.objects.update(attempts=MAX_ATTEMPTS - 1)
        self.assertRedirects(self.verify(code), reverse('website:index'))

    def test_five_wrong_codes_lock_the_row(self):
        self.sign_up()
        code = code_from_last_mail()
        for _ in range(MAX_ATTEMPTS):
            response = self.verify(wrong_code(code))

        self.assertContains(response, 'Too many wrong codes')
        self.verify(code)
        self.assertFalse(User.objects.exists())

    def test_resend_waits_for_the_cooldown(self):
        self.sign_up()

        response = self.client.post(reverse('accounts:resend_code'), follow=True)

        self.assertContains(response, 'Wait')
        self.assertEqual(len(mail.outbox), 1)

    def test_resend_after_the_cooldown_mails_a_new_code(self):
        self.sign_up()
        old_code = code_from_last_mail()
        self.backdate_code()

        response = self.client.post(reverse('accounts:resend_code'))
        self.assertRedirects(response, reverse('accounts:verify_email'))
        self.assertEqual(len(mail.outbox), 2)
        new_code = code_from_last_mail()
        self.assertNotEqual(old_code, new_code)

        # the code that was in flight is dead now, the new one works
        self.assertContains(self.verify(old_code), 'not right')
        response = self.verify(new_code)
        self.assertRedirects(response, reverse('website:index'))
        self.assertTrue(User.objects.filter(username='newbie', is_active=True).exists())

    def test_a_locked_row_can_ask_for_a_new_code_right_away(self):
        self.sign_up()
        code = code_from_last_mail()
        for _ in range(MAX_ATTEMPTS):
            self.verify(wrong_code(code))

        response = self.client.post(reverse('accounts:resend_code'))

        self.assertRedirects(response, reverse('accounts:verify_email'))
        self.assertEqual(len(mail.outbox), 2)

    def test_confirmed_email_cannot_sign_up_again(self):
        User.objects.create_user('first', 'same@example.com', 'pw12345678')

        response = self.sign_up(email='SAME@example.com')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already registered')
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(PendingSignup.objects.exists())

    def test_signing_up_again_replaces_the_unconfirmed_row(self):
        self.sign_up()
        first_code = code_from_last_mail()
        pending = PendingSignup.objects.get()

        # another address is another row
        self.sign_up(username='other', email='other@example.com')
        self.assertEqual(PendingSignup.objects.count(), 2)

        # the same address again updates that row, and its old code dies
        self.sign_up(username='newbieagain', email='newbie@example.com')
        self.assertEqual(PendingSignup.objects.count(), 2)
        pending.refresh_from_db()
        self.assertEqual(pending.email, 'newbie@example.com')
        self.assertEqual(pending.username, 'newbieagain')
        self.assertTrue(pending.check_password('Sup3rSecret!23'))
        self.assertEqual(len(mail.outbox), 3)
        self.assertNotEqual(code_from_last_mail(), first_code)

    def test_verify_page_without_a_pending_signup_goes_back_to_signup(self):
        response = self.client.get(reverse('accounts:verify_email'), follow=True)
        self.assertContains(response, 'no code to confirm')

    def test_login_with_unconfirmed_credentials_opens_the_code_page_again(self):
        self.sign_up()
        self.client.logout()
        self.assertNotIn('pending_signup_id', self.client.session)

        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'newbie@example.com',
            'password': 'Sup3rSecret!23',
        })

        self.assertRedirects(response, reverse('accounts:verify_email'))
        # it went out a moment ago, no second mail during the cooldown
        self.assertEqual(len(mail.outbox), 1)

        self.backdate_code()
        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'newbie@example.com',
            'password': 'Sup3rSecret!23',
        })
        self.assertRedirects(response, reverse('accounts:verify_email'))
        self.assertEqual(len(mail.outbox), 2)

    def test_login_with_wrong_password_for_a_pending_signup_still_fails(self):
        self.sign_up()
        self.client.logout()

        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'newbie@example.com',
            'password': 'not-the-password',
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'is not correct')
        self.assertEqual(len(mail.outbox), 1)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user('first', 'same@example.com', 'pw12345678')
        form = CustomUserCreationForm(data={
            'username': 'second',
            'email': 'SAME@example.com',
            'password1': 'Sup3rSecret!23',
            'password2': 'Sup3rSecret!23',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_code_form_only_takes_six_digits(self):
        self.assertTrue(EmailCodeForm(data={'code': '123456'}).is_valid())
        self.assertFalse(EmailCodeForm(data={'code': '12345'}).is_valid())
        self.assertFalse(EmailCodeForm(data={'code': '12345a'}).is_valid())

    def test_password_mismatch_is_a_top_right_alert_not_a_line_by_the_field(self):
        response = self.sign_up(password2='Different!23')

        self.assertContains(response, 'alert-region')
        self.assertContains(response, 'alert-danger')
        self.assertContains(response, 'didn’t match')
        self.assertContains(response, 'data-dismiss="alert"')
        # the old block under the form is gone, the alert carries the text
        self.assertNotContains(response, 'error-list')

    def test_signup_message_is_a_dismissible_top_right_alert(self):
        response = self.client.post(reverse('accounts:signup'), SIGNUP_DATA, follow=True)

        self.assertContains(response, 'alert-region')
        self.assertContains(response, 'alert-success')
        self.assertContains(response, 'enter the code')
        self.assertContains(response, 'data-dismiss="alert"')

    def test_wrong_code_alert_lives_in_the_alert_region(self):
        self.sign_up()
        response = self.verify(wrong_code(code_from_last_mail()))

        self.assertContains(response, 'alert-region')
        self.assertContains(response, 'alert-danger')
        self.assertContains(response, 'That code is not right')
        self.assertNotContains(response, 'error-list')


class LoginTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('someone', 'someone@example.com', 'pw12345678')

    def test_login_with_username(self):
        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'someone', 'password': 'pw12345678',
        })
        self.assertRedirects(response, reverse('website:index'))
        self.assertIn('_auth_user_id', self.client.session)

    def test_login_with_email(self):
        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'someone@example.com', 'password': 'pw12345678',
        })
        self.assertRedirects(response, reverse('website:index'))

    def test_wrong_password_shows_an_error(self):
        response = self.client.post(reverse('accounts:login'), {
            'identifier': 'someone', 'password': 'nope',
        })
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout(self):
        self.client.force_login(self.user)
        self.client.post(reverse('accounts:logout'))
        self.assertNotIn('_auth_user_id', self.client.session)


class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            'resetme', 'resetme@example.com', 'oldpassword123'
        )

    def test_reset_sends_a_link_instead_of_changing_the_password(self):
        response = self.client.post(
            reverse('accounts:forgot_password'), {'email': 'resetme@example.com'}
        )

        self.assertRedirects(response, reverse('accounts:password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('oldpassword123'))

    def test_post_with_extra_fields_cannot_change_the_password(self):
        # the old form had new_password fields, now they are simply ignored
        self.client.post(reverse('accounts:forgot_password'), {
            'username': 'resetme',
            'email': 'resetme@example.com',
            'new_password': 'hacked12345',
            'confirm_password': 'hacked12345',
        })

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('oldpassword123'))

    def test_valid_link_lets_the_user_set_a_new_password(self):
        self.client.post(reverse('accounts:forgot_password'), {'email': 'resetme@example.com'})
        link = re.search(r'http://\S+', mail.outbox[0].body).group(0)
        path = '/' + link.split('/', 3)[3]

        # the confirm view first redirects to a url with the token hidden
        response = self.client.get(path)
        self.assertEqual(response.status_code, 302)
        set_password_path = response['Location']

        response = self.client.post(set_password_path, {
            'new_password1': 'BrandNewPass!55',
            'new_password2': 'BrandNewPass!55',
        })
        self.assertRedirects(response, reverse('accounts:password_reset_complete'))

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('BrandNewPass!55'))

    def test_unknown_email_does_not_leak_that_the_account_is_missing(self):
        response = self.client.post(
            reverse('accounts:forgot_password'), {'email': 'nobody@example.com'}
        )
        self.assertRedirects(response, reverse('accounts:password_reset_done'))
        self.assertEqual(len(mail.outbox), 0)


@override_settings(ACCOUNT_EMAIL_VERIFICATION=True)
class PasswordWarningTests(TestCase):
    """A weak pick is advice, never a reason to turn the form down."""

    def sign_up(self, password, username='newbie', email='newbie@example.com'):
        return self.client.post(reverse('accounts:signup'), {
            'username': username,
            'email': email,
            'password1': password,
            'password2': password,
        }, follow=True)

    def test_a_password_like_the_username_is_accepted_with_advice(self):
        response = self.sign_up('newbie123')

        self.assertRedirects(response, reverse('accounts:verify_email'))
        self.assertEqual(PendingSignup.objects.count(), 1)
        self.assertContains(response, 'looks a lot like your username')

    def test_the_advice_is_a_dismissible_top_right_alert(self):
        html = self.sign_up('newbie123').content.decode()

        self.assertIn('alert-region', html)
        self.assertIn('alert-warning', html)
        self.assertIn('data-dismiss="alert"', html)
        self.assertNotIn('error-list', html)

    def test_a_password_of_digits_only_is_accepted_with_advice(self):
        response = self.sign_up('19374628')

        self.assertEqual(PendingSignup.objects.count(), 1)
        self.assertContains(response, 'only digits')

    def test_a_common_password_is_accepted_with_advice(self):
        response = self.sign_up('password')

        self.assertEqual(PendingSignup.objects.count(), 1)
        self.assertContains(response, 'common one')

    def test_a_strong_password_gets_no_warning(self):
        response = self.sign_up(SIGNUP_DATA['password1'])

        self.assertEqual(PendingSignup.objects.count(), 1)
        self.assertNotContains(response, 'looks a lot like')
        self.assertNotContains(response, 'only digits')
        self.assertNotContains(response, 'common one')

    def test_a_short_password_is_still_a_hard_error(self):
        response = self.sign_up('Ab1')

        self.assertEqual(response.status_code, 200)
        self.assertFalse(PendingSignup.objects.exists())
        self.assertContains(response, 'too short')

    def test_warnings_for_lists_one_line_per_weak_spot(self):
        from accounts.passwords import warnings_for

        lines = warnings_for('newbie123', 'newbie', 'newbie@example.com')

        self.assertTrue(any('username' in line for line in lines))
        self.assertEqual(
            warnings_for('Xk9pQ2vL7mN4', 'someone', 'someone@example.com'), []
        )


class ProfileTests(TestCase):
    def create_user(self):
        return User.objects.create_user(
            'profileuser', 'profile@example.com', 'Sup3rSecret!23'
        )

    def test_a_new_user_gets_a_profile_right_away(self):
        user = self.create_user()

        self.assertTrue(hasattr(user, 'profile'))
        self.assertEqual(user.profile.display_name, 'profileuser')
        # only the email is filled on a fresh account
        self.assertEqual(user.profile.completion, 14)

    def test_display_name_prefers_the_full_name(self):
        user = self.create_user()

        user.first_name = 'Roya'
        user.last_name = 'Karimi'
        user.save()

        self.assertEqual(user.profile.display_name, 'Roya Karimi')

    def test_completion_reaches_hundred_when_every_field_is_filled(self):
        user = self.create_user()
        profile = user.profile
        user.first_name = 'Roya'
        user.last_name = 'Karimi'
        user.save()
        profile.avatar = 'avatars/face.png'
        profile.bio = 'Slow trains.'
        profile.location = 'Tehran'
        profile.website = 'https://roya.example.com'
        profile.save()

        self.assertEqual(profile.completion, 100)


class FollowTests(TestCase):
    """Following is a plain form post on the public profile page."""

    def setUp(self):
        self.fan = User.objects.create_user('fan', 'fan@example.com', 'Sup3rSecret!23')
        self.star = User.objects.create_user('star', 'star@example.com', 'Sup3rSecret!23')

    def follow_url(self, user=None):
        return reverse('accounts:follow', kwargs={'username': (user or self.star).username})

    def test_a_visitor_is_sent_to_the_login_page(self):
        response = self.client.post(self.follow_url())

        self.assertRedirects(
            response,
            f'{reverse("accounts:login")}?next={self.follow_url()}',
            fetch_redirect_response=False,
        )
        self.assertEqual(self.star.followers.count(), 0)

    def test_the_url_is_a_post_only_button(self):
        self.client.force_login(self.fan)

        self.assertEqual(self.client.get(self.follow_url()).status_code, 405)

    def test_following_creates_one_row_and_unfollowing_removes_it(self):
        self.client.force_login(self.fan)

        response = self.client.post(self.follow_url())

        self.assertRedirects(
            response,
            reverse('blog:author', kwargs={'author_username': 'star'}),
            fetch_redirect_response=False,
        )
        self.assertTrue(self.fan.following.filter(following=self.star).exists())
        self.assertEqual(self.star.followers.count(), 1)

        self.client.post(self.follow_url())

        self.assertEqual(self.star.followers.count(), 0)

    def test_following_twice_leaves_a_single_row(self):
        self.client.force_login(self.fan)

        self.client.post(self.follow_url())
        self.client.post(self.follow_url())
        self.client.post(self.follow_url())

        self.assertEqual(self.star.followers.count(), 1)

    def test_nobody_follows_themselves(self):
        self.client.force_login(self.fan)

        response = self.client.post(self.follow_url(self.fan), follow=True)

        self.assertEqual(self.fan.followers.count(), 0)
        self.assertContains(response, 'cannot follow yourself')

    def test_following_a_ghost_is_a_404(self):
        self.client.force_login(self.fan)

        self.assertEqual(
            self.client.post(
                reverse('accounts:follow', kwargs={'username': 'ghost'})
            ).status_code,
            404,
        )
