# SetPad - the script itself: a timer, the page's server and the set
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
import json
import os
import random
import string
import sys

import Live
from _Framework.ControlSurface import ControlSurface

from .live_set import LiveSet
from .server import Server

PORT = 7118
TICK_MS = 30
RETRY_TICKS = 60


def settings_path():
    base = os.environ.get('APPDATA') if sys.platform == 'win32' else os.path.expanduser('~/Library/Application Support')
    return os.path.join(base or os.path.expanduser('~'), 'SetPad', 'settings.json')


def read_settings():
    """The port and the key, made and kept the first time. notes §3"""
    path = settings_path()
    try:
        with open(path) as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {}
    if not isinstance(s, dict):
        s = {}
    if not isinstance(s.get('port'), int):
        s['port'] = PORT
    if not (isinstance(s.get('key'), str) and len(s['key']) >= 16 and s['key'].isalnum()):
        letters = [c for c in string.ascii_lowercase + string.digits if c not in 'ilo01']
        s['key'] = ''.join(random.SystemRandom().choice(letters) for _ in range(16))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            json.dump(s, f, indent=2)
        os.chmod(path, 0o600)
    return s


class SetPad(ControlSurface):
    def __init__(self, c_instance):
        super().__init__(c_instance)
        self._server = self._timer = None
        self._wait = 0
        s = read_settings()
        with open(os.path.join(os.path.dirname(__file__), 'page.html'), 'rb') as f:
            page = f.read()
        self._server = Server(s['port'], s['key'], page, self.log_message)
        self._set = LiveSet(self.song(), self._server, self.log_message)
        self._start()
        self._timer = Live.Base.Timer(callback=self._tick, interval=TICK_MS, repeat=True)
        self._timer.start()

    def _start(self):
        error = self._server.start()
        where = 'http://localhost:%d' % self._server.port
        text = 'SetPad: ' + (error if error else 'open %s on this computer for the iPad\'s code' % where)
        self.log_message(text)
        self.show_message(text)
        self._wait = RETRY_TICKS if error else 0

    def _tick(self):
        if self._wait > 0:      # the port was taken: another go every couple of seconds
            self._wait -= 1
            if self._wait == 0:
                self._start()
            return
        try:
            self._server.poll()
            self._set.tick()
            self._server.flush()
        except Exception as e:  # never out into Live
            self._set.complain('tick', e)

    def disconnect(self):
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        if self._server is not None:
            self._server.stop()
        super().disconnect()
