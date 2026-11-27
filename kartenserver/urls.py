import json
from uuid import UUID

from django.conf import settings
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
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
SYMBOL_KINDS = {
    "observation-post": "room",
    "friendly-recon": "room",
    "reference-point": "room",
    "obstacle-line": "access",
}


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
    source = (settings.BASE_DIR / "3PdF-Grundgeruest.html").read_text(encoding="utf-8")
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


def validate_record(payload, layer):
    title = payload.get("title")
    kind = payload.get("kind")
    feature = payload.get("feature")
    if not isinstance(title, str) or not 0 < len(title.strip()) <= 100:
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
    properties = feature.get("properties")
    symbol = properties.get("symbol") if isinstance(properties, dict) else None
    if symbol is not None and (not isinstance(symbol, str) or SYMBOL_KINDS.get(symbol) != kind):
        raise ValueError("Signatur passt nicht zum Objekttyp.")
    return dict(title=title.strip(), kind=kind, layer=layer,
                feature={"type": "Feature", "properties": {"symbol": symbol} if symbol else {},
                         "geometry": {"type": TYPES[kind], "coordinates": coordinates}})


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
    readable_names = (*REFERENCE, *(name for layer in readable for name in layer_names(layer)))
    if request.method != "GET":
        try:
            if len(request.body) > 100_000:
                return JsonResponse({"error": "Anfrage zu gross."}, status=413)
            payload = json.loads(request.body)
            if not isinstance(payload, dict):
                raise ValueError("Ungültige Anfrage.")
            if request.method in ("POST", "PUT"):
                layer = canonical_layer(payload.get("layer"))
                if layer not in writable:
                    return JsonResponse({"error": "Layer ist schreibgeschützt."}, status=403)
                record = validate_record(payload, layer)
            if request.method == "POST":
                Karteneintrag.objects.create(**record)
            else:
                identifier = payload.get("id")
                if not isinstance(identifier, str):
                    raise ValueError("Ungültige Kennung.")
                existing = Karteneintrag.objects.filter(id=UUID(identifier))
                if request.method == "PUT":
                    changed = existing.filter(layer__in=layer_names(layer)).update(**record)
                else:
                    names = [name for layer in writable for name in layer_names(layer)]
                    changed, _ = existing.filter(layer__in=names).delete()
                if not changed:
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
