"""Keep rapport attachments in the shared library, with a stable generated tree."""
import unicodedata

from .models import Rapport, RapportPoint, SharedFile, SharedFolder
from .permissions import account
from .planning import actor, Denied
from .rapport_templates import schema_for, find_topic, can_read_point_schema


def folder_label(value):
    # Display labels can contain punctuation that isn't allowed in folder names.
    value = ''.join(' – ' if char in '/\\' else char for char in value
                    if not unicodedata.category(char).startswith('C')).strip()
    return unicodedata.normalize('NFC', value)[:160] or 'Abschnitt'


def managed_folder(key, parent, label, user):
    existing = SharedFolder.objects.select_for_update().filter(system_key=key).first()
    if existing:
        return existing
    base = folder_label(label)
    for index in range(1, 101):
        suffix = f' ({index})' if index > 1 else ''
        name = base[:160-len(suffix)] + suffix
        row, _ = SharedFolder.objects.select_for_update().get_or_create(parent=parent, name_key=name.casefold(),
            defaults={'name': name, 'system_key': key, 'created_by': user})
        if row.system_key in (None, key):
            if row.system_key is None:
                row.system_key = key
                row.save(update_fields=['system_key'])
            return row
    raise ValueError('Der Rapportordner konnte nicht erstellt werden. Bitte die Administration kontaktieren.')


def prepare_point_upload(value, user):
    from .shared_files import identifier
    role = account(user)
    if not role or role['role'] not in ('kp', 'zug'):
        raise Denied('Dateien können nur an eigene Rapportpunkte angehängt werden.')
    point_id = identifier(value)
    report_id = RapportPoint.objects.values_list('rapport_id', flat=True).get(pk=point_id)
    # Same lock order as editing points / creating tasks.
    report = Rapport.objects.select_for_update().get(pk=report_id)
    point = RapportPoint.objects.select_for_update().get(pk=point_id, rapport=report)
    point.rapport = report
    if not can_read_point_schema(point, role):
        raise Denied('Dateien können nur an eigene, zugängliche Rapportpunkte angehängt werden.')
    schema = schema_for(report)
    section, topic = find_topic(schema, point.section, point.topic)
    root = managed_folder('rapports', None, 'Rapporte', user)
    report_folder = managed_folder(f'rapport:{report.id}', root,
        f'{report.date.isoformat()} – {report.title[:110]} [{str(report.id)[:8]}]', user)
    if report.files_folder_id != report_folder.id:
        report.files_folder = report_folder
        report.save(update_fields=['files_folder'])
    section_index = schema['sections'].index(section) + 1
    folder = managed_folder(f'rapport-section:{report.id}:{point.section}', report_folder,
                            f'{section_index}. {section["label"]}', user)
    folder = managed_folder(f'rapport-owner:{report.id}:{point.section}:{point.owner}', folder, point.owner, user)
    folder = managed_folder(f'rapport-topic:{report.id}:{point.section}:{point.owner}:{point.topic}', folder, topic['label'], user)
    folder = managed_folder(f'rapport-point:{point.id}', folder, f'Beitrag {str(point.id)[:8]}', user)
    return folder, point


def report_files(report):
    from .shared_files import record
    result = []
    for row in SharedFile.objects.filter(rapport_point__rapport=report).select_related('created_by', 'rapport_point'):
        point = row.rapport_point
        section, topic = find_topic(schema_for(report), point.section, point.topic)
        result.append({**record(row), 'pointId': str(point.id), 'owner': point.owner,
                       'section': section['label'] if section else point.section,
                       'topic': topic['label'] if topic else point.topic})
    return result
