"""Validation shared by API views and services."""
from uuid import UUID
from .signatures import CATALOGUE as SYMBOL_CATALOGUE, validate_signature

TYPES = {"room": "Point", "access": "LineString", "area": "Polygon"}



def valid_point(point):
    return (
        isinstance(point, list) and len(point) == 2 and
        all(type(value) in (int, float) for value in point) and
        -180 <= point[0] <= 180 and -90 <= point[1] <= 90
    )


def validate_symbol_properties(properties, kind):
    if not isinstance(properties, dict):
        return {}
    symbol = properties.get('symbol')
    values = properties.get('symbolValues', {})
    if symbol is None and not values:
        return {}
    return validate_signature(symbol, values, kind)


def validate_record(payload, layer):
    title = payload.get("title", "")
    kind = payload.get("kind")
    feature = payload.get("feature")
    if not isinstance(title, str) or len(title.strip()) > 100:
        raise ValueError("Ungültige Bezeichnung.")
    if not isinstance(kind, str) or kind not in TYPES:
        raise ValueError("Ungültiger Objekttyp.")
    geometry = feature.get("geometry") if isinstance(feature, dict) else None
    if not isinstance(geometry, dict) or geometry.get("type") != TYPES[kind]:
        raise ValueError("Ungültige Geometrie.")
    coordinates = geometry.get("coordinates")
    if kind == "room":
        valid = valid_point(coordinates)
    else:
        polygon = kind == "area"
        vertices = coordinates
        if polygon:
            vertices = coordinates[0] if isinstance(coordinates, list) and len(coordinates) == 1 else None
        valid = (isinstance(vertices, list) and (4 if polygon else 2) <= len(vertices) <= 1000
                 and all(valid_point(point) for point in vertices)
                 and len({tuple(point) for point in vertices}) >= (3 if polygon else 2)
                 and (not polygon or vertices[0] == vertices[-1]))
    if not valid:
        raise ValueError("Ungültige Koordinaten.")
    properties = validate_symbol_properties(feature.get("properties"), kind)
    source_properties = feature.get('properties') if isinstance(feature.get('properties'),dict) else {}
    control_points = source_properties.get('controlPoints')
    entry = SYMBOL_CATALOGUE['symbols'].get(properties.get('symbol'))
    if entry and entry.get('draw') in ('circle','sector','rectangle','corridor') and control_points is None:
        raise ValueError('Die bearbeitbaren Stützpunkte dieser Signatur fehlen.')
    if control_points is not None:
        minimum = entry.get('minimum',1) if entry else 1
        maximum = {'point':1,'circle':2,'sector':3,'rectangle':2,'corridor':499,'polygon':999}.get(entry.get('draw'),1000) if entry else 1000
        if (not entry or entry['renderer'] != 'chapter3-svg' or not isinstance(control_points,list)
                or not minimum <= len(control_points) <= maximum or not all(valid_point(point) for point in control_points)
                or len({tuple(point) for point in control_points}) < minimum):
            raise ValueError('Ungültige Stützpunkte der taktischen Signatur.')
        properties['controlPoints'] = control_points
    return dict(title=title.strip(), kind=kind, layer=layer,
                feature={"type": "Feature", "properties": properties,
                         "geometry": {"type": TYPES[kind], "coordinates": coordinates}})


def validate_import_name(name):
    if not isinstance(name, str) or not 0 < len(name.strip()) <= 100:
        raise ValueError("Ungültiger Name des Importlayers.")
    return name.strip()


PERSON_FIELDS = {"rank": 40, "name": 120, "role": 120, "assignment": 120, "location": 120, "exerciseLocation": 120, "comment": 2000}


def person_values(payload):
    if not isinstance(payload, dict):
        raise ValueError("Ungültige Person.")
    values = {}
    for field, limit in PERSON_FIELDS.items():
        value = payload.get(field, "")
        if not isinstance(value, str) or len(value.strip()) > limit:
            raise ValueError(f"Ungültiges Feld: {field} (maximal {limit} Zeichen).")
        values["exercise_location" if field == "exerciseLocation" else field] = value.strip()
    if not values["name"]:
        raise ValueError("Name fehlt.")
    return values


def person_identifier(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("id"), str):
        raise ValueError("Ungültige Personenkennung.")
    return UUID(payload["id"])


def person_version(payload):
    value = payload.get("version")
    if type(value) is not int or value < 1:
        raise ValueError("Ungültige Version.")
    return value
