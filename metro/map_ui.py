"""Local, dependency-free map UI. Run: python3 -m metro.map_ui."""
import errno
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from metro.routing import route
from metro.localization import LINE_NAMES, english_map, english_rows, station_name

ASSETS = Path(__file__).resolve().parent / 'map_assets'


def localized_network():
    network = json.loads((ASSETS / 'stations.json').read_text(encoding='utf-8'))
    for line in network['lines']:
        line['name_en'] = LINE_NAMES[line['name']]
    for station in network['stations']:
        station['label_en'] = station_name(station['label'])
        station['rows_en'] = english_rows(station['label'], station['rows'])
    return network


def english_schematic():
    return english_map((ASSETS / 'moscow-metro-schema.svg').read_text(encoding='utf-8'))


class MapHandler(BaseHTTPRequestHandler):
    def send_content(self, status, content, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        request = urlsplit(self.path)
        files = {'/': ('index.html', 'text/html; charset=utf-8'),
                 '/map.svg': ('moscow-metro-schema.svg', 'image/svg+xml')}
        if request.path in files:
            filename, mime = files[request.path]
            self.send_content(200, (ASSETS / filename).read_bytes(), mime)
        elif request.path == '/map-en.svg':
            self.send_content(200, english_schematic(), 'image/svg+xml')
        elif request.path == '/api/network':
            self.send_content(200, json.dumps(localized_network(), ensure_ascii=False).encode(),
                              'application/json; charset=utf-8')
        elif request.path == '/api/route':
            query = parse_qs(request.query)
            try:
                result = route(query.get('start', [''])[0], query.get('end', [''])[0])
                status = 200
            except ValueError as error:
                result, status = {'error': str(error)}, 400
            self.send_content(status, json.dumps(result, ensure_ascii=False).encode(),
                              'application/json; charset=utf-8')
        else:
            self.send_content(404, b'Not found', 'text/plain')


def create_server(port):
    """Try nearby ports, then let the OS choose one if they are all occupied."""
    if not 0 <= port <= 65535:
        raise ValueError('Порт должен быть от 0 до 65535.')
    candidates = [0] if port == 0 else [*range(port, min(port + 10, 65536)), 0]
    for candidate in candidates:
        try:
            return ThreadingHTTPServer(('127.0.0.1', candidate), MapHandler)
        except OSError as error:
            if error.errno != errno.EADDRINUSE or candidate == 0:
                raise


def infer_map(port: int = 8502):
    """Start the clickable map on localhost (Ctrl+C to stop)."""
    server = create_server(port)
    if port and server.server_port != port:
        print(f'Порт {port} занят. Используем порт {server.server_port}.', flush=True)
    print(f'Карта метро: http://localhost:{server.server_port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    infer_map()
