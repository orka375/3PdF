"""Dated rapports with independently versioned bullet points and atomic to-do creation."""
import json
from copy import deepcopy
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Rapport, RapportPoint, PlanningItem
from .permissions import account
from .planning import actor, clean, day, enum, item_record, validate_todo, Denied, Conflict
from .rapport_templates import (ACTORS, template_record, schema_for, find_topic,
                                can_read_report, can_read_point_schema)

PALF = ('Personelles', 'Ausbildung', 'Logistik', 'Führung')
SECTIONS = ('review', 'd2', 'd1', 'varia')
DRAP_SECTIONS = ('personnel', 'material', 'ammunition', 'vehicles', 'food', 'finance', 'kp', 'd3', 'd2')
DRAP_PARTICIPANTS = ('Kp Kdt', 'Kdo Z')


def topics(owner, section, template='kprap'):
    if template == 'drap':
        return PALF if section in ('d3', 'd2') else ('Allgemeines',)
    if section == 'review':
        return ('Allgemeines',) if owner == 'Kp Kdt' else PALF
    if section == 'd2':
        return PALF if owner in ('Kp Kdt', 'Kdo Z') else ('Allgemeines',)
    return ('Allgemeines',)


def can_read_point(point, role):
    return can_read_point_schema(point, role)


def require_report_access(report, role):
    if not can_read_report(report, role):
        raise Denied('Du nimmst an diesem Rapport nicht teil.')


def report_record(report):
    return {'id': str(report.id), 'title': report.title, 'date': report.date.isoformat(),
            'template': report.template, 'structure': schema_for(report), 'createdAt': report.created_at.isoformat(),
            'fileCount': report.file_count if hasattr(report, 'file_count') else report.points.aggregate(total=Count('files'))['total'],
            'filesFolderId': str(report.files_folder_id) if report.files_folder_id else ''}


def point_record(point):
    from .shared_files import record as file_record
    return {'id': str(point.id), 'owner': point.owner, 'section': point.section,
            'topic': point.topic, 'text': point.text, 'version': point.version,
            'todoId': str(point.todo_id) if point.todo_id else '',
            'updatedAt': point.updated_at.isoformat(),
            'files': [file_record(row) for row in point.files.all()]}


def single_line(value):
    text = clean(value, 160, True)
    if '\n' in text or '\r' in text:
        raise ValueError('Bitte einen einzelnen Stichpunkt pro Zeile erfassen.')
    return text


def identifier(value):
    if not isinstance(value, str):
        raise ValueError('Ungültige Kennung.')
    return UUID(value)


