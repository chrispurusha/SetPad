# SetPad - the page's web server, run a little at a time from Live's own thread. notes §2
#
# Copyright (C) 2026 Chris Turner <chris_purusha@icloud.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# Notes: Docs/design.md - "notes §k" refers there.
import errno
import hmac
import select
import socket
import time
import zlib

from . import card

CLIENTS_MAX = 24
IN_MAX = 8192
LINES_MAX = 256
LINE_LEN = 80
IDLE_S = 30.0
ALIVE_S = 3.0       # the page takes the link for lost after three of these
AGAIN = (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR)


class Client:
    def __init__(self, sock, peer):
        self.sock, self.peer = sock, peer
        self.inn, self.out = b'', b''
        self.events = self.last = False     # a page being told of changes; closed once all is sent
        self.seen = [0, 0]
        self.at = time.monotonic()


class Server:
    def __init__(self, port, key, page, log=print, host=''):
        self.port, self.key, self.page, self.log, self.host = port, key, page, log, host
        self.page_id = zlib.crc32(page)
        self.listener = None
        self.clients, self.lines = [], []
        self.latest, self.version = [None, None], [0, 0]    # the state, the layout

    def start(self):
        """None, or what went wrong"""
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.setblocking(False)
            s.bind((self.host, self.port))
            s.listen(16)
        except OSError as e:
            s.close()
            return 'port %d is taken' % self.port if e.errno == errno.EADDRINUSE else str(e)
        self.port = s.getsockname()[1]
        self.listener = s
        return None

    def stop(self):
        for c in self.clients:
            c.sock.close()
        self.clients = []
        if self.listener is not None:
            self.listener.close()
            self.listener = None

    @property
    def pages(self):
        return sum(c.events for c in self.clients)

    def publish(self, layout, text):
        k = 1 if layout else 0
        if text != self.latest[k]:
            self.latest[k] = text
            self.version[k] += 1

    def take(self):
        lines, self.lines = self.lines, []
        return lines

    def poll(self):
        if self.listener is None:
            return
        socks = [self.listener] + [c.sock for c in self.clients]
        ready = set(select.select(socks, [], [], 0)[0])
        for c in list(self.clients):
            if c.sock in ready and not self._hear(c):
                self._drop(c)
        if self.listener in ready:
            self._welcome()

    def flush(self):
        now = time.monotonic()
        for c in list(self.clients):
            if c.events and not c.out:      # the newest, once it has taken what it was last sent
                for k, name in ((1, 'event: layout\ndata: '), (0, 'data: ')):
                    if c.seen[k] != self.version[k]:
                        c.out += (name + self.latest[k] + '\n\n').encode()
                        c.seen[k] = self.version[k]
                if not c.out and now - c.at > ALIVE_S:
                    c.out = b'event: alive\ndata:\n\n'
            if not self._say(c) or now - c.at > IDLE_S:
                self._drop(c)

    def _drop(self, c):
        c.sock.close()
        if c in self.clients:
            self.clients.remove(c)

    def _welcome(self):
        while True:
            try:
                s, peer = self.listener.accept()
            except OSError:
                return
            if len(self.clients) >= CLIENTS_MAX:
                s.close()
                continue
            s.setblocking(False)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            c = Client(s, peer[0])
            self.clients.append(c)
            if not self._hear(c):           # most have asked already
                self._drop(c)

    def _hear(self, c):
        """False: it has gone"""
        while True:
            try:
                data = c.sock.recv(IN_MAX)
            except OSError as e:
                return e.errno in AGAIN
            if not data:
                return False
            c.at = time.monotonic()
            if c.events:
                continue
            c.inn += data
            if not self._requests(c):
                return False

    def _requests(self, c):
        while not c.events and not c.last and b'\r\n\r\n' in c.inn:
            head, rest = c.inn.split(b'\r\n\r\n', 1)
            rows = head.decode('latin-1').split('\r\n')
            fields = {}
            for r in rows[1:]:
                name, _, value = r.partition(':')
                fields[name.strip().lower()] = value.strip()
            asked = rows[0].split(' ')
            size = fields.get('content-length', '0')
            if len(asked) != 3 or not size.isdigit() or int(size) > IN_MAX:
                self._refuse(c, '400 Bad Request', 'That was not understood.')
                return True
            if len(rest) < int(size):
                break
            body, c.inn = rest[:int(size)], rest[int(size):]
            self._handle(c, asked[0], asked[1], fields, body)
        return len(c.inn) <= 2 * IN_MAX

    def _handle(self, c, method, target, fields, body):
        path, _, query = target.partition('?')
        if path == '/' and not query and method == 'GET' and self._is_here(c, fields):     # notes §3
            self._answer(c, '200 OK', 'text/html; charset=utf-8', card.page(self.port, self.key, self.pages).encode())
        elif not hmac.compare_digest(query.encode(), b'k=' + self.key.encode()):
            self._refuse(c, '403 Forbidden', 'Open the address SetPad gives at http://localhost:%d on the computer.' % self.port)
        elif (method, path) == ('GET', '/'):
            self._answer(c, '200 OK', 'text/html; charset=utf-8', self.page)
        elif (method, path) == ('POST', '/do'):
            room = LINES_MAX - len(self.lines)
            self.lines += [l for l in body.decode('utf-8', 'replace').split('\n') if 0 < len(l) < LINE_LEN][:room]
            self._answer(c, '200 OK', 'text/plain', b'')
        elif (method, path) == ('GET', '/events'):
            c.out += b'HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-store\r\n\r\nretry: 500\n\n'
            c.events = True
        else:
            self._refuse(c, '404 Not Found', 'There is nothing here.')

    def _is_here(self, c, fields):
        return c.peer == '127.0.0.1' and fields.get('host', '') in ('localhost:%d' % self.port, '127.0.0.1:%d' % self.port)

    def _answer(self, c, status, kind, body):
        c.out += ('HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\n'
                  'X-Content-Type-Options: nosniff\r\nX-Frame-Options: DENY\r\n\r\n' % (status, kind, len(body))).encode() + body

    def _refuse(self, c, status, why):
        self._answer(c, status, 'text/plain; charset=utf-8', why.encode())
        c.last = True

    def _say(self, c):
        while c.out:
            try:
                n = c.sock.send(c.out)
            except OSError as e:
                return e.errno in AGAIN
            c.out = c.out[n:]
            c.at = time.monotonic()
        return not c.last
