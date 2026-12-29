# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import base64
import hashlib
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading
from pathlib import Path

PREFIX = '/repos/owner/repo'

here = Path(__file__).resolve().parent
answers = json.loads((here / sys.argv[1]).read_text(encoding='utf-8'))
event = here / sys.argv[2]
project = sys.argv[3]
digest = hashlib.sha256((here / 'cla.md').read_bytes()).hexdigest()
if 'signed' in answers:
    record = [dict(one, cla=digest) for one in answers.pop('signed')]
    text = base64.b64encode(json.dumps(record).encode()).decode()
    answers['GET /contents/signatures.json?ref=cla-signatures'] = {'content': text, 'sha': 'v1'}
asked = []


class Answer(http.server.BaseHTTPRequestHandler):
    def answer(self):
        size = int(self.headers.get('Content-Length') or 0)
        body = json.loads(self.rfile.read(size)) if size else {}
        path = self.path[len(PREFIX):] if self.path.startswith(PREFIX) else self.path
        line = '%s %s' % (self.command, path)
        asked.append(line + (' %s: %s' % (body['state'], body['description']) if 'state' in body else ''))
        found = answers.get(line)
        data = json.dumps(found if found is not None else {'message': 'Not Found'}).encode()
        self.send_response(200 if found is not None else 404)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        return None

    do_GET = do_POST = do_PUT = answer


class Server(http.server.ThreadingHTTPServer):
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


server = Server(('127.0.0.1', 0), Answer)
threading.Thread(target=server.serve_forever, daemon=True).start()
env = dict(os.environ, GITHUB_API_URL='http://127.0.0.1:%d' % server.server_address[1],
           GITHUB_REPOSITORY='owner/repo', GITHUB_TOKEN='token', GITHUB_EVENT_PATH=str(event))
done = subprocess.run([sys.executable, project, 'cla'], cwd=here, env=env, capture_output=True, text=True)
server.shutdown()
sys.stdout.write(done.stdout + done.stderr)
for line in asked:
    print('asked: ' + line)
sys.exit(done.returncode)
