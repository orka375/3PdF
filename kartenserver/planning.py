"""Shared planning API: row permissions, optimistic versions and atomic attachments."""
from datetime import date
from io import BytesIO
import json
import re
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Prefetch, prefetch_related_objects
from django.http import FileResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import PlanningItem, MatrixLayout, PlanningAttachment
from .permissions import account, UNITS, readable_units
from .rapport_templates import task_participants, ACTORS

CATEGORIES = ('Führung', 'ROT', 'BLAU', 'Andere')
ACTORS = (*UNITS, 'Kp Kdt')
STATES = ('Geplant', 'In Arbeit', 'Abgeschlossen', 'Abgebrochen')
RESOURCE_FIELDS = ('vehicles', 'supplies', 'drivers', 'nonDrivers', 'groupLeaders', 'location')


class Denied(Exception):
    pass


class Conflict(Exception):
    pass


def actor(role):
    return 'Kp Kdt' if role['role'] == 'kp' else role['unit']


def actors(role):
    return (*dict.fromkeys((*UNITS, *readable_units(role))), 'Kp Kdt')


def detachment_scope(item):
    from .models import Detachment
    names = set(Detachment.objects.values_list('name', flat=True))
    values = item.payload
    return names.intersection((item.creator, values.get('unit'), values.get('missionUnit'), values.get('responsibleUnit')))


def can_read(item, role):
    dets = detachment_scope(item)
    if dets:
        return dets.issubset(readable_units(role)) and item.kind == 'entry'
    if role.get('isDetachment') or role['role'] == 'admin':
        return False
    participants = task_participants(item)
    if participants is not None:
        return actor(role) in participants
    if item.kind == 'todo' or role['role'] == 'kp':
        return True
    values = item.payload
    return (values['category'] == 'Führung' or item.creator == actor(role)
            or values['unit'] == role['unit'] or (values['kind'] != 'vorhaben' and not values['unit']))


def is_drap_todo(item):
    source = getattr(item, 'rapport_point', None) if item.kind == 'todo' else None
    return source is not None and source.rapport.template == 'drap'


def can_write(item, role):
    if role['role'] == 'admin' or not can_read(item, role):
        return False
    values = item.payload
    command = role['role'] == 'kp'
    if item.kind == 'todo':
        return command or item.creator == actor(role) or values['assignee'] in (role['unit'], 'Alle Z')
    if values['category'] == 'Führung':
        return command
    if values['kind'] == 'vorhaben':
        destination = values['responsibleUnit'] if values['missionUnit'] == 'TaskForce' else values['missionUnit']
        return actor(role) in (item.creator, destination)
    if command:
        return values['block'] in ('Rahmenprogramm', 'Allgemein') or item.creator == 'Kp Kdt'
    return values['block'] == 'Züge' and values['unit'] == role['unit']


def clean(value, limit=120, required=False):
    if not isinstance(value, str) or len(value.strip()) > limit or (required and not value.strip()):
        raise ValueError('Ungültiger oder fehlender Text.')
    return value.strip()


def enum(value, choices):
    if not isinstance(value, str) or value not in choices:
        raise ValueError('Ungültiger Auswahlwert.')
    return value


def day(value):
    value = clean(value, 10, True)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        raise ValueError('Ungültiges Datum.')
    date.fromisoformat(value)
    return value


