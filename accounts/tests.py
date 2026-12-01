import re

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from accounts.forms import CustomUserCreationForm


class SignupTests(TestCase):
    def test_signup_creates_and_logs_in_the_user(self):
        response = self.client.post(reverse('accounts:signup'), {
            'username': 'newbie',
            'email': 'newbie@example.com',
            'password1': 'Sup3rSecret!23',
            'password2': 'Sup3rSecret!23',
        })
        self.assertRedirects(response, reverse('website:index'))
        self.assertTrue(User.objects.filter(username='newbie').exists())
        self.assertIn('_auth_user_id', self.client.session)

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