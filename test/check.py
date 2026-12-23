# SetPad - checks away from Live: a made-up set, played over real HTTP. "serve" keeps it open for a browser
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
WORDS = {1: (19, 7), 2: (34, 10), 3: (55, 15), 4: (80, 20), 5: (108, 26)}    # data, correction
import http.client
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..'), HERE]
import fakeLive                                                 # noqa: E402
from SetPad import qr                                           # noqa: E402
from SetPad.live_set import LiveSet, Scale                      # noqa: E402
from SetPad.server import Server                                # noqa: E402

KEY = 'abcdefgh23456789'
bad = 0


def check(what, right, got=''):
    global bad
    bad += not right
    print('%-5s %s %s' % ('ok' if right else 'BAD', what, '' if right else got))


def rig(song, port=0):
    page = open(os.path.join(HERE, '..', 'SetPad', 'page.html'), 'rb').read()
    said = []
    server = Server(port, KEY, page, said.append, '127.0.0.1')
    error = server.start()
    assert not error, error
    live = LiveSet(song, server, said.append)
    ticks = []

    def loop():
        while server.listener:
            a = time.perf_counter()
            server.poll(); live.tick(); server.flush()
            ticks.append(time.perf_counter() - a)
            song.run()
            time.sleep(.03)
    threading.Thread(target=loop, daemon=True).start()
    return server, live, said, ticks


class Page:
    """What the iPad does"""

    def __init__(self, port):
        self.port, self.layout, self.state, self.states = port, None, None, 0
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=8)
        c.request('GET', '/events?k=' + KEY)
        self.r = c.getresponse()
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        kind = None
        for raw in self.r:
            line = raw.decode().rstrip('\n')
            if line.startswith('event: '):
                kind = line[7:]
            elif line.startswith('data: '):
                if kind == 'layout':
                    self.layout = json.loads(line[6:])
                else:
                    self.state = json.loads(line[6:])
                    self.states += 1
            elif not line:
                kind = None

    def ask(self, *lines, wait=.25):
        s = get(self.port, 'POST', '/do?k=' + KEY, '\n'.join(lines))[0]
        time.sleep(wait)
        return s


def get(port, method, path, body=None, **head):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    c.request(method, path, body, head)
    r = c.getresponse()
    return r.status, r.read()


def until(what, limit=8):
    end = time.time() + limit
    while time.time() < end:
        if what():
            return True
        time.sleep(.02)
    return False


