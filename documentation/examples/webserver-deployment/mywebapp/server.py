# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

import functools
import json
import os
import sys

from http.server import HTTPServer, SimpleHTTPRequestHandler


# Serves the static files of a folder and the endpoints /api/hello and /health
class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/api/hello':
            self._send(200, 'application/json', json.dumps({'message': 'Hello from mywebapp'}).encode())
        elif self.path == '/health':
            self._send(200, 'text/plain', b'ok\n')
        else:
            super().do_GET()


    def _send(self, status: int, content_type: str, body: bytes):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.end_headers()
        self.wfile.write(body)


# Usage: mywebapp [folder of the static files]
def main():
    site = sys.argv[1] if len(sys.argv) > 1 else '.'
    port = int(os.environ.get('PORT', '8000'))
    HTTPServer(('', port), functools.partial(Handler, directory=site)).serve_forever()


if __name__ == '__main__':
    main()
