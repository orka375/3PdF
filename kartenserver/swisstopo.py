"""Resolve official geo.admin.ch links and read their public drawing layers."""
import math
import re
import zlib
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree as ET

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .permissions import account

MAX_BYTES = 5_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def official_url(value, host, path=None):
    if not isinstance(value, str) or len(value) > 2000:
        raise ValueError('Ungültiger Swisstopo-Link.')
    try:
        url = urlsplit(value)
        valid = (url.scheme == 'https' and url.hostname == host and url.port in (None, 443)
                 and not url.username and not url.password and '\\' not in value
                 and not any(ord(char) < 32 for char in value))
    except ValueError:
        valid = False
    if not valid or (path and not re.fullmatch(path, url.path)):
        raise ValueError('Verwende einen offiziellen HTTPS-Link von geo.admin.ch.')
    return url


def expand_shortlink(value):
    url = official_url(value, 's.geo.admin.ch', r'/[A-Za-z0-9_-]{1,64}')
    current = 'https://s.geo.admin.ch' + url.path
    opener = build_opener(NoRedirect())
    for _ in range(4):
        request = Request(current, headers={'User-Agent': '3PdF (geo.admin.ch map integration)', 'Accept-Encoding': 'identity'})
        try:
            with opener.open(request, timeout=10):
                raise ValueError('Der Kurzlink enthält keine Kartenweiterleitung.')
        except HTTPError as error:
            try:
                if error.code not in (301, 302, 303, 307, 308):
                    raise
                destination = urljoin(current, error.headers.get('Location', ''))
            finally:
                error.close()
        if urlsplit(destination).hostname == 'map.geo.admin.ch':
            official_url(destination, 'map.geo.admin.ch')
            # Drawing administration tokens are unnecessary for a read-only import.
            return re.sub(r'@adminId=[^,;&]*', '', destination)
        official_url(destination, 's.geo.admin.ch', r'/[A-Za-z0-9_-]{1,64}')
        current = destination
    raise ValueError('Der Kurzlink enthält zu viele Weiterleitungen.')


def read_kml(value):
    url = official_url(value, 'public.geo.admin.ch', r'/api/kml/files/[A-Za-z0-9_-]{1,128}')
    if url.query or url.fragment:
        raise ValueError('Verwende die öffentliche KML-Datei ohne Verwaltungsparameter.')
    request = Request('https://public.geo.admin.ch' + url.path,
        headers={'User-Agent': '3PdF (geo.admin.ch map integration)', 'Accept-Encoding': 'identity'})
    with build_opener(NoRedirect()).open(request, timeout=10) as response:
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError('Der KML-Layer ist grösser als 5 MB.')
        encoding = response.headers.get('Content-Encoding', '').lower()
        if encoding == 'gzip':
            decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
            raw = decoder.decompress(raw, MAX_BYTES + 1)
            if len(raw) > MAX_BYTES or not decoder.eof:
                raise ValueError('Der entpackte KML-Layer ist zu gross oder beschädigt.')
        elif encoding not in ('', 'identity'):
            raise ValueError('Unbekannte Komprimierung des KML-Layers.')
    return parse_kml(raw)


