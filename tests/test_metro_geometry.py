"""Geometry regressions for the completed schematic, independent of routing UI."""
import hashlib
import json
import math
from pathlib import Path
import shutil
import tempfile
import unittest

from scripts import build_metro_schema as builder
from scripts.metro_geometry import project


# Approved station/transfer topology, including the corrected 4А terminal order.
TOPOLOGY_SHA256 = '9944c575bde5be5b688620889ef8b9b767351c9c5e5ebcf73abae3761d0e829c'
# The former 3–17 endpoint contact is deliberately removed: no transfer exists.
# The City hub also removes the 4А–17 route crossing; their transfer remains.
# Line 1's reference-correct northern terminal is outside MCC, adding its
# northern crossing while retaining the existing southern crossing.
CROSSINGS = {
    '1|2': 1, '1|3': 1, '1|5': 2, '1|6': 1, '1|7': 1, '1|9': 1,
    '1|10': 1, '1|11': 2, '1|14': 2, '2|3': 1, '2|5': 2, '2|6': 1,
    '2|7': 1, '2|9': 1, '2|11': 2, '2|14': 2, '3|4': 1, '3|5': 2,
    '3|6': 1, '3|7': 1, '3|8А': 1, '3|9': 1, '3|10': 1, '3|11': 2,
    '3|14': 2, '4|4А': 1, '4|5': 1, '4|8А': 1, '4|14': 1,
    '4А|5': 1, '4А|8А': 1, '5|6': 2, '5|7': 2,
    '5|8': 1, '5|9': 2, '5|10': 2, '6|7': 1, '6|9': 1, '6|10': 1,
    '6|11': 2, '6|14': 2, '6|16': 1, '7|8': 1, '7|9': 1, '7|10': 1,
    '7|11': 2, '7|14': 2, '8|10': 1, '8|11': 1, '8|14': 1,
    '8А|11': 1, '8А|14': 1, '9|10': 1, '9|11': 2, '9|14': 2,
    '9|16': 1, '10|11': 2, '10|14': 2, '11|14': 2, '11|16': 1,
    '11|17': 1, '14|16': 1, '14|17': 1,
}


def crossings(a, b):
    """Distinct transverse intersections, including shared vertices/endpoints."""
    hits = []
    for p, p2 in zip(a, a[1:]):
        r = [p2[d] - p[d] for d in (0, 1)]
        for q, q2 in zip(b, b[1:]):
            if any(max(p[d], p2[d]) + .002 < min(q[d], q2[d]) or
                   max(q[d], q2[d]) + .002 < min(p[d], p2[d]) for d in (0, 1)):
                continue
            s = [q2[d] - q[d] for d in (0, 1)]
            den = r[0] * s[1] - r[1] * s[0]
            if abs(den) < 1e-7:
                continue
            delta = [q[d] - p[d] for d in (0, 1)]
            t = (delta[0] * s[1] - delta[1] * s[0]) / den
            u = (delta[0] * r[1] - delta[1] * r[0]) / den
            if -.0001 <= t <= 1.0001 and -.0001 <= u <= 1.0001:
                hit = [p[d] + t * r[d] for d in (0, 1)]
                if all(math.dist(hit, previous) > .1 for previous in hits):
                    hits.append(hit)
    return len(hits)


class MetroGeometryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        original_out = builder.OUT
        builder.OUT = Path(cls.temp.name)
        shutil.copy(original_out / 'moscow-metro-schema-label-layout.json', builder.OUT)
        try:
            builder.build()
            cls.data = json.loads((builder.OUT / 'moscow-metro-schema.json').read_text())
            before = [(builder.OUT / name).read_bytes() for name in
                      ['moscow-metro-schema.svg', 'moscow-metro-schema.json']]
            builder.build()
            cls.deterministic = before == [(builder.OUT / name).read_bytes() for name in
                                          ['moscow-metro-schema.svg', 'moscow-metro-schema.json']]
        finally:
            builder.OUT = original_out

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_connectivity_and_station_order_are_unchanged(self):
        topology = dict(
            stations=[(line['id'], [s['id'] for s in line['stations']]) for line in self.data['lines']],
            transfers=sorted([(t['id'], t['source'], t['destination'], t['kind'])
                              for t in self.data['transfers']], key=lambda t: t[0]))
        digest = hashlib.sha256(json.dumps(topology, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        self.assertEqual(digest, TOPOLOGY_SHA256)
        self.assertTrue(self.deterministic)
        stations = {(line['id'], s['id']): s for line in self.data['lines'] for s in line['stations']}
        for transfer in self.data['transfers']:
            for end, point in zip(['source', 'destination'], transfer['points']):
                station = stations[transfer[end]['line'], transfer[end]['station']]
                self.assertEqual(point, [station['x'], station['y']])

    def test_stations_follow_their_routes_and_branch_joins_at_kievskaya(self):
        lines = {line['id']: line for line in self.data['lines']}
        for line in lines.values():
            if line['id'] == '5':
                for station in line['stations']:
                    self.assertAlmostEqual(math.hypot(station['x'] - 1100, station['y'] - 1040), 440, delta=.002)
                continue
            progress = []
            for station in line['stations']:
                self.assertLess(project(line['points'], [station['x'], station['y']])[0], .003)
                progress.append(station['route_fraction'])
            if line['id'] in {'11', '14'}:
                self.assertEqual(line['points'][0], line['points'][-1])
                cyclic = progress[1:] + progress[:1]
                count = sum(a > b for a, b in zip(progress, cyclic)) if line['id'] == '14' else sum(a < b for a, b in zip(progress, cyclic))
                self.assertEqual(count, 1)
            elif line['id'] in {'8', '8А'}:
                self.assertTrue(all(a > b for a, b in zip(progress, progress[1:])))
            else:
                self.assertTrue(all(a < b for a, b in zip(progress, progress[1:])))
        branch = lines['4А']
        self.assertEqual([s['id'] for s in branch['stations']],
                         ['Москва-Сити (4А)', 'Деловой центр (4А)'])
        terminal = branch['stations'][0]
        self.assertEqual(branch['ends'][0], 'Москва-Сити')
        self.assertEqual(branch['points'][0], [terminal['x'], terminal['y']])
        kiev = next(s for s in lines['4']['stations'] if s['id'] == 'Киевская (4)')
        self.assertEqual(lines['4А']['points'][-1], [kiev['x'], kiev['y']])

    def test_line_17_terminal_is_separate_from_line_3(self):
        lines = {line['id']: line for line in self.data['lines']}
        terminal = lines['17']['stations'][0]
        self.assertEqual(lines['17']['points'][0], [terminal['x'], terminal['y']])
        self.assertGreater(terminal['x'], lines['3']['points'][0][0] + 50)
        self.assertLess(terminal['x'], lines['7']['points'][0][0] - 50)
        self.assertGreater(project(lines['3']['points'], [terminal['x'], terminal['y']])[0], 60)

    def test_city_transfer_is_horizontal_and_clear_of_line_17(self):
        lines = {line['id']: line for line in self.data['lines']}
        branch = lines['4А']
        terminal, business = branch['stations']
        self.assertEqual(terminal['y'], business['y'])
        self.assertEqual(branch['points'][0][1], branch['points'][1][1])
        city = next(s for s in lines['14']['stations'] if s['label'] == 'Москва-Сити')
        self.assertEqual(city['y'], terminal['y'])
        self.assertLess(city['x'], terminal['x'])
        walking = next(t for t in self.data['transfers']
                       if {t['source']['line'], t['destination']['line']} == {'4А', '14'})
        self.assertEqual(walking['kind'], 'walk')
        a, b = walking['points']
        for i in range(21):
            point = [a[d] + (b[d] - a[d]) * i / 20 for d in (0, 1)]
            self.assertGreater(project(lines['17']['points'], point)[0], 35)
        self.assertLess(lines['17']['stations'][-1]['y'], business['y'] - 35)

    def test_ring_tangents_and_curvature_are_continuous(self):
        for line in self.data['lines']:
            if line['id'] not in {'11', '14'}:
                continue
            segments = line['geometry']['cubic_segments']
            for a, b in zip(segments, segments[1:] + segments[:1]):
                for d in (0, 1):
                    self.assertAlmostEqual(a[3][d], b[0][d], places=8)
                    self.assertAlmostEqual(a[3][d] - a[2][d], b[1][d] - b[0][d], places=8)
                    self.assertAlmostEqual(a[3][d] - 2 * a[2][d] + a[1][d],
                                           b[2][d] - 2 * b[1][d] + b[0][d], places=8)

    def test_line_ten_northern_turn_has_continuous_tangents(self):
        line = next(line for line in self.data['lines'] if line['id'] == '10')
        self.assertEqual(line['geometry']['model'], 'rounded-north-and-central-trunk')
        segments = line['geometry']['cubic_segments']
        for a, b in zip(segments[:5], segments[1:6]):
            self.assertEqual(a[3], b[0])
            u = [a[3][d] - a[2][d] for d in (0, 1)]
            v = [b[1][d] - b[0][d] for d in (0, 1)]
            self.assertAlmostEqual(u[0] * v[1] - u[1] * v[0], 0, places=7)
            self.assertGreater(sum(x * y for x, y in zip(u, v)), 0)
        # The four northern transfer anchors retain their approved positions.
        anchors = {'Верхние Лихоборы': [871.831, 250.798],
                   'Окружная': [1012.323, 283.219],
                   'Петровско-Разумовская': [1067.785, 296.018],
                   'Марьина роща': [1193.701, 424.603]}
        for station in line['stations']:
            if station['label'] in anchors:
                self.assertEqual([station['x'], station['y']], anchors[station['label']])

    def test_trubnaya_curves_and_transfer_spacing(self):
        lines = {line['id']: line for line in self.data['lines']}
        green = lines['10']
        segments = green['geometry']['cubic_segments']
        for i in (6, 7, 8, 9):
            a, b = segments[i:i+2]
            self.assertEqual(a[3], b[0])
            u = [a[3][d] - a[2][d] for d in (0, 1)]
            v = [b[1][d] - b[0][d] for d in (0, 1)]
            self.assertAlmostEqual(u[0]*v[1] - u[1]*v[0], 0, places=7)
            self.assertGreater(sum(x*y for x, y in zip(u, v)), 0)
        trub = next(s for s in green['stations'] if s['label'] == 'Трубная')
        color = next(s for s in lines['9']['stations'] if s['label'] == 'Цветной бульвар')
        self.assertGreater(trub['x'], 1013.270 + 30)
        self.assertLess(trub['x'], 1013.270 + 70)
        self.assertAlmostEqual(trub['x'] - color['x'], 23.271, delta=.002)
        self.assertAlmostEqual(trub['y'] - color['y'], -38.673, delta=.002)

    def test_southern_stations_have_clear_spacing_and_transfer_labels(self):
        lines = {line['id']: line for line in self.data['lines']}
        orange = {s['label']: s for s in lines['6']['stations']}
        gray = {s['label']: s for s in lines['9']['stations']}
        ring = {s['label']: s for s in lines['11']['stations']}
        south = lines['6']['stations'][-9:]
        for a, b in zip(south, south[1:]):
            self.assertGreaterEqual(b['y'] - a['y'], 45)
        kaluga = orange['Калужская']
        vorontsov = ring['Воронцовская']
        self.assertLess(math.dist([kaluga['x'], kaluga['y']],
                                  [vorontsov['x'], vorontsov['y']]), 25)
        self.assertGreater(project(lines['11']['points'],
                                   [orange['Новые Черёмушки']['x'], orange['Новые Черёмушки']['y']])[0], 50)
        self.assertGreater(gray['Нахимовский проспект']['y'] - gray['Нагорная']['y'], 60)
        self.assertGreater(gray['Севастопольская']['y'] - gray['Нахимовский проспект']['y'], 40)
        zyuzino = ring['Зюзино']
        self.assertEqual(zyuzino['text_x'], zyuzino['x'])
        self.assertLess(zyuzino['text_y'] - zyuzino['y'], 40)
        self.assertEqual(self.data['height'], 2910)

    def test_kashirskaya_transfer_is_short_and_bkl_runs_below_kolomenskaya(self):
        lines = {line['id']: line for line in self.data['lines']}
        green = {s['label']: s for s in lines['2']['stations']}
        turquoise = next(s for s in lines['11']['stations'] if s['label'] == 'Каширская')
        kashirskaya = green['Каширская']
        separation = math.dist([kashirskaya['x'], kashirskaya['y']],
                               [turquoise['x'], turquoise['y']])
        self.assertGreater(separation, 16)
        self.assertLess(separation, 30)
        kolomenskaya = green['Коломенская']
        south_crossings = []
        for a, b in zip(lines['11']['points'], lines['11']['points'][1:]):
            if min(a[0], b[0]) < kolomenskaya['x'] < max(a[0], b[0]):
                t = (kolomenskaya['x']-a[0])/(b[0]-a[0])
                south_crossings.append(a[1]+t*(b[1]-a[1]))
        self.assertGreater(max(south_crossings), kolomenskaya['y']+50)
        self.assertEqual(kolomenskaya['anchor'], 'end')
        self.assertLess(kolomenskaya['text_x'], kolomenskaya['x'])

    def test_varshavskaya_arc_has_no_inward_wave(self):
        ring = next(line for line in self.data['lines'] if line['id'] == '11')
        # The bottom-right contour rises smoothly toward Каширская; it must
        # not dip inward and turn back down around Варшавская.
        contour = sorted([p for p in ring['points'] if 1200 <= p[0] <= 1510 and p[1] > 1900])
        self.assertGreater(len(contour), 50)
        for a, b in zip(contour, contour[1:]):
            self.assertLessEqual(b[1], a[1]+.003)
        stations = {s['label']: s for s in ring['stations']}
        for name, point in {'Каховская': [1136.401, 1976.758],
                            'Каширская': [1522.260, 1963.081],
                            'Кленовый бульвар': [1633.839, 1781.805]}.items():
            self.assertEqual([stations[name]['x'], stations[name]['y']], point)

    def test_line_sixteen_transfer_pairs_are_compact_and_approach_is_smooth(self):
        transfers = {t['id']: t for t in self.data['transfers']}
        for key in ('transfer-11-16-novatorskaya', 'transfer-6-16-akademicheskaya'):
            separation = math.dist(*transfers[key]['points'])
            self.assertGreater(separation, 16)
            self.assertLess(separation, 30)
        line = next(line for line in self.data['lines'] if line['id'] == '16')
        stations = {s['label']: s for s in line['stations']}
        academic, vavilov, novator = [stations[name] for name in
                                     ('Академическая', 'Вавиловская', 'Новаторская')]
        self.assertLess(academic['y'], vavilov['y'])
        self.assertLess(vavilov['y'], novator['y']-50)
        self.assertLess(novator['x'], vavilov['x'])
        self.assertLess(vavilov['x'], academic['x'])
        segments = line['geometry']['cubic_segments']
        for a, b in zip(segments, segments[1:]):
            self.assertEqual(a[3], b[0])
            u = [a[3][d]-a[2][d] for d in (0, 1)]
            v = [b[1][d]-b[0][d] for d in (0, 1)]
            self.assertAlmostEqual(u[0]*v[1]-u[1]*v[0], 0, places=7)
            self.assertGreater(sum(x*y for x, y in zip(u, v)), 0)

    def test_central_transfer_triangle_and_kitay_gorod_are_compact(self):
        stations = {(line['id'], s['label']): [s['x'], s['y']]
                    for line in self.data['lines'] for s in line['stations']}
        a, b, c = [stations[key] for key in [('1', 'Чистые пруды'),
                                            ('6', 'Тургеневская'),
                                            ('10', 'Сретенский бульвар')]]
        for p, q in ((a, b), (b, c), (c, a)):
            self.assertGreater(math.dist(p, q), 16)
            self.assertLess(math.dist(p, q), 35)
        self.assertGreater(abs((b[0]-a[0])*(c[1]-a[1]) -
                               (b[1]-a[1])*(c[0]-a[0])), 100)
        separation = math.dist(stations['6', 'Китай-город'], stations['7', 'Китай-город'])
        self.assertGreater(separation, 16)
        self.assertLess(separation, 30)

    def test_line_one_northern_terminal_bends_parallel_to_line_fifteen(self):
        lines = {line['id']: line for line in self.data['lines']}
        red = lines['1']
        a, b, c = red['points'][:3]
        self.assertEqual(a, [red['stations'][0]['x'], red['stations'][0]['y']])
        self.assertEqual(a[0], b[0])
        self.assertGreater(b[1]-a[1], 60)
        self.assertLess(c[0], b[0]-80)
        vertical = next((p, q) for p, q in zip(lines['15']['points'], lines['15']['points'][1:])
                        if p[0] == q[0] and q[1]-p[1] > 100)
        u = [b[d]-a[d] for d in (0, 1)]
        v = [vertical[1][d]-vertical[0][d] for d in (0, 1)]
        self.assertEqual(u[0]*v[1]-u[1]*v[0], 0)
        # The upper stem crosses MCC between its terminal and Черкизовская.
        hit_y = []
        for p, q in zip(lines['14']['points'], lines['14']['points'][1:]):
            if min(p[0], q[0]) < a[0] < max(p[0], q[0]):
                t = (a[0]-p[0])/(q[0]-p[0])
                hit_y.append(p[1]+t*(q[1]-p[1]))
        self.assertTrue(any(a[1] < y < b[1] for y in hit_y))
        transfers = {t['id']: t for t in self.data['transfers']}
        terminal, lokomotiv = (transfers[key] for key in
                               ('transfer-14-1-rokossovskogo', 'transfer-14-1-lokomotiv'))
        for transfer in (terminal, lokomotiv):
            self.assertEqual(transfer['kind'], 'walk')
            self.assertEqual(transfer['connector_style'], 'compact-walk')
            self.assertLess(math.dist(*transfer['points']), 27)
        self.assertGreater(math.dist(terminal['points'][0], lokomotiv['points'][0]), 60)

    def test_line_crossings_are_preserved(self):
        paths = {line['id']: line.get('points', []) for line in self.data['lines']}
        paths['5'] = [[1100 + 440 * math.cos(i * math.pi / 180),
                       1040 + 440 * math.sin(i * math.pi / 180)] for i in range(361)]
        actual = {}
        for i, a in enumerate(paths):
            for b in list(paths)[i + 1:]:
                count = crossings(paths[a], paths[b])
                if count:
                    actual[a + '|' + b] = count
        self.assertEqual(actual, CROSSINGS)


if __name__ == '__main__':
    unittest.main()
