"""User-created drawing layers, stored in the existing shared configuration table."""
import json
import re
from uuid import uuid4
from django.db import transaction, IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from .models import SharedConfiguration
from .permissions import account, readable_units


def rows():
    row=SharedConfiguration.objects.filter(key='map_layers').first()
    return row.values if row else []


def readable(layer, role, user):
    from .models import Detachment
    scope = layer['scope']
    if Detachment.objects.filter(name=scope).exists():
        return layer['ownerId'] == user.pk or (layer['visibility'] != 'private' and scope in readable_units(role))
    if role.get('isDetachment') or role['role'] == 'admin':
        return layer['ownerId'] == user.pk
    if layer['ownerId']==user.pk:
        return True
    if layer['visibility']=='private':
        return False
    return (role['role']=='kp' or layer['visibility']=='all' or
            role['role']=='zug' and layer['scope']==role['unit'])


def access(role, user):
    visible=[layer for layer in rows() if readable(layer,role,user)]
    return tuple(layer['id'] for layer in visible),tuple(layer['id'] for layer in visible if layer['ownerId']==user.pk)


def records(role,user):
    return [{'id':layer['id'],'name':layer['name'],'color':layer['color'],'visibility':layer['visibility'],
             'scope':layer['scope'],'writable':layer['ownerId']==user.pk}
            for layer in rows() if readable(layer,role,user)]


@never_cache
@require_http_methods(['GET','POST'])
def layers(request):
    role=account(request.user)
    if not role or role['role'] not in ('kp','zug','admin'):
        return JsonResponse({'error':'Zugriff verweigert.'},status=403)
    if role['role'] == 'admin' and request.method != 'GET':
        return JsonResponse({'error': 'Kartenansicht ist schreibgeschützt.'}, status=403)
    if request.method=='POST':
        try:
            if len(request.body)>2000:
                raise ValueError('Anfrage zu gross.')
            payload=json.loads(request.body)
            if not isinstance(payload,dict):
                raise ValueError('Ungültiger Layer.')
            name,color,visibility=payload.get('name'),payload.get('color'),payload.get('visibility','unit')
            if not isinstance(name,str) or not 1<=len(name.strip())<=80:
                raise ValueError('Bitte einen Layernamen mit höchstens 80 Zeichen eingeben.')
            if not isinstance(color,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',color):
                raise ValueError('Ungültige Layerfarbe.')
            if visibility not in ('private','unit','all') or visibility=='all' and role['role']!='kp':
                raise ValueError('Ungültige Sichtbarkeit.')
            with transaction.atomic():
                row=SharedConfiguration.objects.select_for_update().filter(key='map_layers').first()
                row=row or SharedConfiguration(key='map_layers',values=[],version=0)
                existing=row.values
                if sum(layer['ownerId']==request.user.pk for layer in existing)>=100:
                    raise ValueError('Pro Benutzer sind maximal 100 eigene Layer möglich.')
                scope='Kp Kdt' if role['role']=='kp' else role['unit']
                if any(layer['ownerId']==request.user.pk and layer['name'].casefold()==name.strip().casefold() for layer in existing):
                    raise ValueError('Du hast bereits einen Layer mit diesem Namen.')
                identifier='usr:'+uuid4().hex[:20]
                existing.append({'id':identifier,'name':name.strip(),'color':color.lower(),'ownerId':request.user.pk,
                                 'scope':scope,'visibility':visibility})
                row.values=existing
                row.version+=1
                row.save()
        except (ValueError,UnicodeError) as error:
            return JsonResponse({'error':str(error)},status=400)
        except IntegrityError:
            return JsonResponse({'error':'Ein anderer Layer wurde gleichzeitig angelegt. Bitte erneut speichern.'},status=409)
        return JsonResponse({'layers':records(role,request.user),'createdId':identifier})
    return JsonResponse({'layers':records(role,request.user)})
