from concurrent.futures import ThreadPoolExecutor
import json
from threading import Barrier
from unittest import skipUnless
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase

from .models import Person, StatusSection


class StatusTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for name in ('Ambos', 'Bivio', 'Kdo Z', 'Kp Kdt', 'admin'):
            user = User.objects.create_user(username=name, is_staff=name == 'admin')
            if name != 'admin':
                user.groups.add(Group.objects.get_or_create(name=name)[0])
            cls.users[name] = user

    def post(self, chapter='stand', values=None, version=0, **extra):
        payload = {'chapter': chapter, 'values': values if values is not None else {'task': 'Auftrag'}, 'version': version, **extra}
        return self.client.post('/api/status/', json.dumps(payload), content_type='application/json')

    def test_status_access_and_unit_isolation(self):
        self.assertEqual(self.client.get('/api/status/').status_code, 403)
        self.client.force_login(self.users['Ambos'])
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(self.post(unit='Bivio').status_code, 403)
        self.assertEqual(list(self.client.get('/api/status/').json()), ['Ambos'])
        self.client.force_login(self.users['Bivio'])
        self.assertEqual(self.client.get('/api/status/').json(), {})
        self.client.force_login(self.users['Kp Kdt'])
        self.assertEqual(self.client.get('/api/status/').json()['Ambos']['stand']['task'], 'Auftrag')
        self.assertEqual(self.post().status_code, 403)
        self.client.force_login(self.users['admin'])
        self.assertEqual(self.client.get('/api/status/').status_code, 403)

    def test_sections_have_independent_versions_and_server_timestamps(self):
        self.client.force_login(self.users['Ambos'])
        stand = self.post().json()
        self.assertEqual(stand['version'], 1)
        self.assertIn('updatedAt', stand)
        self.assertEqual(self.post('mbg', {'MBG': '4'}).status_code, 200)
        self.assertEqual(self.post(values={'task': 'Neuer Auftrag'}, version=1).status_code, 200)
        self.assertEqual(self.post(values={'task': 'Veraltet'}, version=1).status_code, 409)
        report = self.client.get('/api/status/').json()['Ambos']
        self.assertEqual(report['versions'], {'mbg': 1, 'stand': 2})
        self.assertEqual(report['stand']['task'], 'Neuer Auftrag')
        self.assertEqual(StatusSection.objects.get(chapter='stand').updated_by, self.users['Ambos'])

    def test_text_and_mbg_validation(self):
        self.client.force_login(self.users['Ambos'])
        for chapter, values in [('stand', {'total': 'bad'}), ('stand', {'task': 'x' * 4001}),
                                ('stand', {'unknown': 'x'}), ('stand', []), ('bogus', {}),
                                ('mbg', {'MBG': '5'}), ('mbg', {'MBG': 2}), ('notes', {'remarks': None})]:
            with self.subTest(chapter=chapter, values=str(values)[:80]):
                self.assertEqual(self.post(chapter, values).status_code, 400)
        self.client.force_login(self.users['Kdo Z'])
        self.assertEqual(self.post('mbg', {'MBG Kampf': '1'}).status_code, 400)
        self.assertEqual(self.post('mbg', {'MBG': '1', 'ABC MBG': '2', 'TEL MBG': '3'}).status_code, 200)

    def test_counts_and_supplies_validation(self):
        self.client.force_login(self.users['Ambos'])
        response = self.post('people', {'Personenbestand:Of:Bestand': 10, 'Personenbestand:Of:Tot': 2, 'Personenbestand:Of:Verfügbar': 999})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['values']['Personenbestand:Of:Verfügbar'], 8)
        for values in ({'Personenbestand:Of:Bestand': -1}, {'Personenbestand:Of:Bestand': 1.1},
                       {'Personenbestand:Of:Bestand': True}, {'Personenbestand:Of:Bestand': float('nan')},
                       {'Personenbestand:Of:Bestand': 1, 'Personenbestand:Of:Tot': 2}, {'unknown': 0}):
            self.assertEqual(self.post('people', values, 1).status_code, 400)
        self.assertEqual(self.post('goods', {'Schlüsselgüter:Bidon Diesel:Total': 10.5, 'Schlüsselgüter:Bidon Diesel:Verbraucht': 2.25}).status_code, 200)
        self.assertEqual(self.post('goods', {'Schlüsselgüter:Bidon Diesel:Total': 1, 'Schlüsselgüter:Bidon Diesel:Verbraucht': 2}, 1).status_code, 400)

    def test_network_timestamps_are_controlled_by_server(self):
        self.client.force_login(self.users['Ambos'])
        rows = [{'id': str(uuid4()), 'name': name, 'quality': 'Gut', 'updatedAt': 'fake'} for name in ('A', 'B')]
        first = self.post('networks', rows).json()['values']
        self.assertNotEqual(first[0]['updatedAt'], 'fake')
        rows[0]['quality'] = 'Keine Verbindung'
        second = self.post('networks', rows, 1).json()['values']
        self.assertNotEqual(first[0]['updatedAt'], second[0]['updatedAt'])
        self.assertEqual(first[1]['updatedAt'], second[1]['updatedAt'])
        self.assertEqual(self.post('networks', [rows[0], rows[0]], 2).status_code, 400)
        self.assertEqual(self.post('networks', [{'id': str(uuid4()), 'name': 'A', 'quality': 'bogus'}], 2).status_code, 400)

    def test_request_validation_and_csrf(self):
        self.client.force_login(self.users['Ambos'])
        for version in (-1, True, '0', None):
            self.assertEqual(self.post(version=version).status_code, 400)
        for raw in ('{', '[]', b'\xff'):
            self.assertEqual(self.client.post('/api/status/', raw, content_type='application/json').status_code, 400)
        self.assertEqual(self.client.post('/api/status/', ' ' * 100_001, content_type='application/json').status_code, 413)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.users['Ambos'])
        body = json.dumps({'chapter': 'notes', 'version': 0, 'values': {'remarks': 'Test'}})
        self.assertEqual(client.post('/api/status/', body, content_type='application/json').status_code, 403)
        client.get('/api/session/')
        self.assertEqual(client.post('/api/status/', body, content_type='application/json', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value).status_code, 200)