def main():
    song = fakeLive.Song()
    server, live, said, ticks = rig(song)
    port = server.port
    check('the page needs the key', get(port, 'GET', '/?k=wrong')[0] == 403 and get(port, 'POST', '/do', 'play')[0] == 403 and not song.is_playing)
    check('the page is served', b'SetPad' in get(port, 'GET', '/?k=' + KEY)[1])
    s, body = get(port, 'GET', '/')
    check('the card is served to this computer', s == 200 and b'<h1>SetPad</h1>' in body, body[:200])
    check('and to no other name for it', get(port, 'GET', '/', Host='evil.example:%d' % port)[0] == 403)
    check('nonsense is refused', get(port, 'GET', '/nothing?k=' + KEY)[0] == 404)
    p = Page(port)
    check('the layout and state arrive', until(lambda: p.layout and p.state), said)
    L = p.layout
    check('every track, return and main', [t['k'] for t in L['tracks']] == ['g'] + ['c'] * 9 + ['g'] + ['c'] * 9 + ['r', 'r', 'm'])
    check('groups hold their tracks', L['tracks'][5]['up'] == 0 and L['tracks'][15]['up'] == 10 and L['tracks'][0]['up'] == -1)
    check('names come whole', L['tracks'][3]['name'] == song.tracks[3].name)
    check('the clips are the set\'s', all(set(map(int, t['slots'])) == {i for i, x in enumerate(q.clip_slots) if x.has_clip or x.controls_other_clips}
                                         for t, q in zip(L['tracks'], song.tracks)))
    t = 4
    full = next(i for i, x in enumerate(song.tracks[t].clip_slots) if x.has_clip)
    empty = next(i for i, x in enumerate(song.tracks[t].clip_slots) if not x.has_clip)
    p.ask('clip %d %d' % (t, full))
    check('a clip waits', p.state['t'][t][1] == full, p.state['t'][t])
    check('then plays', until(lambda: p.state['t'][t][0] == full and p.state['t'][t][1] == -1 and p.state['run']))
    check('its level shows', until(lambda: p.state['t'][t][3] > -30))
    p.ask('clip %d %d' % (t, empty))
    check('an empty slot is never fired', song.tracks[t].clip_slots[empty].fires == 0)
    p.ask('stop %d' % t)
    check('it stops', p.state['t'][t][0] == -1)
    p.ask('scene 5')
    check('a scene waits', p.state['due'] == 5 and p.state['sel'] == 5, p.state)
    check('then plays', until(lambda: p.state['now'] == 5 and p.state['due'] == -1))
    p.ask('vol 4 -6.0', 'vol 22 -12.0', 'pan 4 -0.50', 'send 4 1 -10.0', 'cross 0.25', 'on 4 0')
    n = p.state['t']
    check('volume', abs(song.tracks[4].mixer_device.volume.value - .7) < 1e-6 and n[4][4] == -6.0 and n[22][4] == -12.0, (n[4], n[22]))
    check('pan, crossfader, on', n[4][8] == -.5 and p.state['cross'] == .25 and song.tracks[4].mute and n[4][5] == 0)
    check('sends', n[4][9] == [-70.0, -10.0] and abs(song.tracks[4].mixer_device.sends[1].value - .75) < 1e-6, n[4][9])
    p.ask('vol 4 -80', 'send 4 1 -66.0')
    check('all the way down is off', song.tracks[4].mixer_device.volume.value == 0 and song.tracks[4].mixer_device.sends[1].value == 0)
    p.ask('solo 4'); p.ask('solo 5'); p.ask('arm 6'); p.ask('arm 7')
    check('solo and arm, one at a time', [x.solo for x in song.tracks[3:7]] == [False, False, True, False] and [x.arm for x in song.tracks[5:9]] == [False, False, True, False])
    song.exclusive_solo = False
    p.ask('solo 4')
    check('or together', song.tracks[4].solo and song.tracks[5].solo)
    p.ask('tap', 'click', 'stopall')
    check('tap, click, stop all', song.taps == 1 and song.metronome and all(x.playing_slot_index < 0 for x in song.tracks))
    fires = sum(x.fires for k in song.tracks for x in k.clip_slots)
    p.ask('clip 99 1', 'clip 4 99', 'clip -1 0', 'vol 4 nan', 'vol 4', 'clip 4 0; import os', 'scene 77', 'arm 0', 'solo 22', 'x' * 500, '')
    check('nonsense does nothing', fires == sum(x.fires for k in song.tracks for x in k.clip_slots) and not said, said)
    gone = song.tracks.pop(4)
    was = gone.mixer_device.volume.value
    song.tracks[4].name = 'Moved up'
    check('a removed track is noticed', until(lambda: p.layout['tracks'][4]['name'] == 'Moved up' and len(p.layout['tracks']) == 22))
    p.ask('vol 4 -3')
    check('and its number means the next', gone.mixer_device.volume.value == was and abs(song.tracks[4].mixer_device.volume.value - .775) < 1e-6)
    song.tracks[4].clip_slots[full].clip = fakeLive.Clip(song, 'Fresh', 0xffffff)
    check('a new clip is noticed', until(lambda: p.layout['tracks'][4]['slots'].get(str(full), [''])[0] == 'Fresh'))
    p.ask('play')
    check('stop', not song.is_playing and p.state['now'] == -1)
    scale = Scale(song.master_track.mixer_device.volume)
    check('the fader\'s scale goes both ways', all(abs(scale.to_db(scale.to_value(d)) - d) < .02 for d in [6, 0, -5.55, -18, -25, -40, -44]))
    check('nothing went wrong', not said, said)
    server.stop()

    big = fakeLive.Song(160, 150)
    server, live, said, ticks = rig(big)
    a = time.time()
    p = Page(server.port)
    check('a set of 160 tracks and 150 scenes arrives', until(lambda: p.layout and p.state, 20), said)
    print('      in %.2f s; %d KB of layout, %.1f KB of state' % (time.time() - a, len(json.dumps(p.layout)) / 1000, len(json.dumps(p.state)) / 1000))
    ticks.clear(); states = p.states
    big.scenes[3].fire(); time.sleep(3)
    ticks.sort()
    print('      a tick: %.2f ms in the middle, %.2f at worst; %.0f states a second' % (ticks[len(ticks) // 2] * 1e3, ticks[-1] * 1e3, (p.states - states) / 3))
    server.stop()
    if len(sys.argv) > 1 and sys.argv[1] != 'serve':            # do-test reads them back
        for i, text in enumerate(['HELLO', 'http://169.254.123.234:7118/?k=' + KEY, 'http://192.168.100.200:65535/?k=' + KEY + 'x' * 40]):
            open('%s/%d.txt' % (sys.argv[1], i), 'w').write(text)
            m = qr.qr_cells(text); n = len(m) + 8; big = 6
            rows = [[255] * n for _ in range(n)]
            for r, row in enumerate(m):
                for c, on in enumerate(row):
                    rows[r + 4][c + 4] = 0 if on else 255
            with open('%s/%d.pgm' % (sys.argv[1], i), 'wb') as f:
                f.write(b'P5 %d %d 255\n' % (n * big, n * big))
                for row in rows:
                    f.write(bytes(v for v in row for _ in range(big)) * big)
    print('%d wrong' % bad)
    return bad > 0


if sys.argv[1:] == ['serve']:
    server = rig(fakeLive.Song(34, 24), 7119)[0]
    print('http://127.0.0.1:7119/?k=' + KEY, flush=True)
    time.sleep(3600)
else:
    code = main()
    sys.stdout.flush()
    os._exit(code)
