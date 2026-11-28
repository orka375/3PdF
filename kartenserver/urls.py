import json
import re
from uuid import UUID, uuid4

from django.conf import settings
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods

from .models import Karteneintrag

UNITS = ("Kdo Z", "Ambos", "Bivio", "Canale")
GENERAL = "General"
SHARED = "Kp gemeinsam"
REFERENCE = ("GRID", "Referenz", "BLEM")
UNIT_LAYER_PREFIXES = ("myRED", "myBlue")
COMMAND_ROLE = "Kp Kdt"
TYPES = {"room": "Point", "access": "LineString", "area": "Polygon"}
APP_HTML = settings.BASE_DIR / "3PdF-Grundgeruest.html"

# The JSON is embedded so the catalogue also works when the prototype is opened as a local file.
catalogue_text = APP_HTML.read_text(encoding="utf-8").split(
    '<script type="application/json" id="map-symbol-catalog">', 1
)[1].split("</script>", 1)[0]
SYMBOL_CATALOGUE = json.loads(catalogue_text)


def account(user):
    if not user.is_authenticated:
        return None
    groups = set(user.groups.values_list("name", flat=True))
    if COMMAND_ROLE in groups:
        return {"role": "kp", "unit": None}
    assigned = groups.intersection(UNITS)
    if len(assigned) == 1:
        return {"role": "zug", "unit": assigned.pop()}
    if user.is_staff:
        return {"role": "admin", "unit": None}
    return None


@never_cache
@login_required(login_url="/login/")
@ensure_csrf_cookie
def home(request):
    if not account(request.user):
        return HttpResponse("Dieses Konto hat noch keine Rolle in 3 PdF.", status=403)
    source = APP_HTML.read_text(encoding="utf-8")
    return HttpResponse(source.replace("<html lang=", "<html data-server lang=", 1))


@never_cache
@ensure_csrf_cookie
@require_http_methods(["GET"])
def session(request):
    role = account(request.user)
    return JsonResponse(role or {"error": "Zugriff verweigert."}, status=200 if role else 403)


def valid_point(point):
    return (
        isinstance(point, list) and len(point) == 2 and
        all(type(value) in (int, float) for value in point) and
        -180 <= point[0] <= 180 and -90 <= point[1] <= 90
    )


def canonical_layer(layer):
    if layer == SHARED:
        return GENERAL
    if layer in UNITS:
        return f"myRED:{layer}"
    return layer


def layer_names(layer):
    if layer == GENERAL:
        return (GENERAL, SHARED)
    if layer.startswith("myRED:"):
        return (layer, layer.removeprefix("myRED:"))
    return (layer,)


def unit_layers(unit):
    return tuple(f"{prefix}:{unit}" for prefix in UNIT_LAYER_PREFIXES)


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


@never_cache
@require_http_methods(["GET", "POST", "PUT", "DELETE"])
def map_records(request):
    role = account(request.user)
    if not role or role["role"] == "admin":
        return JsonResponse({"error": "Zugriff verweigert."}, status=403)
    is_command = role["role"] == "kp"
    writable = (GENERAL,) if is_command else unit_layers(role["unit"])
    readable_units = UNITS if is_command else (role["unit"],)
    readable = (GENERAL, *(layer for unit in readable_units for layer in unit_layers(unit)))
    import_layers = (f"kadas:{GENERAL}", *(f"kadas:{unit}" for unit in readable_units))
    readable_names = (*REFERENCE, *import_layers, *(name for layer in readable for name in layer_names(layer)))
    if request.method != "GET":
        try:
            body = request.body
            if len(body) > 1_000_000:
                return JsonResponse({"error": "Anfrage zu gross."}, status=413)
            payload = json.loads(body)
            if not isinstance(payload, dict):
                raise ValueError("Ungültige Anfrage.")
            importing = request.method == "POST" and "records" in payload
            if not importing and len(body) > 100_000:
                return JsonResponse({"error": "Anfrage zu gross."}, status=413)
            if importing:
                scope = GENERAL if is_command else role["unit"]
                create_imported_layer(payload, f"kadas:{scope}")
            elif request.method in ("POST", "PUT"):
                layer = canonical_layer(payload.get("layer"))
                if layer not in writable:
                    return JsonResponse({"error": "Layer ist schreibgeschützt."}, status=403)
                record = validate_record(payload, layer)
            if request.method == "POST" and not importing:
                Karteneintrag.objects.create(**record)
            elif request.method in ("PUT", "DELETE"):
                identifier = payload.get("id")
                if not isinstance(identifier, str):
                    raise ValueError("Ungültige Kennung.")
                existing = Karteneintrag.objects.filter(id=UUID(identifier))
                editable = existing.filter(feature__properties__importedLayer__isnull=True)
                if request.method == "PUT":
                    changed = editable.filter(layer__in=layer_names(layer)).update(**record)
                else:
                    names = [name for layer in writable for name in layer_names(layer)]
                    changed, _ = editable.filter(layer__in=names).delete()
                if not changed:
                    if existing.filter(layer__in=readable_names,
                                       feature__properties__importedLayer__isnull=False).exists():
                        return JsonResponse({"error": "Der KADAS-Layer ist schreibgeschützt."}, status=403)
                    return JsonResponse({"error": "Eintrag nicht gefunden."}, status=404)
        except (ValueError, UnicodeError) as error:
            return JsonResponse({"error": str(error)}, status=400)
    records = Karteneintrag.objects.filter(layer__in=readable_names).values("id", "title", "layer", "kind", "feature")
    return JsonResponse(list(records), safe=False)


urlpatterns = [
    path("", home),
    path("login/", LoginView.as_view(template_name="kartenserver/login.html"), name="login"),
    path("logout/", LogoutView.as_view(next_page="/login/"), name="logout"),
    path("admin/", admin.site.urls),
    path("api/session/", session),
    path("api/map/", map_records),
]
