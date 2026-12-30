import errno
import json
import math
import unittest
from unittest.mock import Mock, call, patch
from xml.etree import ElementTree as ET

from data_load import load_lines, load_weights_neibs
from metro.map_ui import ASSETS, MapHandler, create_server, english_schematic, localized_network, route


class MapTests(unittest.TestCase):
    @patch('metro.map_ui.ThreadingHTTPServer')
    def test_busy_port_uses_next_port(self, server):
        available = Mock()
        server.side_effect = [OSError(errno.EADDRINUSE, 'Address in use'), available]
        self.assertIs(create_server(8502), available)
        self.assertEqual(server.call_args_list, [call(('127.0.0.1', 8502), MapHandler),
                                                call(('127.0.0.1', 8503), MapHandler)])

    @patch('metro.map_ui.ThreadingHTTPServer')
    def test_busy_range_uses_os_assigned_port(self, server):
        available = Mock()
        server.side_effect = [OSError(errno.EADDRINUSE, 'Address in use')] * 10 + [available]
        self.assertIs(create_server(8502), available)
        self.assertEqual(server.call_args, call(('127.0.0.1', 0), MapHandler))

    @patch('metro.map_ui.ThreadingHTTPServer')
    def test_other_socket_errors_are_reported(self, server):
        server.side_effect = PermissionError(errno.EACCES, 'Permission denied')
        with self.assertRaises(PermissionError):
            create_server(8502)
        server.assert_called_once()

    @patch('metro.map_ui.ThreadingHTTPServer')
    def test_os_assigned_port_and_invalid_ports(self, server):
        self.assertIs(create_server(0), server.return_value)
        server.assert_called_once_with(('127.0.0.1', 0), MapHandler)
        for port in [-1, 65536]:
            with self.assertRaises(ValueError):
                create_server(port)

    def test_map_covers_exactly_supported_stations(self):
        network = json.loads((ASSETS / 'stations.json').read_text())
        lines, _ = load_lines()
        stations = network['stations']
        self.assertEqual(len(stations), len(lines))
        self.assertEqual({s['id'] for s in stations}, set(lines))
        for s in stations:
            self.assertEqual(s['line'], lines[s['id']])
            self.assertTrue(0 < s['x'] < network['width'])
            self.assertTrue(0 < s['y'] < network['height'])
        # Shared interchange symbols need distinct selectable targets.
        self.assertEqual(len({(s['x'], s['y']) for s in stations}), len(stations))

    def test_english_map_and_route_labels_share_geometry(self):
        ns = {'svg': 'http://www.w3.org/2000/svg'}
        original = ET.parse(ASSETS / 'moscow-metro-schema.svg').getroot()
        english = ET.fromstring(english_schematic())
        for tag in ('path', 'circle', 'rect'):
            self.assertEqual([el.attrib for el in original.findall(f'.//svg:{tag}', ns)],
                             [el.attrib for el in english.findall(f'.//svg:{tag}', ns)])
        self.assertEqual(english.get('viewBox'), original.get('viewBox'))
        labels = {}
        for group in english.findall('.//svg:g[@data-station-id]', ns):
            text = group.find('svg:text', ns)
            if text is not None:
                labels[(float(text.get('x')), float(text.get('y')))] = [
                    span.text for span in text.findall('svg:tspan', ns)]
        network = localized_network()
        for station in network['stations']:
            self.assertNotRegex(station['label_en'], r'[А-Яа-яЁё]')
            self.assertEqual(station['rows_en'], labels[(station['text_x'], station['text_y'])])
        self.assertEqual(len({(s['label_en'], s['line']) for s in network['stations']}), len(network['stations']))
        for node in english.iter():
            self.assertNotRegex(node.text or '', r'[А-Яа-яЁё]')
            self.assertNotRegex(node.get('aria-label', ''), r'[А-Яа-яЁё]')

    def test_yellow_lines(self):
        for start, end, stops, seconds in [
            ('Третьяковская (8)', 'Новокосино', 8, 1431),
            ('Деловой центр (8A)', 'Аэропорт Внуково', 14, 2713),
        ]:
            trip = route(start, end)
            self.assertEqual(len(trip['stations']), stops)
            self.assertEqual(trip['transfers'], [])
            self.assertAlmostEqual(trip['minutes'] * 60, seconds)
        self.assertAlmostEqual(route('Деловой центр (8А)', 'Деловой центр (17)')['minutes'] * 60, 126)
        self.assertAlmostEqual(route('Третьяковская (8)', 'Третьяковская (6)')['minutes'] * 60, 115)
        self.assertTrue(route('Новокосино', 'Аэропорт Внуково')['transfers'])

    def test_filevskaya_branch_change(self):
        for city, seconds in [('Деловой центр (4А)', 1615), ('Москва-Сити (4А)', 1690)]:
            west = 'Кунцевская (4)'
            for a, b in [(city, west), (west, city)]:
                trip = route(a, b)
                self.assertEqual(trip['stations'].count('Киевская (4)'), 1)
                self.assertEqual(trip['transfers'], [dict(source='Киевская (4)', destination='Киевская (4)')])
                self.assertAlmostEqual(trip['minutes'] * 60, seconds)
                self.assertLess(trip['alternative']['minutes'], trip['minutes'])

    def test_filevskaya_shared_track(self):
        for origin, seconds in [('Деловой центр (4A)', 261), ('Москва-Сити (4А)', 336),
                                ('Кунцевская (4)', 1069)]:
            for stop, extra in [('Киевская (4А)', 0), ('Смоленская (4)', 159),
                                ('Арбатская (4A)', 315), ('Александровский сад', 382)]:
                for start, end in [(origin, stop), (stop, origin)]:
                    trip = route(start, end)
                    self.assertEqual(trip['transfers'], [])
                    self.assertAlmostEqual(trip['minutes'] * 60, seconds + extra)
        trip = route('Деловой центр (4А)', 'Киевская (5)')
        self.assertEqual(trip['transfers'], [dict(source='Киевская (4)', destination='Киевская (5)')])
        self.assertAlmostEqual(trip['minutes'] * 60, 506)

    def test_direct_route(self):
        result = route('Чертановская', 'Севастопольская')
        self.assertEqual(result['stations'], ['Чертановская', 'Севастопольская'])
        self.assertEqual(result['transfers'], [])
        self.assertAlmostEqual(result['minutes'] * 60, 131)

    def test_weights_cover_every_connection(self):
        _, neighbors = load_lines()
        weights = load_weights_neibs(neighbors)
        expected = {':'.join(sorted((a, b))) for a, adjacent in neighbors.items() for b in adjacent}
        branch_change = 'Киевская (4):Киевская (4А)'
        self.assertEqual(set(weights), expected | {branch_change})
        self.assertEqual(len(weights), 393)
        self.assertTrue(all(math.isfinite(value) and value > 0 for value in weights.values()))
        self.assertAlmostEqual(weights[branch_change] * 60, 285)

    def test_route_geometry_covers_all_track_connections(self):
        network = json.loads((ASSETS / 'stations.json').read_text())
        stations = {s['id']: s for s in network['stations']}
        lines, neighbors = load_lines()
        load_weights_neibs(neighbors)
        branch = frozenset(('Киевская (4)', 'Деловой центр (4А)'))
        edges = set()
        for edge in network['edges']:
            a, b = edge['source'], edge['target']
            self.assertIn(b, neighbors[a])
            if frozenset((a, b)) != branch:
                self.assertEqual(lines[a], lines[b])
            self.assertEqual(edge['points'][0], [stations[a]['x'], stations[a]['y']])
            self.assertEqual(edge['points'][-1], [stations[b]['x'], stations[b]['y']])
            for x, y in edge['points']:
                self.assertTrue(0 <= x <= network['width'])
                self.assertTrue(0 <= y <= network['height'])
            edges.add(frozenset((a, b)))
        expected = {frozenset((a, b)) for a, adjacent in neighbors.items()
                    for b in adjacent if lines[a] == lines[b]}
        self.assertEqual(edges, expected | {branch})

    def test_route_with_transfer_uses_existing_graph(self):
        result = route('Чертановская', 'Каховская')
        self.assertEqual(result['transfers'], [dict(source='Севастопольская', destination='Каховская')])
        _, neighbors = load_lines()
        weights = load_weights_neibs(neighbors)
        total = 0
        for a, b in zip(result['stations'], result['stations'][1:]):
            self.assertIn(b, neighbors[a])
            total += weights[':'.join(sorted([a, b]))]
        self.assertEqual(result['minutes'], total)

    def test_line_one_extension(self):
        trip = route('Бульвар Рокоссовского', 'Потапово')
        self.assertEqual(len(trip['stations']), 27)
        self.assertEqual(trip['stations'][-3:], ['Ольховая', 'Новомосковская', 'Потапово'])
        self.assertAlmostEqual(trip['minutes'] * 60, 3813)
        trip = route('Потапово', 'Коммунарка (1)')
        self.assertEqual(trip['stations'], ['Потапово', 'Новомосковская'])
        self.assertEqual(trip['transfers'], [])
        self.assertAlmostEqual(trip['minutes'] * 60, 162)

    def test_nekrasovskaya_line(self):
        trip = route('Нижегородская (15)', 'Некрасовка')
        self.assertEqual(len(trip['stations']), 8)
        self.assertEqual(trip['transfers'], [])
        self.assertAlmostEqual(trip['minutes'] * 60, 1229)
        for a, b, seconds in [('Косино (15)', 'Лермонтовский проспект', 338),
                              ('Нижегородская (15)', 'Нижегородская (11)', 115)]:
            for start, end in [(a, b), (b, a)]:
                transfer = route(start, end)
                self.assertEqual(transfer['transfers'], [dict(source=start, destination=end)])
                self.assertAlmostEqual(transfer['minutes'] * 60, seconds)

    def test_troitskaya_line(self):
        trip = route('ЗИЛ (16)', 'Новомосковская (16)')
        self.assertEqual(len(trip['stations']), 11)
        self.assertEqual(trip['transfers'], [])
        self.assertAlmostEqual(trip['minutes'] * 60, 2211)
        self.assertEqual(route('Коммунарка', 'Потапово')['stations'], [
            'Коммунарка (16)', 'Новомосковская (16)', 'Новомосковская', 'Потапово'])
        for station, other, seconds in [('Академическая', 6, 248),
                                        ('Новаторская', 11, 299),
                                        ('Новомосковская', 1, 270)]:
            transfer = route(f'{station} (16)', f'{station} ({other})')
            self.assertEqual(len(transfer['transfers']), 1)
            self.assertAlmostEqual(transfer['minutes'] * 60, seconds)

    def test_line_three(self):
        trip = route('Пятницкое шоссе', 'Щёлковская')
        self.assertEqual(len(trip['stations']), 22)
        self.assertAlmostEqual(trip['minutes'] * 60, 3960)
        self.assertEqual(trip['transfers'], [])
        for a, b, seconds in [('Арбатская (3)', 'Библиотека имени Ленина', 382),
                              ('Арбатская (3)', 'Боровицкая', 223),
                              ('Площадь Революции (3)', 'Театральная', 286),
                              ('Электрозаводская (3)', 'Электрозаводская (11)', 293),
                              ('Кунцевская (3)', 'Кунцевская (11)', 326)]:
            for start, end in [(a, b), (b, a)]:
                trip = route(start, end)
                self.assertEqual(trip['stations'], [start, end])
                self.assertAlmostEqual(trip['minutes'] * 60, seconds)

    def test_line_six(self):
        trip = route('Медведково', 'Новоясеневская')
        self.assertEqual(len(trip['stations']), 24)
        self.assertAlmostEqual(trip['minutes'] * 60, 3331)
        self.assertEqual(trip['transfers'], [])
        for a, b, seconds in [('Рижская (6)', 'Рижская (11)', 168),
                              ('Калужская (6)', 'Воронцовская', 289),
                              ('Тургеневская (6)', 'Чистые пруды', 176),
                              ('Китай-город (6)', 'Китай-город (7)', 115),
                              ('Третьяковская (6)', 'Новокузнецкая', 204)]:
            for start, end in [(a, b), (b, a)]:
                trip = route(start, end)
                self.assertEqual(trip['stations'], [start, end])
                self.assertAlmostEqual(trip['minutes'] * 60, seconds)

    def test_line_ten(self):
        trip = route('Физтех', 'Зябликово')
        self.assertEqual(len(trip['stations']), 26)
        self.assertAlmostEqual(trip['minutes'] * 60, 3859)
        self.assertEqual(trip['transfers'], [])
        transfers = [
            ('Петровско-Разумовская', 'Петровско-Разумовская (9)', 115),
            ('Марьина роща', 'Марьина роща (11)', 222),
            ('Трубная', 'Цветной бульвар', 317),
            ('Сретенский бульвар', 'Чистые пруды', 191),
            ('Сретенский бульвар', 'Тургеневская (6)', 202),
            ('Чкаловская', 'Курская (3)', 293),
            ('Крестьянская застава', 'Пролетарская', 266),
            ('Печатники', 'Печатники (11)', 220),
            ('Зябликово', 'Красногвардейская', 209),
        ]
        for name, other, seconds in transfers:
            station = name + ' (10)'
            for start, end in [(station, other), (other, station)]:
                trip = route(start, end)
                self.assertEqual(trip['stations'], [start, end])
                self.assertAlmostEqual(trip['minutes'] * 60, seconds)

    def test_butovskaya_line(self):
        trip = route('Битцевский парк', 'Бунинская аллея')
        self.assertEqual(len(trip['stations']), 7)
        self.assertEqual(trip['transfers'], [])
        self.assertAlmostEqual(trip['minutes'] * 60, 877)
        for a, b, seconds in [('Битцевский парк (12)', 'Новоясеневская (6)', 226),
                              ('Улица Старокачаловская (12)', 'Бульвар Дмитрия Донского', 122)]:
            for start, end in [(a, b), (b, a)]:
                transfer = route(start, end)
                self.assertEqual(transfer['transfers'], [dict(source=start, destination=end)])
                self.assertAlmostEqual(transfer['minutes'] * 60, seconds)

    def test_mcc_ring_and_transfers(self):
        lines, neighbors = load_lines()
        weights = load_weights_neibs(neighbors)
        ring = {s for s, line in lines.items() if line == 14}
        self.assertEqual(len(ring), 31)
        for station in ring:
            self.assertEqual(len(ring.intersection(neighbors[station])), 2)
        for a, b in [('Лихоборы (14)', 'Окружная (14)'), ('Окружная (14)', 'Лихоборы (14)')]:
            trip = route(a, b)
            self.assertEqual(trip['stations'], [a, b])
            self.assertAlmostEqual(trip['minutes'] * 60, 111)

        transfers = [
            ('Кутузовская (14)', 'Кутузовская (4)', 212),
            ('Москва-Сити (14)', 'Москва-Сити (4А)', 298),
            ('Автозаводская (14)', 'Автозаводская', 634),
            ('Балтийская (14)', 'Войковская', 810),
            ('Ботанический сад (14)', 'Ботанический сад (6)', 306),
            ('Бульвар Рокоссовского (14)', 'Бульвар Рокоссовского', 545),
            ('Верхние Котлы (14)', 'Нагатинская', 1063),
            ('Владыкино (14)', 'Владыкино', 364),
            ('Дубровка (14)', 'Дубровка (10)', 936),
            ('ЗИЛ (14)', 'ЗИЛ (16)', 733),
            ('Зорге (14)', 'Октябрьское Поле', 870),
            ('Измайлово (14)', 'Партизанская (3)', 570),
            ('Крымская (14)', 'Крымская (16)', 510),
            ('Локомотив (14)', 'Черкизовская', 350),
            ('Лужники (14)', 'Спортивная', 496),
            ('Москва-Сити (14)', 'Деловой центр (8А)', 640),
            ('Нижегородская (14)', 'Нижегородская (11)', 584),
            ('Нижегородская (14)', 'Нижегородская (15)', 584),
            ('Окружная (14)', 'Окружная (10)', 535),
            ('Панфиловская (14)', 'Октябрьское Поле', 789),
            ('Площадь Гагарина (14)', 'Ленинский проспект (6)', 218),
            ('Стрешнево (14)', 'Войковская', 1263),
            ('Хорошёво (14)', 'Полежаевская', 823),
            ('Хорошёво (14)', 'Хорошевская', 834),
            ('Шелепиха (14)', 'Шелепиха (17)', 331),
            ('Шоссе Энтузиастов (14)', 'Шоссе Энтузиастов (8)', 537),
        ]
        self.assertEqual({(a, b) for a in ring for b in neighbors[a] if b not in ring},
                         {(a, b) for a, b, _ in transfers})
        for a, b, seconds in transfers:
            self.assertIn(a, neighbors[b])
            self.assertAlmostEqual(weights[':'.join(sorted((a, b)))] * 60, seconds)

    def test_koltsevaya_ring(self):
        lines, neighbors = load_lines()
        load_weights_neibs(neighbors)
        ring = {s for s, line in lines.items() if line == 5}
        self.assertEqual(len(ring), 12)
        for station in ring:
            self.assertEqual(len(ring.intersection(neighbors[station])), 2)
        self.assertEqual(sum(len(set(neighbors[s]) - ring) for s in ring), 15)
        stops = ['Киевская (5)', 'Краснопресненская (5)', 'Белорусская (5)',
                 'Новослободская (5)']
        for expected in (stops, stops[::-1]):
            trip = route(expected[0], expected[-1])
            self.assertEqual(trip['stations'], expected)
            self.assertAlmostEqual(trip['minutes'] * 60, 455)
        trip = route('Баррикадная', 'Белорусская (2)')
        self.assertEqual(trip['stations'], ['Баррикадная', 'Краснопресненская (5)',
                                           'Белорусская (5)', 'Белорусская (2)'])
        self.assertAlmostEqual(trip['minutes'] * 60, 505)

    def test_former_branch_and_ring(self):
        lines, neighbors = load_lines()
        load_weights_neibs(neighbors)
        ring = {s for s, line in lines.items() if line == 11}
        self.assertEqual(len(ring), 29)
        for station in ring:
            self.assertEqual(len(ring.intersection(neighbors[station])), 2)
        trip = route('Бульвар Генерала Карбышева', 'Деловой центр (17)')
        self.assertEqual(trip['stations'], [
            'Бульвар Генерала Карбышева (17)', 'Народное Ополчение (17)',
            'Звенигородская (17)', 'Шелепиха (17)', 'Деловой центр (17)'])
        self.assertAlmostEqual(trip['minutes'] * 60, 764)
        self.assertFalse(trip['transfers'])
        self.assertAlmostEqual(route('Народное Ополчение (11)', 'Народное Ополчение (17)')['minutes'] * 60, 323)
        self.assertAlmostEqual(route('Деловой центр (17)', 'Хорошёвская')['minutes'] * 60, 1126)

    def test_same_station(self):
        self.assertEqual(route('Чертановская', 'Чертановская')['minutes'], 0)

    def test_unknown_or_unsupported_station(self):
        for invalid in ['', 'Кутузовская (99)', '<script>']:
            with self.assertRaises(ValueError):
                route(invalid, 'Чертановская')


if __name__ == '__main__':
    unittest.main()
