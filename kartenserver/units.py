"""Detachment accounts and explicit, versioned assignments of people and vehicles."""
import json
import re
from uuid import UUID, uuid4

from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Detachment, Person, StatusSection, SharedConfiguration
from .permissions import UNITS, account, readable_units
from .services import person_record, PersonConflict


def record(row):
    return {'name': row.name, 'affiliation': row.affiliation, 'visibleKp': row.visible_kp,
            'visibleAdmin': row.visible_admin, 'version': row.version}


def catalogue(role):
    rows = Detachment.objects.all()
    if role['role'] != 'admin':
        rows = rows.filter(name__in=readable_units(role))
    return {'detachments': [record(row) for row in rows], 'baseUnits': list(UNITS)}


def payload_for(request):
    if len(request.body) > 10000:
        raise ValueError('Anfrage zu gross.')
    payload = json.loads(request.body)
    if not isinstance(payload, dict):
        raise ValueError('Ungültige Anfrage.')
    return payload


def save_detachment(payload):
    name = payload.get('name', '')
    if (not isinstance(name, str) or name != name.strip() or not re.fullmatch(r'[\w .-]{1,16}', name)
            or name.casefold() in {value.casefold() for value in (*UNITS, 'Kp Kdt', 'Admin', 'General', 'TaskForce', 'Alle Z')}):
        raise ValueError('Name: 1–16 Buchstaben, Zahlen, Leerzeichen, Punkte oder Bindestriche; keine bestehende Einheit.')
    affiliation = payload.get('affiliation')
    if affiliation not in ('friend', 'hostile') or any(type(payload.get(key)) is not bool for key in ('visibleKp', 'visibleAdmin')):
        raise ValueError('Zugehörigkeit und Sichtbarkeit auswählen.')
    if not payload['visibleKp'] and not payload['visibleAdmin']:
        raise ValueError('Mindestens Kp Kdt oder Admin muss das Detachement sehen können.')
    password = payload.get('password', '')
    if not isinstance(password, str) or len(password) > 128:
        raise ValueError('Ungültiges Passwort (maximal 128 Zeichen).')
    with transaction.atomic():
        row = Detachment.objects.select_for_update().filter(name__iexact=name).first()
        if type(payload.get('version')) is not int or payload['version'] != (row.version if row else 0):
            raise PersonConflict('Das Detachement wurde inzwischen geändert. Bitte neu laden.')
        if row is None:
            if not password:
                raise ValueError('Für einen neuen Zugang ein Passwort setzen.')
            if Detachment.objects.count() >= 100:
                raise ValueError('Maximal 100 Detachemente möglich.')
            user = get_user_model().objects.create_user(username='det-' + uuid4().hex[:20], password=password)
            row = Detachment(name=name, user=user, version=0)
        elif password:
            row.user.set_password(password)
            row.user.save(update_fields=['password'])
        row.affiliation, row.visible_kp, row.visible_admin = affiliation, payload['visibleKp'], payload['visibleAdmin']
        row.version += 1
        row.save()
        symbols = SharedConfiguration.objects.select_for_update().filter(key='login_symbols').first()
        if symbols and any(item['key'] == row.name for item in symbols.values):
            symbols.values = [{**item, 'affiliation': '6' if affiliation == 'hostile' else '3'}
                              if item['key'] == row.name else item for item in symbols.values]
            symbols.version += 1
            symbols.save()
    return row


def assignment_catalogue():
    names = (*UNITS, *Detachment.objects.values_list('name', flat=True))
    sections = {row.unit: row for row in StatusSection.objects.filter(chapter='fleet', unit__in=names)}
    return {'people': [person_record(person) for person in Person.objects.filter(unit__in=names)],
            'vehicles': [{**vehicle, 'unit': unit} for unit, section in sections.items() for vehicle in section.values],
            'fleetVersions': {unit: sections[unit].version if unit in sections else 0 for unit in names}}


