#!/usr/bin/env python3
"""Local development server for the Clinic Portal demo. Uses only Python's standard library."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse
import json, sqlite3, os

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / 'clinic_portal.sqlite3'
HOST, PORT = '0.0.0.0', 8000


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute('CREATE TABLE IF NOT EXISTS app_state (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
        db.commit()

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlparse(self.path).path == '/api/state':
            with sqlite3.connect(DB_PATH) as db:
                row = db.execute('SELECT payload FROM app_state WHERE id=1').fetchone()
            self._json(200, json.loads(row[0]) if row else {})
            return
        if urlparse(self.path).path == '/':
            self.path = '/index.html'
        return super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != '/api/state':
            self._json(404, {'error': 'Not found'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if length > 5_000_000:
                self._json(413, {'error': 'Payload too large'})
                return
            payload = json.loads(self.rfile.read(length).decode('utf-8'))
            allowed = {'clinics', 'staff', 'stock', 'checks', 'logs', 'requests', 'transfers', 'equipment', 'handovers', 'usageRecords', 'chatMessages'}
            if not isinstance(payload, dict) or not set(payload).issubset(allowed):
                self._json(400, {'error': 'Invalid state payload'})
                return
            with sqlite3.connect(DB_PATH) as db:
                db.execute('''INSERT INTO app_state(id,payload,updated_at) VALUES(1,?,CURRENT_TIMESTAMP)
                              ON CONFLICT(id) DO UPDATE SET payload=excluded.payload, updated_at=CURRENT_TIMESTAMP''',
                           (json.dumps(payload, ensure_ascii=False),))
                db.commit()
            self._json(200, {'ok': True, 'message': 'Saved to SQLite'})
        except (ValueError, UnicodeDecodeError):
            self._json(400, {'error': 'Invalid JSON'})

    def log_message(self, fmt, *args):
        # Keep the local console readable; standard request logs are still useful.
        super().log_message(fmt, *args)

if __name__ == '__main__':
    init_db()
    print('\nClinic Portal development server')
    print('Open on this computer: http://127.0.0.1:8000')
    try:
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(('8.8.8.8', 80))
        local_ip = sock.getsockname()[0]
        sock.close()
        print(f'Open from devices on the same Wi-Fi: http://{local_ip}:{PORT}')
    except OSError:
        print('Local network address could not be detected; use http://127.0.0.1:8000')
    print('Database: clinic_portal.sqlite3')
    print('Press Ctrl+C to stop.\n')
    try:
        ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print('\nServer stopped.')
