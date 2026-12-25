"""Improve MCC transfer estimates using mapped station entrances and footpaths.

Input: tmp/mcc-osm-entrances.json, an Overpass snapshot of station stop areas
and subway entrances. OpenStreetMap data © OpenStreetMap contributors, ODbL
(https://www.openstreetmap.org/copyright). Pedestrian distances are obtained
from Valhalla (https://valhalla.github.io/valhalla/api/matrix/) and cached.
The private reference times are used only for evaluation.

The network uses symmetric transfer weights. For entrances with separate
entry and exit doors, average the best estimates for each direction using
the mapped pedestrian distances as a symmetric approximation.
"""

import argparse
import csv
import json
import math
import subprocess
import time
from statistics import mean

import estimate_mcc_transfers as mcc


# OSM stop_area relation IDs, checked against station names, lines and locations.
STOP_AREAS = {
    'Автозаводская': 7588436,
    'Автозаводская (14)': 6604095,
    'Балтийская (14)': 6604119,
    'Войковская': 7588390,
    'Ботанический сад (14)': 6604128,
    'Ботанический сад (6)': 7588377,
    'Бульвар Рокоссовского': 7588373,
    'Бульвар Рокоссовского (14)': 7627043,
    'Верхние Котлы (14)': 7588493,
    'Нагатинская': 7588494,
    'Владыкино': 7588381,
    'Владыкино (14)': 6604129,
    'Стрешнево (14)': 6604118,
    'Деловой центр (8А)': 7588515,
    'Москва-Сити (14)': 6604109,
    'Дубровка (10)': 7588433,
    'Дубровка (14)': 7588434,
    'ЗИЛ (14)': 7588437,
    'ЗИЛ (16)': 19598277,
    'Зорге (14)': 6604111,
    'Октябрьское Поле': 7588513,
    'Измайлово (14)': 6604088,
    'Партизанская (3)': 7588402,
    'Крымская (14)': 7588495,
    'Крымская (16)': 19599388,
    'Кутузовская (14)': 6604098,
    'Кутузовская (4)': 7588517,
    'Ленинский проспект (6)': 7588477,
    'Площадь Гагарина (14)': 6604100,
    'Локомотив (14)': 7588357,
    'Черкизовская': 7588372,
    'Лужники (14)': 6604099,
    'Спортивная': 7588474,
    'Москва-Сити (4А)': 7588516,
    'Нижегородская (11)': 15779953,
    'Нижегородская (14)': 7588425,
    'Нижегородская (15)': 10948919,
    'Окружная (10)': 8119270,
    'Окружная (14)': 6604124,
    'Панфиловская (14)': 7588512,
    'Полежаевская': 7588511,
    'Хорошёво (14)': 7588514,
    'Хорошевская': 8057430,
    'Шелепиха (14)': 6604110,
    'Шелепиха (17)': 8119154,
    'Шоссе Энтузиастов (14)': 6604102,
    'Шоссе Энтузиастов (8)': 7588416,
}

# This newly opened entrance appears in the adjacent MCC stop area but serves
# the metro station. The line 16 stop area currently omits entrances.
EXTRA_ENTRANCES = {'Крымская (16)': {13462541384}}
EXCLUDED_ENTRANCES = {'Крымская (14)': {13462541384}}

DIRECT_UNDERGROUND = {'Ленинский проспект (6):Площадь Гагарина (14)'}
MAX_SNAP_DISTANCE_M = 40
ROUTER = 'https://valhalla1.openstreetmap.de/sources_to_targets'


def point(node):
    return node['lat'], node['lon']


