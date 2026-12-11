import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.db import close_old_connections, connection
from django.test import Client, TestCase, TransactionTestCase

from .models import Rapport, RapportPoint, PlanningItem
from .rapports import apply_change, topics
from .rapport_templates import default_templates


class RapportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for name in ('Kp Kdt', 'Kdo Z', 'Ambos', 'Bivio', 'Canale', 'admin'):
            user = User.objects.create_user(username=name, is_staff=name == 'admin')
            if name != 'admin':
                user.groups.add(Group.objects.get_or_create(name=name)[0])
            cls.users[name] = user

    def login(self, name='Kp Kdt'):
        self.client.force_login(self.users[name])

    def post(self, **payload):
        return self.client.post('/api/rapports/', json.dumps(payload), content_type='application/json')

    def create(self, **extra):
        return self.post(action='create', **{'id': str(uuid4()), 'title': 'KpRap',
            'date': '2026-12-11', 'template': 'kprap', **extra})

    def add(self, report, **extra):
        return self.post(action='add_point', **{'reportId': report['id'], 'id': str(uuid4()),
            'section': 'review', 'topic': 'Allgemeines', 'text': 'Material prüfen', **extra})

    def test_access_and_creation_permissions(self):
        self.assertEqual(self.client.get('/api/rapports/').status_code, 403)
        self.assertEqual(self.create().status_code, 403)
        self.login('admin')
        self.assertEqual(self.client.get('/api/rapports/').status_code, 403)
        self.login('Ambos')
        self.assertEqual(self.create().status_code, 403)
        self.login()
        self.assertEqual(self.create().status_code, 200)
        self.assertEqual(Rapport.objects.get().created_by, self.users['Kp Kdt'])

    def test_overview_orders_by_report_date_not_creation_date(self):
        self.login()
        self.create(title='Morgen', date='2026-12-12')
        self.create(title='Gestern', date='2026-12-10')
        self.create(title='Heute', date='2026-12-11')
        self.login('Bivio')
        rows = self.client.get('/api/rapports/').json()['reports']
        self.assertEqual([row['title'] for row in rows], ['Morgen', 'Heute', 'Gestern'])
        self.assertEqual(len(rows), 3)

    def test_creation_validation_and_retry_identifier(self):
        self.login()
        for extra in ({'date': '2026-02-30'}, {'date': '11.12.2026'}, {'title': ''},
                      {'title': 'X' * 161}, {'title': 'a\nb'}, {'template': 'unknown'}, {'id': 'bad'}):
            with self.subTest(extra=extra):
                self.assertEqual(self.create(**extra).status_code, 400)
        identifier = str(uuid4())
        self.assertEqual(self.create(id=identifier).status_code, 200)
        self.assertEqual(self.create(id=identifier).status_code, 409)
        self.assertEqual(Rapport.objects.count(), 1)

    def test_section_template_matrix_for_all_roles(self):
        self.login()
        report = self.create().json()['report']
        for name in ('Kp Kdt', 'Kdo Z', 'Ambos', 'Bivio', 'Canale'):
            self.login(name)
            for section in ('review', 'd2', 'd1', 'varia'):
                expected = (('Allgemeines',) if name == 'Kp Kdt' else ('Personelles', 'Ausbildung', 'Logistik', 'Führung')) if section == 'review' else (
                    ('Personelles', 'Ausbildung', 'Logistik', 'Führung') if section == 'd2' and name in ('Kp Kdt', 'Kdo Z') else ('Allgemeines',))
                self.assertEqual(topics(name, section), expected)
                for topic in expected:
                    result = self.add(report, section=section, topic=topic)
                    self.assertEqual(result.status_code, 200, result.content)
                    self.assertEqual(result.json()['point']['owner'], name)
            self.assertEqual(self.add(report, owner='someone else').status_code, 403)
            self.assertEqual(self.add(report, section='invalid').status_code, 400)
        self.login('Ambos')
        self.assertEqual(self.add(report, section='d2', topic='Logistik').status_code, 403)

    def test_visibility_is_own_points_and_command_review(self):
        self.login()
        report = self.create().json()['report']
        command = self.add(report).json()['point']
        self.add(report, section='d2', topic='Führung')
        self.login('Ambos')
        own = self.add(report, topic='Personelles').json()['point']
        self.login('Bivio')
        other = self.add(report, topic='Ausbildung').json()['point']
        self.login('Ambos')
        rows = self.client.get('/api/rapports/', {'id': report['id']}).json()['points']
        self.assertEqual({row['id'] for row in rows}, {own['id'], command['id']})
        self.assertEqual(self.post(action='create_todo', reportId=report['id'], id=other['id'], version=1).status_code, 403)
        self.login()
        self.assertEqual(len(self.client.get('/api/rapports/', {'id': report['id']}).json()['points']), 4)

    def test_only_owner_edits_and_stale_edits_do_not_overwrite(self):
        self.login()
        report = self.create().json()['report']
        self.login('Ambos')
        point = self.add(report, topic='Personelles').json()['point']
        change = {'action': 'update_point', 'reportId': report['id'], 'id': point['id'], 'version': 1, 'text': 'Neu'}
        self.login()
        self.assertEqual(self.post(**change).status_code, 403)
        self.login('Ambos')
        self.assertEqual(self.post(**change).json()['point']['version'], 2)
        self.assertEqual(self.post(**{**change, 'text': 'Veraltet'}).status_code, 409)
        self.assertEqual(RapportPoint.objects.get().text, 'Neu')
        self.assertEqual(self.post(**{**change, 'version': True}).status_code, 400)

    def test_todo_is_real_assigned_and_retry_safe(self):
        self.login()
        report = self.create().json()['report']
        self.login('Ambos')
        point = self.add(report, topic='Logistik').json()['point']
        self.login()
        payload = {'action': 'create_todo', 'reportId': report['id'], 'id': point['id'], 'version': 1}
        result = self.post(**payload).json()
        self.assertEqual(result['todo']['title'], point['text'])
        self.assertEqual(result['todo']['assignee'], 'Ambos')
        self.assertEqual(result['todo']['createdBy'], 'Kp Kdt')
        self.assertEqual(self.post(**payload).json()['todo']['id'], result['todo']['id'])
        self.assertEqual(PlanningItem.objects.count(), 1)
        self.assertEqual(self.client.get('/api/planning/').json()['todos'][0]['id'], result['todo']['id'])
        PlanningItem.objects.get().delete()
        current = RapportPoint.objects.get()
        self.assertIsNone(current.todo_id)
        self.assertEqual(self.post(**{**payload, 'version': current.version}).status_code, 200)

    def test_todo_requires_latest_text_and_keeps_original_copy(self):
        self.login()
        report = self.create().json()['report']
        point = self.add(report).json()['point']
        self.post(action='update_point', reportId=report['id'], id=point['id'], version=1, text='Neuer Text')
        self.assertEqual(self.post(action='create_todo', reportId=report['id'], id=point['id'], version=1).status_code, 409)
        result = self.post(action='create_todo', reportId=report['id'], id=point['id'], version=2).json()
        self.assertEqual(result['todo']['title'], 'Neuer Text')
        self.post(action='update_point', reportId=report['id'], id=point['id'], version=3, text='Spätere Rapportkorrektur')
        self.assertEqual(PlanningItem.objects.get().payload['title'], 'Neuer Text')

    def test_presentation_popup_fields_are_validated_and_saved_atomically(self):
        self.login()
        report = self.create().json()['report']
        point = self.add(report).json()['point']
        payload = {'action': 'create_todo', 'reportId': report['id'], 'id': point['id'], 'version': 1}
        for values in ([], {'priority': 'D'}, {'date': '2026-12-12'}, {'title': ''}):
            self.assertEqual(self.post(**payload, values=values).status_code, 400)
            self.assertEqual(PlanningItem.objects.count(), 0)
            self.assertEqual(RapportPoint.objects.get().version, 1)
        values = {'title': 'Nachfassen', 'priority': 'A', 'assignee': 'Ambos',
                  'date': '2026-12-12', 'time': '09:00', 'timePreset': '', 'done': True}
        response = self.post(**payload, values=values)
        self.assertEqual(response.status_code, 200)
        todo = response.json()['todo']
        self.assertEqual(todo['title'], 'Nachfassen')
        self.assertEqual(todo['priority'], 'A')
        self.assertEqual(todo['assignee'], 'Ambos')
        self.assertEqual(todo['time'], '09:00')
        self.assertFalse(todo['done'])
        self.assertEqual(RapportPoint.objects.get().text, 'Material prüfen')
        retry = self.post(**payload, values={**values, 'title': 'Doppelklick'})
        self.assertEqual(retry.json()['todo']['id'], todo['id'])
        self.assertEqual(retry.json()['todo']['title'], 'Nachfassen')

    def test_malformed_requests_and_single_bullet_validation(self):
        self.login()
        report = self.create().json()['report']
        for text in ('', 'a\nb', 'x' * 161, None):
            self.assertEqual(self.add(report, text=text).status_code, 400)
        for data in ('[]', 'null', '{broken'):
            self.assertEqual(self.client.post('/api/rapports/', data, content_type='application/json').status_code, 400)
        self.assertEqual(self.client.get('/api/rapports/', {'id': str(uuid4())}).status_code, 404)
        self.assertEqual(self.client.get('/api/rapports/', {'id': 'bad'}).status_code, 400)
        self.assertEqual(self.client.post('/api/rapports/', ' ' * 20001, content_type='application/json').status_code, 413)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.users['Kp Kdt'])
        self.assertEqual(csrf.post('/api/rapports/', '{}', content_type='application/json').status_code, 403)

    def test_drap_template_sections_and_both_participants_read_all_contributions(self):
        self.login()
        report = self.create(template='drap', title='D Rap').json()['report']
        self.assertEqual(report['template'], 'drap')
        for owner in ('Kp Kdt', 'Kdo Z'):
            self.login(owner)
            for section in ('personnel', 'material', 'ammunition', 'vehicles', 'food', 'finance', 'kp', 'd3', 'd2'):
                expected = ('Personelles', 'Ausbildung', 'Logistik', 'Führung') if section in ('d3', 'd2') else ('Allgemeines',)
                for topic in expected:
                    response = self.add(report, section=section, topic=topic)
                    self.assertEqual(response.status_code, 200, response.content)
                    self.assertEqual(response.json()['point']['owner'], owner)
        self.assertEqual(len(self.client.get('/api/rapports/', {'id': report['id']}).json()['points']), 30)
        self.assertEqual(self.add(report, section='review').status_code, 400)
        self.assertEqual(self.add(report, section='d3', topic='Allgemeines').status_code, 400)
        self.assertEqual(self.add(report, section='material', topic='Logistik').status_code, 400)
        self.login()
        self.assertEqual(len(self.client.get('/api/rapports/', {'id': report['id']}).json()['points']), 30)

    def test_drap_is_inaccessible_to_other_units_even_with_known_identifiers(self):
        self.login()
        public = self.create().json()['report']
        report = self.create(template='drap').json()['report']
        point = self.add(report, section='personnel').json()['point']
        for owner in ('Ambos', 'Bivio', 'Canale'):
            self.login(owner)
            self.assertEqual([row['id'] for row in self.client.get('/api/rapports/').json()['reports']], [public['id']])
            self.assertEqual(self.client.get('/api/rapports/', {'id': report['id']}).status_code, 403)
            self.assertEqual(self.add(report, section='personnel').status_code, 403)
            self.assertEqual(self.post(action='update_point', reportId=report['id'], id=point['id'], version=1, text='Fremd').status_code, 403)
            self.assertEqual(self.post(action='create_todo', reportId=report['id'], id=point['id'], version=1).status_code, 403)
        self.login('Kdo Z')
        self.assertEqual(self.post(action='update_point', reportId=report['id'], id=point['id'], version=1, text='Fremd').status_code, 403)
        self.assertEqual(len(self.client.get('/api/rapports/').json()['reports']), 2)

    def test_drap_todos_remain_private_in_the_existing_planning_api(self):
        self.login()
        report = self.create(template='drap').json()['report']
        point = self.add(report, section='personnel').json()['point']
        payload = {'action': 'create_todo', 'reportId': report['id'], 'id': point['id'], 'version': 1}
        self.assertEqual(self.post(**payload, values={'assignee': 'Ambos'}).status_code, 400)
        todo = self.post(**payload, values={'assignee': 'Kdo Z'}).json()['todo']
        self.assertEqual(todo['sourceRapportTemplate'], 'drap')
        for owner in ('Ambos', 'Bivio', 'Canale'):
            self.login(owner)
            self.assertEqual(self.client.get('/api/planning/').json()['todos'], [])
            response = self.client.post('/api/planning/', json.dumps({'kind': 'todo', 'id': todo['id'],
                'version': 1, 'values': {**todo, 'assignee': owner}}), content_type='application/json')
            self.assertEqual(response.status_code, 403)
        self.login('Kdo Z')
        self.assertEqual(self.client.get('/api/planning/').json()['todos'][0]['id'], todo['id'])
        response = self.client.post('/api/planning/', json.dumps({'kind': 'todo', 'id': todo['id'],
            'version': 1, 'values': {**todo, 'assignee': 'Ambos'}}), content_type='application/json')
        self.assertEqual(response.status_code, 400)

    def save_templates(self, values, version=0):
        return self.client.post('/api/rapport-templates/', json.dumps({'version': version, 'values': values}), content_type='application/json')

    def test_only_admin_can_save_template_configuration_with_conflict_protection(self):
        values = default_templates()
        self.assertEqual(self.client.get('/api/rapport-templates/').status_code, 403)
        for role in ('Kp Kdt', 'Kdo Z', 'Ambos'):
            self.login(role)
            self.assertEqual(self.save_templates(values).status_code, 403)
        self.login('admin')
        self.assertEqual(self.client.get('/api/rapport-templates/').json()['version'], 0)
        values[0]['label'] = 'Kompanierapport'
        result = self.save_templates(values)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()['version'], 1)
        self.assertEqual(self.save_templates(default_templates()).status_code, 409)
        self.assertEqual(self.client.get('/api/rapport-templates/').json()['values'][0]['label'], 'Kompanierapport')
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.users['admin'])
        self.assertEqual(csrf.post('/api/rapport-templates/', '{}', content_type='application/json').status_code, 403)

    def test_custom_sections_topics_and_creators_apply_only_to_new_rapports(self):
        values = default_templates()
        template = values[1]
        template['label'] = 'Stabsrapport'
        template['creators'] = ['Kp Kdt', 'Kdo Z']
        template['sections'].insert(0, {'id': 'san', 'label': 'Sanität D+4', 'dayOffset': 4,
            'participants': ['Kp Kdt', 'Kdo Z'], 'topics': [{'id': 'sanitaet', 'label': 'Sanität', 'contributors': ['Kdo Z'], 'shared': False}]})
        self.login('admin')
        self.assertEqual(self.save_templates(values).status_code, 200)
        self.login('Kdo Z')
        report = self.create(template='drap').json()['report']
        self.assertEqual(report['structure']['label'], 'Stabsrapport')
        self.assertEqual(report['structure']['sections'][0]['dayOffset'], 4)
        point = self.add(report, section='san', topic='sanitaet')
        self.assertEqual(point.status_code, 200)
        self.login()
        self.assertEqual(self.add(report, section='san', topic='sanitaet').status_code, 403)
        self.login('admin')
        self.assertEqual(self.save_templates(default_templates(), 1).status_code, 200)
        self.login('Kdo Z')
        self.assertEqual(self.create(template='drap').status_code, 403)
        existing = self.client.get('/api/rapports/', {'id': report['id']}).json()
        self.assertEqual(existing['report']['structure']['sections'][0]['id'], 'san')
        self.assertEqual(len(existing['points']), 1)
        self.assertEqual(self.add(report, section='san', topic='sanitaet').status_code, 200)
        self.login()
        self.assertEqual(self.create(template='drap', templateVersion=1).status_code, 409)
        self.assertEqual(self.create(template='drap', templateVersion=2).json()['report']['structure']['label'], 'D Rap')

    def test_custom_template_and_section_participants_control_reports_points_and_tasks(self):
        template = {'id': 'custom', 'label': 'Zugrapport', 'active': True, 'participants': ['Kp Kdt', 'Ambos', 'Bivio'],
            'creators': ['Kp Kdt'], 'readMode': 'all', 'sections': [{'id': 'phase', 'label': 'Phase D+5', 'dayOffset': 5,
            'participants': ['Ambos', 'Bivio'], 'topics': [{'id': 'abc', 'label': 'ABC', 'contributors': ['Ambos'], 'shared': False}]}]}
        self.login('admin')
        self.assertEqual(self.save_templates([*default_templates(), template]).status_code, 200)
        self.login()
        report = self.create(template='custom').json()['report']
        self.assertEqual(self.add(report, section='phase', topic='abc').status_code, 403)
        self.login('Ambos')
        point = self.add(report, section='phase', topic='abc').json()['point']
        self.login('Bivio')
        self.assertEqual(self.add(report, section='phase', topic='abc').status_code, 403)
        self.assertEqual(len(self.client.get('/api/rapports/', {'id': report['id']}).json()['points']), 1)
        task = self.post(action='create_todo', reportId=report['id'], id=point['id'], version=1).json()['todo']
        self.assertEqual(task['sourceRapportParticipants'], ['Ambos', 'Bivio'])
        self.login('Canale')
        self.assertEqual(self.client.get('/api/rapports/', {'id': report['id']}).status_code, 403)
        self.assertEqual(self.client.get('/api/planning/').json()['todos'], [])
        self.login()
        self.assertEqual(self.client.get('/api/rapports/', {'id': report['id']}).json()['points'], [])
        self.assertEqual(self.client.get('/api/planning/').json()['todos'], [])

    def test_template_validation_rejects_inconsistent_roles_identifiers_and_structure(self):
        self.login('admin')
        for field, value in (('participants', []), ('creators', ['invalid']), ('readMode', 'bad'), ('sections', []), ('id', '../bad')):
            values = default_templates()
            values[0][field] = value
            self.assertEqual(self.save_templates(values).status_code, 400)
        for field, value in (('contributors', ['invalid']), ('shared', 'yes'), ('id', 'a|b')):
            values = default_templates()
            values[0]['sections'][0]['topics'][0][field] = value
            self.assertEqual(self.save_templates(values).status_code, 400)
        values = default_templates()
        values[0]['sections'][0]['dayOffset'] = 366
        self.assertEqual(self.save_templates(values).status_code, 400)


@skipUnless(connection.vendor == 'postgresql', 'Requires PostgreSQL row locks')
class RapportConcurrencyTests(TransactionTestCase):
    def test_two_simultaneous_todo_requests_create_one_task(self):
        user = User.objects.create_user(username='command')
        report = Rapport.objects.create(title='Test', date='2026-12-11', template='kprap', created_by=user)
        point = RapportPoint.objects.create(rapport=report, owner='Kp Kdt', section='review', topic='Allgemeines', text='Prüfen', updated_by=user)
        barrier = Barrier(2)
        def create():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return apply_change({'action': 'create_todo', 'reportId': str(report.id), 'id': str(point.id), 'version': 1},
                                    {'role': 'kp', 'unit': None}, User.objects.get(pk=user.pk))['todo']['id']
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(create), pool.submit(create)]
            results = [future.result(timeout=20) for future in futures]
        self.assertEqual(results[0], results[1])
        self.assertEqual(PlanningItem.objects.count(), 1)
