"""Final native-coordinate geometry for the metro schematic (standard library).

Station order is carried by the original route parameter, rather than by a
nearest-point projection onto the new route. Transfers are rebuilt afterwards.
"""
import bisect
import json
import math
import re

REVISION = 'straight-routes-rounded-rings-v1'
SOUTHERN_ADDED_HEIGHT = 170


def cumulative(points):
    result = [0.0]
    for a, b in zip(points, points[1:]):
        result.append(result[-1] + math.dist(a, b))
    return result


def lerp(a, b, t):
    return [a[d] + (b[d] - a[d]) * t for d in (0, 1)]


def point_at(points, distances, distance):
    i = max(0, min(len(points) - 2, bisect.bisect_right(distances, distance) - 1))
    span = distances[i + 1] - distances[i]
    return lerp(points[i], points[i + 1], (distance - distances[i]) / span if span else 0)


def project(points, point):
    distances = cumulative(points)
    candidates = []
    for i, (a, b) in enumerate(zip(points, points[1:])):
        delta = [b[d] - a[d] for d in (0, 1)]
        length2 = sum(v * v for v in delta)
        t = max(0, min(1, sum((point[d] - a[d]) * delta[d] for d in (0, 1)) / length2)) if length2 else 0
        candidates.append((math.dist(point, lerp(a, b, t)), distances[i] + t * math.sqrt(length2)))
    return min(candidates)


def simplify_indices(points, tolerance=22, protected=()):
    def reduce(first, last):
        if last - first < 2:
            return [first, last]
        candidates = [(project([points[first], points[last]], points[i])[0], i)
                      for i in range(first + 1, last)]
        distance, index = max(candidates)
        if distance <= tolerance:
            return [first, last]
        return reduce(first, index)[:-1] + reduce(index, last)

    anchors = sorted({0, len(points) - 1, *protected})
    indices = []
    for a, b in zip(anchors, anchors[1:]):
        indices += reduce(a, b)[:-1]
    return indices + [anchors[-1]]


def solve(matrix, values):
    """Small pivoted linear solve; avoids adding a numeric runtime dependency."""
    rows = [list(row) + [value] for row, value in zip(matrix, values)]
    n = len(rows)
    for i in range(n):
        pivot = max(range(i, n), key=lambda k: abs(rows[k][i]))
        if abs(rows[pivot][i]) < 1e-10:
            return None
        rows[i], rows[pivot] = rows[pivot], rows[i]
        divisor = rows[i][i]
        rows[i] = [v / divisor for v in rows[i]]
        for k in range(n):
            if k == i:
                continue
            factor = rows[k][i]
            rows[k] = [a - factor * b for a, b in zip(rows[k], rows[i])]
    return [row[-1] for row in rows]


def regularize(points):
    """Align near-horizontal, vertical and 45-degree runs without moving ends."""
    directions = []
    for a, b in zip(points, points[1:]):
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        snapped = round(angle / (math.pi / 4)) * math.pi / 4
        if abs(snapped - angle) < math.radians(7):
            angle = snapped
        directions.append([math.cos(angle), math.sin(angle)])
    n = len(directions)
    # Unknowns are positive segment lengths. The last two rows enforce the
    # endpoint exactly; interior positions are fitted in least squares.
    matrix = [[0.0] * (n + 2) for _ in range(n + 2)]
    values = [0.0] * (n + 2)
    for i, point in enumerate(points[1:-1], 1):
        for dimension in (0, 1):
            row = [directions[k][dimension] if k < i else 0 for k in range(n)]
            target = point[dimension] - points[0][dimension]
            for a in range(n):
                values[a] += row[a] * target
                for b in range(n):
                    matrix[a][b] += row[a] * row[b]
    for i, (a, b) in enumerate(zip(points, points[1:])):
        matrix[i][i] += .001
        values[i] += .001 * math.dist(a, b)
        for dimension in (0, 1):
            matrix[i][n + dimension] = directions[i][dimension]
            matrix[n + dimension][i] = directions[i][dimension]
    for d in (0, 1):
        values[n + d] = points[-1][d] - points[0][d]
    solution = solve(matrix, values)
    if solution is None or min(solution[:n]) < 1:
        return points
    result = [points[0][:]]
    for length, direction in zip(solution, directions):
        result.append([result[-1][d] + length * direction[d] for d in (0, 1)])
    result[-1] = points[-1][:]
    return result if max(math.dist(a, b) for a, b in zip(points, result)) <= 35 else points


def spline_segments(points, count=16):
    distances = cumulative(points)
    controls = [point_at(points, distances, i * distances[-1] / count) for i in range(count)]
    segments = []
    for i in range(count):
        a, b, c, d = [controls[k % count] for k in (i - 1, i, i + 1, i + 2)]
        segments.append([
            [(a[k] + 4 * b[k] + c[k]) / 6 for k in (0, 1)],
            [(4 * b[k] + 2 * c[k]) / 6 for k in (0, 1)],
            [(2 * b[k] + 4 * c[k]) / 6 for k in (0, 1)],
            [(b[k] + 4 * c[k] + d[k]) / 6 for k in (0, 1)],
        ])
    return segments


