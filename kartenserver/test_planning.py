from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json
from unittest import skipUnless
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase

from .models import PlanningAttachment, PlanningItem, MatrixLayout


def task(**extra):
    return {'title': 'Test', 'priority': 'B', 'assignee': 'Ambos', 'done': False,
            'date': '2026-11-28', 'time': '23:50', 'timePreset': '', **extra}


def entry(**extra):
    return {'title': 'Block', 'kind': 'zeitblock', 'category': 'BLAU', 'block': 'Züge', 'unit': 'Ambos',
            'date': '2026-11-28', 'start': '08:00', 'end': '09:00', 'owner': 'Ambos', **extra}


class PlanningTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for name in ('Ambos', 'Bivio', 'Kp Kdt', 'admin', 'none'):
            user = User.objects.create_user(username=name, is_staff=name == 'admin')
            if name not in ('admin', 'none'):
                user.groups.add(Group.objects.get_or_create(name=name)[0])
            cls.users[name] = user

    def login(self, name='Ambos'):
        self.client.force_login(self.users[name])

    def post(self, kind='todo', values=None, identifier=None, version=0, action='save'):
        payload = {'kind': kind, 'values': task() if values is None else values, 'id': identifier or str(uuid4()),
                   'version': version, 'action': action}
        return self.client.post('/api/planning/', json.dumps(payload), content_type='application/json')

    def test_access_and_immutable_server_creator(self):
        self.assertEqual(self.client.get('/api/planning/').status_code, 403)
        for name in ('admin', 'none'):
            self.login(name)
            self.assertEqual(self.client.get('/api/planning/').status_code, 403)
            self.assertEqual(self.post().status_code, 403)
        self.login()
        created = self.post(values=task(createdBy='Kp Kdt', createdAt='fake')).json()
        self.assertEqual(created['createdBy'], 'Ambos')
        self.assertNotEqual(created['createdAt'], 'fake')
        self.assertEqual(PlanningItem.objects.get().created_by, self.users['Ambos'])
        self.login('Kp Kdt')
        response = self.post(values=task(createdBy='Bivio'), identifier=created['id'], version=1)
        self.assertEqual(response.json()['createdBy'], 'Ambos')

    def test_shared_tasks_and_edit_permissions(self):
        self.login('Kp Kdt')
        created = self.post().json()
        self.login('Bivio')
        self.assertEqual(len(self.client.get('/api/planning/').json()['todos']), 1)
        self.assertEqual(self.post(identifier=created['id'], version=1).status_code, 403)
        self.login()
        self.assertEqual(self.post(values=task(done=True), identifier=created['id'], version=1).status_code, 200)
        self.login('Kp Kdt')
        all_units = self.post(values=task(assignee='Alle Z')).json()
        self.login('Bivio')
        self.assertEqual(self.post(values=task(assignee='Alle Z', done=True), identifier=all_units['id'], version=1).status_code, 200)

    def test_task_edit_conflict_and_delete(self):
        self.login()
        record = self.post().json()
        self.assertEqual(self.post(identifier=record['id'], version=1).status_code, 200)
        self.assertEqual(self.post(identifier=record['id'], version=1).status_code, 409)
        self.assertEqual(self.post(identifier=record['id'], version=1, action='delete').status_code, 409)
        self.assertEqual(self.post(identifier=record['id'], version=2, action='delete').status_code, 200)
        self.assertEqual(self.post(identifier=record['id'], version=2).status_code, 409)

    def test_task_validation(self):
        self.login()
        for fields in ({'title': ''}, {'priority': 'D'}, {'done': 'yes'}, {'date': '2026-02-30'},
                       {'date': ''}, {'time': '24:01'}, {'timePreset': 'unknown'}, {'assignee': ''}):
            with self.subTest(fields=fields):
                self.assertEqual(self.post(values=task(**fields)).status_code, 400)

    def test_zug_blocks_are_private_and_fuehrung_is_shared_read_only(self):
        self.login()
        private = self.post('entry', entry()).json()
        self.assertEqual(self.post('entry', entry(unit='Bivio')).status_code, 403)
        self.assertEqual(self.post('entry', entry(category='Führung')).status_code, 403)
        self.login('Kp Kdt')
        self.assertEqual(len(self.client.get('/api/planning/').json()['entries']), 1)
        self.assertEqual(self.post('entry', entry(), private['id'], 1).status_code, 403)
        command = self.post('entry', entry(category='Führung', block='Allgemein', unit='')).json()
        self.login('Bivio')
        records = self.client.get('/api/planning/').json()['entries']
        self.assertEqual([row['id'] for row in records], [command['id']])
        self.assertEqual(self.post('entry', entry(category='Andere', unit='Bivio'), command['id'], 1).status_code, 403)

    def test_mission_creator_and_destination_can_edit(self):
        self.login()
        values = entry(kind='vorhaben', missionUnit='Bivio', responsibleUnit='Bivio', responsible='Bivio', endDate='2026-11-29')
        created = self.post('entry', values).json()
        self.assertEqual(created['unit'], 'Bivio')
        self.assertEqual(len(self.client.get('/api/planning/').json()['entries']), 1)
        self.login('Bivio')
        self.assertEqual(self.post('entry', {**values, 'title': 'Changed'}, created['id'], 1).status_code, 200)
        self.login('Kp Kdt')
        self.assertEqual(self.post('entry', values, created['id'], 2).status_code, 403)

    def test_entry_calendar_and_input_validation(self):
        self.login()
        for fields in ({'date': '2026-02-30'}, {'start': '25:00'}, {'end': '07:00'},
                       {'category': 'unknown'}, {'block': 'Allgemein'}, {'title': 'X' * 161}):
            self.assertIn(self.post('entry', entry(**fields)).status_code, (400, 403))
        self.assertEqual(self.post('entry', entry(end='24:00')).status_code, 200)
        self.assertEqual(self.post('entry', entry(kind='vorhaben', missionUnit='TaskForce', responsibleUnit='Kp Kdt',
                         responsible='Test', endDate='2026-11-29')).status_code, 400)

    def test_lane_visibility_permissions_and_conflicts(self):
        self.login()
        payload = {'kind': 'layout', 'unit': 'Ambos', 'category': 'BLAU', 'version': 0,
                   'lanes': [{'id': 'patr12', 'title': 'Patr12'}, {'id': 'extra', 'title': 'Extra'}], 'names': {'main': 'Chef'}}
        post = lambda data: self.client.post('/api/planning/', json.dumps(data), content_type='application/json')
        self.assertEqual(post(payload).status_code, 200)
        self.assertEqual(post(payload).status_code, 409)
        self.assertEqual(post({**payload, 'category': 'Führung'}).status_code, 403)
        self.assertEqual(post({**payload, 'unit': 'Bivio'}).status_code, 403)
        self.login('Bivio')
        self.assertEqual(self.client.get('/api/planning/').json()['layouts'], [])
        self.login('Kp Kdt')
        self.assertEqual(post({**payload, 'category': 'Führung'}).status_code, 200)
        self.login('Bivio')
        self.assertEqual(self.client.get('/api/planning/').json()['layouts'][0]['category'], 'Führung')

    def test_attachments_download_copy_and_cleanup(self):
        self.login()
        file_id = str(uuid4())
        identifier = str(uuid4())
        values = entry(attachments=[{'id': file_id, 'name': 'ignored.txt'}])
        payload = {'kind': 'entry', 'id': identifier, 'version': 0, 'values': values}
        response = self.client.post('/api/planning/', {'payload': json.dumps(payload),
                    'file:' + file_id: SimpleUploadedFile('test.txt', b'file contents')})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['attachments'][0]['name'], 'test.txt')
        url = '/api/planning/attachments/' + file_id + '/'
        downloaded = self.client.get(url)
        self.assertEqual(b''.join(downloaded.streaming_content), b'file contents')
        self.login('Bivio')
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.post('entry', entry(unit='Bivio', attachments=[{'id': file_id}])).status_code, 403)
        self.login()
        copied = self.post('entry', values).json()
        self.assertEqual(len(copied['attachments']), 1)
        self.assertEqual(self.post('entry', identifier=identifier, version=1, action='delete').status_code, 200)
        self.assertTrue(PlanningAttachment.objects.filter(pk=file_id).exists())
        self.assertEqual(self.post('entry', identifier=copied['id'], version=1, action='delete').status_code, 200)
        self.assertFalse(PlanningAttachment.objects.exists())

    def test_invalid_attachment_rolls_back_item_and_files(self):
        self.login()
        file_id = str(uuid4())
        values = entry(attachments=[{'id': file_id}, {'id': str(uuid4())}])
        payload = {'kind': 'entry', 'id': str(uuid4()), 'version': 0, 'values': values}
        response = self.client.post('/api/planning/', {'payload': json.dumps(payload),
                    'file:' + file_id: SimpleUploadedFile('test.txt', b'file contents')})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(PlanningItem.objects.exists())
        self.assertFalse(PlanningAttachment.objects.exists())

    def test_malformed_requests_and_csrf(self):
        self.login()
        for payload in ('{', '[]', b'\xff'):
            self.assertEqual(self.client.post('/api/planning/', payload, content_type='application/json').status_code, 400)
        for version in (-1, True, None):
            self.assertEqual(self.post(version=version).status_code, 400)
        self.assertEqual(self.client.post('/api/planning/', ' ' * 200001, content_type='application/json').status_code, 413)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.users['Ambos'])
        self.assertEqual(client.post('/api/planning/', '{}', content_type='application/json').status_code, 403)
        client.get('/api/session/')
        payload = {'kind': 'todo', 'id': str(uuid4()), 'version': 0, 'values': task()}
        self.assertEqual(client.post('/api/planning/', json.dumps(payload), content_type='application/json',
                         HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value).status_code, 200)


