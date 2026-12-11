import json
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings

from .models import SharedFile, SharedFolder, Rapport, RapportPoint
from .shared_files import storage


class SharedFilesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for name in ('Kp Kdt', 'Kdo Z', 'Ambos', 'Bivio', 'Canale', 'admin'):
            user = User.objects.create_user(username=name, is_staff=name == 'admin')
            if name != 'admin':
                user.groups.add(Group.objects.get_or_create(name=name)[0])
            cls.users[name] = user

    def setUp(self):
        scratch = Path(__file__).resolve().parent.parent / 'tmp'
        scratch.mkdir(exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(prefix='share-test-', dir=scratch)
        self.addCleanup(self.directory.cleanup)
        self.config = override_settings(PDF3_SHARE_ROOT=self.directory.name)
        self.config.enable()
        self.addCleanup(self.config.disable)
        self.client.force_login(self.users['Ambos'])

    def post(self, **payload):
        return self.client.post('/api/files/', json.dumps(payload), content_type='application/json')

    def folder(self, name='Ausbildung', parent=''):
        response = self.post(action='create_folder', name=name, folder=parent)
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()['folder']['id']

    def upload(self, folder='', name='Plan.txt', contents=b'Unveraenderter Inhalt', client=None, point=''):
        return (client or self.client).post('/api/files/', {'folder': folder, 'rapportPoint': point, 'file': SimpleUploadedFile(name, contents)})

    def test_all_roles_share_the_exact_tree_and_download_bytes(self):
        parent = self.folder()
        child = self.folder('Woche 1', parent)
        response = self.upload(child)
        self.assertEqual(response.status_code, 201, response.content)
        file_id = response.json()['file']['id']
        before = self.client.get('/api/files/', {'folder': child}).json()
        for name, user in self.users.items():
            with self.subTest(name=name):
                self.client.force_login(user)
                snapshot = self.client.get('/api/files/', {'folder': child}).json()
                self.assertEqual(snapshot['path'], [{'id': parent, 'name': 'Ausbildung'}, {'id': child, 'name': 'Woche 1'}])
                self.assertEqual(snapshot['files'], before['files'])
                self.assertEqual(snapshot['canDelete'], name == 'admin')
                response = self.client.get(f'/api/files/{file_id}/download/')
                self.assertEqual(response.status_code, 200)
                self.assertEqual(b''.join(response.streaming_content), b'Unveraenderter Inhalt')

    def test_anonymous_and_accounts_without_role_have_no_access(self):
        file_id = self.upload().json()['file']['id']
        for client in (Client(), self.client):
            if client is self.client:
                client.force_login(User.objects.create_user(username='no-role'))
            self.assertEqual(client.get('/api/files/').status_code, 403)
            self.assertEqual(client.post('/api/files/', {'file': SimpleUploadedFile('x', b'x')}).status_code, 403)
            self.assertEqual(client.get(f'/api/files/{file_id}/download/').status_code, 403)

    def test_folder_creation_is_shared_from_every_account(self):
        for name, user in self.users.items():
            self.client.force_login(user)
            self.folder(name)
        self.assertEqual(len(self.client.get('/api/files/').json()['folders']), len(self.users))

    def test_same_names_never_overwrite_files(self):
        first = self.upload(contents=b'first').json()['file']['id']
        second = self.upload(contents=b'second').json()['file']['id']
        self.assertNotEqual(first, second)
        self.assertEqual(SharedFile.objects.count(), 2)
        self.assertEqual(len(list(Path(self.directory.name).iterdir())), 2)
        for identifier, contents in ((first,b'first'), (second,b'second')):
            response = self.client.get(f'/api/files/{identifier}/download/')
            self.assertEqual(b''.join(response.streaming_content), contents)
        self.assertEqual(self.post(action='update_file', id=first, name='Changed').status_code, 400)
        for method in ('put', 'patch', 'delete'):
            self.assertEqual(getattr(self.client, method)('/api/files/').status_code, 405)

    def test_sibling_names_are_unique_but_other_folders_are_independent(self):
        parent = self.folder('Material')
        self.assertEqual(self.post(action='create_folder', name='MATERIAL').status_code, 409)
        self.folder('Material', parent)
        self.assertEqual(SharedFolder.objects.count(), 2)

    def test_names_and_identifiers_are_validated_and_depth_is_bounded(self):
        for name in ('', '.', '..', '../x', 'a/b', 'a\\b', 'a\nb', '\x00', 'x'*161):
            with self.subTest(name=name):
                self.assertEqual(self.post(action='create_folder', name=name).status_code, 400)
        for folder in ('bad', str(uuid4())):
            expected = 400 if folder == 'bad' else 404
            self.assertEqual(self.client.get('/api/files/', {'folder':folder}).status_code, expected)
            self.assertEqual(self.upload(folder).status_code, expected)
        self.assertEqual(SharedFile.objects.count(), 0)
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])
        parent = ''
        for _ in range(30):
            parent = self.folder('Subfolder', parent)
        self.assertEqual(self.post(action='create_folder', folder=parent, name='Too deep').status_code, 400)

    @override_settings(PDF3_SHARE_MAX_FILE_BYTES=8)
    def test_upload_limit_checks_actual_bytes_and_rejects_multiple_files(self):
        self.assertEqual(self.upload(contents=b'12345678').status_code, 201)
        self.assertEqual(self.upload(contents=b'123456789').status_code, 413)
        response = self.client.post('/api/files/', {'file': [SimpleUploadedFile('a', b'a'), SimpleUploadedFile('b', b'b')]})
        self.assertEqual(response.status_code, 413)
        self.assertEqual(SharedFile.objects.count(), 1)
        self.assertEqual(len(list(Path(self.directory.name).iterdir())), 1)
        self.assertEqual(self.client.post('/api/files/', {}).status_code, 400)

    def test_download_is_an_attachment_and_does_not_expose_storage_path(self):
        row = self.upload(name='Datei ä.html', contents=b'<script>unsafe</script>').json()['file']
        self.assertNotIn('storage_key', row)
        self.assertNotIn('contents', row)
        response = self.client.get(f'/api/files/{row["id"]}/download/')
        self.assertTrue(response['Content-Disposition'].startswith('attachment;'))
        self.assertEqual(response['Content-Type'], 'application/octet-stream')
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(b''.join(response.streaming_content), b'<script>unsafe</script>')
        self.assertEqual(self.client.get('/.local/shared-files/' + SharedFile.objects.get().storage_key).status_code, 404)

    def test_only_administration_deletes_and_only_empty_folders(self):
        folder_id = self.folder()
        child = self.folder('Unterordner', folder_id)
        file_id = self.upload(child).json()['file']['id']
        for name in ('Ambos', 'Kp Kdt', 'Bivio'):
            self.client.force_login(self.users[name])
            self.assertEqual(self.post(action='delete_file', id=file_id).status_code, 403)
            self.assertEqual(self.post(action='delete_folder', id=child).status_code, 403)
        self.client.force_login(self.users['admin'])
        self.assertEqual(self.post(action='delete_folder', id=child).status_code, 409)
        self.assertEqual(self.post(action='delete_folder', id=folder_id).status_code, 409)
        key = SharedFile.objects.get().storage_key
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.post(action='delete_file', id=file_id).status_code, 200)
        self.assertFalse(storage().exists(key))
        self.assertEqual(self.post(action='delete_folder', id=child).status_code, 200)
        self.assertEqual(self.post(action='delete_folder', id=folder_id).status_code, 200)
        self.assertEqual(self.client.get(f'/api/files/{file_id}/download/').status_code, 404)

    def test_database_failure_cleans_up_the_uploaded_file(self):
        with patch('kartenserver.shared_files.SharedFile.objects.create', side_effect=IntegrityError):
            self.assertEqual(self.upload().status_code, 409)
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])
        self.assertEqual(SharedFile.objects.count(), 0)

    def test_upload_and_folder_creation_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.users['Ambos'])
        self.assertEqual(self.upload(client=client).status_code, 403)
        self.assertEqual(client.post('/api/files/', json.dumps({'action':'create_folder', 'name':'x'}), content_type='application/json').status_code, 403)
        client.cookies['csrftoken'] = 'a' * 32
        response = client.post('/api/files/', {'file':SimpleUploadedFile('good.txt', b'good')}, HTTP_X_CSRFTOKEN='a'*32)
        self.assertEqual(response.status_code, 201, response.content)

    def make_rapport_point(self, template='kprap', owner='Ambos'):
        self.client.force_login(self.users['Kp Kdt'])
        response = self.client.post('/api/rapports/', json.dumps({'action':'create', 'id':str(uuid4()),
            'title':'Wochenrapport', 'date':'2026-12-11', 'template':template}), content_type='application/json')
        self.assertEqual(response.status_code, 200, response.content)
        report = response.json()['report']
        self.client.force_login(self.users[owner])
        response = self.client.post('/api/rapports/', json.dumps({'action':'add_point', 'id':str(uuid4()),
            'reportId':report['id'], 'section':'review' if template == 'kprap' else 'material',
            'topic':'Personelles' if template == 'kprap' else 'Allgemeines', 'text':'Nicht im Share veröffentlichter Stichpunkt'}), content_type='application/json')
        self.assertEqual(response.status_code, 200, response.content)
        return report, response.json()['point']

    def test_rapport_point_upload_builds_stable_shared_tree_and_overview(self):
        report, point = self.make_rapport_point()
        response = self.upload(point=point['id'])
        self.assertEqual(response.status_code, 201, response.content)
        result = response.json()
        self.assertEqual(result['point']['files'][0]['id'], result['file']['id'])
        self.assertEqual(result['point']['version'], point['version'])
        self.assertEqual(result['report']['fileCount'], 1)
        self.assertEqual(SharedFile.objects.get().rapport_point_id, RapportPoint.objects.get().id)
        path = self.client.get('/api/files/', {'folder':result['file']['folderId']}).json()['path']
        self.assertEqual([row['name'] for row in path], ['Rapporte',
            f'2026-12-11 – Wochenrapport [{report["id"][:8]}]', '1. Rückblick', 'Ambos', 'Personelles', f'Beitrag {point["id"][:8]}'])
        self.assertEqual(result['report']['filesFolderId'], path[1]['id'])
        self.client.force_login(self.users['Kp Kdt'])
        overview = self.client.get('/api/rapports/', {'id':report['id'], 'files':1}).json()
        self.assertEqual(overview['files'][0]['owner'], 'Ambos')
        self.assertEqual(overview['files'][0]['section'], 'Rückblick')
        self.assertNotIn(point['text'], json.dumps(overview))
        self.assertEqual(self.client.get('/api/rapports/').json()['reports'][0]['fileCount'],1)

    def test_only_owner_can_attach_and_client_cannot_choose_another_folder(self):
        report, point = self.make_rapport_point()
        for owner in ('Kp Kdt', 'Bivio', 'admin'):
            self.client.force_login(self.users[owner])
            self.assertEqual(self.upload(point=point['id']).status_code, 403)
        self.assertEqual(SharedFolder.objects.count(), 0)
        self.assertEqual(SharedFile.objects.count(), 0)
        self.assertEqual(list(Path(self.directory.name).iterdir()), [])
        self.client.force_login(self.users['Ambos'])
        folder = self.folder('Anderer Ordner')
        response = self.upload(folder=folder, point=point['id'])
        self.assertEqual(response.status_code, 201)
        self.assertNotEqual(response.json()['file']['folderId'], folder)
        self.assertEqual(self.client.get('/api/files/', {'folder':folder}).json()['files'], [])

    def test_rapport_file_tree_survives_point_edits_and_reuses_folders(self):
        report, point = self.make_rapport_point()
        first = self.upload(point=point['id']).json()['file']
        folders = SharedFolder.objects.count()
        self.client.post('/api/rapports/', json.dumps({'action':'update_point', 'reportId':report['id'],
            'id':point['id'], 'version':point['version'], 'text':'Text geändert'}), content_type='application/json')
        second = self.upload(point=point['id']).json()['file']
        self.assertNotEqual(first['id'], second['id'])
        self.assertEqual(first['folderId'], second['folderId'])
        self.assertEqual(SharedFolder.objects.count(), folders)
        current = self.client.get('/api/rapports/', {'id':report['id']}).json()
        self.assertEqual(current['report']['fileCount'], 2)
        self.assertEqual(len(current['points'][0]['files']),2)
        self.assertEqual(current['points'][0]['text'], 'Text geändert')

    def test_restricted_rapport_files_are_explicitly_shared_but_rapport_stays_private(self):
        report, point = self.make_rapport_point(template='drap', owner='Kdo Z')
        response = self.upload(point=point['id'])
        self.assertEqual(response.status_code,201,response.content)
        file = response.json()['file']
        for owner in ('Ambos','Bivio','Canale','admin'):
            self.client.force_login(self.users[owner])
            self.assertEqual(self.client.get('/api/rapports/', {'id':report['id'], 'files':1}).status_code,403)
            folder = self.client.get('/api/files/', {'folder':file['folderId']}).json()
            self.assertEqual(folder['files'][0]['id'],file['id'])
            download = self.client.get(f'/api/files/{file["id"]}/download/')
            self.assertEqual(download.status_code,200)
            self.assertEqual(b''.join(download.streaming_content),b'Unveraenderter Inhalt')
            self.assertNotIn(point['text'],json.dumps(folder))

    def test_administration_deletion_updates_rapport_lists_and_counts(self):
        report, point = self.make_rapport_point()
        file = self.upload(point=point['id']).json()['file']
        self.client.force_login(self.users['admin'])
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.post(action='delete_file',id=file['id']).status_code,200)
        self.client.force_login(self.users['Ambos'])
        result = self.client.get('/api/rapports/', {'id':report['id']}).json()
        self.assertEqual(result['report']['fileCount'],0)
        self.assertEqual(result['points'][0]['files'],[])
        self.assertEqual(self.client.get('/api/rapports/', {'id':report['id'],'files':1}).json()['files'],[])

    def test_failed_rapport_upload_rolls_back_generated_folders_and_file(self):
        report, point = self.make_rapport_point()
        with patch('kartenserver.shared_files.SharedFile.objects.create',side_effect=IntegrityError):
            self.assertEqual(self.upload(point=point['id']).status_code,409)
        self.assertEqual(SharedFolder.objects.count(),0)
        self.assertEqual(SharedFile.objects.count(),0)
        self.assertIsNone(Rapport.objects.get().files_folder_id)
        self.assertEqual(list(Path(self.directory.name).iterdir()),[])
        self.assertEqual(self.upload(point='invalid').status_code,400)
        self.assertEqual(self.upload(point=str(uuid4())).status_code,404)