def apply_change(payload, role, user):
    action = enum(payload.get('action'), ('create', 'add_point', 'update_point', 'create_todo'))
    with transaction.atomic():
        if action == 'create':
            config = template_record()
            template = next((row for row in config['values'] if row['id'] == payload.get('template') and row['active']), None)
            if not template:
                raise ValueError('Die gewählte Vorlage ist nicht verfügbar.')
            if actor(role) not in template['creators']:
                raise Denied('Du darfst mit dieser Vorlage keinen Rapport erstellen.')
            if 'templateVersion' in payload and (type(payload['templateVersion']) is not int or payload['templateVersion'] != config['version']):
                raise Conflict()
            report = Rapport.objects.create(id=identifier(payload.get('id')),
                title=single_line(payload.get('title')), date=day(payload.get('date')),
                template=template['id'], structure=deepcopy(template), created_by=user)
            # DateField is a string until the first database read.
            report.refresh_from_db()
            return {'report': report_record(report), 'points': []}
        report = Rapport.objects.select_for_update().get(pk=identifier(payload.get('reportId')))
        require_report_access(report, role)
        if action == 'add_point':
            owner = payload.get('owner', actor(role))
            schema = schema_for(report)
            section, topic = find_topic(schema, payload.get('section'), payload.get('topic'))
            if not section or not topic:
                raise ValueError('Ungültiger Abschnitt oder ungültiges Thema.')
            if owner not in section['participants'] or owner not in topic['contributors']:
                raise Denied('Für dieses Thema hast du kein Beitragsrecht.')
            if actor(role) not in schema.get('participants', []):
                raise Denied('Du nimmst nicht an diesem Rapport teil.')
            point = RapportPoint.objects.create(id=identifier(payload.get('id')), rapport=report,
                owner=owner, section=section['id'], topic=topic['id'],
                text=single_line(payload.get('text')), updated_by=user)
        else:
            point = RapportPoint.objects.select_for_update().get(
                pk=identifier(payload.get('id')), rapport=report)
            if not can_read_point(point, role):
                raise Denied('Dieser Stichpunkt ist nicht zugänglich.')
            if action == 'create_todo' and point.todo_id:
                # Retrying a successful request returns the same task, even with the old version.
                return {'point': point_record(point), 'todo': item_record(point.todo)}
            if action == 'update_point' and point.owner != actor(role):
                raise Denied('Nur eigene Stichpunkte sind bearbeitbar.')
            if type(payload.get('version')) is not int or payload['version'] < 1:
                raise ValueError('Ungültige Version.')
            if payload['version'] != point.version:
                raise Conflict()
            if action == 'update_point':
                point.text = single_line(payload.get('text'))
            else:
                values = payload.get('values', {})
                if not isinstance(values, dict):
                    raise ValueError('Ungültige ToDo-Angaben.')
                values = validate_todo({'title': point.text, 'priority': 'B', 'assignee': point.owner,
                    'date': '', 'time': '', 'timePreset': '', **values, 'done': False})
                source_section, _ = find_topic(schema_for(report), point.section, point.topic)
                participants = source_section['participants']
                if set(participants) != set(ACTORS) and values['assignee'] not in participants:
                    raise ValueError('Das ToDo kann nur einem Teilnehmer dieses Abschnitts zugewiesen werden.')
                point.todo = PlanningItem.objects.create(kind='todo', creator=actor(role),
                    created_by=user, updated_by=user, payload=values)
            point.version += 1
            point.updated_by = user
            point.save()
        result = {'point': point_record(point)}
        if action == 'create_todo':
            result['todo'] = item_record(point.todo)
        return result


@never_cache
@require_http_methods(['GET', 'POST'])
def rapports(request):
    role = account(request.user)
    if role and role.get('isDetachment'):
        return JsonResponse({'error': 'Detachemente nehmen nicht an Rapporten teil.'}, status=403)
    if not role or role['role'] not in ('kp', 'zug'):
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    try:
        if request.method == 'GET':
            if 'id' not in request.GET:
                rows = Rapport.objects.annotate(file_count=Count('points__files')).order_by('-date', '-created_at', '-id')
                return JsonResponse({'reports': [report_record(row) for row in rows if can_read_report(row, role)]})
            report = Rapport.objects.get(pk=identifier(request.GET['id']))
            require_report_access(report, role)
            if request.GET.get('files') == '1':
                from .rapport_files import report_files
                return JsonResponse({'report': report_record(report), 'files': report_files(report)})
            return JsonResponse({'report': report_record(report), 'points': [point_record(point)
                for point in report.points.prefetch_related('files__created_by') if can_read_point(point, role)]})
        if len(request.body) > 20_000:
            return JsonResponse({'error': 'Anfrage zu gross.'}, status=413)
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ValueError('Ungültige Anfrage.')
        return JsonResponse(apply_change(payload, role, request.user))
    except (Rapport.DoesNotExist, RapportPoint.DoesNotExist):
        return JsonResponse({'error': 'Rapport oder Stichpunkt nicht gefunden. Bitte neu laden.'}, status=404)
    except Denied as error:
        return JsonResponse({'error': str(error)}, status=403)
    except (Conflict, IntegrityError):
        return JsonResponse({'error': 'Der Eintrag wurde inzwischen geändert. Bitte neu laden.'}, status=409)
    except (ValueError, UnicodeError) as error:
        return JsonResponse({'error': str(error)}, status=400)
