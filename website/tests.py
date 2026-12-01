from unittest import mock

from django.test import TestCase
from django.urls import reverse

from website.models import Contact, Newsletter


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