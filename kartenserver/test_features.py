import json
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase

from .features import DEFAULT_COMPANY
from .models import FeatureRequest, FeatureVote, Person


class FeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for name, role in [('a', 'Ambos'), ('a2', 'Ambos'), ('b', 'Bivio'), ('kp', 'Kp Kdt'), ('admin', None)]:
            user = User.objects.create_user(name, is_staff=name == 'admin')
            if role:
                user.groups.add(Group.objects.get_or_create(name=role)[0])
            cls.users[name] = user
        cls.person = Person.objects.create(name='Test', unit='Ambos')
        cls.foreign = Person.objects.create(name='Andere', unit='Bivio')

    def login(self, name='a'):
        self.client.force_login(self.users[name])

    def post(self, path, body):
        return self.client.post(path, json.dumps(body), content_type='application/json')

    def status(self, chapter, values, version=0, unit='Ambos'):
        return self.post('/api/status/', {'chapter': chapter, 'values': values, 'version': version, 'unit': unit})

    def test_configuration_shared_and_versioned(self):
        self.assertEqual(self.client.get('/api/configuration/').status_code, 403)
        self.login()
        self.assertEqual(self.post('/api/configuration/', {'key': 'company', 'values': DEFAULT_COMPANY, 'version': 0}).status_code, 403)
        self.login('kp')
        settings = {**DEFAULT_COMPANY, 'staleWarningEnabled': True, 'staleWarningMinutes': 30}
        response = self.post('/api/configuration/', {'key': 'company', 'values': settings, 'version': 0})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['version'], 1)
        self.assertEqual(self.post('/api/configuration/', {'key': 'company', 'values': settings, 'version': 0}).status_code, 409)
        self.login('b')
        self.assertEqual(self.client.get('/api/configuration/').json()['company']['values']['staleWarningMinutes'], 30)

    def test_configuration_rejects_invalid_values(self):
        self.login('kp')
        for value in ({**DEFAULT_COMPANY, 'staleWarningMinutes': -1},
                      {**DEFAULT_COMPANY, 'statusOptions': [{'name': 'X', 'color': 'purple'}]},
                      {**DEFAULT_COMPANY, 'todoTimes': {'KpRap': 'bad'}}):
            self.assertEqual(self.post('/api/configuration/', {'key': 'company', 'values': value, 'version': 0}).status_code, 400)

    def test_person_status_reality_and_exercise_roundtrip(self):
        self.login()
        response = self.post('/api/people/', {'changes': [{'id': str(self.person.pk), 'version': 1,
            'name': 'Test', 'assignment': 'Patr 34', 'location': 'Urlaub', 'exerciseLocation': 'Bei Truppe'}]})
        self.assertEqual(response.status_code, 200)
        self.login('kp')
        record = next(item for item in self.client.get('/api/people/').json() if item['id'] == str(self.person.pk))
        self.assertEqual((record['location'], record['exerciseLocation'], record['assignment']), ('Urlaub', 'Bei Truppe', 'Patr 34'))

    def test_custom_stock_rows_and_derived_availability(self):
        self.login()
        values = {'_rows': {'Schlüsselsysteme': ['Neues System']}, 'Schlüsselsysteme:Neues System:Bestand': 10,
            'Schlüsselsysteme:Neues System:Defekt': 2, 'Schlüsselsysteme:Neues System:In Reparatur': 1,
            'Schlüsselsysteme:Neues System:Verfügbar': 999}
        response = self.status('equipment', values)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['values']['Schlüsselsysteme:Neues System:Verfügbar'], 7)
        self.login('kp')
        self.assertEqual(self.client.get('/api/status/').json()['Ambos']['equipment']['_rows']['Schlüsselsysteme'], ['Neues System'])
        self.assertEqual(self.status('equipment', values, 1).status_code, 403)

    def test_stock_rejects_overlapping_losses_and_unsafe_custom_rows(self):
        self.login()
        for values in ({'Schlüsselsysteme:MG 7.5 mm:Bestand': 10, 'Schlüsselsysteme:MG 7.5 mm:Defekt': 7,
                        'Schlüsselsysteme:MG 7.5 mm:Zerstört': 4},
                       {'_rows': {'Schlüsselsysteme': ['MG 7.5 mm']}},
                       {'_rows': {'Schlüsselsysteme': ['x:y']}},
                       {'_rows': {'Fremd': ['X']}}):
            self.assertEqual(self.status('equipment', values).status_code, 400)
        response = self.status('people', {'Personenbestand:Sdt:Bestand': 20,
            'Personenbestand:Sdt:Urlaub': 3, 'Personenbestand:Sdt:Wache': 2})
        self.assertEqual(response.json()['values']['Personenbestand:Sdt:Verfügbar'], 15)

    def test_training_catalog_and_results_are_shared_with_kp(self):
        self.login('kp')
        catalog = [{'id': 'first', 'title': 'Ausbildung', 'active': True}]
        self.assertEqual(self.post('/api/configuration/', {'key': 'training', 'values': catalog, 'version': 0}).status_code, 200)
        self.login()
        values = {str(self.person.pk): {'first': 'Absolviert'}}
        self.assertEqual(self.status('trainingResults', values).status_code, 200)
        self.assertEqual(self.status('trainingResults', values, 0).status_code, 409)
        self.assertEqual(self.status('trainingResults', {str(self.foreign.pk): {'first': 'Absolviert'}}, 1).status_code, 403)
        self.assertEqual(self.status('trainingResults', {str(self.person.pk): {'unknown': 'Absolviert'}}, 1).status_code, 400)
        self.login('b')
        self.assertNotIn('Ambos', self.client.get('/api/status/').json())
        self.login('kp')
        self.assertEqual(self.client.get('/api/status/').json()['Ambos']['trainingResults'], values)

    def test_command_vehicle_and_motivation_persist(self):
        self.login()
        vehicle = {'id': str(uuid4()), 'unit': 'Ambos', 'inventory': 'ZFhr-1', 'isCommand': True,
            'state': 'Verfügbar', 'type': 'Eagle', 'driver': str(self.person.pk)}
        response = self.status('fleet', [vehicle])
        self.assertEqual(response.status_code, 200)
        saved = response.json()['values'][0]
        self.assertTrue(saved['isCommand'])
        self.assertIn('updatedAt', saved)
        unchanged = self.status('fleet', [vehicle], 1)
        self.assertEqual(unchanged.json()['values'][0]['updatedAt'], saved['updatedAt'])
        self.assertEqual(self.status('fleet', [{**vehicle, 'driver': str(self.foreign.pk)}], 2).status_code, 400)
        self.assertEqual(self.status('notes', {'motivation': 'Hoch', 'remarks': 'Test'}).status_code, 200)
        self.login('kp')
        self.assertEqual(self.client.get('/api/status/').json()['Ambos']['fleet'][0]['inventory'], 'ZFhr-1')

    def test_votes_are_per_user_idempotent_and_retractable(self):
        self.login()
        response = self.post('/api/requests/', {'action': 'create', 'title': 'Test', 'description': 'Beschreibung'})
        self.assertEqual(response.status_code, 200)
        identifier = response.json()[0]['id']
        vote = {'action': 'vote', 'id': identifier, 'voted': True, 'user': self.users['b'].pk}
        self.assertEqual(self.post('/api/requests/', vote).json()[0]['voteCount'], 1)
        self.assertEqual(self.post('/api/requests/', vote).json()[0]['voteCount'], 1)
        self.assertEqual(FeatureVote.objects.get().user, self.users['a'])
        self.login('a2')
        self.assertFalse(self.client.get('/api/requests/').json()[0]['voted'])
        self.assertEqual(self.post('/api/requests/', vote).json()[0]['voteCount'], 2)
        self.login('b')
        self.assertEqual(self.post('/api/requests/', vote).json()[0]['voteCount'], 3)
        response = self.post('/api/requests/', {**vote, 'voted': False})
        self.assertEqual(response.json()[0]['voteCount'], 2)
        self.assertFalse(response.json()[0]['voted'])

    def test_request_state_access_and_csrf(self):
        record = FeatureRequest.objects.create(title='Test', description='Text', author='Ambos')
        self.assertEqual(self.client.get('/api/requests/').status_code, 403)
        self.login()
        payload = {'action': 'state', 'id': str(record.pk), 'state': 'Umgesetzt'}
        self.assertEqual(self.post('/api/requests/', payload).status_code, 403)
        self.login('admin')
        self.assertEqual(self.post('/api/requests/', payload).json()[0]['state'], 'Umgesetzt')
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.users['a'])
        self.assertEqual(client.post('/api/requests/', json.dumps({'action': 'vote', 'id': str(record.pk), 'voted': True}), content_type='application/json').status_code, 403)

    def test_deleted_people_do_not_block_later_fleet_or_training_saves(self):
        self.login()
        vehicle = {'id': str(uuid4()), 'inventory': 'Fz-1', 'driver': str(self.person.pk)}
        self.assertEqual(self.status('fleet', [vehicle]).status_code, 200)
        self.assertEqual(self.status('trainingResults', {str(self.person.pk): {'0': 'Absolviert'}}).status_code, 200)
        self.person.delete()
        report = self.client.get('/api/status/').json()['Ambos']
        self.assertEqual(report['fleet'][0]['driver'], '')
        self.assertEqual(report['trainingResults'], {})
        self.assertEqual(self.status('fleet', report['fleet'], 1).status_code, 200)
        self.assertEqual(self.status('trainingResults', {}, 1).status_code, 200)
