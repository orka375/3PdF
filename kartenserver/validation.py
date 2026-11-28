"""Validation shared by API views and services."""
import json
import re
from uuid import UUID
from django.conf import settings

TYPES = {"room": "Point", "access": "LineString", "area": "Polygon"}
APP_HTML = settings.BASE_DIR / "3PdF-Grundgeruest.html"

# The JSON is embedded so the catalogue also works when the prototype is opened as a local file.
catalogue_text = APP_HTML.read_text(encoding="utf-8").split(
    '<script type="application/json" id="map-symbol-catalog">', 1
)[1].split("</script>", 1)[0]
SYMBOL_CATALOGUE = json.loads(catalogue_text)


def valid_point(point):
    return (
        isinstance(point, list) and len(point) == 2 and
        all(type(value) in (int, float) for value in point) and
        -180 <= point[0] <= 180 and -90 <= point[1] <= 90
    )


def validate_symbol_properties(properties, kind):
    if not isinstance(properties, dict):
        return {}
    symbol = properties.get("symbol")
    values = properties.get("symbolValues", {})
    if not isinstance(values, dict):
        raise ValueError("Ungültige Signaturangaben.")
    if symbol is None and not values:
        return {}
    entry = SYMBOL_CATALOGUE["symbols"].get(symbol) if isinstance(symbol, str) else None
    if not entry or entry["kind"] != kind:
        raise ValueError("Signatur passt nicht zum Objekttyp.")
    fields = entry.get("fields", [])
    if values.keys() - set(fields):
        raise ValueError("Unbekannte Signaturangaben.")
    for name in fields:
        field = SYMBOL_CATALOGUE["fields"][name]
        required = field.get("required") or name in entry.get("requiredFields", [])
        label = field["label"]
        if name not in values:
            if required:
                raise ValueError(f"{label} fehlt.")
            continue
        value = values[name]
        if not isinstance(value, str):
            raise ValueError(f"Ungültiger Wert für {label}.")
        if "options" in field and value not in {option[0] for option in field["options"]}:
            raise ValueError(f"Ungültiger Wert für {label}.")
        if "pattern" in field and not re.fullmatch(field["pattern"], value):
            raise ValueError(f"Ungültiger Wert für {label}.")
    return {"symbol": symbol, "symbolValues": values} if values else {"symbol": symbol}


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