def parse_kml(raw):
    if len(raw) > MAX_BYTES or b'\x00' in raw or re.search(br'<!\s*(DOCTYPE|ENTITY)', raw, re.I):
        raise ValueError('Ungültige KML-Datei.')
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ValueError('Der Link enthält keine gültige KML-Datei.') from error
    if root.tag.rsplit('}', 1)[-1] != 'kml':
        raise ValueError('Der Link enthält keine KML-Datei.')
    name = (root.findtext('.//{*}Document/{*}name') or 'Swisstopo-Zeichnung').strip()[:100]
    features, skipped = [], 0
    styles = {element.get('id'): element for element in root.iter() if element.tag.rsplit('}', 1)[-1] == 'Style' and element.get('id')}
    style_maps = {}
    for node in root.findall('.//{*}StyleMap'):
        normal = next((pair for pair in node.findall('{*}Pair') if pair.findtext('{*}key') == 'normal'), None)
        if normal is not None:
            style_maps[node.get('id')] = normal.findtext('{*}styleUrl','').lstrip('#')

    def color(value, fallback):
        if value and re.fullmatch(r'[0-9a-fA-F]{8}', value):
            return '#' + value[6:8] + value[4:6] + value[2:4], int(value[:2], 16) / 255
        return fallback, 1

    def points(node):
        text = node.findtext('{*}coordinates', '') if node is not None else ''
        result = []
        for item in text.split():
            parts = item.split(',')
            if len(parts) < 2:
                raise ValueError()
            lng, lat = float(parts[0]), float(parts[1])
            if not math.isfinite(lng) or not math.isfinite(lat) or not (-180 <= lng <= 180 and -90 <= lat <= 90):
                raise ValueError()
            result.append([lng, lat])
            if len(result) > 1000:
                raise ValueError()
        return result

    for placemark in root.findall('.//{*}Placemark'):
        title = placemark.findtext('{*}name', '').strip()[:100]
        style = placemark.find('{*}Style')
        if style is None:
            key = placemark.findtext('{*}styleUrl', '').lstrip('#')
            style = styles.get(style_maps.get(key,key))
        find = lambda path, default=None: style.findtext(path, default) if style is not None else default
        stroke, opacity = color(find('{*}LineStyle/{*}color') or find('{*}IconStyle/{*}color') or find('{*}LabelStyle/{*}color'), '#154e9d')
        fill, fill_opacity = color(find('{*}PolyStyle/{*}color'), stroke)
        try:
            width = float(find('{*}LineStyle/{*}width', '3'))
        except ValueError:
            width = 3
        if not math.isfinite(width) or not 0 <= width <= 20:
            width = 3
        properties = {'name': title, 'color': stroke, 'opacity': opacity, 'weight': width,
            'fillColor': fill, 'fillOpacity': fill_opacity * 0.35 if find('{*}PolyStyle/{*}color') is None else fill_opacity,
            'fill': find('{*}PolyStyle/{*}fill') != '0', 'stroke': find('{*}PolyStyle/{*}outline') != '0'}
        icon = find('{*}IconStyle/{*}Icon/{*}href')
        if icon:
            icon = urljoin(value, icon)
            parsed_icon = urlsplit(icon)
            if parsed_icon.scheme == 'https' and (parsed_icon.hostname or '').endswith(('.geo.admin.ch','.swisstopo.admin.ch')):
                properties['iconUrl'] = icon
        for key, path, default, maximum in [('iconScale','{*}IconStyle/{*}scale',1,5),('iconHeading','{*}IconStyle/{*}heading',0,360)]:
            try:
                number = float(find(path,str(default)))
                properties[key] = number if math.isfinite(number) and 0 <= number <= maximum else default
            except ValueError:
                properties[key] = default
        hotspot = style.find('{*}IconStyle/{*}hotSpot') if style is not None else None
        if hotspot is not None:
            for axis in ('x','y'):
                try:
                    coordinate = float(hotspot.get(axis,'0.5'))
                    if hotspot.get(axis+'units') == 'pixels':
                        coordinate /= 32
                    if math.isfinite(coordinate) and 0 <= coordinate <= 1:
                        properties['iconAnchor'+axis.upper()] = coordinate
                except ValueError:
                    pass
        found = False
        for geometry in placemark.iter():
            kind = geometry.tag.rsplit('}', 1)[-1]
            if kind not in ('Point', 'LineString', 'Polygon'):
                continue
            found = True
            try:
                if kind == 'Polygon':
                    rings = [points(ring) for ring in geometry.findall('.//{*}LinearRing')]
                    if (not rings or sum(map(len, rings)) > 1000 or any(len(ring) < 4 or ring[0] != ring[-1]
                            or len({tuple(point) for point in ring}) < 3 for ring in rings)):
                        raise ValueError()
                    coordinates = rings
                else:
                    coordinates = points(geometry)
                    if (kind == 'Point' and len(coordinates) != 1) or (kind == 'LineString' and len({tuple(point) for point in coordinates}) < 2):
                        raise ValueError()
                    if kind == 'Point':
                        coordinates = coordinates[0]
                features.append({'type': 'Feature', 'properties': properties,
                                 'geometry': {'type': kind, 'coordinates': coordinates}})
            except (ValueError, OverflowError):
                skipped += 1
            if len(features) > 500:
                raise ValueError('Der Layer enthält mehr als 500 Kartenobjekte.')
        if not found:
            skipped += 1
    if not features:
        raise ValueError('Der KML-Layer enthält keine unterstützten Punkte, Linien oder Flächen.')
    return {'name': name, 'features': {'type': 'FeatureCollection', 'features': features}, 'skipped': skipped}


@never_cache
@require_GET
def swisstopo_link(request):
    role = account(request.user)
    if not role or role['role'] not in ('zug', 'kp'):
        return JsonResponse({'error': 'Zugriff verweigert.'}, status=403)
    value = request.GET.get('url', '')
    try:
        if urlsplit(value).hostname == 's.geo.admin.ch':
            return JsonResponse({'url': expand_shortlink(value)})
        return JsonResponse(read_kml(value))
    except HTTPError as error:
        return JsonResponse({'error': 'Swisstopo-Link nicht gefunden oder nicht öffentlich zugänglich.'}, status=404 if error.code in (403, 404) else 502)
    except (URLError, TimeoutError, OSError, zlib.error):
        return JsonResponse({'error': 'Swisstopo ist vorübergehend nicht erreichbar. Bitte erneut versuchen.'}, status=502)
    except ValueError as error:
        return JsonResponse({'error': str(error)}, status=400)
