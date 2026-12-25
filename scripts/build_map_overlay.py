"""Build the clickable subset of the native schematic from the routing database."""
import csv
import json
import math
from pathlib import Path

if __package__:
    from .metro_geometry import cumulative, project
else:
    from metro_geometry import cumulative, project

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'metro' / 'map_assets'


def build_overlay():
    schema = json.loads((ASSETS / 'moscow-metro-schema.json').read_text(encoding='utf-8'))
    with (ROOT / 'lines.csv').open(encoding='utf-8') as source:
        supported = {row['station']: row['line'] for row in csv.DictReader(source)}
    labels = {s['label']: s for line in schema['lines'] for s in line['stations']
              if s.get('show_label', True)}
    result = dict(width=schema['width'], height=schema['height'], lines=[], stations=[], edges=[])
    for line in schema['lines']:
        if line['id'] not in supported.values():
            continue
        number = int(line['id']) if line['id'].isdigit() else line['id']
        result['lines'].append(dict(id=number, name=line['name'], color=line['color']))
        if line.get('geometry', {}).get('model') == 'exact-circle':
            # Sample the SVG circle at two-degree intervals for the polyline overlay.
            cx, cy = line['center']
            radius = line['radius']
            track = [[round(cx + radius * math.sin(angle), 3),
                      round(cy - radius * math.cos(angle), 3)]
                     for angle in map(math.radians, range(0, 361, 2))]
        else:
            track = line['points']
        distances = cumulative(track)
        stops = []
        for station in line['stations']:
            key = station.get('routing_id', station['id'])
            if number == 1 and key == 'Коммунарка':
                key = 'Новомосковская'
            if supported.get(key) != line['id']:
                continue
            point = [station['x'], station['y']]
            _, distance = project(track, point)
            stops.append((distance, key, point))
            # Interchanges share one printed name across their platforms.
            label = station if station.get('show_label', True) else labels[station['label']]
            result['stations'].append(dict(
                id=key, line=number, label=station['label'], x=point[0], y=point[1],
                text_x=label['text_x'], text_y=label['text_y'], anchor=label['anchor'],
                rows=label.get('rows', [label['label']]), leader=label.get('leader', [])))
        if number == '4А':
            # The branch ends at the shared line 4 marker.
            stops.append((distances[-1], 'Киевская (4)', track[-1]))
        stops.sort()
        vertices = list(zip(distances, track))
        if line.get('ring'):
            first, key, point = stops[0]
            stops.append((first + distances[-1], key, point))
            vertices.extend((d + distances[-1], p) for d, p in zip(distances[1:], track[1:]))
        for (start, a, origin), (end, b, destination) in zip(stops, stops[1:]):
            points = [origin] + [p for d, p in vertices if start < d < end] + [destination]
            result['edges'].append(dict(source=a, target=b, points=points))
    return result


if __name__ == '__main__':
    (ASSETS / 'stations.json').write_text(
        json.dumps(build_overlay(), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
