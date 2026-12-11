import json
from django.test import Client, TestCase
from lab4.models import Book


class AddBookTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get('/lab7/')
        self.token = self.client.cookies['csrftoken'].value
        self.url = '/lab7/api/ksiazki/dodaj/'
        self.data = {
            'title': 'Nowa książka', 'author': 'Jan Kowalski',
            'description': 'Krótki opis', 'year': '2026', 'genre': 'Powieść',
            'available': True, 'rating': '4', 'added_on': '2026-11-27',
        }

    def post(self, data):
        return self.client.post(self.url, json.dumps(data),
                                content_type='application/json', HTTP_X_CSRFTOKEN=self.token)

    def test_valid_book_is_saved_and_returned_by_api(self):
        response = self.post(self.data)
        self.assertEqual(response.status_code, 201)
        book = Book.objects.get(pk=response.json()['id'])
        self.assertEqual(book.title, self.data['title'])
        self.assertEqual(book.rating, 4)
        items = self.client.get('/lab7/api/ksiazki/').json()['items']
        self.assertEqual(items[0]['id'], book.id)

    def test_missing_and_empty_fields(self):
        for field in ['title', 'author', 'description', 'year', 'genre']:
            for value in [None, '', '   ']:
                with self.subTest(field=field, value=value):
                    data = self.data.copy()
                    if value is None:
                        del data[field]
                    else:
                        data[field] = value
                    self.assertEqual(self.post(data).status_code, 400)
        self.assertEqual(Book.objects.count(), 0)

    def test_invalid_format_length_and_types(self):
        for field, value in [('title', 'a' * 151), ('author', 'a' * 101),
                             ('genre', 'a' * 61), ('year', 'abc'), ('year', '2.5'),
                             ('year', 0), ('year', 10000), ('year', True),
                             ('rating', 6), ('added_on', '2026-02-30'),
                             ('available', 'false'), ('title', ['abc']),
                             ('title', 123), ('rating', {'value': 4})]:
            with self.subTest(field=field, value=value):
                data = dict(self.data, **{field: value})
                response = self.post(data)
                self.assertEqual(response.status_code, 400)
                self.assertFalse(response.json()['ok'])
        self.assertEqual(Book.objects.count(), 0)

    def test_invalid_json_and_non_object(self):
        for body in ['{', '[]', 'null', '42', '"text"', b'\xff']:
            response = self.client.post(self.url, body, content_type='application/json',
                                        HTTP_X_CSRFTOKEN=self.token)
            self.assertEqual(response.status_code, 400)
        self.assertEqual(Book.objects.count(), 0)

    def test_csrf_is_required(self):
        for token in ['', 'wrong']:
            response = self.client.post(self.url, json.dumps(self.data),
                                        content_type='application/json', HTTP_X_CSRFTOKEN=token)
            self.assertEqual(response.status_code, 403)
        self.assertEqual(Book.objects.count(), 0)

    def test_only_post_is_allowed(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_optional_fields_and_database_id(self):
        data = dict(self.data, rating='', added_on='', available=False, id=999999)
        response = self.post(data)
        self.assertEqual(response.status_code, 201)
        book = Book.objects.get()
        self.assertNotEqual(book.id, 999999)
        self.assertIsNone(book.rating)
        self.assertIsNone(book.added_on)
        self.assertFalse(book.available)

    def test_form_has_csrf_labels_and_no_id_field(self):
        response = self.client.get('/lab7/')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'name="title"')
        self.assertContains(response, 'for="id_title"')
        self.assertNotContains(response, 'name="id"')


import json

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils.html import escape


class SecurityTests(TestCase):
    def setUp(self):
        from lab4.models import Book
        self.Book = Book
        self.client = Client(enforce_csrf_checks=True)
        self.client.get('/lab7/')
        self.token = self.client.cookies['csrftoken'].value
        self.url = '/lab7/api/ksiazki/dodaj/'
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
        for url in ['/lab7/']:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, escape(self.payload))
                self.assertNotContains(response, self.payload)

    def test_json_preserves_text_for_textcontent(self):
        self.Book.objects.create(**self.book)
        for number in [7]:
            data = self.client.get(f'/lab{number}/api/ksiazki/').json()
            self.assertEqual(data['items'][0]['description'], self.payload)

    def test_cors_endpoint_is_read_only(self):
        response = self.client.get('/lab7/api/cors-test/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            'message': 'Odpowiedz z Django', 'status': 'ok',
        })
        response = self.client.post('/lab7/api/cors-test/', HTTP_X_CSRFTOKEN=self.token)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.Book.objects.count(), 0)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_allowed_cors_origin(self):
        response = self.client.get('/lab7/api/cors-test/',
                                    HTTP_ORIGIN='http://127.0.0.1:5500')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Access-Control-Allow-Origin'],
                         'http://127.0.0.1:5500')
        self.assertNotIn('Access-Control-Allow-Credentials', response)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_other_origin_is_not_allowed(self):
        response = self.client.get('/lab7/api/cors-test/',
                                    HTTP_ORIGIN='http://localhost:5500')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Access-Control-Allow-Origin', response)

    @override_settings(CORS_ALLOWED_ORIGINS=[])
    def test_removed_origin_is_not_allowed(self):
        response = self.client.get('/lab7/api/cors-test/',
                                    HTTP_ORIGIN='http://127.0.0.1:5500')
        self.assertNotIn('Access-Control-Allow-Origin', response)

    @override_settings(CORS_ALLOWED_ORIGINS=['http://127.0.0.1:5500'])
    def test_cors_does_not_open_other_api(self):
        response = self.client.get('/lab7/api/ksiazki/',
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
            '/lab7/api/cors-test/', HTTP_ORIGIN='http://127.0.0.1:5500',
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
