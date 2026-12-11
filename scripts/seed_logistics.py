"""Fill missing fictional vehicle and material data without changing the roster."""
import json
import subprocess

from local_dev import ROOT, configuration, environment


def main():
    environment(configuration())
    import django
    django.setup()
    from django.core import serializers
    from django.db import transaction
    from django.utils import timezone
    from kartenserver.models import Detachment, Person, StatusSection
    from kartenserver.permissions import UNITS
    from kartenserver.services import person_record
    from kartenserver.status import save_section

    units = (*UNITS, *Detachment.objects.values_list('name', flat=True))
    chapters = ('fleet', 'equipment', 'goods')
    with transaction.atomic():
        sections = {(row.unit, row.chapter): row for row in StatusSection.objects.select_for_update().filter(
            unit__in=units, chapter__in=chapters).order_by('unit', 'chapter')}
        backup = ROOT / '.local' / ('logistics-backup-' + timezone.now().strftime('%Y%m%d-%H%M%S-%f') + '.json')
        backup.write_text(serializers.serialize('json', sections.values()), encoding='utf-8')
        people = [person_record(person) for person in Person.objects.filter(unit__in=units)]
        inputs = []
        for unit in units:
            item = {'unit': unit, 'people': [person for person in people if person['unit'] == unit]}
            for chapter in chapters:
                section = sections.get((unit, chapter))
                item[chapter] = section.values if section else [] if chapter == 'fleet' else {}
            inputs.append(item)
        result = subprocess.run(['node', str(ROOT / 'scripts' / 'export_demo.cjs'), '--logistics'],
                                input=json.dumps(inputs), capture_output=True, text=True, encoding='utf-8', check=True)
        generated = json.loads(result.stdout)
        changed = 0
        for item in generated:
            unit = item['unit']
            for chapter in chapters:
                section = sections.get((unit, chapter))
                # The generator only fills absent fields and empty fleets.
                if section and section.values == item[chapter]:
                    continue
                save_section({'unit': unit, 'chapter': chapter, 'values': item[chapter],
                              'version': section.version if section else 0}, unit,
                             section.updated_by if section else None)
                changed += 1
    print(f'Fantasiedaten gespeichert: {len(units)} Einheiten, {changed} ergänzte Fahrzeug-/Materialabschnitte.')
    print(f'Sicherung der bisherigen Abschnitte: {backup.name}')


if __name__ == '__main__':
    main()