@skipUnless(connection.vendor == 'postgresql', 'Requires real PostgreSQL locking')
class PlanningConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='parallel')
        self.user.groups.add(Group.objects.create(name='Ambos'))

    def race(self, payload):
        barrier = Barrier(2)
        user_id = self.user.pk

        def write(index):
            close_old_connections()
            try:
                client = Client()
                client.force_login(User.objects.get(pk=user_id))
                body = payload(index)
                barrier.wait(timeout=10)
                return client.post('/api/planning/', json.dumps(body), content_type='application/json').status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(list(pool.map(write, range(2))), [200, 409])

    def test_task_conflicting_updates(self):
        row = PlanningItem.objects.create(kind='todo', payload=task(), creator='Ambos')
        self.race(lambda i: {'kind': 'todo', 'id': str(row.id), 'version': 1, 'values': task(title=str(i))})
        row.refresh_from_db()
        self.assertEqual(row.version, 2)

    def test_entry_conflicting_moves(self):
        row = PlanningItem.objects.create(kind='entry', payload=entry(), creator='Ambos')
        self.race(lambda i: {'kind': 'entry', 'id': str(row.id), 'version': 1, 'values': entry(start=f'08:{i}0')})
        row.refresh_from_db()
        self.assertEqual(row.version, 2)

    def test_layout_initial_creation_conflict(self):
        self.race(lambda i: {'kind': 'layout', 'unit': 'Ambos', 'category': 'BLAU', 'version': 0,
                            'lanes': [], 'names': {'main': str(i)}})
        self.assertEqual(MatrixLayout.objects.get().version, 1)
