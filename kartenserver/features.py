"""Shared configuration and per-user voting for feature requests."""
import json
import re
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import SharedConfiguration, FeatureRequest, FeatureVote
from .permissions import account
from .services import PersonConflict

DEFAULT_COMPANY = {
    'statusOptions': [{'name': name, 'color': color} for name, color in (
        ('Bei Truppe', 'green'), ('SonderDet', 'green'), ('Urlaub', 'yellow'),
        ('Wache', 'yellow'), ('MZR/San', 'red'), ('Tot', 'red'), ('Krank', 'red'))],
    'staleWarningEnabled': False, 'staleWarningMinutes': 120,
    'todoTimes': {'KpRap': '08:00', 'Abend': '18:00', 'AV': '20:00'},
}
DEFAULT_TRAINING = [{'id': str(index), 'title': 'Stgw ' + str(index + 1), 'active': True} for index in range(5)]
REQUEST_STATES = ('Offen', 'In Prüfung', 'Umgesetzt')


def clean_text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise ValueError('Ungültiger oder fehlender Text.')
    return value.strip()


def payload_for(request):
    if len(request.body) > 200_000:
        raise ValueError('Anfrage zu gross.')
    payload = json.loads(request.body)
    if not isinstance(payload, dict):
        raise ValueError('Ungültige Anfrage.')
    return payload


def configuration_record(key):
    row = SharedConfiguration.objects.filter(key=key).first()
    return {'values': row.values if row else DEFAULT_COMPANY if key == 'company' else DEFAULT_TRAINING,
            'version': row.version if row else 0}


def validate_configuration(key, values):
    if key == 'training':
        if not isinstance(values, list) or len(values) > 200:
            raise ValueError('Maximal 200 Ausbildungsinhalte sind zulässig.')
        rows = []
        for row in values:
            if not isinstance(row, dict) or type(row.get('active')) is not bool:
                raise ValueError('Ungültiger Ausbildungsinhalt.')
            rows.append({'id': clean_text(row.get('id'), 64), 'title': clean_text(row.get('title'), 120), 'active': row['active']})
        if len({row['id'] for row in rows}) != len(rows) or len({row['title'].casefold() for row in rows}) != len(rows):
            raise ValueError('Ausbildungsinhalte müssen eindeutig sein.')
        return rows
    if key != 'company' or not isinstance(values, dict):
        raise ValueError('Unbekannte Konfiguration.')
    options = values.get('statusOptions')
    if not isinstance(options, list) or not 1 <= len(options) <= 100:
        raise ValueError('1 bis 100 Personenstatus sind zulässig.')
    rows = []
    for option in options:
        if not isinstance(option, dict) or option.get('color') not in ('green', 'yellow', 'red'):
            raise ValueError('Ungültige Statusfarbe.')
        rows.append({'name': clean_text(option.get('name'), 120), 'color': option['color']})
    duration = values.get('staleWarningMinutes')
    times = values.get('todoTimes')
    if (len({row['name'].casefold() for row in rows}) != len(rows)
            or type(values.get('staleWarningEnabled')) is not bool
            or type(duration) is not int or not 1 <= duration <= 525600
            or not isinstance(times, dict) or set(times) != {'KpRap', 'Abend', 'AV'}
            or any(not isinstance(value, str) or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value) for value in times.values())):
        raise ValueError('Ungültige Kp-Einstellungen.')
    return {'statusOptions': rows, 'staleWarningEnabled': values['staleWarningEnabled'],
            'staleWarningMinutes': duration, 'todoTimes': times}


@never_cache
@require_http_methods(['GET', 'POST'])
def configuration(request):
    role = account(request.user)
    if not role:
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    if request.method == 'GET':
        return JsonResponse({key: configuration_record(key) for key in ('company', 'training')})
    if role['role'] != 'kp':
        return JsonResponse({'error': 'Nur Kp Kdt kann gemeinsame Einstellungen ändern.'}, status=403)
    try:
        payload = payload_for(request)
        key = payload.get('key')
        values = validate_configuration(key, payload.get('values'))
        version = payload.get('version')
        with transaction.atomic():
            existing = SharedConfiguration.objects.select_for_update().filter(key=key).first()
            if type(version) is not int or version != (existing.version if existing else 0):
                raise PersonConflict()
            row = existing or SharedConfiguration(key=key, version=0)
            row.values, row.version = values, row.version + 1
            row.save()
        return JsonResponse({'values': row.values, 'version': row.version})
    except (PersonConflict, IntegrityError):
        return JsonResponse({'error': 'Die Konfiguration wurde inzwischen geändert. Bitte neu laden.'}, status=409)
    except (ValueError, UnicodeError) as error:
        return JsonResponse({'error': str(error)}, status=400)


def request_records(user):
    records = FeatureRequest.objects.annotate(vote_count=Count('votes'),
        voted=Exists(FeatureVote.objects.filter(request=OuterRef('pk'), user=user))).order_by('-created_at', 'id')
    return [{'id': str(row.id), 'title': row.title, 'description': row.description, 'author': row.author,
             'state': row.state, 'voteCount': row.vote_count, 'voted': row.voted} for row in records]


@never_cache
@require_http_methods(['GET', 'POST'])
def feature_requests(request):
    role = account(request.user)
    if not role:
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    if request.method == 'GET':
        return JsonResponse(request_records(request.user), safe=False)
    try:
        payload = payload_for(request)
        action = payload.get('action')
        if action == 'create':
            FeatureRequest.objects.create(title=clean_text(payload.get('title'), 120),
                description=clean_text(payload.get('description'), 1000),
                author=role.get('unit') or ('Kp Kdt' if role['role'] == 'kp' else 'Admin'))
        elif action in ('vote', 'state'):
            identifier = UUID(clean_text(payload.get('id'), 36))
            with transaction.atomic():
                row = FeatureRequest.objects.select_for_update().filter(pk=identifier).first()
                if not row:
                    return JsonResponse({'error': 'Vorschlag nicht gefunden.'}, status=404)
                if action == 'vote':
                    if type(payload.get('voted')) is not bool:
                        raise ValueError('Ungültige Stimmabgabe.')
                    if payload['voted']:
                        FeatureVote.objects.get_or_create(request=row, user=request.user)
                    else:
                        FeatureVote.objects.filter(request=row, user=request.user).delete()
                else:
                    if role['role'] != 'admin':
                        return JsonResponse({'error': 'Nur die Administration kann den Status ändern.'}, status=403)
                    if payload.get('state') not in REQUEST_STATES:
                        raise ValueError('Ungültiger Status.')
                    row.state = payload['state']
                    row.save(update_fields=['state'])
        else:
            raise ValueError('Unbekannte Aktion.')
        return JsonResponse(request_records(request.user), safe=False)
    except (ValueError, UnicodeError) as error:
        return JsonResponse({'error': str(error)}, status=400)
