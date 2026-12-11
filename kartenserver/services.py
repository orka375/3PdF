"""Atomic application operations, independent of HTTP requests."""
from uuid import uuid4
from django.db import transaction
from .models import Karteneintrag, Person
from .validation import validate_import_name, validate_record, person_values, person_identifier, person_version


def create_imported_layer(payload, layer):
    name = validate_import_name(payload.get("importName"))
    records = payload["records"]
    if not isinstance(records, list) or not 1 <= len(records) <= 500:
        raise ValueError("Ein Import muss zwischen 1 und 500 Kartenobjekte enthalten.")
    source = {"id": str(uuid4()), "name": name}
    objects = []
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("Ungültiges Kartenobjekt im Import.")
        item = validate_record(record, layer)
        item["feature"]["properties"]["importedLayer"] = source
        objects.append(Karteneintrag(**item))
    with transaction.atomic():
        Karteneintrag.objects.bulk_create(objects)


class PersonConflict(Exception):
    pass


class PersonAccessDenied(Exception):
    pass


def person_record(person):
    return {"id": str(person.id), "unit": person.unit, 'homeUnit': person.home_unit or person.unit, "rank": person.rank,
            "name": person.name, "role": person.role, "assignment": person.assignment, "location": person.location,
            "exerciseLocation": person.exercise_location, "comment": person.comment, "version": person.version,
            "updatedAt": person.updated_at.isoformat()}


def save_people(payload, unit, user):
    """Apply an explicit change set; never replace an entire unit roster."""
    changes = payload.get("changes", [])
    deletes = payload.get("deletes", [])
    if (not isinstance(changes, list) or not isinstance(deletes, list)
            or not 1 <= len(changes) + len(deletes) <= 500):
        raise ValueError("Eine Anfrage muss 1 bis 500 Änderungen enthalten.")
    prepared = [(person_identifier(row), row, person_values(row)) for row in changes]
    removed = [(person_identifier(row), person_version(row)) for row in deletes]
    ids = [key for key, _, _ in prepared] + [key for key, _ in removed]
    if len(set(ids)) != len(ids):
        raise ValueError("Eine Person darf pro Anfrage nur einmal vorkommen.")
    for _, row, _ in prepared:
        if row.get("unit", unit) != unit:
            raise PersonAccessDenied("Nur Personen des eigenen Zugs sind bearbeitbar.")
    with transaction.atomic():
        existing = {p.id: p for p in Person.objects.select_for_update().filter(id__in=ids).order_by("id")}
        for key in ids:
            if key in existing and existing[key].unit != unit:
                raise PersonAccessDenied("Nur Personen des eigenen Zugs sind bearbeitbar.")
        # Validate every version before writing anything, including deletions.
        for key, row, _ in prepared:
            person = existing.get(key)
            if person:
                if person_version(row) != person.version:
                    raise PersonConflict("Die Personenliste wurde inzwischen geändert. Bitte neu laden.")
            elif row.get("version") is not None:
                raise PersonConflict("Diese Person wurde inzwischen entfernt. Bitte neu laden.")
        for key, version in removed:
            if key not in existing or existing[key].version != version:
                raise PersonConflict("Die Personenliste wurde inzwischen geändert. Bitte neu laden.")
        for key, row, values in prepared:
            person = existing.get(key)
            if person:
                for field, value in values.items():
                    setattr(person, field, value)
                person.version += 1
                person.updated_by = user
                person.save()
            else:
                Person.objects.create(id=key, unit=unit, home_unit=unit, created_by=user, updated_by=user, **values)
        Person.objects.filter(id__in=[key for key, _ in removed], unit=unit).delete()
