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
SHARED = "Kp gemeinsam"
COMMAND_ROLE = "Kp Kdt"
TYPES = {"room": "Point", "access": "LineString", "area": "Polygon"}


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


def validate_record(payload, own_layer):
    title = payload.get("title")
    kind = payload.get("kind")
    feature = payload.get("feature")
    if not isinstance(title, str) or not 0 < len(title.strip()) <= 100:
        raise ValueError("Ungültige Bezeichnung.")
    if not isinstance(kind, str) or kind not in TYPES or payload.get("layer") != own_layer:
        raise ValueError("Ungültiger Objekttyp oder Layer.")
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
    return dict(title=title.strip(), kind=kind, layer=own_layer,
                feature={"type": "Feature", "properties": {},
                         "geometry": {"type": TYPES[kind], "coordinates": coordinates}})


@never_cache
@require_http_methods(["GET", "POST", "PUT", "DELETE"])
def map_records(request):
    role = account(request.user)
    if not role or role["role"] == "admin":
        return JsonResponse({"error": "Zugriff verweigert."}, status=403)
    own_layer = SHARED if role["role"] == "kp" else role["unit"]
    allowed = (SHARED, *UNITS) if role["role"] == "kp" else (SHARED, own_layer)
    if request.method != "GET":
        try:
            if len(request.body) > 100_000:
                return JsonResponse({"error": "Anfrage zu gross."}, status=413)
            payload = json.loads(request.body)
            if not isinstance(payload, dict):
                raise ValueError("Ungültige Anfrage.")
            if request.method == "POST":
                Karteneintrag.objects.create(**validate_record(payload, own_layer))
            else:
                identifier = payload.get("id")
                if not isinstance(identifier, str):
                    raise ValueError("Ungültige Kennung.")
                existing = Karteneintrag.objects.filter(id=UUID(identifier), layer=own_layer)
                if request.method == "PUT":
                    changed = existing.update(**validate_record(payload, own_layer))
                else:
                    changed, _ = existing.delete()
                if not changed:
                    return JsonResponse({"error": "Eintrag nicht gefunden."}, status=404)
        except (ValueError, UnicodeError) as error:
            return JsonResponse({"error": str(error)}, status=400)
    records = Karteneintrag.objects.filter(layer__in=allowed).values("id", "title", "layer", "kind", "feature")
    return JsonResponse(list(records), safe=False)


urlpatterns = [
    path("", home),
    path("login/", LoginView.as_view(template_name="kartenserver/login.html"), name="login"),
    path("logout/", LogoutView.as_view(next_page="/login/"), name="logout"),
    path("admin/", admin.site.urls),
    path("api/session/", session),
    path("api/map/", map_records),
]
