import json

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase, override_settings

from .models import Person


@override_settings(DEBUG=True, DEV_VIEWS=True, SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class WorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for role in ('Kdo Z', 'Ambos', 'Bivio', 'Canale', 'Kp Kdt', 'admin'):
            user = User.objects.create_user(username=role, password='unused', is_staff=role == 'admin')
            if role != 'admin':
                user.groups.add(Group.objects.get_or_create(name=role)[0])
            cls.users[role] = user
        User.objects.create_user(username='unassigned')
        inactive = User.objects.create_user(username='inactive', is_active=False)
        inactive.groups.add(Group.objects.get(name='Ambos'))
        Person.objects.create(name='Echte Person', unit='Ambos')
        Person.objects.create(name='Andere Person', unit='Bivio')

    def switch(self, role):
        return self.client.post('/api/dev/users/', json.dumps({'userId': self.users[role].pk}), content_type='application/json')

    def test_workspace_controls_are_bundled_in_all_workspaces(self):
        self.client.force_login(self.users['Ambos'])
        for url in ('/', '/dev/', '/gast/'):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, 'function installWorkspaceUI(')
                self.assertContains(response, '.chapter-heading')
                self.assertNotContains(response, 'src="/assets/workspace-ui.js"')
                self.assertNotContains(response, 'href="/assets/workspace-ui.css"')

    def test_workspace_assets_are_served_with_correct_mime_types(self):
        for asset, mime in (
            ('workspace-ui.js', 'text/javascript'),
            ('workspace-ui.css', 'text/css'),
        ):
            with self.subTest(asset=asset):
                response = self.client.get('/assets/' + asset)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response['Content-Type'].startswith(mime))
                body = b''.join(response.streaming_content)
                self.assertTrue(body)
                if asset.endswith('.js'):
                    self.assertIn(b'function installWorkspaceUI(', body)

    def test_entry_requires_login_but_dev_and_guest_are_available_without_password(self):
        self.assertRedirects(self.client.get('/'), '/login/?next=%2F', fetch_redirect_response=False)
        self.assertContains(self.client.get('/dev/'), 'data-server data-workspace="dev" data-user-switching')
        guest = self.client.get('/gast/')
        self.assertContains(guest, 'data-workspace="guest"')
        self.assertNotContains(guest, 'data-server lang=')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_switches_every_account_and_retains_real_data_and_permissions(self):
        listing = self.client.get('/api/dev/users/').json()
        self.assertEqual({user['username'] for user in listing['users']}, set(self.users))
        for role in self.users:
            result = self.switch(role)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()['currentUserId'], self.users[role].pk)
            self.assertEqual(self.client.get('/api/session/').json()['role'], 'admin' if role == 'admin' else 'kp' if role == 'Kp Kdt' else 'zug')
        self.switch('Ambos')
        self.assertEqual([person['name'] for person in self.client.get('/api/people/').json()], ['Echte Person'])
        self.switch('Kp Kdt')
        self.assertEqual(len(self.client.get('/api/people/').json()), 2)
        self.client.get('/gast/')
        self.assertEqual(Person.objects.count(), 2)

    def test_switch_requires_valid_account_and_csrf(self):
        for payload in ([], {'userId': '1'}, {'userId': True}):
            self.assertEqual(self.client.post('/api/dev/users/', json.dumps(payload), content_type='application/json').status_code, 400)
        for name in ('unassigned', 'inactive'):
            identifier = User.objects.get(username=name).pk
            self.assertEqual(self.client.post('/api/dev/users/', json.dumps({'userId': identifier}), content_type='application/json').status_code, 404)
        client = Client(enforce_csrf_checks=True)
        client.get('/dev/')
        payload = json.dumps({'userId': self.users['Ambos'].pk})
        self.assertEqual(client.post('/api/dev/users/', payload, content_type='application/json').status_code, 403)
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post('/api/dev/users/', payload, content_type='application/json', HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_passwordless_switch_is_disabled_outside_local_development(self):
        for values in ({'DEV_VIEWS': False},):
            with self.settings(**values):
                self.assertEqual(self.client.get('/dev/').status_code, 404)
                self.assertEqual(self.client.get('/api/dev/users/').status_code, 404)
                self.assertRedirects(self.client.get('/'), '/login/?next=/', fetch_redirect_response=False)
        for url in ('/dev/', '/api/dev/users/'):
            self.assertEqual(self.client.get(url, REMOTE_ADDR='192.0.2.1').status_code, 404)
        with self.settings(DEV_VIEWS=False):
            self.assertContains(self.client.get('/gast/'), 'data-workspace="guest"')
