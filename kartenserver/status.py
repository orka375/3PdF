"""Validation and transactional storage for individual status chapters."""
import math
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from .models import StatusSection, Person
from .services import PersonConflict, PersonAccessDenied

EQUIPMENT_COLUMNS = ['Bestand', 'Defekt', 'Zerstört', 'In Reparatur', 'Verfügbar']
TABLES = {
    'people': [('Personenbestand', ['Of', 'Höh Uof', 'Uof', 'Sdt'],
                ['Bestand', 'Disp.', 'Tot', 'Vermisst', 'Gefangen', 'Urlaub', 'Wache', 'Verletzt', 'Verfügbar'])],
    'equipment': [('Schlüsselsysteme', ['MG 7.5 mm', 'Stgw 90', 'RLV', 'WBG', 'WBG LR', 'SE-135', 'SE-235', 'M8', 'Feldtelefon'], EQUIPMENT_COLUMNS),
                  ('Fahrzeuge', ['Eagle', 'Duro', 'G-Klasse', 'G-Klasse M2+'], EQUIPMENT_COLUMNS)],
    'goods': [('Schlüsselgüter', ['Batterien RLV', 'Batterien WBG LR', 'Bidon Benzin', 'Bidon Diesel', 'Treibstoff Fz'], ['Total', 'Verbraucht'])],
}


def text(value, limit=2000):
    if not isinstance(value, str) or len(value.strip()) > limit:
        raise ValueError(f'Ungültiger Text (maximal {limit} Zeichen).')
    return value.strip()


def table_definitions(chapter, values):
    custom = values.get('_rows', {})
    known = {title for title, _, _ in TABLES[chapter]}
    if not isinstance(custom, dict) or custom.keys() - known:
        raise ValueError('Unbekannte Bestandstabelle.')
    result = []
    for title, defaults, columns in TABLES[chapter]:
        extra = custom.get(title, [])
        if (not isinstance(extra, list) or len(extra) > 100
                or any(not isinstance(row, str) or not row.strip() or row != row.strip()
                       or ':' in row or len(row) > 120 for row in extra)
                or len({row.casefold() for row in defaults + extra}) != len(defaults + extra)):
            raise ValueError('Zusätzliche Positionen müssen eindeutig sein (maximal 120 Zeichen, kein Doppelpunkt).')
        result.append((title, defaults + extra, columns))
    return result


