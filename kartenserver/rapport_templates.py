"""Versioned rapport templates; each created rapport keeps its own structure and rights."""
from copy import deepcopy
import json
import re

from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import SharedConfiguration
from .permissions import account, UNITS

ACTORS = ('Kp Kdt', *UNITS)
PALF = ('Personelles', 'Ausbildung', 'Logistik', 'Führung')
KEY = 'rapportTemplates'


def default_templates():
    all_roles, units, command = list(ACTORS), list(UNITS), ['Kp Kdt', 'Kdo Z']
    def topic(identifier, label, contributors, shared=False):
        return {'id': identifier, 'label': label, 'contributors': list(contributors), 'shared': shared}
    def section(identifier, label, participants, topics, offset=None):
        return {'id': identifier, 'label': label, 'participants': list(participants), 'topics': topics, 'dayOffset': offset}
    kprap = {'id': 'kprap', 'label': 'KpRap', 'active': True, 'participants': all_roles,
             'creators': ['Kp Kdt'], 'readMode': 'own', 'sections': [
        section('review', 'Rückblick', all_roles, [topic('Allgemeines', 'Kp Kdt', ['Kp Kdt'], True),
            *[topic(name, name, units) for name in PALF]]),
        section('d2', 'Ausblick D+2', all_roles, [*[topic(name, name, command) for name in PALF],
            topic('Allgemeines', 'Allgemeines', ['Ambos', 'Bivio', 'Canale'])], 2),
        section('d1', 'D+1', all_roles, [topic('Allgemeines', 'D+1', all_roles)], 1),
        section('varia', 'Varia', all_roles, [topic('Allgemeines', 'Varia', all_roles)]),
    ]}
    basic = [('personnel', 'Personelles'), ('material', 'Material'), ('ammunition', 'Munition'),
             ('vehicles', 'Fz'), ('food', 'Food'), ('finance', 'Finanzen'), ('kp', 'KP')]
    drap = {'id': 'drap', 'label': 'D Rap', 'active': True, 'participants': command,
            'creators': ['Kp Kdt'], 'readMode': 'all', 'sections': [
        *[section(identifier, label, command, [topic('Allgemeines', label, command)]) for identifier, label in basic],
        *[section('d' + str(offset), 'D+' + str(offset), command,
            [topic(name, name, command) for name in PALF], offset) for offset in (3, 2)],
    ]}
    return [kprap, drap]


def template_record():
    row = SharedConfiguration.objects.filter(key=KEY).first()
    return {'values': row.values if row else default_templates(), 'version': row.version if row else 0}


def schema_for(report):
    if report.structure:
        return report.structure
    return next((row for row in default_templates() if row['id'] == report.template), {})


def role_actor(role):
    return 'Kp Kdt' if role['role'] == 'kp' else role.get('unit')


def find_topic(schema, section_id, topic_id):
    section = next((row for row in schema.get('sections', []) if row['id'] == section_id), None)
    topic = next((row for row in section['topics'] if row['id'] == topic_id), None) if section else None
    return section, topic


def can_read_report(report, role):
    return role_actor(role) in schema_for(report).get('participants', [])


def can_read_point_schema(point, role):
    schema, actor = schema_for(point.rapport), role_actor(role)
    section, topic = find_topic(schema, point.section, point.topic)
    return actor in schema.get('participants', []) and section is not None and topic is not None


def task_participants(item):
    point = getattr(item, 'rapport_point', None) if item.kind == 'todo' else None
    if not point:
        return None
    schema = schema_for(point.rapport)
    section, _ = find_topic(schema, point.section, point.topic)
    return section['participants'] if section else schema.get('participants', [])


