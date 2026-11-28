"""Exercise the running local app with independent authenticated HTTP sessions."""
from http.cookiejar import CookieJar
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request
from uuid import uuid4

from local_dev import configuration, environment, LOCAL

BASE = 'http://127.0.0.1:8000'


class Session:
    def __init__(self, name, password):
        self.cookies = CookieJar()
        self.http = build_opener(HTTPCookieProcessor(self.cookies))
        self.call('/login/')
        body = urlencode({'username': name, 'password': password, 'csrfmiddlewaretoken': self.token()}).encode()
        status, _ = self.call('/login/', 'POST', body, 'application/x-www-form-urlencoded')
        assert status == 200, 'Login failed'
        assert self.call('/api/session/')[0] == 200, 'Session not authenticated'

    def token(self):
        return next(cookie.value for cookie in self.cookies if cookie.name == 'csrftoken')

    def call(self, path, method='GET', payload=None, content_type='application/json'):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode() if payload is not None else None
        request = Request(BASE + path, data=body, method=method,
                          headers={'Content-Type': content_type, 'X-CSRFToken': self.token()} if method != 'GET' else {})
        try:
            response = self.http.open(request, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read().decode()
            return response.status, json.loads(raw) if response.headers.get('Content-Type', '').startswith('application/json') else raw


def main():
    config = configuration()
    sessions = []
    identifier = str(uuid4())
    old_stand = None
    saved_version = None
    ambos = None
    try:
        for name in ('dev-ambos', 'dev-ambos', 'dev-bivio', 'dev-kp'):
            sessions.append(Session(name, config['accounts'][name]))
        ambos, second, bivio, company = sessions
        assert ambos.call('/api/session/')[1] == {'role': 'zug', 'unit': 'Ambos'}
        assert company.call('/api/session/')[1] == {'role': 'kp', 'unit': None}
        assert ambos.call('/api/people/', 'POST', {'changes': [{'id': identifier, 'name': 'HTTP-Prüfung ' + identifier}]})[0] == 200
        assert any(person['id'] == identifier for person in second.call('/api/people/')[1])
        assert any(person['id'] == identifier for person in company.call('/api/people/')[1])
        assert all(person['id'] != identifier for person in bivio.call('/api/people/')[1])
        change = {'id': identifier, 'name': 'HTTP-Prüfung geändert', 'version': 1}
        assert bivio.call('/api/people/', 'POST', {'changes': [change]})[0] == 403
        assert ambos.call('/api/people/', 'POST', {'changes': [change]})[0] == 200
        assert second.call('/api/people/', 'POST', {'changes': [change]})[0] == 409
        old_stand = ambos.call('/api/status/')[1].get('Ambos', {})
        version = old_stand.get('versions', {}).get('stand', 0)
        payload = {'chapter': 'stand', 'version': version, 'values': {'task': 'HTTP-Prüfung ' + identifier, 'total': 'Grün', 'location': 'Lokal'}}
        status, record = ambos.call('/api/status/', 'POST', payload)
        assert status == 200
        saved_version = record['version']
        assert company.call('/api/status/')[1]['Ambos']['stand']['task'] == payload['values']['task']
        assert 'Ambos' not in bivio.call('/api/status/')[1]
        assert company.call('/api/status/', 'POST', payload)[0] == 403
        assert second.call('/api/status/', 'POST', payload)[0] == 409
        print('HTTP-Prüfung bestanden: echte Logins, getrennte Sitzungen, Zugrechte, Kp-Lesezugriff und Versionskonflikte.')
    finally:
        if ambos:
            people = ambos.call('/api/people/')[1]
            for person in people:
                if person['id'] == identifier:
                    assert ambos.call('/api/people/', 'POST', {'deletes': [{'id': identifier, 'version': person['version']}]})[0] == 200
            if saved_version is not None:
                if 'stand' in old_stand:
                    assert ambos.call('/api/status/', 'POST', {'chapter': 'stand', 'version': saved_version, 'values': old_stand['stand']})[0] == 200
                else:
                    environment(config)
                    import django
                    django.setup()
                    from kartenserver.models import StatusSection
                    StatusSection.objects.filter(unit='Ambos', chapter='stand', version=saved_version,
                                                 values__task='HTTP-Prüfung ' + identifier).delete()
        for session in sessions:
            session.call('/logout/', 'POST', b'', 'application/x-www-form-urlencoded')


if __name__ == '__main__':
    main()