def validate_values(chapter, values, unit):
    if chapter == 'food':
        if not isinstance(values, dict) or set(values) != {'hours'} or type(values['hours']) is not int or not 0 <= values['hours'] <= 168 or values['hours'] % 8:
            raise ValueError('Durchhaltefähigkeit in 8-Stunden-Schritten erfassen.')
        return values
    if chapter == 'ammunition':
        if not isinstance(values, dict) or set(values) - {'GP90', 'GP11', 'Hg', 'NbK'}:
            raise ValueError('Unbekannter Munitionstyp.')
        for row in values.values():
            if not isinstance(row, dict) or set(row) - {'percent', 'maximum'}:
                raise ValueError('Ungültige Munitionsangaben.')
            for key, value in row.items():
                if type(value) is not int or not 0 <= value <= (100 if key == 'percent' else 1_000_000_000):
                    raise ValueError('Ungültiger Munitionswert.')
        return values
    if chapter == 'sustainment':
        allowed = ('I','II','III','IV','V','VI','VII','VIII')
        if not isinstance(values, dict) or set(values) - set(allowed):
            raise ValueError('Ungültige Nachschubklasse.')
        result = {}
        for key, row in values.items():
            if not isinstance(row, dict):
                raise ValueError('Ungültige Nachschubangaben.')
            clean = {field: text(row.get(field,''),80) for field in ('label','unit')}
            for field in ('stock','used','daily'):
                value = row.get(field,0)
                if type(value) not in (int,float) or not math.isfinite(value) or not 0 <= value <= 1_000_000_000:
                    raise ValueError('Ungültiger Bestand oder Tagesbedarf.')
                clean[field] = value
            if clean['used'] > clean['stock']:
                raise ValueError('Verbrauch übersteigt den Bestand.')
            result[key] = clean
        return result
    if chapter == 'fleet':
        if not isinstance(values, list) or len(values) > 100:
            raise ValueError('Maximal 100 Fahrzeuge sind zulässig.')
        result = []
        crew = {'driver', 'radioOperator', 'commander', 'observer'}
        people = {str(pk) for pk in Person.objects.filter(unit=unit).values_list('pk', flat=True)}
        for item in values:
            if not isinstance(item, dict) or item.get('unit', unit) != unit:
                raise ValueError('Ungültiges Fahrzeug oder fremder Zug.')
            row = {'unit': unit, 'id': text(item.get('id'), 64), 'inventory': text(item.get('inventory'), 40),
                   'type': text(item.get('type', ''), 120), 'isCommand': item.get('isCommand', False),
                   'state': item.get('state', 'Verfügbar'), 'comment': text(item.get('comment', ''), 500),
                   'homeUnit': unit}
            if not row['id'] or not row['inventory'] or type(row['isCommand']) is not bool or row['state'] not in ('Verfügbar', 'Defekt', 'Zerstört', 'In Reparatur'):
                raise ValueError('Ungültige Fahrzeugangaben.')
            losses = item.get('lossMaterial', [])
            if not isinstance(losses, list) or len(losses) > 100:
                raise ValueError('Maximal 100 Verlustmaterialpositionen pro Fahrzeug sind zulässig.')
            row['lossMaterial'] = []
            for loss in losses:
                if not isinstance(loss, dict):
                    raise ValueError('Ungültige Verlustmaterialposition.')
                name = text(loss.get('name', ''), 120)
                quantity = loss.get('quantity')
                if not name or type(quantity) is not int or not 1 <= quantity <= 999999:
                    raise ValueError('Verlustmaterial benötigt eine Bezeichnung und eine ganze Menge zwischen 1 und 999999.')
                row['lossMaterial'].append({'name': name, 'quantity': quantity,
                                            'note': text(loss.get('note', ''), 500)})
            for key in crew:
                row[key] = text(item.get(key, ''), 64)
                if row[key] and row[key] not in people:
                    raise ValueError('Besatzung muss aus dem eigenen Zug stammen.')
            for key in ('tank', 'ammunition', 'material'):
                value = item.get(key)
                if value is not None:
                    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 100:
                        raise ValueError('Fahrzeugwerte müssen zwischen 0 und 100 liegen.')
                    row[key] = value
            result.append(row)
        if len({row['id'] for row in result}) != len(result) or len({row['inventory'] for row in result}) != len(result):
            raise ValueError('Fahrzeugkennungen müssen eindeutig sein.')
        return result
    if chapter == 'trainingResults':
        from .features import configuration_record
        if not isinstance(values, dict) or len(values) > 500:
            raise ValueError('Ungültige Ausbildungsstände.')
        people = {str(pk) for pk in Person.objects.filter(unit=unit).values_list('pk', flat=True)}
        lessons = {lesson['id'] for lesson in configuration_record('training')['values']}
        if values.keys() - people:
            raise PersonAccessDenied('Ausbildungsstände sind nur für Personen des eigenen Zugs bearbeitbar.')
        for results in values.values():
            if (not isinstance(results, dict) or results.keys() - lessons
                    or any(value not in ('Offen', 'Absolviert', 'Nachholen') for value in results.values())):
                raise ValueError('Ungültiger Ausbildungsinhalt oder Ausbildungsstand.')
        return values
    if chapter == 'networks':
        if not isinstance(values, list) or len(values) > 100:
            raise ValueError('Maximal 100 Funknetze sind zulässig.')
        result = []
        for row in values:
            if not isinstance(row, dict) or set(row) - {'id', 'name', 'quality', 'updatedAt', 'refresh'}:
                raise ValueError('Ungültiges Funknetz.')
            identifier = str(UUID(text(row.get('id'), 36)))
            name = text(row.get('name'), 120)
            quality = row.get('quality')
            if not name or quality not in ('Gut', 'Eingeschränkt', 'Keine Verbindung'):
                raise ValueError('Name und gültige Funkqualität sind erforderlich.')
            result.append({'id': identifier, 'name': name, 'quality': quality, 'refresh':row.get('refresh') is True})
        if len({row['id'] for row in result}) != len(result):
            raise ValueError('Doppelte Funknetzkennung.')
        return result
    if not isinstance(values, dict):
        raise ValueError('Ungültiger Statusabschnitt.')
    if chapter in TABLES:
        tables = table_definitions(chapter, values)
        allowed = {':'.join((title, row, col)) for title, rows, cols in tables for row in rows for col in cols}
        if set(values) - allowed - {'_rows','_hidden','_labels'}:
            raise ValueError('Unbekannte Bestandsfelder.')
        for key, value in values.items():
            if key in ('_rows','_hidden','_labels'):
                continue
            if (type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1_000_000_000
                    or (chapter != 'goods' and int(value) != value)):
                raise ValueError('Ungültiger Bestandswert.')
        for title, rows, columns in tables:
            hidden = values.get('_hidden', {})
            labels = values.get('_labels', {})
            if not isinstance(hidden, dict) or not isinstance(labels, dict) or set(hidden) - {item[0] for item in tables} or set(labels) - {item[0] for item in tables}:
                raise ValueError('Ungültige Tabellenkonfiguration.')
            if (not isinstance(hidden.get(title,[]),list) or any(row not in rows for row in hidden.get(title,[]))
                    or not isinstance(labels.get(title,{}),dict) or set(labels.get(title,{})) - set(rows)):
                raise ValueError('Unbekannte Tabellenposition.')
            for label in labels.get(title,{}).values():
                if not text(label,120):
                    raise ValueError('Leere Positionsbezeichnung.')
            for row in rows:
                stock = values.get(f'{title}:{row}:Total' if chapter == 'goods' else f'{title}:{row}:Bestand')
                deductions = ['Verbraucht'] if chapter == 'goods' else [col for col in columns if col not in ('Bestand', 'Verfügbar')]
                used = sum(values.get(f'{title}:{row}:{column}', 0) for column in deductions)
                if used and (stock is None or used > stock):
                    raise ValueError('Ausfälle oder Verbrauch übersteigen den Bestand; Bestand und Abzüge prüfen.')
                if stock is not None and chapter != 'goods':
                    values[f'{title}:{row}:Verfügbar'] = stock - used
        return values
    fields = {
        'stand': {'location', 'total', 'task'},
        'mbg': {'MBG', 'ABC MBG', 'TEL MBG'} if unit == 'Kdo Z' else {'MBG', 'MBG KP', 'TEL MBG', 'ABC MBG', 'MBG Kampf'},
        'contacts': {'command', 'unit', 'guard', 'threema'},
        'notes': {'remarks', 'motivation'},
    }
    if chapter not in fields or set(values) - fields[chapter]:
        raise ValueError('Unbekannter Statusabschnitt oder unbekannte Felder.')
    result = {key: text(values.get(key, ''), 4000 if key in ('task', 'remarks') else 200) for key in fields[chapter]}
    if chapter == 'stand' and result['total'] not in ('', 'Grün', 'Gelb', 'Rot'):
        raise ValueError('Ungültiger Gesamtstatus.')
    if chapter == 'mbg' and any(value not in ('', '1', '2', '3', '4') for value in result.values()):
        raise ValueError('MBG muss zwischen 1 und 4 liegen.')
    if chapter == 'notes' and result['motivation'] not in ('', 'Hoch', 'Mittel', 'Tief'):
        raise ValueError('Ungültige Motivation.')
    return result


