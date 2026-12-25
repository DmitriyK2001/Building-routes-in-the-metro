"""Route over train services while exposing one marker per physical station."""
from data_load import load_lines, load_weights_neibs, resolve_station
from metro.algorithms.dejkstra import dejkstra, path

JUNCTION = 'Киевская (4)'
BRANCH = 'Киевская (4А)'
CITY = 'Деловой центр (4А)'
WEST = 'Студенческая (4)'
FILEVSKAYA = {4, '4А'}


def split_junction(neighbors, weights):
    """Both services run east and serve the same interchanges at Киевская."""
    neighbors[BRANCH] = [JUNCTION]
    for other in neighbors[JUNCTION].copy():
        if other == WEST:
            continue
        neighbors[BRANCH].append(other)
        neighbors[other].append(BRANCH)
        weights[':'.join(sorted((BRANCH, other)))] = weights[':'.join(sorted((JUNCTION, other)))]
        if other == CITY:
            neighbors[JUNCTION].remove(other)
            neighbors[other].remove(JUNCTION)
    neighbors[JUNCTION].append(BRANCH)


def find_trip(start, end, lines, neighbors, weights):
    if JUNCTION not in (start, end):
        split_junction(neighbors, weights)
    distances, previous = dejkstra(start, neighbors, weights)
    if distances[end] >= 1e7:
        raise ValueError('Между этими станциями нет маршрута в текущих данных.')
    stops, minutes = path(previous, end, weights)
    stations, transfers = [], []
    for stop in stops:
        station = JUNCTION if stop == BRANCH else stop
        if stations:
            last = stations[-1]
            if station == last:
                transfers.append(dict(source=station, destination=station))
                continue
            if lines[last] != lines[station] and {last, station} != {CITY, JUNCTION}:
                transfers.append(dict(source=last, destination=station))
        stations.append(station)
    return dict(stations=stations, minutes=minutes, transfers=transfers)


def route(start, end):
    lines, neighbors = load_lines()
    start = resolve_station(start, lines)
    end = resolve_station(end, lines)
    if start not in lines or end not in lines:
        raise ValueError('Выберите станции из доступных линий.')
    weights = load_weights_neibs(neighbors)
    if lines[start] in FILEVSKAYA and lines[end] in FILEVSKAYA:
        local = {a: [b for b in adjacent if lines[b] in FILEVSKAYA]
                 for a, adjacent in neighbors.items() if lines[a] in FILEVSKAYA}
        trip = find_trip(start, end, lines, local, weights)
        fastest = find_trip(start, end, lines, neighbors, weights)
        if fastest['minutes'] < trip['minutes']:
            trip['alternative'] = fastest
        return trip
    return find_trip(start, end, lines, neighbors, weights)
