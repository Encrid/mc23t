# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""proxy takes each request of a program for the network, and answers none.

told      The function gets the address of each request, and gives nothing.
names     The variables of the environment that bring the requests of a program
          to the proxy. near are the machines that the program still reaches.
"""
import http.server
import threading


class Refused(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self):
        self.send_error(500 if self.server.told(self.path) else 502)

    do_CONNECT = do_GET = do_HEAD = do_POST = answer


class Proxy(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, told, near=''):
        super().__init__(('127.0.0.1', 0), Refused)
        self.told, address = told, 'http://127.0.0.1:%d' % self.server_port
        self.names = {'HTTP_PROXY': address, 'HTTPS_PROXY': address, 'ALL_PROXY': address, 'NO_PROXY': near}
        threading.Thread(target=self.serve_forever, daemon=True).start()
