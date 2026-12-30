import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {route} from '../metro/map_assets/routing.js';

const html = readFileSync(process.argv[2], 'utf8');
const graph = JSON.parse(html.match(/^const graph = (.+);$/m)[1]);
const cases = spawnSync('python3', ['-c', `
import json, random
from data_load import load_lines
from metro.routing import route
ids = list(load_lines()[0])
pairs = [('Деловой центр (4А)', 'Кунцевская (4)'), ('Москва-Сити (4А)', 'Александровский сад (4)'), ('Чертановская', 'Каховская'), ('Потапово', 'Потапово')]
pairs += [(b,a) for a,b in pairs]
rng = random.Random(42)
pairs += [tuple(rng.sample(ids, 2)) for _ in range(140)]
print(json.dumps([dict(start=a,end=b,expected=route(a,b)) for a,b in pairs]))
`], {encoding:'utf8',maxBuffer:4*1024*1024});
if (cases.status !== 0) throw Error(cases.stderr);
function compare(actual, expected) {
    assert.ok(Math.abs(actual.minutes - expected.minutes) < 1e-8);
    assert.deepEqual(actual.stations, expected.stations);
    assert.deepEqual(actual.transfers, expected.transfers);
    assert.equal(Boolean(actual.alternative), Boolean(expected.alternative));
    if (actual.alternative) compare(actual.alternative, expected.alternative);
}
const tests = JSON.parse(cases.stdout);
for (const {start,end,expected} of tests) compare(route(start,end,graph), expected);
console.log(`${tests.length} browser routes match Python.`);
