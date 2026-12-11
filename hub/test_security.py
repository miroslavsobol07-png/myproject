import json
from unittest import skipUnless

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils.html import escape


@skipUnless(settings.ROOT_URLCONF == 'hub.urls', 'Testy głównego projektu')
class SecurityTests(TestCase):
    def setUp(self):
        from lab4.models import Book
        self.Book = Book
        self.client = Client(enforce_csrf_checks=True)
        self.client.get('/lab6/')
        self.token = self.client.cookies['csrftoken'].value
        self.url = '/lab6/api/ksiazki/dodaj/'
        self.payload = "<script>alert('XSS')</script>"
        self.book = {
            'title': self.payload, 'author': 'Test Lab 7',
            'description': self.payload, 'year': 2026,
            'genre': self.payload, 'available': True,
            'rating': 4, 'added_on': '2026-12-10',
        }

    def post_book(self, token):
        return self.client.post(
            self.url, json.dumps(self.book), content_type='application/json',
            HTTP_X_CSRFTOKEN=token,
        )

    def test_valid_csrf_saves_exactly_one_book(self):
        response = self.post_book(self.token)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.Book.objects.count(), 1)
        self.assertEqual(self.Book.objects.get().description, self.payload)

    def test_missing_csrf_does_not_save_book(self):
        response = self.client.post(self.url, json.dumps(self.book),
                                    content_type='application/json')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.Book.objects.count(), 0)

    def test_invalid_csrf_does_not_save_book(self):
        self.assertEqual(self.post_book('wrong').status_code, 403)
        self.assertEqual(self.Book.objects.count(), 0)

    def test_templates_escape_saved_user_data(self):
        self.Book.objects.create(**self.book)
        for url in ['/lab7/', '/lab5/', '/lab6/']:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, escape(self.payload))
                self.assertNotContains(response, self.payload)

    def test_json_preserves_text_for_textcontent(self):
        self.Book.objects.create(**self.book)
        for number in [4, 5, 6]:
            data = self.client.get(f'/lab{number}/api/ksiazki/').json()
            self.assertEqual(data['items'][0]['description'], self.payload)

    def test_cors_endpoint_is_read_only(self):
        response = self.client.get('/api/cors-test/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'message': 'Odpowiedz z Django', 'status': 'ok',
        })
        response = self.client.post('/api/cors-test/', HTTP_X_CSRFTOKEN=self.token)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.Book.objects.count(), 0)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_allowed_cors_origin(self):
        response = self.client.get('/api/cors-test/',
                                    HTTP_ORIGIN='http://127.0.0.1:5500')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Access-Control-Allow-Origin'],
                         'http://127.0.0.1:5500')
        self.assertNotIn('Access-Control-Allow-Credentials', response)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_other_origin_is_not_allowed(self):
        response = self.client.get('/api/cors-test/',
                                    HTTP_ORIGIN='http://localhost:5500')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Access-Control-Allow-Origin', response)

    @override_settings(CORS_ALLOWED_ORIGINS=[])
    def test_removed_origin_is_not_allowed(self):
        response = self.client.get('/api/cors-test/',
                                    HTTP_ORIGIN='http://127.0.0.1:5500')
        self.assertNotIn('Access-Control-Allow-Origin', response)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_cors_does_not_open_other_api(self):
        response = self.client.get('/lab6/api/ksiazki/',
                                    HTTP_ORIGIN='http://127.0.0.1:5500')
        self.assertNotIn('Access-Control-Allow-Origin', response)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_cors_does_not_disable_csrf(self):
        response = self.client.post(self.url, json.dumps(self.book),
                                    content_type='application/json',
                                    HTTP_ORIGIN='http://127.0.0.1:5500')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.Book.objects.count(), 0)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_preflight_options(self):
        response = self.client.options(
            '/api/cors-test/', HTTP_ORIGIN='http://127.0.0.1:5500',
            HTTP_ACCESS_CONTROL_REQUEST_METHOD='GET',
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS='content-type',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Access-Control-Allow-Origin'],
                         'http://127.0.0.1:5500')
        self.assertEqual(response['Access-Control-Allow-Methods'], 'GET, OPTIONS')
        self.assertIn('content-type', response['Access-Control-Allow-Headers'])

    def test_admin_login_sets_secure_session_attributes(self):
        get_user_model().objects.create_user(
            username='lab7_test', password='Only-for-isolated-tests-7!', is_staff=True,
        )
        self.client.get('/admin/login/')
        token = self.client.cookies['csrftoken'].value
        response = self.client.post('/admin/login/', {
            'username': 'lab7_test', 'password': 'Only-for-isolated-tests-7!',
            'csrfmiddlewaretoken': token, 'next': '/admin/',
        })
        self.assertEqual(response.status_code, 302)
        cookie = response.cookies['sessionid']
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')
        self.assertEqual(bool(cookie['secure']), settings.SESSION_COOKIE_SECURE)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        response = self.client.post('/admin/logout/',
            HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get('/admin/').status_code, 302)