@never_cache
@require_http_methods(['GET', 'POST'])
def units_api(request):
    role = account(request.user)
    if not role:
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    if request.method == 'POST' or request.GET.get('assignments') == '1':
        if role['role'] != 'admin':
            return JsonResponse({'error': 'Nur die Administration verwaltet Detachemente und Zuteilungen.'}, status=403)
    try:
        if request.method == 'POST':
            save_detachment(payload_for(request))
        result = catalogue(role)
        if request.GET.get('assignments') == '1':
            result.update(assignment_catalogue())
        return JsonResponse(result)
    except (ValueError, UnicodeError) as error:
        return JsonResponse({'error': str(error)}, status=400)
    except (PersonConflict, IntegrityError) as error:
        return JsonResponse({'error': str(error) if isinstance(error, PersonConflict) else 'Die Einheit wurde gleichzeitig geändert. Bitte neu laden.'}, status=409)


@never_cache
@require_http_methods(['POST'])
def assign(request):
    role = account(request.user)
    if not role or role['role'] != 'admin':
        return JsonResponse({'error': 'Nur die Administration darf Einheiten zuteilen.'}, status=403)
    try:
        payload = payload_for(request)
        source, target = payload.get('source'), payload.get('target')
        names = (*UNITS, *Detachment.objects.values_list('name', flat=True))
        dets = set(Detachment.objects.values_list('name', flat=True))
        if source not in names or target not in names or source == target or not ({source, target} & dets):
            raise ValueError('Eine bestehende Quelle und ein anderes Ziel wählen; mindestens eines muss ein Detachement sein.')
        kind = payload.get('kind')
        if kind not in ('person', 'vehicle') or type(payload.get('version')) is not int:
            raise ValueError('Ungültige Zuteilung.')
        with transaction.atomic():
            # Serialize transfers and concurrent fleet saves in a consistent unit order.
            sections = {row.unit: row for row in StatusSection.objects.select_for_update().filter(
                chapter='fleet', unit__in=(source, target)).order_by('unit')}
            now = timezone.now().isoformat()
            if kind == 'person':
                person = Person.objects.select_for_update().get(id=UUID(payload.get('id', '')), unit=source)
                if person.version != payload['version']:
                    raise PersonConflict('Die Person wurde inzwischen geändert. Bitte neu laden.')
                person.home_unit = person.home_unit or source
                person.unit, person.updated_by = target, request.user
                person.version += 1
                person.save()
                section = sections.get(source)
                if section:
                    changed = False
                    for vehicle in section.values:
                        for key in ('driver', 'radioOperator', 'commander', 'observer'):
                            if vehicle.get(key) == str(person.id):
                                vehicle[key] = ''
                                vehicle['updatedAt'] = now
                                changed = True
                    if changed:
                        section.version += 1
                        section.updated_by = request.user
                        section.save()
            else:
                origin = sections.get(source)
                destination = sections.get(target)
                if not origin or origin.version != payload['version'] or type(payload.get('targetVersion')) is not int or payload['targetVersion'] != (destination.version if destination else 0):
                    raise PersonConflict('Die Fahrzeugliste wurde inzwischen geändert. Bitte neu laden.')
                vehicle = next((row for row in origin.values if row['id'] == payload.get('id')), None)
                if not vehicle:
                    raise ValueError('Fahrzeug nicht gefunden.')
                destination = destination or StatusSection(unit=target, chapter='fleet', values=[], version=0)
                if len(destination.values) >= 100 or any(row['inventory'] == vehicle['inventory'] or row['id'] == vehicle['id'] for row in destination.values):
                    raise ValueError('Ziel hat bereits diese Fahrzeugnummer oder bereits 100 Fahrzeuge.')
                vehicle = {**vehicle, 'homeUnit': vehicle.get('homeUnit', source), 'unit': target, 'updatedAt': now}
                people = {str(pk) for pk in Person.objects.filter(unit=target).values_list('pk', flat=True)}
                for key in ('driver', 'radioOperator', 'commander', 'observer'):
                    if vehicle.get(key) not in people:
                        vehicle[key] = ''
                origin.values = [row for row in origin.values if row['id'] != vehicle['id']]
                destination.values = [*destination.values, vehicle]
                for section in (origin, destination):
                    section.version += 1
                    section.updated_by = request.user
                    section.save()
        return JsonResponse(assignment_catalogue())
    except (ValueError, TypeError, UnicodeError, Person.DoesNotExist) as error:
        return JsonResponse({'error': str(error) if not isinstance(error, Person.DoesNotExist) else 'Person nicht gefunden. Bitte neu laden.'}, status=400)
    except (PersonConflict, IntegrityError):
        return JsonResponse({'error': 'Die Zuteilung wurde inzwischen geändert. Bitte neu laden.'}, status=409)
