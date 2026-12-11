import json
from uuid import UUID
from django.db import IntegrityError
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model, login
from django.http import HttpResponse, JsonResponse, FileResponse, Http404
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from .models import Karteneintrag, Person
from .permissions import account, map_access, canonical_layer, layer_names, readable_units, writable_units
from .validation import validate_record
from .services import create_imported_layer, save_people, person_record, PersonConflict, PersonAccessDenied
from .status import reports_for, save_section
from .signatures import normalise_properties

APP_HTML = settings.BASE_DIR / "3PdF-Grundgeruest.html"
GENERAL = "General"


def dev_views_enabled(request):
    return settings.DEV_VIEWS and request.META.get('REMOTE_ADDR') in ('127.0.0.1', '::1')


def app_response(*, server=False, workspace=None, switching=False):
    source = APP_HTML.read_text(encoding="utf-8")
    # Bundle the local workspace controls into the served document so a
    # missing/stale asset route cannot prevent the entire workspace loading.
    assets = settings.BASE_DIR / 'assets'
    workspace_css = (assets / 'workspace-ui.css').read_text(encoding='utf-8')
    workspace_js = (assets / 'workspace-ui.js').read_text(encoding='utf-8')
    source = source.replace('<link rel="stylesheet" href="assets/workspace-ui.css">',
                            '<style>' + workspace_css + '</style>', 1)
    source = source.replace('<script src="assets/workspace-ui.js"></script>',
                            '<script>' + workspace_js + '</script>', 1)
    source = source.replace('src="assets/', 'src="/assets/')
    source = source.replace('href="assets/', 'href="/assets/')
    attributes = (' data-server' if server else '')
    if workspace:
        attributes += f' data-workspace="{workspace}"'
    if switching:
        attributes += ' data-user-switching'
    return HttpResponse(source.replace('<html lang=', f'<html{attributes} lang=', 1))


@require_http_methods(['GET'])
def app_asset(request, asset):
    if asset == 'workspace-ui.css':
        return FileResponse((settings.BASE_DIR / 'assets' / asset).open('rb'), content_type='text/css; charset=utf-8')
    if asset == 'workspace-ui.js':
        return FileResponse((settings.BASE_DIR / 'assets' / asset).open('rb'), content_type='text/javascript; charset=utf-8')
    allowed = {'signatures.js', 'tactical-signatures.js', 'signatures/catalogue.js', 'login-symbols.js', 'login-page.js', 'rapport-template-defaults.js', 'shared-files.js', 'rapport-files.js'}
    if asset not in allowed:
        raise Http404()
    return FileResponse((settings.BASE_DIR / 'assets' / asset).open('rb'), content_type='text/javascript; charset=utf-8')


@never_cache
def entry(request):
    return home(request)


@never_cache
@ensure_csrf_cookie
@require_http_methods(['GET'])
def dev_home(request):
    if not dev_views_enabled(request):
        return HttpResponse('DEV-Ansicht ist nicht aktiviert.', status=404)
    return app_response(server=True, workspace='dev', switching=True)


@never_cache
@ensure_csrf_cookie
@require_http_methods(['GET'])
def guest_home(request):
    return app_response(workspace='guest', switching=dev_views_enabled(request))


@never_cache
@ensure_csrf_cookie
@require_http_methods(['GET', 'POST'])
def dev_users(request):
    if not dev_views_enabled(request):
        return JsonResponse({'error': 'DEV-Ansicht ist nicht aktiviert.'}, status=404)
    users = [(user, role) for user in get_user_model().objects.filter(is_active=True).prefetch_related('groups').order_by('username')
             if (role := account(user))]
    if request.method == 'POST':
        try:
            if len(request.body) > 1024:
                raise ValueError()
            payload = json.loads(request.body)
            if not isinstance(payload, dict) or type(payload.get('userId')) is not int:
                raise ValueError()
        except (ValueError, UnicodeError):
            return JsonResponse({'error': 'Ungültiges Benutzerkonto.'}, status=400)
        selected = next((user for user, _ in users if user.pk == payload['userId']), None)
        if selected is None:
            return JsonResponse({'error': 'Benutzerkonto ist nicht verfügbar.'}, status=404)
        login(request, selected, backend='django.contrib.auth.backends.ModelBackend')
    return JsonResponse({'users': [{'id': user.pk, 'username': user.username, **role} for user, role in users],
                         'currentUserId': request.user.pk if request.user.is_authenticated else None})


@never_cache
@login_required(login_url="/login/")
@ensure_csrf_cookie
def home(request):
    if not account(request.user):
        return HttpResponse("Dieses Konto hat noch keine Rolle in 3 PdF.", status=403)
    return app_response(server=True)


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
    if not role:
        return JsonResponse({"error": "Zugriff verweigert."}, status=403)
    if role['role'] == 'admin' and request.method != 'GET':
        return JsonResponse({'error': 'Kartenansicht ist schreibgeschützt.'}, status=403)
    is_command = role["role"] == "kp"
    readable_names, writable = map_access(role, request.user)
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
    result = list(records)
    for record in result:
        record['feature']['properties'] = normalise_properties(record['feature'].get('properties',{}),record['kind'])
    return JsonResponse(result, safe=False)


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