def clock(value, midnight=False):
    if not isinstance(value, str) or not (re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', value) or midnight and value == '24:00'):
        raise ValueError('Ungültige Uhrzeit.')
    return value


def validate_todo(values):
    result = {key: clean(values.get(key, ''), limit, key in ('title', 'assignee'))
              for key, limit in (('title', 160), ('assignee', 120), ('date', 10), ('time', 5), ('timePreset', 20))}
    from .models import Detachment
    if Detachment.objects.filter(name=result['assignee']).exists():
        raise ValueError('Detachemente nehmen nicht an Rapporten oder Kp-ToDos teil.')
    result['priority'] = enum(values.get('priority'), ('A', 'B', 'C'))
    result['done'] = values.get('done', False)
    if type(result['done']) is not bool:
        raise ValueError('Ungültiger Aufgabenstatus.')
    enum(result['timePreset'], ('', 'KpRap', 'Abend', 'AV'))
    if bool(result['date']) != bool(result['time']):
        raise ValueError('Datum und Uhrzeit müssen gemeinsam angegeben werden.')
    if result['date']:
        day(result['date'])
        clock(result['time'])
    return result


def validate_entry(values, role):
    result = {key: clean(values.get(key, ''), limit, key == 'title') for key, limit in (
        ('title', 160), ('details', 1000), ('owner', 120), ('laneId', 64), ('customResponsible', 120))}
    result['kind'] = enum(values.get('kind', 'zeitblock'), ('zeitblock', 'vorhaben'))
    result['category'] = enum(values.get('category'), CATEGORIES)
    result['date'] = day(values.get('date'))
    result['start'] = clock(values.get('start'))
    result['end'] = clock(values.get('end'), result['kind'] == 'zeitblock')
    if result['category'] == 'Führung' and role['role'] != 'kp':
        raise Denied('Nur Kp Kdt darf Führung bearbeiten.')
    if result['kind'] == 'vorhaben':
        result['missionUnit'] = enum(values.get('missionUnit'), (*actors(role), 'TaskForce'))
        result['responsibleUnit'] = enum(values.get('responsibleUnit'), actors(role))
        destination = result['responsibleUnit'] if result['missionUnit'] == 'TaskForce' else result['missionUnit']
        if result['missionUnit'] == 'TaskForce' and destination not in actors(role)[:-1]:
            raise ValueError('TaskForce benötigt einen verantwortlichen Zug.')
        result['unit'] = '' if destination == 'Kp Kdt' else destination
        result['block'] = 'Züge' if result['unit'] else 'Allgemein'
        result['responsible'] = clean(values.get('responsible', ''), 120, True)
        result['endDate'] = day(values.get('endDate'))
        resources = values.get('resources', {})
        if not isinstance(resources, dict) or set(resources) - set(RESOURCE_FIELDS):
            raise ValueError('Ungültige Ressourcen.')
        result['resources'] = {key: clean(resources.get(key, ''), 200) for key in RESOURCE_FIELDS}
    else:
        result['block'] = enum(values.get('block'), ('Züge', 'Allgemein', 'Rahmenprogramm'))
        result['unit'] = enum(values.get('unit', ''), ('', *actors(role)[:-1]))
        if (result['block'] == 'Züge') != bool(result['unit']):
            raise ValueError('Zugblock benötigt einen Zug.')
        if role['role'] == 'zug' and (result['block'] != 'Züge' or result['unit'] != role['unit']):
            raise Denied('Nur eigene Zugblöcke sind bearbeitbar.')
        clean(result['owner'], 120, True)
        result['endDate'] = result['date']
    if role.get('isDetachment') and result['unit'] != role['unit']:
        raise Denied('Detachemente dürfen nur ihre eigenen Blöcke und Vorhaben bearbeiten.')
    if result['endDate'] + result['end'] <= result['date'] + result['start']:
        raise ValueError('Das Ende muss nach dem Start liegen.')
    return result


def layout_readable(unit, category, role):
    from .models import Detachment
    if Detachment.objects.filter(name=unit).exists():
        return unit in readable_units(role)
    if role.get('isDetachment') or role['role'] == 'admin':
        return False
    return role['role'] == 'kp' or category == 'Führung' or unit in (role['unit'], 'Kp Kdt')


def item_record(item):
    participants = task_participants(item)
    return {**{key:value for key,value in item.payload.items() if key != 'missionState'}, 'id': str(item.id), 'version': item.version, 'createdBy': item.creator,
            'createdAt': item.created_at.isoformat(), 'updatedAt': item.updated_at.isoformat(),
            **({'sourceRapportTemplate': item.rapport_point.rapport.template,
                'sourceRapportParticipants': participants} if participants is not None else {}),
            **({'attachments': [{'id': str(file.id), 'name': file.name} for file in item.attachments.all()]} if item.kind == 'entry' else {})}


def layout_record(row):
    return {'unit': row.unit, 'category': row.category, 'version': row.version, **row.payload}


def snapshot(role):
    result = {'todos': [], 'entries': [], 'layouts': []}
    for item in PlanningItem.objects.select_related('rapport_point__rapport').prefetch_related(Prefetch('attachments', queryset=PlanningAttachment.objects.defer('contents'))):
        if can_read(item, role):
            result['todos' if item.kind == 'todo' else 'entries'].append(item_record(item))
    result['layouts'] = [layout_record(row) for row in MatrixLayout.objects.all() if layout_readable(row.unit, row.category, role)]
    return result


def save_layout(payload, role):
    unit = enum(payload.get('unit'), actors(role))
    category = enum(payload.get('category'), CATEGORIES)
    if role['role'] != 'kp' and (unit != role['unit'] or category == 'Führung'):
        raise Denied('Diese Linie ist schreibgeschützt.')
    lanes, names = payload.get('lanes'), payload.get('names')
    if not isinstance(lanes, list) or len(lanes) > 100 or not isinstance(names, dict) or len(names) > 110:
        raise ValueError('Ungültige Linienkonfiguration.')
    normalized = []
    for lane in lanes:
        if not isinstance(lane, dict):
            raise ValueError('Ungültige Linie.')
        normalized.append({'id': clean(lane.get('id'), 64, True), 'title': clean(lane.get('title'), 64, True)})
    if len({lane['id'] for lane in normalized}) != len(normalized):
        raise ValueError('Linienkennungen müssen eindeutig sein.')
    names = {clean(key, 64, True): clean(value, 64, True) for key, value in names.items()}
    if any('|' in lane['id'] for lane in normalized) or any('|' in key for key in names):
        raise ValueError('Ungültige Linienkennung.')
    row = MatrixLayout.objects.select_for_update().filter(unit=unit, category=category).first()
    if payload['version'] != (row.version if row else 0):
        raise Conflict()
    row = row or MatrixLayout(unit=unit, category=category, version=0)
    row.payload = {'lanes': normalized, 'names': names}
    row.version += 1
    row.save()
    return layout_record(row)


def save_attachments(item, values, uploads, role):
    references = values.get('attachments', [])
    if not isinstance(references, list) or len(references) > 10:
        raise ValueError('Maximal 10 Anhänge sind zulässig.')
    identifiers = []
    for ref in references:
        if not isinstance(ref, dict) or not isinstance(ref.get('id'), str):
            raise ValueError('Ungültiger Anhang.')
        identifiers.append(UUID(ref['id']))
    if len(set(identifiers)) != len(identifiers) or set(uploads) - {str(key) for key in identifiers}:
        raise ValueError('Ungültige Anhangszuordnung.')
    if sum(file.size for file in uploads.values()) > 25_000_000:
        raise ValueError('Anhänge dürfen zusammen höchstens 25 MB gross sein.')
    files = []
    for identifier in identifiers:
        upload = uploads.get(str(identifier))
        if upload:
            if upload.size > 10_000_000:
                raise ValueError('Ein Anhang darf höchstens 10 MB gross sein.')
            files.append(PlanningAttachment.objects.create(id=identifier, name=clean(upload.name, 200, True), contents=upload.read()))
        else:
            file = PlanningAttachment.objects.defer('contents').filter(pk=identifier).first()
            if not file or not any(can_read(parent, role) for parent in file.items.all()):
                raise Denied('Anhang ist nicht zugänglich.')
            files.append(file)
    old = list(item.attachments.values_list('id', flat=True))
    item.attachments.set(files)
    PlanningAttachment.objects.filter(id__in=old, items__isnull=True).delete()


def apply_change(payload, uploads, role, user):
    version = payload.get('version')
    if type(version) is not int or version < 0:
        raise ValueError('Ungültige Version.')
    kind = enum(payload.get('kind'), ('todo', 'entry', 'layout'))
    with transaction.atomic():
        if kind == 'layout':
            if uploads:
                raise ValueError('Linien haben keine Anhänge.')
            return save_layout(payload, role)
        identifier = payload.get('id')
        if not isinstance(identifier, str):
            raise ValueError('Ungültige Kennung.')
        identifier = UUID(identifier)
        item = PlanningItem.objects.select_for_update().filter(pk=identifier).first()
        if item and (item.kind != kind or not can_read(item, role) or not can_write(item, role)):
            raise Denied('Dieser Eintrag ist schreibgeschützt.')
        if version != (item.version if item else 0):
            raise Conflict()
        action = enum(payload.get('action', 'save'), ('save', 'delete'))
        if action == 'delete':
            if not item:
                raise Conflict()
            attached = list(item.attachments.values_list('id', flat=True))
            item.delete()
            PlanningAttachment.objects.filter(id__in=attached, items__isnull=True).delete()
            return {'id': str(identifier), 'deleted': True}
        values = payload.get('values')
        if not isinstance(values, dict):
            raise ValueError('Ungültiger Eintrag.')
        if role.get('isDetachment') and kind != 'entry':
            raise Denied('Detachemente haben keine Rapport- oder ToDo-Teilnahme.')
        normalized = validate_todo(values) if kind == 'todo' else validate_entry(values, role)
        participants = task_participants(item) if item else None
        if participants is not None and set(participants) != set(ACTORS) and normalized['assignee'] not in participants:
            raise ValueError('Das ToDo kann nur einem Teilnehmer seines Rapportabschnitts zugewiesen werden.')
        if kind == 'todo' and uploads:
            raise ValueError('Aufgaben haben keine Anhänge.')
        item = item or PlanningItem(id=identifier, kind=kind, creator=actor(role), created_by=user, version=0)
        item.payload = normalized
        item.version += 1
        item.updated_by = user
        item.save()
        if kind == 'entry':
            save_attachments(item, values, uploads, role)
        prefetch_related_objects([item], Prefetch('attachments', queryset=PlanningAttachment.objects.defer('contents')))
        return item_record(item)


@never_cache
@require_http_methods(['GET', 'POST'])
def planning(request):
    role = account(request.user)
    if not role or role['role'] not in ('kp', 'zug', 'admin'):
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    if request.method == 'GET':
        return JsonResponse(snapshot(role))
    if role['role'] == 'admin':
        return JsonResponse({'error': 'Planungsansicht ist schreibgeschützt.'}, status=403)
    try:
        uploads = {}
        if request.content_type == 'multipart/form-data':
            raw = request.POST.get('payload', '')
            uploads = {key.removeprefix('file:'): request.FILES[key] for key in request.FILES}
        else:
            if len(request.body) > 200_000:
                return JsonResponse({'error': 'Anfrage zu gross.'}, status=413)
            raw = request.body
        if len(raw) > 200_000:
            return JsonResponse({'error': 'Anfrage zu gross.'}, status=413)
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError('Ungültige Anfrage.')
        return JsonResponse(apply_change(payload, uploads, role, request.user))
    except Denied as error:
        return JsonResponse({'error': str(error)}, status=403)
    except (Conflict, IntegrityError):
        return JsonResponse({'error': 'Die Planung wurde inzwischen geändert. Bitte neu laden.'}, status=409)
    except (ValueError, UnicodeError) as error:
        return JsonResponse({'error': str(error)}, status=400)


@never_cache
@require_http_methods(['GET'])
def attachment(request, identifier):
    role = account(request.user)
    if not role or role['role'] not in ('kp', 'zug', 'admin'):
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    file = PlanningAttachment.objects.defer('contents').filter(pk=identifier).first()
    if not file or not any(can_read(item, role) for item in file.items.all()):
        return JsonResponse({'error': 'Anhang nicht gefunden.'}, status=404)
    return FileResponse(BytesIO(bytes(file.contents)), as_attachment=True, filename=file.name, content_type='application/octet-stream')
