/* Browser implementation of metro/routing.py and metro/algorithms/dejkstra.py. */
const JUNCTION = 'Киевская (4)';
const BRANCH = 'Киевская (4А)';
const CITY = 'Деловой центр (4А)';
const WEST = 'Студенческая (4)';
const FILEVSKAYA = new Set([4, '4А']);
const edgeKey = (a, b) => [a, b].sort().join(':');

function splitJunction(neighbors, weights) {
    neighbors[BRANCH] = [JUNCTION];
    for (const other of [...neighbors[JUNCTION]]) {
        if (other === WEST) continue;
        neighbors[BRANCH].push(other);
        neighbors[other].push(BRANCH);
        weights[edgeKey(BRANCH, other)] = weights[edgeKey(JUNCTION, other)];
        if (other === CITY) {
            neighbors[JUNCTION] = neighbors[JUNCTION].filter(id => id !== other);
            neighbors[other] = neighbors[other].filter(id => id !== JUNCTION);
        }
    }
    neighbors[JUNCTION].push(BRANCH);
}

function findTrip(start, end, lines, sourceNeighbors, sourceWeights) {
    const neighbors = Object.fromEntries(Object.entries(sourceNeighbors).map(([id, stops]) => [id, [...stops]]));
    const weights = {...sourceWeights};
    if (start !== JUNCTION && end !== JUNCTION) splitJunction(neighbors, weights);
    const ids = Object.keys(neighbors);
    const distances = new Map(ids.map(id => [id, Infinity]));
    const previous = new Map();
    const used = new Set();
    distances.set(start, 0);
    let current = start;
    while (current !== undefined) {
        if (current === end) break;
        used.add(current);
        for (const next of neighbors[current]) {
            const weight = weights[edgeKey(current, next)];
            if (!Number.isFinite(weight)) throw new Error('Missing edge weight');
            const distance = distances.get(current) + weight;
            if (distance < distances.get(next)) {
                distances.set(next, distance);
                previous.set(next, current);
            }
        }
        current = undefined;
        let minimum = Infinity;
        for (const id of ids) {
            if (!used.has(id) && distances.get(id) < minimum) {
                current = id;
                minimum = distances.get(id);
            }
        }
    }
    if (!Number.isFinite(distances.get(end))) throw new Error('noRoute');

    const stops = [];
    let minutes = 0;
    for (let id = end; id !== undefined; id = previous.get(id)) {
        stops.push(id);
        if (previous.has(id)) minutes += weights[edgeKey(previous.get(id), id)];
    }
    const stations = [];
    const transfers = [];
    for (const stop of stops.reverse()) {
        const station = stop === BRANCH ? JUNCTION : stop;
        const last = stations.at(-1);
        if (last === station) {
            transfers.push({source: station, destination: station});
            continue;
        }
        const sharedBranch = (last === CITY && station === JUNCTION) || (last === JUNCTION && station === CITY);
        if (last !== undefined && lines[last] !== lines[station] && !sharedBranch) {
            transfers.push({source: last, destination: station});
        }
        stations.push(station);
    }
    return {stations, minutes, transfers};
}

export function route(start, end, {lines, neighbors, weights}) {
    if (!Object.hasOwn(lines, start) || !Object.hasOwn(lines, end)) throw new Error('unsupported');
    if (FILEVSKAYA.has(lines[start]) && FILEVSKAYA.has(lines[end])) {
        const local = Object.fromEntries(Object.entries(neighbors)
            .filter(([id]) => FILEVSKAYA.has(lines[id]))
            .map(([id, stops]) => [id, stops.filter(stop => FILEVSKAYA.has(lines[stop]))]));
        const trip = findTrip(start, end, lines, local, weights);
        const fastest = findTrip(start, end, lines, neighbors, weights);
        if (fastest.minutes < trip.minutes) trip.alternative = fastest;
        return trip;
    }
    return findTrip(start, end, lines, neighbors, weights);
}