def spline_at(segments, fraction):
    value = (fraction % 1) * len(segments)
    index = min(len(segments) - 1, int(value))
    t = value - index
    weights = [(1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3]
    return [sum(w * p[d] for w, p in zip(weights, segments[index])) for d in (0, 1)]


def move_station(station, point, fraction):
    delta = [point[d] - station[key] for d, key in enumerate(('x', 'y'))]
    station['x'], station['y'] = point
    station['text_x'] += delta[0]
    station['text_y'] += delta[1]
    if station.get('leader'):
        station['leader'] = [[p[d] + delta[d] for d in (0, 1)] for p in station['leader']]
        station['leader'][0] = point[:]
    station['route_fraction'] = fraction


def sampled_quadratic_path(path):
    tokens = re.findall(r'[MLQZ]|-?\d+(?:\.\d+)?',path)
    points = []
    index = 0
    while index < len(tokens):
        command = tokens[index]
        index += 1
        if command in {'M','L'}:
            points.append([float(tokens[index]),float(tokens[index+1])])
            index += 2
        elif command == 'Q':
            control = [float(tokens[index]),float(tokens[index+1])]
            end = [float(tokens[index+2]),float(tokens[index+3])]
            start = points[-1]
            for step in range(1,25):
                t = step/24
                points.append([(1-t)**2*start[d]+2*(1-t)*t*control[d]+t*t*end[d] for d in (0,1)])
            index += 4
        elif command == 'Z':
            if points[-1] != points[0]:
                points.append(points[0])
        else:
            raise ValueError(f'Unsupported curve command: {command}')
    return points


def cubic_at(segment, t):
    weights = [(1-t)**3, 3*(1-t)**2*t, 3*(1-t)*t*t, t**3]
    return [sum(w*p[d] for w, p in zip(weights, segment)) for d in (0, 1)]


def cubic_path(segments):
    fmt = lambda p: ' '.join(f'{v:.3f}' for v in p)
    return 'M ' + fmt(segments[0][0]) + ' ' + ' '.join(
        'C ' + ' '.join(fmt(p) for p in segment[1:]) for segment in segments)


def split_cubic(segment, t=.5):
    a, b, c = [lerp(p, q, t) for p, q in zip(segment, segment[1:])]
    d, e = lerp(a, b, t), lerp(b, c, t)
    middle = lerp(d, e, t)
    return [segment[0], a, d, middle], [middle, e, c, segment[-1]]


def lower_kashirskaya_hub(lines):
    """Lower the southeast BKL arc beneath Коломенская and shorten the transfer."""
    lookup = {line['id']: line for line in lines}
    ring = lookup['11']
    green = next(s for s in lookup['2']['stations'] if s['label'] == 'Каширская')
    turquoise = next(s for s in ring['stations'] if s['label'] == 'Каширская')
    original = ring['geometry']['cubic_segments']
    controls = [[2*s[1][d]-s[2][d] for d in (0, 1)] for s in original]
    center, width = turquoise['route_fraction'], .055
    weights = [max(0, 1-((i/len(controls)-center)/width)**2)**3
               for i in range(len(controls))]
    def displaced(amount):
        points = [[p[0], p[1]+amount*w] for p, w in zip(controls, weights)]
        segments = []
        for i in range(len(points)):
            a, b, c, d = [points[k % len(points)] for k in (i-1, i, i+1, i+2)]
            segments.append([
                [(a[k]+4*b[k]+c[k])/6 for k in (0, 1)],
                [(4*b[k]+2*c[k])/6 for k in (0, 1)],
                [(2*b[k]+4*c[k])/6 for k in (0, 1)],
                [(b[k]+4*c[k]+d[k])/6 for k in (0, 1)]])
        return segments
    before = spline_at(original, center)[1]
    response = spline_at(displaced(1), center)[1] - before
    amount = (green['y']-20-before)/response
    segments = displaced(amount)
    for station in ring['stations']:
        if abs(station['route_fraction']-center) < width + 2/len(controls):
            move_station(station, spline_at(segments, station['route_fraction']), station['route_fraction'])
        for key in ('x', 'y', 'text_x', 'text_y'):
            station[key] = round(station[key], 3)
        if station.get('leader'):
            station['leader'] = [[round(v, 3) for v in p] for p in station['leader']]
        if station['label'] == 'Варшавская':
            station.update(text_x=station['x']+18, text_y=station['y']-14,
                           anchor='start', leader=[])
    ring['geometry'].update(cubic_segments=segments,
                            kashirskaya_lowering=dict(center_fraction=center, support_width=width,
                                                     control_displacement=amount))
    parameters = sorted({i/2048 for i in range(2049)} |
                        {s['route_fraction'] for s in ring['stations']})
    ring['points'] = [[round(v, 3) for v in spline_at(segments, t)] for t in parameters]
    ring['points'][-1] = ring['points'][0][:]
    ring['path'] = cubic_path(segments) + ' Z'
    kolomenskaya = next(s for s in lookup['2']['stations'] if s['label'] == 'Коломенская')
    kolomenskaya.update(text_x=kolomenskaya['x']-25, text_y=kolomenskaya['y']+6,
                        anchor='end', leader=[])


def round_varshavskaya_arc(lines):
    """Remove the bottom-right ring's wave without moving transfer anchors."""
    ring = next(line for line in lines if line['id'] == '11')
    original = ring['geometry']['cubic_segments']
    controls = [[2*s[1][d]-s[2][d] for d in (0, 1)] for s in original]
    # Open the gap between the MCC and BKL at Волгоградский проспект.
    for index, offset in enumerate((5, 14, 25, 32, 35, 32, 23, 12, 4), 42):
        controls[index][0] += offset
    indices = list(range(55, 71))
    station_by_name = {s['label']: s for s in ring['stations']}
    anchors = [station_by_name[name] for name in ('Каховская', 'Каширская', 'Кленовый бульвар')]
    n, constraints = len(indices), len(anchors)
    matrix = [[0.]*(n+constraints) for _ in range(n+constraints)]
    values = [0.]*(n+constraints)
    def residual(coefficients, target, weight):
        row = [coefficients.get(i, 0.) for i in indices]
        target -= sum(coefficient*controls[i][1] for i, coefficient in coefficients.items()
                      if i not in indices)
        for a in range(n):
            values[a] += weight*row[a]*target
            for b in range(n):
                matrix[a][b] += weight*row[a]*row[b]
    # Favor a single shallow, convex arc through the fixed transfer pair.
    # Its vertex stays beside the existing flat bottom of the ring.
    left, right = anchors[:2]
    cx = 1050
    coefficient = (left['y']-right['y'])/((right['x']-cx)**2-(left['x']-cx)**2)
    peak = left['y'] + coefficient*(left['x']-cx)**2
    for i in indices:
        residual({i:1}, controls[i][1], .001)
        if controls[i][0] <= right['x']:
            residual({i:1}, peak-coefficient*(controls[i][0]-cx)**2, 20)
    # Discrete curvature regularization rounds the approach to Кленовый бульвар.
    for i in range(indices[0]-2, indices[-1]+1):
        residual({i:1, i+1:-2, i+2:1}, 0, 1)
    for k, station in enumerate(anchors):
        parameter = station['route_fraction']*len(controls)
        i, t = int(parameter), parameter % 1
        weights = [(1-t)**3/6, (3*t**3-6*t*t+4)/6,
                   (-3*t**3+3*t*t+3*t+1)/6, t**3/6]
        coefficients = dict(zip((i-1, i, i+1, i+2), weights))
        # Preserve the exact native curve position, avoiding rounding drift.
        target = spline_at(original, station['route_fraction'])[1]
        target -= sum(w*controls[j][1] for j, w in coefficients.items() if j not in indices)
        for a, index in enumerate(indices):
            matrix[a][n+k] = matrix[n+k][a] = coefficients.get(index, 0.)
        values[n+k] = target
    solution = solve(matrix, values)
    if solution is None:
        raise ValueError('Could not fit the Варшавская ring arc')
    for i, y in zip(indices, solution):
        controls[i][1] = y
    segments = []
    for i in range(len(controls)):
        a, b, c, d = [controls[k % len(controls)] for k in (i-1, i, i+1, i+2)]
        segments.append([
            [(a[k]+4*b[k]+c[k])/6 for k in (0, 1)],
            [(4*b[k]+2*c[k])/6 for k in (0, 1)],
            [(2*b[k]+4*c[k])/6 for k in (0, 1)],
            [(b[k]+4*c[k]+d[k])/6 for k in (0, 1)]])
    station = station_by_name['Варшавская']
    move_station(station, spline_at(segments, station['route_fraction']), station['route_fraction'])
    for key in ('x', 'y', 'text_x', 'text_y'):
        station[key] = round(station[key], 3)
    ring['geometry'].update(cubic_segments=segments,
                            varshavskaya_arc=dict(model='convex-bottom-arc', control_indices=indices))
    parameters = sorted({i/2048 for i in range(2049)} |
                        {s['route_fraction'] for s in ring['stations']})
    ring['points'] = [[round(v, 3) for v in spline_at(segments, t)] for t in parameters]
    ring['points'][-1] = ring['points'][0][:]
    ring['path'] = cubic_path(segments) + ' Z'


def compact_line_sixteen_transfers(lines):
    """Raise Вавиловская and round the approach between two compact hubs."""
    lookup = {line['id']: line for line in lines}
    line = lookup['16']
    stations = {s['label']: s for s in line['stations']}
    academic = next(s for s in lookup['6']['stations'] if s['label'] == 'Академическая')
    novator = next(s for s in lookup['11']['stations'] if s['label'] == 'Новаторская')
    start, bend = line['points'][:2]
    academy_point = [academic['x']+23.333, academic['y']-8]
    vavilov_point = [780, 1780]
    tail = [650, 1900]
    def straight(a, b):
        return [a, lerp(a, b, 1/3), lerp(a, b, 2/3), b]
    segments = [straight(start, bend),
                [bend, [930, bend[1]], [920, academy_point[1]], academy_point],
                [academy_point, [850, academy_point[1]], [815, vavilov_point[1]], vavilov_point],
                [vavilov_point, [710, vavilov_point[1]], [tail[0], 1830], tail],
                straight(tail, line['points'][-1])]
    parameters = [{0., 1.} if i in {0, 4} else {j/64 for j in range(65)}
                  for i in range(len(segments))]
    move_station(stations['Академическая'], academy_point, stations['Академическая']['route_fraction'])
    move_station(stations['Вавиловская'], vavilov_point, stations['Вавиловская']['route_fraction'])
    move_station(stations['Новаторская'], cubic_at(segments[3], .76), stations['Новаторская']['route_fraction'])
    for station in line['stations']:
        name = station['label']
        if name == 'Академическая':
            i, t = 1, 1.
        elif name == 'Вавиловская':
            i, t = 2, 1.
        elif name == 'Новаторская':
            i, t = 3, .76
        elif station['y'] >= tail[1]:
            i, t = 4, (station['y']-tail[1])/(line['points'][-1][1]-tail[1])
        else:
            i, t = 0, (station['x']-start[0])/(bend[0]-start[0])
        parameters[i].add(t)
        for key in ('x', 'y', 'text_x', 'text_y'):
            station[key] = round(station[key], 3)
        if station.get('leader'):
            station['leader'] = [[round(v, 3) for v in p] for p in station['leader']]
    stations['Вавиловская'].update(text_x=765, text_y=1762, anchor='end', leader=[])
    novator.update(text_x=695, text_y=1840, anchor='start', leader=[])
    line['geometry'].update(model='rounded-compact-transfer-approach', cubic_segments=segments,
                            novatorskaya_curve_parameter=.76)
    line['points'] = [[round(v, 3) for v in cubic_at(segment, t)]
                      for segment, values in zip(segments, parameters) for t in sorted(values)]
    line['path'] = cubic_path(segments)


def compact_central_transfers(lines):
    """Tighten the central triangle and Китай-город on their existing tracks."""
    lookup = {line['id']: line for line in lines}
    stations = {key: {s['label']: s for s in lookup[key]['stations']}
                for key in ('1', '6', '7', '10')}
    sretensky = stations['10']['Сретенский бульвар']
    segment = lookup['10']['geometry']['cubic_segments'][10]
    # This segment is straight; slide toward Трубная by 27 horizontal units.
    t = (sretensky['x']-27-segment[0][0])/(segment[-1][0]-segment[0][0])
    move_station(sretensky, lerp(segment[0], segment[-1], t), sretensky['route_fraction'])
    sretensky.update(text_x=1290, text_y=838, anchor='start', leader=[])
    stations['6']['Тургеневская'].update(text_x=1205, text_y=820, anchor='end', leader=[])
    chistye = stations['1']['Чистые пруды']
    chistye.update(text_x=1210, text_y=858, anchor='end',
                   leader=[[chistye['x'], chistye['y']], [1216, 850]])

    city = stations['6']['Китай-город']
    tretyakov = stations['6']['Третьяковская']
    move_station(city, lerp([city['x'], city['y']], [tretyakov['x'], tretyakov['y']], .13),
                 city['route_fraction'])
    stations['7']['Китай-город'].update(text_x=1415, text_y=1117, anchor='start', leader=[])
    for line_id, station in (('6', city), ('10', sretensky)):
        point = [station['x'], station['y']]
        line = lookup[line_id]
        distances = cumulative(line['points'])
        progress = project(line['points'], point)[1]
        index = bisect.bisect_right(distances, progress)
        line['points'].insert(index, point)
        line['points'] = [[round(v, 3) for v in p] for p in line['points']]
        for key in ('x', 'y', 'text_x', 'text_y'):
            station[key] = round(station[key], 3)
        line['geometry'].setdefault('compact_station_hubs', []).append(station['id'])


def compact_pushkinskaya_triangle(lines):
    """Slide three markers along their existing tracks into a compact triangle."""
    routes = {line['id']: line for line in lines}
    placements = (
        ('2', 'Тверская', 1050, 1030, 986, 'end'),
        ('7', 'Пушкинская', 1042, 997, 942, 'end'),
        ('9', 'Чеховская', 943, 1085, 939, 'start'),
    )
    for line_id, name, coordinate, text_x, text_y, anchor in placements:
        route = routes[line_id]
        station = next(s for s in route['stations'] if s['label'] == name)
        if line_id == '9':
            segment = route['geometry']['cubic_segments'][3]
            # The curve descending from Цветной бульвар is monotone in y.
            lo, hi = 0., 1.
            for _ in range(40):
                mid = (lo + hi) / 2
                if cubic_at(segment, mid)[1] < coordinate:
                    lo = mid
                else:
                    hi = mid
            point = [round(v, 3) for v in cubic_at(segment, (lo + hi) / 2)]
            # Include the exact marker in the polyline sampled for JSON.
            index = bisect.bisect_right([p[1] for p in route['points']], point[1])
            route['points'].insert(index, point)
        else:
            a, b = next((a, b) for a, b in zip(route['points'], route['points'][1:])
                        if a[0] <= coordinate < b[0])
            point = [round(v, 3) for v in lerp(a, b, (coordinate - a[0]) / (b[0] - a[0]))]
        move_station(station, point, station['route_fraction'])
        station.update(text_x=text_x, text_y=text_y, anchor=anchor, leader=[])


def compact_taganskaya_triangle(lines):
    """Place both Таганская markers and Марксистская on a small triangle."""
    routes = {line['id']: line for line in lines}
    ring, purple, yellow = [routes[line_id] for line_id in ('5', '7', '8')]
    ring_station = next(s for s in ring['stations'] if s['label'] == 'Таганская')
    angle = 33.5
    direction = [math.cos(math.radians(angle)), math.sin(math.radians(angle))]
    x, y = [round(center + ring['radius'] * component, 3)
            for center, component in zip(ring['center'], direction)]
    ring_station.update(x=x, y=y, angle_degrees=angle, text_x=1488, text_y=1338,
                        anchor='middle', leader=[])

    purple_station = next(s for s in purple['stations'] if s['label'] == 'Таганская')
    a, b = next((a, b) for a, b in zip(purple['points'], purple['points'][1:])
                if a[0] <= 1486 < b[0])
    fraction = (1486 - a[0]) / (b[0] - a[0])
    point = [round(v, 3) for v in lerp(a, b, fraction)]
    move_station(purple_station, point, purple_station['route_fraction'])
    mark = next(s for s in yellow['stations'] if s['label'] == 'Марксистская')
    move_station(mark, [1461, yellow['points'][-1][1]], mark['route_fraction'])
    mark.update(text_x=1447, text_y=1248, anchor='end', leader=[])


def compact_kurskaya_triangle(lines):
    """Bring the two Курская markers and Чкаловская together on their tracks."""
    routes = {line['id']: line for line in lines}
    blue, ring, green = [routes[line_id] for line_id in ('3', '5', '10')]
    kurskaya_ring = next(s for s in ring['stations'] if s['label'] == 'Курская')
    angle = 351.5
    direction = [math.cos(math.radians(angle)), math.sin(math.radians(angle))]
    x, y = [round(center + ring['radius'] * component, 3)
            for center, component in zip(ring['center'], direction)]
    kurskaya_ring.update(x=x, y=y, angle_degrees=angle, text_x=1552, text_y=978,
                         anchor='start', leader=[])

    kurskaya_blue = next(s for s in blue['stations'] if s['label'] == 'Курская')
    blue_x = 1521.5
    a, b = next((a, b) for a, b in zip(blue['points'], blue['points'][1:])
                if a[0] <= blue_x < b[0])
    point = [round(v, 3) for v in lerp(a, b, (blue_x - a[0]) / (b[0] - a[0]))]
    move_station(kurskaya_blue, point, kurskaya_blue['route_fraction'])

    chkalovskaya = next(s for s in green['stations'] if s['label'] == 'Чкаловская')
    # Чкаловская stays on the straight run from Сретенский бульвар.
    a, _, _, b = green['geometry']['cubic_segments'][10]
    point = [round(v, 3) for v in lerp(a, b, (1511 - a[0]) / (b[0] - a[0]))]
    move_station(chkalovskaya, point, chkalovskaya['route_fraction'])
    chkalovskaya.update(text_x=1508, text_y=1014, anchor='end', leader=[])


def compact_tretyakovskaya_triangle(lines):
    """Bring the line 8 terminal closer to the two other markers."""
    routes = {line['id']: line for line in lines}
    green, orange, yellow = [routes[line_id] for line_id in ('2', '6', '8')]
    novokuznetskaya = next(s for s in green['stations'] if s['label'] == 'Новокузнецкая')
    tretyakov_orange = next(s for s in orange['stations'] if s['label'] == 'Третьяковская')
    tretyakov_yellow = next(s for s in yellow['stations'] if s['label'] == 'Третьяковская')

    for route, station, neighbor_offset, x in (
        (green, novokuznetskaya, -1, 1280),
        (orange, tretyakov_orange, 1, 1256),
    ):
        original = [station['x'], station['y']]
        index = route['points'].index(original)
        neighbor = route['points'][index + neighbor_offset]
        fraction = (x - original[0]) / (neighbor[0] - original[0])
        point = [round(v, 3) for v in lerp(original, neighbor, fraction)]
        move_station(station, point, station['route_fraction'])

    terminal = [1281, yellow['points'][-1][1]]
    yellow['points'][-1] = terminal
    move_station(tretyakov_yellow, terminal, tretyakov_yellow['route_fraction'])
    tretyakov_orange.update(text_x=1248, text_y=1247, anchor='end', leader=[])
    novokuznetskaya.update(text_x=1298, text_y=1287, anchor='start', leader=[])


def align_teatralnaya_transfers(lines):
    """Stack the three markers with two links as short as the central triangles."""
    routes = {line['id']: line for line in lines}
    red, green, blue = [routes[line_id] for line_id in ('1', '2', '3')]
    okhotny = next(s for s in red['stations'] if s['label'] == 'Охотный ряд')
    teatralnaya = next(s for s in green['stations'] if s['label'] == 'Театральная')
    revolyutsii = next(s for s in blue['stations'] if s['label'] == 'Площадь Революции')
    red_point, green_point, blue_point = ([s['x'], s['y']]
                                           for s in (okhotny, teatralnaya, revolyutsii))
    transfer_gap = 25
    x = 1208

    blue_index = blue['points'].index(blue_point)
    a = blue['points'][blue_index - 1]
    y = lerp(a, blue_point, (x - a[0]) / (blue_point[0] - a[0]))[1]
    lubyanka = next(s for s in red['stations'] if s['label'] == 'Лубянка')
    green_entry = lerp(green['points'][green['points'].index(green_point) - 1], green_point, .75)
    for route, station, original, target_y, entry, exit_fraction in (
        (red, okhotny, red_point, y - 2 * transfer_gap, [lubyanka['x'], lubyanka['y']], .7),
        (green, teatralnaya, green_point, y - transfer_gap, green_entry, .5),
    ):
        index = route['points'].index(original)
        departure = lerp(original, route['points'][index + 1], exit_fraction)
        point = [x, round(target_y, 3)]
        route['points'][index:index + 1] = [
            [round(v, 3) for v in p] for p in (entry, point, departure)]
        move_station(station, point, station['route_fraction'])
    move_station(revolyutsii, [x, round(y, 3)], revolyutsii['route_fraction'])

    okhotny.update(text_x=1222, text_y=1085, anchor='start', leader=[])
    teatralnaya.update(text_x=1227, text_y=1131, anchor='start', leader=[])
    revolyutsii.update(text_x=1182, text_y=1177, anchor='middle', leader=[])


def compact_dobryninskaya_transfer(lines):
    """Slide Добрынинская along the ring toward Серпуховская."""
    routes = {line['id']: line for line in lines}
    ring = routes['5']
    dobryninskaya = next(s for s in ring['stations'] if s['label'] == 'Добрынинская')
    serpukhovskaya = next(s for s in routes['9']['stations'] if s['label'] == 'Серпуховская')

    center_x, center_y = ring['center']
    radius = ring['radius']
    x = round(serpukhovskaya['x'] + 25, 3)
    angle = math.acos((x - center_x) / radius)
    y = round(center_y + radius * math.sin(angle), 3)
    dobryninskaya.update(x=x, y=y, angle_degrees=round(math.degrees(angle), 6),
                         text_x=1120, text_y=1503, anchor='start', leader=[])
    serpukhovskaya.update(text_x=1095, text_y=1454, anchor='start', leader=[])


def compact_lubyanka_transfer(lines):
    """Bring Лубянка and Кузнецкий Мост together on their existing tracks."""
    routes = {line['id']: line for line in lines}
    red, purple = routes['1'], routes['7']
    lubyanka = next(s for s in red['stations'] if s['label'] == 'Лубянка')
    kuznetsky = next(s for s in purple['stations'] if s['label'] == 'Кузнецкий Мост')

    index = red['points'].index([lubyanka['x'], lubyanka['y']])
    a, b = red['points'][index:index + 2]
    y = 966
    point = [round(v, 3) for v in lerp(a, b, (y - a[1]) / (b[1] - a[1]))]
    move_station(lubyanka, point, lubyanka['route_fraction'])

    index = purple['points'].index([kuznetsky['x'], kuznetsky['y']])
    a, b = purple['points'][index - 1:index + 1]
    x = 1228
    point = [round(v, 3) for v in lerp(a, b, (x - a[0]) / (b[0] - a[0]))]
    move_station(kuznetsky, point, kuznetsky['route_fraction'])

    lubyanka.update(text_x=1199, text_y=998, anchor='end', leader=[])
    kuznetsky.update(text_x=1218, text_y=945, anchor='start', leader=[])


def compact_belorusskaya_transfer(lines):
    """Bring the line 2 marker closer to the ring and align their shared label."""
    routes = {line['id']: line for line in lines}
    green = routes['2']
    green_station = next(s for s in green['stations'] if s['label'] == 'Белорусская')
    ring_station = next(s for s in routes['5']['stations'] if s['label'] == 'Белорусская')
    index = green['points'].index([green_station['x'], green_station['y']])
    a, b = green['points'][index:index + 2]
    x = 785
    point = [round(v, 3) for v in lerp(a, b, (x - a[0]) / (b[0] - a[0]))]
    move_station(green_station, point, green_station['route_fraction'])
    ring_station.update(text_x=769, text_y=720, anchor='end', leader=[])


def reshape_kievskaya_area(lines):
    """Raise the Филёвская bend and shorten the two western ring interchanges."""
    routes = {line['id']: line for line in lines}
    blue, cyan, branch, ring = [routes[key] for key in ('3', '4', '4А', '5')]
    stations = {line['id']: {s['label']: s for s in line['stations']}
                for line in (routes['1'], blue, cyan, ring)}

    # The City branch joins the main track at the line 4 triangle vertex.
    cyan_kiev = [713, 1205]
    blue_kiev = [726, 1227]
    cyan['points'][0] = [350, 1310]
    cyan['points'][3] = [479, 1205]
    approach = cyan['points'][:-2] + [cyan_kiev]
    terminal_x, terminal_y = 1038, 1150
    cyan['path'] = ('M ' + ' L '.join(f'{x} {y}' for x, y in approach)
                    + ' Q 726 1205 736 1195 L 778 1153 Q 787 1144 800 1144'
                    + ' L 940 1144 Q 948 1144 954 1147 Q 960 1150 968 1150'
                    + f' L {terminal_x} {terminal_y}')
    cyan['points'] = [[round(x, 3), round(y, 3)] for x, y in sampled_quadratic_path(cyan['path'])]
    cyan['geometry'].update(model='polyline-with-rounded-kievskaya-bend')
    branch['points'][-1] = cyan_kiev
    blue['points'].insert(blue['points'].index([806.667, 1186.667]), blue_kiev)
    for line_id, name, point in (
        ('3', 'Киевская', blue_kiev), ('4', 'Киевская', cyan_kiev),
        ('4', 'Смоленская', [800, 1144]), ('4', 'Арбатская', [932, 1144]),
    ):
        station = stations[line_id][name]
        move_station(station, point, station['route_fraction'])

    for name, angle in (('Киевская', 155.1), ('Парк культуры', 139.8)):
        radians = math.radians(angle)
        x, y = [round(c + ring['radius'] * d, 3) for c, d in
                zip(ring['center'], (math.cos(radians), math.sin(radians)))]
        stations['5'][name].update(x=x, y=y, angle_degrees=angle)

    for line_id, name, x, y, anchor in (
        ('5', 'Киевская', 739, 1247, 'start'),
        ('4', 'Студенческая', 613, 1233, 'middle'),
        ('4', 'Смоленская', 790, 1129, 'middle'),
        ('3', 'Смоленская', 872, 1208, 'middle'),
        ('4', 'Арбатская', 922, 1166, 'end'),
        ('1', 'Парк культуры', 803, 1360, 'start'),
    ):
        stations[line_id][name].update(text_x=x, text_y=y, anchor=anchor, leader=[])


def bend_line_one_north(lines):
    """Turn the northern terminal upright, matching the reference's orientation."""
    line = next(line for line in lines if line['id'] == '1')
    stations = {s['label']: s for s in line['stations']}
    positions = {'Бульвар Рокоссовского':[1784, 415], 'Черкизовская':[1784, 476],
                 'Преображенская площадь':[1660, 500], 'Сокольники':[1561.616, 520]}
    for name, point in positions.items():
        move_station(stations[name], point, stations[name]['route_fraction'])
    stations['Бульвар Рокоссовского'].update(text_x=1880, text_y=370, anchor='end', leader=[])
    stations['Черкизовская'].update(text_x=1758, text_y=454, anchor='end',
        leader=[[1784, 476], [1763, 456]])
    stations['Преображенская площадь'].update(text_x=1638, text_y=477, anchor='end', leader=[])
    stations['Сокольники'].update(text_x=1520, text_y=540, anchor='end', leader=[])
    line['points'] = list(positions.values()) + [[s['x'], s['y']] for s in
        (stations['Красносельская'], stations['Комсомольская'])] + line['points'][1:]
    line['badge_position'] = [1840, 409]
    line['geometry']['local_refinement'] = 'vertical-northern-terminal-parallel-to-line-15'
    mcc = next(line for line in lines if line['id'] == '14')
    mcc_stations = {s['label']: s for s in mcc['stations']}
    segments = mcc['geometry']['cubic_segments']
    # Spread the two markers along the existing ring and keep them on
    # opposite sides of the crossing with the line 1 stem.
    for name, fraction in (('Бульвар Рокоссовского', .8809), ('Локомотив', .89315)):
        station = mcc_stations[name]
        move_station(station, [round(v, 3) for v in spline_at(segments, fraction)], fraction)
    mcc_stations['Белокаменная'].update(text_x=1652, text_y=372, anchor='end', leader=[])
    lokomotiv = mcc_stations['Локомотив']
    lokomotiv.update(text_x=1790, text_y=441, anchor='start',
                     leader=[[lokomotiv['x'], lokomotiv['y']], [lokomotiv['x'], 447]])
    parameters = sorted({i / 1024 for i in range(1025)} |
                        {s['route_fraction'] for s in mcc['stations']})
    mcc['points'] = [[round(v, 3) for v in spline_at(segments, t)] for t in parameters]


def expand_southern_band(lines):
    """Add room below MCC, with C2 ring geometry and ordered station labels."""
    def height(y):
        return y + 2 * max(0, min(85, y - 1755))
    def transform(point):
        return [point[0], height(point[1])]
    def transform_polyline(points):
        result = [transform(points[0])]
        for a, b in zip(points, points[1:]):
            parameters = [0, 1]
            if a[1] != b[1]:
                parameters += [(y-a[1])/(b[1]-a[1]) for y in (1755, 1840)
                               if min(a[1], b[1]) < y < max(a[1], b[1])]
            result += [transform(lerp(a, b, t)) for t in sorted(parameters)[1:]]
        return result
    for line in lines:
        if line['id'] == '11':
            # Subdivide the existing periodic spline exactly before moving
            # its control vertices. Local support limits the transition to
            # the southern band while preserving C2 joins around the ring.
            subdivided = line['geometry']['cubic_segments']
            for _ in range(3):
                subdivided = [part for segment in subdivided for part in split_cubic(segment)]
            controls = [[2*s[1][d]-s[2][d] for d in (0, 1)] for s in subdivided]
            controls = [transform(p) for p in controls]
            segments = []
            for i in range(len(controls)):
                a, b, c, d = [controls[k % len(controls)] for k in (i-1, i, i+1, i+2)]
                segments.append([
                    [(a[k]+4*b[k]+c[k])/6 for k in (0, 1)],
                    [(4*b[k]+2*c[k])/6 for k in (0, 1)],
                    [(2*b[k]+4*c[k])/6 for k in (0, 1)],
                    [(b[k]+4*c[k]+d[k])/6 for k in (0, 1)]])
            line['geometry']['cubic_segments'] = segments
            line['path'] = cubic_path(segments) + ' Z'
            for station in line['stations']:
                move_station(station, spline_at(segments, station['route_fraction']), station['route_fraction'])
            parameters = sorted({i/2048 for i in range(2049)} |
                                {s['route_fraction'] for s in line['stations']})
            line['points'] = [spline_at(segments, t) for t in parameters]
            line['points'][-1] = line['points'][0][:]
        elif line['id'] not in {'5', '14'}:
            if line.get('path'):
                segments = []
                for original in line['geometry']['cubic_segments']:
                    remaining = original
                    # Only the monotone, straight southern trunk crosses
                    # these boundaries; the earlier rounded areas stay fixed.
                    for boundary in (1755, 1840):
                        if remaining[0][1] < boundary < remaining[-1][1]:
                            lo, hi = 0., 1.
                            for _ in range(50):
                                mid = (lo+hi)/2
                                if cubic_at(remaining, mid)[1] < boundary:
                                    lo = mid
                                else:
                                    hi = mid
                            part, remaining = split_cubic(remaining, (lo+hi)/2)
                            segments.append([transform(p) for p in part])
                    segments.append([transform(p) for p in remaining])
                line['geometry']['cubic_segments'] = segments
                line['path'] = cubic_path(segments)
            line['points'] = transform_polyline(line['points'])
            for station in line['stations']:
                move_station(station, transform([station['x'], station['y']]), station.get('route_fraction', 0))
        if line.get('points'):
            line['points'] = [[round(v, 3) for v in p] for p in line['points']]
        for station in line['stations']:
            for key in ('x', 'y', 'text_x', 'text_y'):
                station[key] = round(station[key], 3)
            if station.get('leader'):
                station['leader'] = [[round(v, 3) for v in p] for p in station['leader']]

    lookup = {line['id']: line for line in lines}
    vorontsov = next(s for s in lookup['11']['stations'] if s['label'] == 'Воронцовская')
    southern_heights = {'Академическая':1785, 'Профсоюзная':1845,
                        'Новые Черёмушки':1905, 'Калужская':vorontsov['y'],
                        'Беляево':2030, 'Коньково':2078, 'Тёплый Стан':2126,
                        'Ясенево':2174, 'Новоясеневская':2220}
    for station in lookup['6']['stations']:
        if station['label'] not in southern_heights:
            continue
        move_station(station, [station['x'], southern_heights[station['label']]], station['route_fraction'])
        station.update(text_x=898.333, text_y=station['y']+6, anchor='start', leader=[])
        if station['label'] in {'Калужская', 'Новоясеневская'}:
            station.update(text_x=825, anchor='end')
    lookup['6']['points'][-1][1] = southern_heights['Новоясеневская']
    # Short, direct captions instead of detached captions among adjacent stops.
    for station in lookup['9']['stations']:
        if station['y'] > 1755:
            station.update(text_x=station['x']+38, text_y=station['y']+6, anchor='start', leader=[])
            if station['label'] == 'Нахимовский проспект':
                station['text_y'] = station['y']-8
            elif station['label'] == 'Севастопольская':
                station.update(text_x=station['x']+38, text_y=station['y']+33)
    for station in lookup['11']['stations']:
        if station['label'] == 'Воронцовская':
            station.update(text_x=905, text_y=station['y']-14, anchor='start', leader=[])
        elif station['label'] == 'Зюзино':
            station.update(text_x=station['x'], text_y=station['y']+32, anchor='middle', leader=[])
        elif station['label'] == 'Каховская':
            station.update(text_x=station['x']+38, text_y=station['y']+6, anchor='start', leader=[])
    shabolov = next(s for s in lookup['6']['stations'] if s['label'] == 'Шаболовская')
    shabolov['leader'] = []


def round_trubnaya_hub(lines):
    """Round the two central green bends and move their transfer pair together."""
    lookup = {line['id']: line for line in lines}
    green, gray = lookup['10'], lookup['9']
    segments = green['geometry']['cubic_segments']
    start, corner = segments[6][0], segments[6][-1]
    second, end = segments[8][0], segments[8][-1]
    def straight(a, b):
        return [a, lerp(a, b, 1/3), lerp(a, b, 2/3), b]
    def quadratic(a, control, b):
        return [a, lerp(a, control, 2/3), lerp(b, control, 2/3), b]
    entry = [corner[0] + 80, corner[1] - 80]
    exit = [corner[0] + 80, corner[1]]
    entry2 = [second[0] - 35, second[1]]
    exit2 = lerp(second, end, 35 / math.dist(second, end))
    curve = quadratic(entry, corner, exit)
    curve2 = quadratic(entry2, second, exit2)
    trubnaya = next(s for s in green['stations'] if s['label'] == 'Трубная')
    old = [trubnaya['x'], trubnaya['y']]
    moved = cubic_at(curve, .8)
    delta = [moved[d] - old[d] for d in (0, 1)]
    move_station(trubnaya, moved, trubnaya['route_fraction'])
    original = green['points']
    distances = cumulative(original)
    first_cut, last_cut = [project(original, p)[1] for p in (start, exit2)]
    green['points'] = ([p for p, distance in zip(original, distances) if distance <= first_cut] +
                       [start, entry] + [cubic_at(curve, t) for t in sorted({i/64 for i in range(65)} | {.8})] +
                       [entry2] + [cubic_at(curve2, i/64) for i in range(65)] +
                       [p for p, distance in zip(original, distances) if distance >= last_cut])
    updated = segments[:6] + [straight(start, entry), curve, straight(exit, entry2),
                              curve2, straight(exit2, end)] + segments[9:]
    green['geometry'].update(model='rounded-north-and-central-trunk', cubic_segments=updated,
                             central_curves=[curve, curve2], central_curve_indices=[7, 9],
                             trubnaya_curve_parameter=.8)
    green['path'] = cubic_path(updated)

    # A gentle gray approach accommodates the moved marker while preserving
    # Менделеевская, Чеховская and the original routes on either side.
    tsvetnoy = next(s for s in gray['stations'] if s['label'] == 'Цветной бульвар')
    move_station(tsvetnoy, [tsvetnoy['x'] + delta[0], tsvetnoy['y'] + delta[1]],
                 tsvetnoy['route_fraction'])
    a, b = gray['points'][2:4]
    marker = [tsvetnoy['x'], tsvetnoy['y']]
    gray_curves = [[a, [a[0]+24, a[1]+58], [marker[0]-12.5, marker[1]-50], marker],
                   [marker, [marker[0]+12.5, marker[1]+50], [b[0]-1.5, b[1]-45], b]]
    gray_segments = ([straight(p, q) for p, q in zip(gray['points'][:2], gray['points'][1:3])] +
                     gray_curves + [straight(gray['points'][3], gray['points'][4])])
    gray['points'] = (gray['points'][:2] +
                      [cubic_at(segment, i/64) for segment in gray_curves for i in range(65)] +
                      gray['points'][4:])
    gray['path'] = cubic_path(gray_segments)
    gray['geometry'].update(model='straight-polyline-with-curved-central-approach',
                            cubic_segments=gray_segments, central_curves=gray_curves)
    for line in (green, gray):
        line['points'] = [[round(v, 3) for v in p] for p in line['points']]
        for station in line['stations']:
            for key in ('x', 'y', 'text_x', 'text_y'):
                station[key] = round(station[key], 3)


def round_line_ten_north(line):
    """Round the northern approach and hook, keeping its interchange anchors.

    Each curve carries an interval of the previous polyline's distance. This
    preserves station order without ambiguous nearest-point reassignment on
    the return side of the hook. The rest of the route stays exactly fixed.
    """
    points = line['points']
    distances = cumulative(points)
    a, corner, east, turn, mary = points[:5]
    entry = [a[0], corner[1] - 50]
    likhobory = next(s for s in line['stations'] if s['label'] == 'Верхние Лихоборы')
    exit = [likhobory['x'], likhobory['y']]
    cap_start = lerp(corner, east, (mary[0] - corner[0]) / (east[0] - corner[0]))
    butyrskaya = next(s for s in line['stations'] if s['label'] == 'Бутырская')
    apex = [east[0], butyrskaya['y']]
    # Straight pieces also use cubic controls, making one consistent native
    # path and allowing exact marker parameters in the exported samples.
    def straight(p, q):
        return [p, lerp(p, q, 1 / 3), lerp(p, q, 2 / 3), q]
    def quadratic(p, control, q):
        return [p, lerp(p, control, 2 / 3), lerp(q, control, 2 / 3), q]
    cuts = [0, project(points, entry)[1], project(points, exit)[1],
            project(points, cap_start)[1], project(points, apex)[1], distances[4]]
    segments = [straight(a, entry), quadratic(entry, corner, exit),
                straight(exit, cap_start),
                [cap_start, [1260, cap_start[1] + (1260 - cap_start[0]) *
                             (east[1] - corner[1]) / (east[0] - corner[0])],
                 [east[0], 340], apex],
                [apex, [east[0], 410], [mary[0], 380], mary]]
    for i in range(4, len(points) - 1):
        segments.append(straight(points[i], points[i + 1]))
        cuts.append(distances[i + 1])
    parameters = [set(k / 64 for k in range(65)) if i in {1, 3, 4} else {0.0, 1.0}
                  for i in range(len(segments))]
    def evaluate(segment, t):
        weights = [(1-t)**3, 3*(1-t)**2*t, 3*(1-t)*t*t, t**3]
        return [sum(w*p[d] for w, p in zip(weights, segment)) for d in (0, 1)]
    for station in line['stations']:
        distance = project(points, [station['x'], station['y']])[1]
        i = max(0, min(len(segments) - 1, bisect.bisect_right(cuts, distance) - 1))
        t = (distance - cuts[i]) / (cuts[i + 1] - cuts[i])
        parameters[i].add(t)
        # No rounding drift outside the edited northern interval.
        if distance < distances[4]:
            move_station(station, evaluate(segments[i], t), station['route_fraction'])
    line['points'] = [evaluate(segment, t) for segment, values in zip(segments, parameters)
                      for t in sorted(values)]
    fmt = lambda p: ' '.join(f'{v:.3f}' for v in p)
    line['path'] = 'M ' + fmt(segments[0][0]) + ' ' + ' '.join(
        'C ' + ' '.join(fmt(p) for p in segment[1:]) for segment in segments)
    line['geometry'].update(model='rounded-north-straight-trunk', cubic_segments=segments,
                            northern_curve_end=mary)


def reshape_city_hub(lines):
    """Keep the Москва-Сити walking link clear of the line 17 approach."""
    lookup = {line['id']: line for line in lines}
    branch, mcc, rublevo = [lookup[key] for key in ('4А', '14', '17')]
    terminal, business = branch['stations']
    y = business['y']
    # The branch starts on its horizontal approach, with no downward spur.
    move_station(terminal, [terminal['x'], y], terminal['route_fraction'])
    terminal.update(text_x=480, text_y=985, anchor='end', leader=[])
    branch['points'] = [[terminal['x'], y]] + branch['points'][2:]
    branch['geometry']['local_refinement'] = 'straight-city-terminal'

    # Move the MCC marker along the existing smooth ring, preserving both
    # its contour and the station order between Кутузовская and Шелепиха.
    city = next(s for s in mcc['stations'] if s['label'] == 'Москва-Сити')
    neighbors = {s['label']: s for s in mcc['stations']}
    lo, hi = [neighbors[name]['route_fraction'] for name in ('Кутузовская', 'Шелепиха')]
    segments = mcc['geometry']['cubic_segments']
    for _ in range(60):
        mid = (lo + hi) / 2
        if spline_at(segments, mid)[1] > y:
            lo = mid
        else:
            hi = mid
    fraction = (lo + hi) / 2
    move_station(city, spline_at(segments, fraction), fraction)
    parameters = sorted({i / 1024 for i in range(1025)} |
                        {s['route_fraction'] for s in mcc['stations']})
    mcc['points'] = [spline_at(segments, t) for t in parameters]
    mcc['points'][-1] = mcc['points'][0][:]

    # Approach Деловой центр above the walking link rather than across it.
    shelepikha = next(s for s in rublevo['stations'] if s['label'] == 'Шелепиха')
    end = rublevo['stations'][-1]
    move_station(end, [end['x'], 960], end['route_fraction'])
    rublevo['points'] = rublevo['points'][:2] + [
        [shelepikha['x'], shelepikha['y']], [400, 920], [470, 950], [end['x'], end['y']]]
    rublevo['geometry']['local_refinement'] = 'city-approach-above-walking-transfer'
    for line in (branch, mcc, rublevo):
        line['points'] = [[round(v, 3) for v in p] for p in line['points']]
        for station in line['stations']:
            for key in ('x', 'y', 'text_x', 'text_y'):
                station[key] = round(station[key], 3)
            if station.get('leader'):
                station['leader'] = [[round(v, 3) for v in p] for p in station['leader']]


def polish_interchanges(lines):
    """Place markers on their own approaches, preserving the shared tracks."""
    routes = {line['id']: line for line in lines}
    stations = {(line['id'], s['label']): s for line in lines for s in line['stations']}

    def place(key, point):
        station = stations[key]
        move_station(station, [round(v, 3) for v in point], station['route_fraction'])

    # Endpoints and bends that must move together with their stations.
    for line_id, name, index, point in (
        ('4', 'Кунцевская', 0, [350, 1310]),
        ('4', 'Александровский сад', -1, [1038, 1150]),
        ('4А', 'Москва-Сити', 0, [467, 1003.333]),
        ('15', 'Нижегородская', 0, [1874, 1223.333]),
        ('17', 'Народное Ополчение', 1, [362, 644]),
        ('17', 'Деловой центр', -1, [560, 967]),
    ):
        routes[line_id]['points'][index] = point
        place((line_id, name), point)
    routes['4']['badge_position'] = [306, 1345]
    routes['15']['badge_position'] = [1920, 1190]
    routes['10']['badge_position'] = [775, 130]
    routes['7']['points'][1:1] = [[420, 430], [439, 465]]
    routes['12']['points'][1] = [1077, 2245]
    october = stations['5', 'Октябрьская']
    angle = math.radians(107)
    october.update(x=round(1100 + 440 * math.cos(angle), 3),
                   y=round(1040 + 440 * math.sin(angle), 3), angle_degrees=107)
    # Project onto the edited polylines, including the sampled ring curves.
    for line_id, name, x, y in (
        ('1', 'Библиотека имени Ленина', 1053, 1171),
        ('1', 'Проспект Вернадского', 570, 1745),
        ('1', 'Спортивная', 590, 1591),
        ('1', 'Воробьёвы горы', 582, 1614),
        ('2', 'Динамо', 620, 435), ('2', 'Войковская', 620, 298),
        ('3', 'Кунцевская', 360, 1290), ('11', 'Кунцевская', 340, 1280), ('3', 'Электрозаводская', 1727, 638),
        ('3', 'Партизанская', 1860, 490), ('3', 'Арбатская', 1033, 1166),
        ('4', 'Пионерская', 373, 1226), ('4', 'Филёвский парк', 377, 1155),
        ('4', 'Кутузовская', 480, 1205),
        ('6', 'Октябрьская', 981, 1480),
        ('7', 'Октябрьское Поле', 439, 465), ('7', 'Полежаевская', 424, 530), ('7', 'Текстильщики', 1803, 1520),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('7', 'Волгоградский проспект', 1760, 1488),
        ('8А', 'Минская', 564, 1383), ('8А', 'Ломоносовский проспект', 555, 1428),
        ('8', 'Авиамоторная', 1839, 973), ('8', 'Шоссе Энтузиастов', 1949, 717),
        ('10', 'Кожуховская', 1730, 1569),
        ('11', 'Савёловская', 1021, 405), ('11', 'Печатники', 1744, 1576),
        ('11', 'Авиамоторная', 1818, 977), ('11', 'Текстильщики', 1799, 1542),
        ('11', 'Нижегородская', 1848, 1223),
        ('12', 'Улица Старокачаловская', 1075, 2248),
        ('14', 'Панфиловская', 470, 449), ('14', 'Окружная', 999, 249), ('14', 'Нижегородская', 1858, 1245),
        ('14', 'Кутузовская', 448, 1210), ('14', 'Дубровка', 1696, 1525),
        ('14', 'Автозаводская', 1453, 1706), ('14', 'Лужники', 559, 1608),
        ('17', 'Звенигородская', 367, 702),
    ):
        points = routes[line_id]['points']
        distance = project(points, [x, y])[1]
        place((line_id, name), point_at(points, cumulative(points), distance))


def refine_geometry(lines, label_layout_path=None):
    """Straighten final routes; smooth the outer rings; preserve route order."""
    lookup = {line['id']: line for line in lines}
    for line in lines:
        if line['id'] == '5':
            line['geometry'] = dict(revision=REVISION, model='exact-circle')
            continue
        original = line['points']
        distances = cumulative(original)
        station_positions = [project(original, [s['x'], s['y']])[1] for s in line['stations']]
        if line['id'] in {'11', '14'}:
            segments = spline_segments(original)
            fractions = [value / distances[-1] for value in station_positions]
            for station, fraction in zip(line['stations'], fractions):
                move_station(station, spline_at(segments, fraction), fraction)
            parameters = sorted({i / 1024 for i in range(1025)} | set(fractions))
            line['points'] = [spline_at(segments, t) for t in parameters]
            line['points'][-1] = line['points'][0][:]
            fmt = lambda p: ' '.join(f'{v:.3f}' for v in p)
            line['path'] = 'M ' + fmt(segments[0][0]) + ' ' + ' '.join(
                'C ' + ' '.join(fmt(p) for p in segment[1:]) for segment in segments) + ' Z'
            line['geometry'] = dict(revision=REVISION, model='periodic-cubic-bspline',
                                    cubic_segments=segments, original_vertex_count=len(original))
        else:
            protected = []
            if line['id'] == '4':
                kiev = next(s for s in line['stations'] if s['id'] == 'Киевская (4)')
                protected = [min(range(len(original)), key=lambda i: math.dist(original[i], [kiev['x'], kiev['y']]))]
            indices = simplify_indices(original, protected=protected)
            simplified = [original[i][:] for i in indices]
            # The central blue approach must remain below the cyan approach.
            # Snapping this shallow diagonal creates extra crossings.
            points = simplified if line['id'] == '3' else regularize(simplified)
            if line['id'] == '4А':
                kiev = next(s for s in lookup['4']['stations'] if s['id'] == 'Киевская (4)')
                points[-1] = [kiev['x'], kiev['y']]
            for station, distance in zip(line['stations'], station_positions):
                segment = max(0, min(len(indices) - 2,
                                    bisect.bisect_right([distances[i] for i in indices], distance) - 1))
                a, b = [distances[i] for i in indices[segment:segment + 2]]
                point = lerp(points[segment], points[segment + 1], (distance - a) / (b - a) if b > a else 0)
                move_station(station, point, distance / distances[-1])
            line['points'] = points
            line['geometry'] = dict(revision=REVISION, model='straight-polyline',
                                    original_vertex_count=len(original), source_vertex_indices=indices)
        if line['id'] == '10':
            round_line_ten_north(line)
        if line.get('terminal_position'):
            # Keep the finished interchange geometry fixed while separating
            # this outer terminal from the neighboring radial line.
            point = line['terminal_position'][:]
            line['points'][0] = point
            move_station(line['stations'][0], point, 0.0)
        # Stable, compact SVG/JSON output; label positioning is independent.
        line['points'] = [[round(v, 3) for v in p] for p in line['points']]
        for station in line['stations']:
            for key in ('x', 'y', 'text_x', 'text_y'):
                station[key] = round(station[key], 3)
            if station.get('leader'):
                station['leader'] = [[round(v, 3) for v in p] for p in station['leader']]
    round_trubnaya_hub(lines)
    reshape_city_hub(lines)
    if label_layout_path and label_layout_path.exists():
        layout = json.loads(label_layout_path.read_text(encoding='utf-8'))
        if layout['geometry_revision'] != REVISION:
            raise ValueError('Station label layout belongs to another geometry revision')
        for line in lines:
            for station in line['stations']:
                key = f"{line['id']}|{station['id']}"
                if key in layout['stations']:
                    station.update(layout['stations'][key])
    expand_southern_band(lines)
    lower_kashirskaya_hub(lines)
    round_varshavskaya_arc(lines)
    compact_line_sixteen_transfers(lines)
    compact_central_transfers(lines)
    compact_pushkinskaya_triangle(lines)
    compact_taganskaya_triangle(lines)
    compact_kurskaya_triangle(lines)
    compact_tretyakovskaya_triangle(lines)
    align_teatralnaya_transfers(lines)
    compact_dobryninskaya_transfer(lines)
    compact_lubyanka_transfer(lines)
    compact_belorusskaya_transfer(lines)
    reshape_kievskaya_area(lines)
    bend_line_one_north(lines)
    polish_interchanges(lines)
    if label_layout_path and label_layout_path.exists():
        for line in lines:
            for station in line['stations']:
                key = f"{line['id']}|{station['id']}"
                station.update(layout.get('final_labels', {}).get(key, {}))
    return lines