def distance_m(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371008.8 * 2 * math.asin(math.sqrt(h))


def entrances(station, relations, nodes):
    relation = relations[STOP_AREAS[station]]
    ids = {member['ref'] for member in relation['members'] if member['type'] == 'node'}
    ids.update(EXTRA_ENTRANCES.get(station, ()))
    ids.difference_update(EXCLUDED_ENTRANCES.get(station, ()))
    return [nodes[node_id] for node_id in sorted(ids) if node_id in nodes and
            nodes[node_id]['tags'].get('railway') == 'subway_entrance']


def location(node):
    return dict(lat=node['lat'], lon=node['lon'], search_cutoff=MAX_SNAP_DISTANCE_M)


def fetch_matrix(sources, targets):
    payload = dict(sources=[location(n) for n in sources], targets=[location(n) for n in targets],
                   costing='pedestrian', costing_options={'pedestrian': {'walking_speed': 4.32, 'use_ferry': 0}},
                   units='kilometers', verbose=True)
    response = subprocess.run([
        'curl', '-fsS', '--max-time', '25', '--get', ROUTER,
        '-A', 'Moscow-Metro-transfer-estimation/1.0',
        '-H', 'X-Client-Id: moscow-metro-transfer-experiment',
        '--data-urlencode', 'json=' + json.dumps(payload, separators=(',', ':')),
    ], capture_output=True, check=True)
    return json.loads(response.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true', help='Retrieve missing matrices from Valhalla')
    parser.add_argument('--apply', action='store_true', help='Update the experimental weights')
    args = parser.parse_args()
    work = mcc.geo.WORK
    raw = json.loads((work / 'mcc-osm-entrances.json').read_text(encoding='utf-8'))
    nodes = {n['id']: n for n in raw['elements'] if n['type'] == 'node'}
    relations = {r['id']: r for r in raw['elements'] if r['type'] == 'relation'}
    cache_file = work / 'mcc-pedestrian-matrices.json'
    cache = json.loads(cache_file.read_text(encoding='utf-8')) if cache_file.exists() else {}
    with (mcc.geo.ROOT / 'lines.csv').open(encoding='utf-8') as file:
        lines = {r['station']: r['line'] for r in csv.DictReader(file)}
    with (work / 'mcc-transfers-comparison.csv').open(encoding='utf-8') as file:
        previous = list(csv.DictReader(file))

    report = []
    for row in previous:
        key = row['segment']
        a, b = key.split(':')
        sources, targets = entrances(a, relations, nodes), entrances(b, relations, nodes)
        if not sources or not targets:
            raise ValueError(f'Missing mapped entrances for {key}')
        if key not in DIRECT_UNDERGROUND and key not in cache and args.fetch:
            print(f'Retrieving pedestrian routes for {key}', flush=True)
            result = fetch_matrix(sources, targets)
            cache[key] = dict(source_ids=[n['id'] for n in sources], target_ids=[n['id'] for n in targets],
                              response=result)
            cache_file.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            time.sleep(1)

        old = int(row['estimate_seconds'])
        reference = int(row['reference_seconds'])
        record = dict(segment=key, reference_seconds=reference, previous_seconds=old,
                      estimate_seconds=old, path_m='', platform_access_m='', source_entrance='', target_entrance='',
                      reverse_source_entrance='', reverse_target_entrance='',
                      method='geographic fallback', historic_official_seconds=row['historic_official_seconds'])
        if key in DIRECT_UNDERGROUND:
            record['method'] = 'direct underground connection, geographic estimate retained'
        elif key in cache:
            entry = cache[key]
            if entry['source_ids'] != [n['id'] for n in sources] or entry['target_ids'] != [n['id'] for n in targets]:
                raise ValueError(f'Cached entrance IDs mismatch for {key}')
            center_a = tuple(map(math.degrees, mcc.geo.coordinates(mcc.station_coordinates(a, lines[a]))))
            center_b = tuple(map(math.degrees, mcc.geo.coordinates(mcc.station_coordinates(b, lines[b]))))
            vertical = float(row['vertical_distance_m'])
            candidates = []
            for group in entry['response']['sources_to_targets']:
                for route in group:
                    if route['distance'] is None or route['time'] is None:
                        continue
                    i, j = route['from_index'], route['to_index']
                    source, target = sources[i], targets[j]
                    path = route['distance'] * 1000
                    # Reject routes with a large gap between mapped entrances and
                    # the router's snapped endpoints, or a physically impossible length.
                    snapped_a = point(entry['response']['sources'][i])
                    snapped_b = point(entry['response']['targets'][j])
                    gap_a = distance_m(point(source), snapped_a)
                    gap_b = distance_m(point(target), snapped_b)
                    if max(gap_a, gap_b) > MAX_SNAP_DISTANCE_M or path + 5 < distance_m(snapped_a, snapped_b):
                        continue
                    path += gap_a + gap_b
                    # Interior paths are still approximated by their horizontal
                    # projections. Allow for the horizontal part of the escalator
                    # already covered by the separate vertical travel time.
                    access = max(0, distance_m(center_a, point(source)) - abs(mcc.ELEVATIONS[a]) / math.tan(math.pi / 6))
                    access += max(0, distance_m(center_b, point(target)) - abs(mcc.ELEVATIONS[b]) / math.tan(math.pi / 6))
                    seconds = round((path + access) / mcc.WALKING_SPEED + vertical / mcc.VERTICAL_SPEED + mcc.ACCESS_SECONDS)
                    candidates.append((seconds, path, access, source['id'], target['id']))
            forward = [c for c in candidates if nodes[c[3]]['tags'].get('entrance') != 'entrance'
                       and nodes[c[4]]['tags'].get('entrance') != 'exit']
            reverse = [c for c in candidates if nodes[c[4]]['tags'].get('entrance') != 'entrance'
                       and nodes[c[3]]['tags'].get('entrance') != 'exit']
            if forward and reverse:
                first, second = min(forward), min(reverse)
                seconds = round(mean((first[0], second[0])))
                path = mean((first[1], second[1]))
                access = mean((first[2], second[2]))
                source_id, target_id = first[3:]
                record.update(estimate_seconds=seconds, path_m=round(path, 1), platform_access_m=round(access, 1),
                              source_entrance=source_id, target_entrance=target_id,
                              reverse_source_entrance=second[4], reverse_target_entrance=second[3],
                              method='shared entrance' if source_id == target_id and second[3] == second[4]
                              else 'OSM pedestrian path')
        record['error_seconds'] = record['estimate_seconds'] - reference
        record['absolute_error_percent'] = round(abs(record['error_seconds']) / reference * 100, 2)
        report.append(record)

    with (work / 'mcc-pedestrian-comparison.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=report[0].keys())
        writer.writeheader()
        writer.writerows(report)
    print('Routed transfers:', sum(r['method'] == 'OSM pedestrian path' for r in report))
    print('Shared entrances:', sum(r['method'] == 'shared entrance' for r in report))
    for col in ('previous_seconds', 'estimate_seconds'):
        print(col, 'MAE:', mean(abs(r[col] - r['reference_seconds']) for r in report),
              'MAPE:', mean(abs(r[col] - r['reference_seconds']) / r['reference_seconds'] * 100 for r in report))
    if args.apply:
        if any(r['method'] == 'geographic fallback' for r in report):
            raise ValueError('Some pedestrian routes are missing; run with --fetch before applying.')
        output = work / 'weights.line5-estimated.json'
        weights = mcc.geo.experimental_weights()
        for row in report:
            if row['segment'] not in weights:
                raise ValueError(f"Unknown transfer {row['segment']}")
            weights[row['segment']] = row['estimate_seconds'] / 60
        output.write_text(json.dumps(weights, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'Updated {len(report)} MCC transfer weights.')


if __name__ == '__main__':
    main()
