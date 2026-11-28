import json
from uuid import UUID
from django.db import IntegrityError
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from .models import Karteneintrag, Person
from .permissions import account, map_access, canonical_layer, layer_names, readable_units, writable_units
from .validation import validate_record
from .services import create_imported_layer, save_people, person_record, PersonConflict, PersonAccessDenied
from .status import reports_for, save_section

APP_HTML = settings.BASE_DIR / "3PdF-Grundgeruest.html"
GENERAL = "General"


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


@never_cache
@require_http_methods(["GET", "POST", "PUT", "DELETE"])
def map_records(request):
    role = account(request.user)
    if not role or role["role"] == "admin":
        return JsonResponse({"error": "Zugriff verweigert."}, status=403)
    is_command = role["role"] == "kp"
    readable_names, writable = map_access(role)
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


@never_cache
@require_http_methods(["GET", "POST"])
def people(request):
    role = account(request.user)
    units = readable_units(role)
    if not units:
        return JsonResponse({"error": "Zugriff verweigert."}, status=403)
    if request.method == "POST":
        writable = writable_units(role)
        if not writable:
            return JsonResponse({"error": "Personenliste ist schreibgeschützt."}, status=403)
        if len(request.body) > 1_000_000:
            return JsonResponse({"error": "Anfrage zu gross."}, status=413)
        try:
            payload = json.loads(request.body)
            if not isinstance(payload, dict):
                raise ValueError("Ungültige Anfrage.")
            save_people(payload, writable[0], request.user)
        except PersonAccessDenied as error:
            return JsonResponse({"error": str(error)}, status=403)
        except PersonConflict as error:
            return JsonResponse({"error": str(error)}, status=409)
        except IntegrityError:
            return JsonResponse({"error": "Die Personenliste wurde inzwischen geändert. Bitte neu laden."}, status=409)
        except (ValueError, UnicodeError) as error:
            return JsonResponse({"error": str(error)}, status=400)
    records = Person.objects.filter(unit__in=units)
    return JsonResponse([person_record(person) for person in records], safe=False)


@never_cache
@require_http_methods(["GET", "POST"])
def status_reports(request):
    role = account(request.user)
    units = readable_units(role)
    if not units:
        return JsonResponse({"error": "Zugriff verweigert."}, status=403)
    if request.method == 'GET':
        return JsonResponse(reports_for(units))
    writable = writable_units(role)
    if not writable:
        return JsonResponse({"error": "Statusmeldungen sind schreibgeschützt."}, status=403)
    if len(request.body) > 100_000:
        return JsonResponse({"error": "Anfrage zu gross."}, status=413)
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise ValueError('Ungültige Anfrage.')
        return JsonResponse(save_section(payload, writable[0], request.user))
    except PersonAccessDenied as error:
        return JsonResponse({"error": str(error)}, status=403)
    except (PersonConflict, IntegrityError):
        return JsonResponse({"error": "Dieser Statusabschnitt wurde inzwischen geändert. Bitte neu laden."}, status=409)
    except (ValueError, UnicodeError) as error:
        return JsonResponse({"error": str(error)}, status=400)
