"""Export the current Python metro planner as a self-contained static website."""
import argparse
import base64
import json
from pathlib import Path
import sys
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data_load import load_lines, load_weights_neibs
from metro.map_ui import ASSETS, english_schematic, localized_network


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f'Expected exactly one occurrence of {old!r} in the map UI')
    return text.replace(old, new, 1)


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    lines, neighbors = load_lines()
    weights = load_weights_neibs(neighbors)
    network = localized_network()
    if {station['id'] for station in network['stations']} != set(lines):
        raise ValueError('Map and routing stations differ; rebuild the map overlay first')
    # Embed the entire tested release in one document so the map and its data
    # always come from the same commit, even during concurrent deployments.
    def js(value):
        return json.dumps(value, ensure_ascii=False).replace('<', '\\u003c')

    def svg_url(content):
        return 'data:image/svg+xml;base64,' + base64.b64encode(content).decode('ascii')

    graph = dict(lines=lines, neighbors=neighbors, weights=weights)
    router = (ASSETS / 'routing.js').read_text(encoding='utf-8').replace('export function route(', 'function route(')
    russian_map = svg_url((ASSETS / 'moscow-metro-schema.svg').read_bytes())
    english_map = svg_url(english_schematic())
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    html = (ASSETS / 'index.html').read_text(encoding='utf-8')
    html = replace_once(html, '<script>', '<script type="module">\n' + router +
        '\nconst graph = ' + js(graph) + ';\nconst releaseNetwork = ' + js(network) +
        ';\nconst releaseMaps = ' + js(dict(en=english_map, ru=russian_map)) + ';')
    html = replace_once(html,
        "const response=await fetch('/api/route?'+new URLSearchParams({start,end}));const result=await response.json();if(requestVersion!==version)return;if(!response.ok){const key=['unsupported','noRoute'].find(key=>messages.ru[key]===result.error);status(key||'routeError',true);return}",
        "const result=route(start,end,graph);if(requestVersion!==version)return;")
    html = replace_once(html, "if(requestVersion===version)status('routeError',true)",
        "if(requestVersion===version)status(['unsupported','noRoute'].includes(error.message)?error.message:'routeError',true)")
    html = replace_once(html,
        "const response=await fetch('/api/network');if(!response.ok)throw Error('network');network=await response.json();",
        "network=releaseNetwork;")
    html = replace_once(html, "language==='en'?'/map-en.svg':'/map.svg'", 'releaseMaps[language]')
    html = replace_once(html, 'href="/map-en.svg"', 'href=""')
    html = replace_once(html, '<meta charset="utf-8">',
        f'<meta charset="utf-8"><meta name="metro-release" content="{revision}">'
        '<meta name="description" content="Plan routes on an interactive bilingual Moscow Metro map with independently estimated travel times.">')
    (output / 'index.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    build(parser.parse_args().output)