@skipUnless(connection.vendor == 'postgresql', 'Requires real PostgreSQL row locks')
class ConcurrentWriteTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='parallel')
        self.user.groups.add(Group.objects.create(name='Ambos'))

    def race(self, url, payload):
        barrier = Barrier(2)
        user_id = self.user.pk

        def write(index):
            close_old_connections()
            try:
                client = Client()
                client.force_login(User.objects.get(pk=user_id))
                body = payload(index)
                barrier.wait(timeout=10)
                return client.post(url, json.dumps(body), content_type='application/json').status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(write, range(2))), [200, 409])

    def test_two_person_updates_cannot_overwrite_each_other(self):
        person = Person.objects.create(unit='Ambos', name='Original')
        self.race('/api/people/', lambda i: {'changes': [{'id': str(person.id), 'version': 1, 'name': f'Change {i}'}]})
        person.refresh_from_db()
        self.assertEqual(person.version, 2)

    def test_two_initial_status_writes_cannot_overwrite_each_other(self):
        self.race('/api/status/', lambda i: {'chapter': 'stand', 'version': 0, 'values': {'task': f'Change {i}'}})
        self.assertEqual(StatusSection.objects.get().version, 1)

    def test_two_status_updates_cannot_overwrite_each_other(self):
        section = StatusSection.objects.create(unit='Ambos', chapter='stand', values={'task': 'Original'})
        self.race('/api/status/', lambda i: {'chapter': 'stand', 'version': 1, 'values': {'task': f'Change {i}'}})
        section.refresh_from_db()
        self.assertEqual(section.version, 2)