def text(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit or '\n' in value or '\r' in value:
        raise ValueError('Bitte gültige Bezeichnungen eingeben.')
    return value.strip()


def roles(value, allowed, required=True):
    if (not isinstance(value, list) or len(value) != len(set(value)) or (required and not value)
            or any(not isinstance(role, str) or role not in allowed for role in value)):
        raise ValueError('Bitte gültige Teilnehmer und Beitragsrechte wählen.')
    return value


def validate_templates(values):
    if not isinstance(values, list) or not 1 <= len(values) <= 20:
        raise ValueError('1 bis 20 Rapportvorlagen sind zulässig.')
    result = []
    for value in values:
        if not isinstance(value, dict):
            raise ValueError('Ungültige Vorlage.')
        identifier = text(value.get('id'), 24)
        if not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', identifier) or type(value.get('active')) is not bool:
            raise ValueError('Ungültige Vorlagenkennung oder Aktivierung.')
        participants = roles(value.get('participants'), ACTORS)
        creators = roles(value.get('creators'), participants, value['active'])
        read_mode = value.get('readMode')
        if read_mode not in ('all', 'own'):
            raise ValueError('Ungültige Sichtbarkeit.')
        sections = value.get('sections')
        if not isinstance(sections, list) or not 1 <= len(sections) <= 30:
            raise ValueError('Jede Vorlage benötigt 1 bis 30 Abschnitte.')
        normalized = []
        for section in sections:
            if not isinstance(section, dict):
                raise ValueError('Ungültiger Abschnitt.')
            section_id = text(section.get('id'), 12)
            if not re.fullmatch(r'[a-zA-Z0-9_-]+', section_id):
                raise ValueError('Ungültige Abschnittskennung.')
            section_roles = roles(section.get('participants'), participants)
            offset = section.get('dayOffset')
            if offset is not None and (type(offset) is not int or not -365 <= offset <= 365):
                raise ValueError('Der Tagesabstand muss leer oder eine ganze Zahl zwischen -365 und 365 sein.')
            topics = section.get('topics')
            if not isinstance(topics, list) or not 1 <= len(topics) <= 30:
                raise ValueError('Jeder Abschnitt benötigt 1 bis 30 Themen.')
            topic_rows = []
            for topic in topics:
                if not isinstance(topic, dict) or type(topic.get('shared')) is not bool:
                    raise ValueError('Ungültiges Thema.')
                if not re.fullmatch(r'[\w-]+', text(topic.get('id'), 24)):
                    raise ValueError('Ungültige Themenkennung.')
                topic_rows.append({'id': text(topic.get('id'), 24), 'label': text(topic.get('label'), 80),
                    'contributors': roles(topic.get('contributors'), section_roles), 'shared': topic['shared']})
            if len({row['id'] for row in topic_rows}) != len(topic_rows):
                raise ValueError('Themenkennungen müssen innerhalb des Abschnitts eindeutig sein.')
            normalized.append({'id': section_id, 'label': text(section.get('label'), 80),
                'dayOffset': offset, 'participants': section_roles, 'topics': topic_rows})
        if len({row['id'] for row in normalized}) != len(normalized):
            raise ValueError('Abschnittskennungen müssen innerhalb der Vorlage eindeutig sein.')
        result.append({'id': identifier, 'label': text(value.get('label'), 80), 'active': value['active'],
            'participants': participants, 'creators': creators, 'readMode': read_mode, 'sections': normalized})
    if len({row['id'] for row in result}) != len(result) or len({row['label'].casefold() for row in result}) != len(result):
        raise ValueError('Vorlagen müssen eindeutige Kennungen und Namen haben.')
    return result


@never_cache
@require_http_methods(['GET', 'POST'])
def templates_api(request):
    role = account(request.user)
    if not role:
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    if request.method == 'GET':
        return JsonResponse(template_record())
    if role['role'] != 'admin':
        return JsonResponse({'error': 'Nur die Administration darf Rapportvorlagen bearbeiten.'}, status=403)
    try:
        if len(request.body) > 200_000:
            return JsonResponse({'error': 'Vorlagenkonfiguration zu gross.'}, status=413)
        payload = json.loads(request.body)
        if not isinstance(payload, dict) or type(payload.get('version')) is not int or payload['version'] < 0:
            raise ValueError('Ungültige Konfigurationsversion.')
        values = validate_templates(payload.get('values'))
        with transaction.atomic():
            row = SharedConfiguration.objects.select_for_update().filter(key=KEY).first()
            if payload['version'] != (row.version if row else 0):
                return JsonResponse({'error': 'Die Vorlagen wurden inzwischen geändert. Bitte neu laden; deine Änderungen bleiben erhalten.'}, status=409)
            row = row or SharedConfiguration(key=KEY, version=0)
            row.values, row.version = values, row.version + 1
            row.save()
        return JsonResponse({'values': deepcopy(row.values), 'version': row.version})
    except IntegrityError:
        return JsonResponse({'error': 'Die Vorlagen wurden inzwischen geändert. Bitte neu laden.'}, status=409)
    except (ValueError, TypeError, UnicodeError) as error:
        return JsonResponse({'error': str(error)}, status=400)
