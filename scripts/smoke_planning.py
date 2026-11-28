"""Check planning sharing, permissions, uploads and conflicts using real HTTP logins."""
import json
from uuid import uuid4

from smoke_local import Session, configuration


def main():
    config = configuration()
    sessions, created = [], []
    command = None
    try:
        for name in ('dev-kp', 'dev-ambos', 'dev-ambos', 'dev-bivio'):
            sessions.append(Session(name, config['accounts'][name]))
        command, ambos, second, bivio = sessions
        task_id, entry_id, file_id = (str(uuid4()) for _ in range(3))
        values = {'title': 'HTTP planning ' + task_id, 'priority': 'A', 'assignee': 'Alle Z',
                  'date': '2026-11-28', 'time': '23:50', 'timePreset': '', 'done': False}
        task_payload = {'kind': 'todo', 'id': task_id, 'version': 0, 'values': values}
        status, _ = command.call('/api/planning/', 'POST', task_payload)
        assert status == 200
        created.append(('todo', task_id, command))
        for session in (ambos, bivio):
            assert any(row['id'] == task_id for row in session.call('/api/planning/')[1]['todos'])
        task_payload.update(version=1, values={**values, 'done': True})
        assert ambos.call('/api/planning/', 'POST', task_payload)[0] == 200
        assert second.call('/api/planning/', 'POST', task_payload)[0] == 409
        entry_values = {'kind': 'vorhaben', 'title': 'HTTP mission ' + entry_id, 'category': 'BLAU',
                        'missionUnit': 'Ambos', 'responsibleUnit': 'Ambos', 'responsible': 'Ambos',
                        'date': '2026-11-28', 'endDate': '2026-11-28', 'start': '10:00', 'end': '11:00',
                        'attachments': [{'id': file_id, 'name': 'test.txt'}]}
        payload = {'kind': 'entry', 'id': entry_id, 'version': 0, 'values': entry_values}
        boundary = 'PlanningBoundary' + uuid4().hex
        multipart = (f'--{boundary}\r\nContent-Disposition: form-data; name="payload"\r\n\r\n'
                     + json.dumps(payload) + f'\r\n--{boundary}\r\nContent-Disposition: form-data; name="file:{file_id}"; filename="test.txt"\r\n'
                     + 'Content-Type: text/plain\r\n\r\nShared planning attachment'
                     + f'\r\n--{boundary}--\r\n').encode()
        status, _ = ambos.call('/api/planning/', 'POST', multipart, 'multipart/form-data; boundary=' + boundary)
        assert status == 200
        created.append(('entry', entry_id, ambos))
        assert any(row['id'] == entry_id for row in command.call('/api/planning/')[1]['entries'])
        assert all(row['id'] != entry_id for row in bivio.call('/api/planning/')[1]['entries'])
        attachment = '/api/planning/attachments/' + file_id + '/'
        assert second.call(attachment) == (200, 'Shared planning attachment')
        assert command.call(attachment) == (200, 'Shared planning attachment')
        assert bivio.call(attachment)[0] == 404
        print('Planning HTTP checks passed: shared tasks, missions, attachments, Zug permissions and conflicts.')
    finally:
        for kind, identifier, session in reversed(created):
            snapshot = session.call('/api/planning/')[1]
            rows = snapshot['todos' if kind == 'todo' else 'entries']
            row = next((row for row in rows if row['id'] == identifier), None)
            if row:
                assert session.call('/api/planning/', 'POST', {'kind': kind, 'id': identifier,
                                    'version': row['version'], 'action': 'delete'})[0] == 200
        for session in sessions:
            session.call('/logout/', 'POST', b'', 'application/x-www-form-urlencoded')


if __name__ == '__main__':
    main()
