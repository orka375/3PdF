"""Project-owned signature schema and conversion of earlier saved map objects."""
import json
import re
from django.conf import settings

CATALOGUE = json.loads((settings.BASE_DIR / 'assets/signatures/catalogue.json').read_text(encoding='utf-8'))
SYMBOLS = CATALOGUE['symbols']


def validate_signature(symbol, values, kind):
    entry = SYMBOLS.get(symbol) if isinstance(symbol,str) else None
    if not entry or entry['kind'] != kind or not isinstance(values,dict):
        raise ValueError('Signatur passt nicht zum Objekttyp.')
    if values.keys() - set(entry['fields']):
        raise ValueError('Unbekannte Signaturangaben.')
    clean = {}
    for key,value in values.items():
        field = CATALOGUE['fields'][key]
        if not isinstance(value,str):
            raise ValueError('Ungültiger Wert für ' + field['label'] + '.')
        if len(value) > field.get('maxLength',160):
            raise ValueError(field['label'] + ' ist zu lang.')
        if 'options' in field and value not in {item[0] for item in field['options']}:
            raise ValueError('Ungültige Auswahl für ' + field['label'] + '.')
        if field.get('pattern') and not re.fullmatch(field['pattern'],value):
            raise ValueError('Ungültiger Wert für ' + field['label'] + '.')
        if field.get('type') == 'number' and not field['min'] <= int(value) <= field['max']:
            raise ValueError(field['label'] + ' liegt ausserhalb des erlaubten Bereichs.')
        clean[key] = value
    result = {'symbol':symbol,'symbolValues':clean,'renderer':entry['renderer'],
              'rendererVersion':CATALOGUE['rendererVersion']}
    result['reference'] = entry.get('reference',CATALOGUE['reference'])
    return result


def normalise_properties(properties, kind):
    if not isinstance(properties,dict) or properties.get('importedLayer') or not properties.get('symbol'):
        return properties
    if properties['symbol'] in SYMBOLS:
        return properties
    old = properties.get('symbolValues',{})
    if not isinstance(old,dict):
        old = {}
    if kind != 'room':
        symbol = 'svg:area' if kind == 'area' else 'svg:line'
        values = {key:old[key] for key in SYMBOLS[symbol]['fields'] if key in old}
    else:
        symbol = 'svg:formation'
        values = {'D':old.get('dtg',''),'E':old.get('location',''),'F':old.get('type',''),
                  'G':old.get('uniqueDesignation',old.get('number','')),'J':old.get('staffComments',''),
                  'K':old.get('additionalInformation',''),'L':old.get('higherFormation',''),
                  'M':'true' if old.get('hq') in ('2','3','6','7') else 'false'}
        hierarchy={'00':'','11':'●','12':'●●','13':'●●','14':'●●●','15':'Ⅰ','16':'Ⅱ','17':'Ⅲ','18':'X','21':'XX','22':'XXX','23':'XXXX'}
        values['C'] = old.get('echelon') or hierarchy.get(old.get('milEchelon'),'●●●')
        values['affiliation'] = {'1':'unknown','3':'friend','4':'neutral','6':'hostile'}.get(old.get('affiliation'),'friend')
        values['status'] = {'0':'present','1':'planned','2':'present','3':'damaged','4':'destroyed'}.get(old.get('milStatus'),old.get('status','present'))
    # Only transfer values accepted by the new field schema.
    clean = {}
    for key,value in values.items():
        field = CATALOGUE['fields'][key]
        if not isinstance(value,str):
            continue
        if 'options' in field and value not in {item[0] for item in field['options']}:
            continue
        if field.get('pattern') and not re.fullmatch(field['pattern'],value):
            continue
        clean[key] = value[:field.get('maxLength',160)]
    return validate_signature(symbol,clean,kind)