def section_record(section):
    return {'unit': section.unit, 'chapter': section.chapter, 'values': section.values,
            'version': section.version, 'updatedAt': section.updated_at.isoformat()}


def reports_for(units):
    reports = {}
    crew_fields = ('driver', 'radioOperator', 'commander', 'observer')
    people = {unit: set() for unit in units}
    for identifier, unit in Person.objects.filter(unit__in=units).values_list('id', 'unit'):
        people[unit].add(str(identifier))
    for section in StatusSection.objects.filter(unit__in=units):
        report = reports.setdefault(section.unit, {'versions': {}})
        if section.chapter == 'fleet':
            report[section.chapter] = [{**row, **{key: row.get(key, '') if row.get(key, '') in people[section.unit] else ''
                                                   for key in crew_fields}} for row in section.values]
        elif section.chapter == 'trainingResults':
            report[section.chapter] = {key: value for key, value in section.values.items() if key in people[section.unit]}
        else:
            report[section.chapter] = section.values
        report['versions'][section.chapter] = section.version
        timestamp = section.updated_at.isoformat()
        report['updatedAt'] = max(timestamp, report.get('updatedAt', timestamp))
    return reports


def save_section(payload, unit, user):
    if payload.get('unit', unit) != unit:
        raise PersonAccessDenied('Nur der eigene Zug ist bearbeitbar.')
    chapter = payload.get('chapter')
    if not isinstance(chapter, str):
        raise ValueError('Statusabschnitt fehlt.')
    version = payload.get('version')
    if type(version) is not int or version < 0:
        raise ValueError('Ungültige Version.')
    values = validate_values(chapter, payload.get('values'), unit)
    with transaction.atomic():
        existing = StatusSection.objects.select_for_update().filter(unit=unit, chapter=chapter).first()
        if version != (existing.version if existing else 0):
            raise PersonConflict('Dieser Statusabschnitt wurde inzwischen geändert. Bitte neu laden.')
        if chapter in ('networks', 'fleet'):
            old = {row['id']: row for row in existing.values} if existing else {}
            now = timezone.now().isoformat()
            for row in values:
                previous = old.get(row['id'])
                refresh = row.pop('refresh', False) if chapter == 'networks' else False
                if chapter == 'fleet' and previous:
                    row['homeUnit'] = previous.get('homeUnit', unit)
                keys = ('name', 'quality') if chapter == 'networks' else tuple(row)
                row['updatedAt'] = (previous['updatedAt'] if previous and not refresh and all(previous.get(key) == row[key] for key in keys) else now)
        section = existing or StatusSection(unit=unit, chapter=chapter, version=0)
        section.values = values
        section.version += 1
        section.updated_by = user
        section.save()
        return section_record(section)
