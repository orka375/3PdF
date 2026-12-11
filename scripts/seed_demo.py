"""Add or refresh the explicitly requested local test roster; preserve other records."""
import json
import subprocess
from uuid import NAMESPACE_URL, uuid5

from local_dev import ROOT, configuration, environment, start


def main():
    config = configuration()
    start(config)
    environment(config)
    import django
    django.setup()
    from django.db import transaction
    from django.contrib.auth.models import User
    from django.core import serializers
    from django.utils import timezone
    from itertools import chain
    from kartenserver.models import Person, StatusSection

    sample = json.loads(subprocess.check_output(['node', str(ROOT / 'scripts' / 'export_demo.cjs')], encoding='utf-8'))
    identifiers = {person['id']: str(uuid5(NAMESPACE_URL, '3pdf-local-demo/' + person['id'])) for person in sample['people']}
    backup = ROOT / '.local' / ('demo-backup-' + timezone.now().strftime('%Y%m%d-%H%M%S') + '.json')
    backup.write_text(serializers.serialize('json', chain(Person.objects.all(), StatusSection.objects.all())), encoding='utf-8')
    with transaction.atomic():
        for item in sample['people']:
            row, created = Person.objects.get_or_create(id=identifiers[item['id']], defaults={'unit':item['unit'], 'name':item['name']})
            for key in ('unit', 'rank', 'name', 'role', 'assignment', 'location', 'comment'):
                setattr(row, key, item[key])
            row.exercise_location = item['exerciseLocation']
            if not created:
                row.version += 1
            row.save()
        for unit, report in sample['statusReports'].items():
            fleet = [dict(vehicle) for vehicle in sample['vehicles'] if vehicle['unit'] == unit]
            for vehicle in fleet:
                for key in ('driver', 'commander'):
                    vehicle[key] = identifiers[vehicle[key]]
            training = {identifiers[person['id']]:sample['lessonResults'][person['id']] for person in sample['people'] if person['unit'] == unit}
            sections = {key:value for key, value in report.items() if key != 'updatedAt'}
            sections.update(fleet=fleet, trainingResults=training)
            actor = User.objects.filter(groups__name=unit, is_active=True).first()
            for chapter, values in sections.items():
                row, created = StatusSection.objects.get_or_create(unit=unit, chapter=chapter)
                # Keep manually added vehicles when refreshing the generated test fleet.
                if chapter == 'fleet':
                    values += [vehicle for vehicle in row.values if not str(vehicle.get('id', '')).startswith('guest-fleet-')] if isinstance(row.values, list) else []
                if chapter == 'trainingResults':
                    values = {**row.values, **values}
                row.values = values
                row.updated_by = actor
                if not created:
                    row.version += 1
                row.save()
    print(f"Testbestand gespeichert: {len(sample['people'])} Personen, {len(sample['vehicles'])} Fahrzeuge.")
    print('Vorhandene Personen ausserhalb dieses Testbestands bleiben erhalten.')


if __name__ == '__main__':
    main()
