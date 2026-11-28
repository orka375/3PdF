import gzip
import io
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from django.contrib.auth.models import Group, User
from django.test import TestCase, SimpleTestCase

from .models import Karteneintrag
from .swisstopo import expand_shortlink, official_url, parse_kml, read_kml

SHORT = 'https://s.geo.admin.ch/vfw5gv6nuls3'
DRAWING = 'https://public.geo.admin.ch/api/kml/files/test-drawing'
KML = b'''<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Zeichnung</name>
<Placemark><name>Testpunkt</name><Style><LabelStyle><color>ff0000ff</color></LabelStyle></Style>
<Point><coordinates>7.4,46.96</coordinates></Point></Placemark></Document></kml>'''


class SwisstopoParserTests(SimpleTestCase):
    def test_shortlink_reads_only_the_redirect_and_strips_drawing_administration(self):
        target = 'https://map.geo.admin.ch/#/map?layers=KML%7C' + DRAWING + '@adminId=private-token&lang=de'
        with patch('kartenserver.swisstopo.build_opener') as build:
            build.return_value.open.side_effect = HTTPError(SHORT, 302, 'Found', {'Location': target}, io.BytesIO())
            resolved = expand_shortlink(SHORT)
            self.assertIn(DRAWING, resolved)
            self.assertNotIn('private-token', resolved)
            self.assertEqual(build.return_value.open.call_count, 1)
            self.assertEqual(build.return_value.open.call_args.args[0].full_url, SHORT)

    def test_invalid_hosts_and_redirects_are_never_fetched(self):
        for url in ('http://s.geo.admin.ch/test', 'https://s.geo.admin.ch.evil.test/test',
                    'https://user:pass@s.geo.admin.ch/test', 'https://s.geo.admin.ch:8443/test',
                    'https://s.geo.admin.ch/test/extra', 'https://127.0.0.1/test'):
            with patch('kartenserver.swisstopo.build_opener') as build:
                with self.assertRaises(ValueError):
                    expand_shortlink(url)
                build.assert_not_called()
        for target in ('http://map.geo.admin.ch/', 'https://127.0.0.1/', 'https://map.geo.admin.ch.evil.test/',
                       'https://map.geo.admin.ch:8443/'):
            with patch('kartenserver.swisstopo.build_opener') as build:
                build.return_value.open.side_effect = HTTPError(SHORT, 302, 'Found', {'Location': target}, io.BytesIO())
                with self.assertRaises(ValueError):
                    expand_shortlink(SHORT)
                self.assertEqual(build.return_value.open.call_count, 1)

    def test_kml_geometry_names_and_color(self):
        result = parse_kml(KML)
        self.assertEqual(result['name'], 'Zeichnung')
        point = result['features']['features'][0]
        self.assertEqual(point['geometry'], {'type': 'Point', 'coordinates': [7.4, 46.96]})
        self.assertEqual(point['properties']['name'], 'Testpunkt')
        self.assertEqual(point['properties']['color'], '#ff0000')

    def test_shared_style_lines_polygons_and_multigeometry(self):
        raw = b'''<kml><Document><Style id="blue"><LineStyle><color>ffff0000</color><width>4</width></LineStyle></Style>
        <Placemark><styleUrl>#blue</styleUrl><MultiGeometry><LineString><coordinates>7,46 8,47</coordinates></LineString>
        <Polygon><outerBoundaryIs><LinearRing><coordinates>7,46 8,46 8,47 7,46</coordinates></LinearRing></outerBoundaryIs>
        </Polygon></MultiGeometry></Placemark></Document></kml>'''
        features = parse_kml(raw)['features']['features']
        self.assertEqual([feature['geometry']['type'] for feature in features], ['LineString', 'Polygon'])
        self.assertEqual(features[0]['properties']['color'], '#0000ff')
        self.assertEqual(features[0]['properties']['weight'], 4)

    def test_invalid_geometries_are_skipped_and_xml_entities_rejected(self):
        invalid = b'<Placemark><Point><coordinates>NaN,47</coordinates></Point></Placemark>'
        result = parse_kml(KML.replace(b'</Document>', invalid + b'</Document>'))
        self.assertEqual(result['skipped'], 1)
        self.assertEqual(len(result['features']['features']), 1)
        for raw in (b'<html/>', b'<!DOCTYPE kml [<!ENTITY x "x">]><kml/>',
                    b'<kml><Document/></kml>', b'<kml>\x00</kml>'):
            with self.assertRaises(ValueError):
                parse_kml(raw)

    def test_gzip_is_decoded_and_kml_urls_are_restricted(self):
        response = MagicMock()
        response.__enter__.return_value = response
        response.headers = {'Content-Encoding': 'gzip'}
        response.read.return_value = gzip.compress(KML)
        with patch('kartenserver.swisstopo.build_opener') as build:
            build.return_value.open.return_value = response
            self.assertEqual(read_kml(DRAWING)['name'], 'Zeichnung')
        for value in ('https://127.0.0.1/api/kml/files/test', DRAWING + '?adminId=secret',
                      'https://public.geo.admin.ch/other', 'https://public.geo.admin.ch/api/kml/files/a/../b'):
            with patch('kartenserver.swisstopo.build_opener') as build:
                with self.assertRaises(ValueError):
                    read_kml(value)
                build.assert_not_called()


class SwisstopoApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.users = {}
        for role in ('Ambos', 'Bivio', 'Kp Kdt', 'admin'):
            user = User.objects.create_user(username=role, is_staff=role == 'admin')
            if role != 'admin':
                user.groups.add(Group.objects.get_or_create(name=role)[0])
            cls.users[role] = user

    def test_link_endpoint_requires_a_map_role(self):
        self.assertEqual(self.client.get('/api/map/swisstopo/', {'url': SHORT}).status_code, 403)
        self.client.force_login(self.users['admin'])
        self.assertEqual(self.client.get('/api/map/swisstopo/', {'url': SHORT}).status_code, 403)
        self.client.force_login(self.users['Ambos'])
        with patch('kartenserver.swisstopo.expand_shortlink', return_value='https://map.geo.admin.ch/#/map?layers=ch.test'):
            self.assertEqual(self.client.get('/api/map/swisstopo/', {'url': SHORT}).status_code, 200)
        with patch('kartenserver.swisstopo.read_kml', return_value=parse_kml(KML)):
            self.assertEqual(self.client.get('/api/map/swisstopo/', {'url': DRAWING}).json()['name'], 'Zeichnung')

    def test_remote_errors_and_invalid_urls_produce_useful_errors(self):
        self.client.force_login(self.users['Ambos'])
        self.assertEqual(self.client.get('/api/map/swisstopo/', {'url': 'http://127.0.0.1/'}).status_code, 400)
        with patch('kartenserver.swisstopo.expand_shortlink', side_effect=URLError('offline')):
            self.assertEqual(self.client.get('/api/map/swisstopo/', {'url': SHORT}).status_code, 502)
        with patch('kartenserver.swisstopo.expand_shortlink', side_effect=HTTPError(SHORT, 404, 'Missing', {}, None)):
            self.assertEqual(self.client.get('/api/map/swisstopo/', {'url': SHORT}).status_code, 404)

    def test_all_units_read_red_blue_but_cannot_edit_foreign_layers(self):
        feature = {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [8, 47]}, 'properties': {}}
        for layer in ('myRED:Ambos', 'myBlue:Ambos', 'myBlue:Bivio'):
            Karteneintrag.objects.create(layer=layer, kind='room', title=layer, feature=feature)
        self.client.force_login(self.users['Bivio'])
        records = self.client.get('/api/map/').json()
        self.assertEqual(len(records), 3)
        target = next(record for record in records if record['layer'] == 'myRED:Ambos')
        self.assertEqual(self.client.put('/api/map/', target, content_type='application/json').status_code, 403)
        self.assertIn(self.client.delete('/api/map/', {'id': target['id']}, content_type='application/json').status_code, (403, 404))
