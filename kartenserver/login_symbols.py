"""Symbol-based account selection and administrator-owned login appearance."""
import json
from django.contrib.auth import authenticate, get_user_model, login
from django.db import transaction, IntegrityError
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from .models import SharedConfiguration
from .permissions import account, UNITS
from .signatures import SYMBOLS, validate_signature

ROLES = (*UNITS, 'Kp Kdt', 'Admin')


def roles():
    from .models import Detachment
    return (*ROLES, *Detachment.objects.values_list('name', flat=True))


def default_choices():
    return [{'key':key, 'symbol':'svg:recon', 'affiliation':'3',
             'echelon':'15' if key == 'Kp Kdt' else '14',
             'leftNumber':str(index) if key in UNITS else '', 'rightNumber':'', 'userId':None}
            for index,key in enumerate(ROLES, 1)]


def configuration():
    row = SharedConfiguration.objects.filter(key='login_symbols').first()
    choices = row.values if row else default_choices()
    from .models import Detachment
    choices = [dict(item) for item in choices]
    keys = {item['key'] for item in choices}
    choices.extend({'key':det.name, 'symbol':'svg:formation', 'affiliation':'6' if det.affiliation == 'hostile' else '3',
                    'echelon':'12', 'leftNumber':'', 'rightNumber':'', 'userId':det.user_id}
                   for det in Detachment.objects.all() if det.name not in keys)
    order = {key: index for index, key in enumerate(roles())}
    choices = sorted((item for item in choices if item['key'] in order), key=lambda item: order[item['key']])
    choices = [{**item,'symbol':item['symbol'] if item.get('symbol') in SYMBOLS else 'svg:formation'} for item in choices]
    return {'version':row.version if row else 0, 'choices':choices}


def eligible_users():
    result = {}
    for user in get_user_model().objects.filter(is_active=True).prefetch_related('groups').order_by('username'):
        role = account(user)
        if role:
            result[user.pk] = (user, role['unit'] if role['role'] == 'zug' else 'Kp Kdt' if role['role'] == 'kp' else 'Admin')
    return result


def selected_user(choice, users):
    if choice.get('userId') is not None:
        item = users.get(choice['userId'])
        return item[0] if item and item[1] == choice['key'] else None
    return next((user for user,key in users.values() if key == choice['key']), None)


@never_cache
@ensure_csrf_cookie
@require_http_methods(['GET', 'POST'])
def symbol_login(request):
    config = configuration()
    users = eligible_users()
    error, selected = '', ''
    destination = request.POST.get('next', request.GET.get('next', '/'))
    if not url_has_allowed_host_and_scheme(destination, {request.get_host()}, require_https=request.is_secure()):
        destination = '/'
    if request.method == 'POST':
        selected = request.POST.get('choice', '')
        choice = next((item for item in config['choices'] if item['key'] == selected), None)
        user = selected_user(choice,users) if choice else None
        # Authentication still uses Django's password backend; the account name stays server-side.
        authenticated = authenticate(request, username=user.get_username() if user else '__unavailable_symbol_account__',
                                     password=request.POST.get('password',''))
        if authenticated and user and authenticated.pk == user.pk and account(authenticated):
            login(request,authenticated)
            return redirect(destination or '/')
        error = 'Anmeldung fehlgeschlagen. Bitte Passwort erneut eingeben.'
    public = [{key:value for key,value in choice.items() if key != 'userId'} | {'available':selected_user(choice,users) is not None}
              for choice in config['choices']]
    from .views import dev_views_enabled
    return render(request,'kartenserver/login.html',{'choices':public, 'selected':selected, 'error':error,
                  'next':destination, 'dev_enabled':dev_views_enabled(request)})


@never_cache
@require_http_methods(['GET','POST'])
def settings_api(request):
    role = account(request.user)
    if not role or role['role'] != 'admin':
        return JsonResponse({'error':'Nur die Administration darf die Login-Symbole bearbeiten.'},status=403)
    users = eligible_users()
    if request.method == 'POST':
        try:
            if len(request.body) > 200_000:
                raise ValueError('Anfrage zu gross.')
            payload = json.loads(request.body)
            if not isinstance(payload,dict) or type(payload.get('version')) is not int or not isinstance(payload.get('choices'),list):
                raise ValueError('Ungültige Konfiguration.')
            choices = payload['choices']
            if len(choices) != len(roles()) or any(not isinstance(item,dict) for item in choices):
                raise ValueError('Die Konfiguration muss alle Kontotypen enthalten.')
            if [item.get('key') for item in choices] != list(roles()):
                raise ValueError('Ungültige Kontotypen.')
            clean = []
            for item in choices:
                symbol = SYMBOLS.get(item.get('symbol')) if isinstance(item.get('symbol'),str) else None
                if not symbol or symbol['renderer'] != 'formation-svg':
                    raise ValueError('Bitte ein Formationssymbol auswählen.')
                if item.get('affiliation') not in ('1','3','4','6') or item.get('echelon') not in ('00','11','12','13','14','15','16','17','18','21','22','23'):
                    raise ValueError('Ungültige Symbolauswahl.')
                if any(not isinstance(item.get(key),str) or len(item[key]) > 12 for key in ('leftNumber','rightNumber')):
                    raise ValueError('Die Nummern dürfen höchstens 12 Zeichen enthalten.')
                user_id = item.get('userId')
                if user_id is not None and (type(user_id) is not int or user_id not in users or users[user_id][1] != item['key']):
                    raise ValueError('Das Benutzerkonto passt nicht zur ausgewählten Rolle.')
                values = item.get('values',{})
                values = validate_signature(item['symbol'],values,'room')['symbolValues']
                clean.append({**{key:item.get(key) for key in ('key','symbol','affiliation','echelon','leftNumber','rightNumber','userId')},'values':values})
            with transaction.atomic():
                row = SharedConfiguration.objects.select_for_update().filter(key='login_symbols').first()
                if payload['version'] != (row.version if row else 0):
                    return JsonResponse({'error':'Die Login-Symbole wurden inzwischen geändert. Bitte neu laden.'},status=409)
                row = row or SharedConfiguration(key='login_symbols',version=0)
                row.values, row.version = clean,row.version+1
                row.save()
        except (ValueError,UnicodeError) as error:
            return JsonResponse({'error':str(error)},status=400)
        except IntegrityError:
            return JsonResponse({'error':'Die Login-Symbole wurden inzwischen geändert. Bitte neu laden.'},status=409)
    return JsonResponse({**configuration(), 'users':[{'id':user.pk,'username':user.get_username(),'key':key} for user,key in users.values()]})
