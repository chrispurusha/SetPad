# SetPad - what the set looks like, and what the page asks of it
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
import re
import time

STATE_S = 0.05
REST_S = 0.4            # between one look at the names and clips and the next
FIRST_S = 0.020         # of each tick: the first look, then the later ones. notes §4
LATER_S = 0.003
SILENT = -70.0
PLAIN = ('4f4f4f', 'e0e0e0')
NUMBER = r'(-?\d+(?:\.\d+)?)'
ORDERS = [(name, re.compile('^%s%s$' % (name, args))) for name, args in (
    ('clip', r' (\d+) (\d+)'), ('stop', r' (\d+)'), ('scene', r' (\d+)'), ('vol', r' (\d+) ' + NUMBER), ('pan', r' (\d+) ' + NUMBER),
    ('send', r' (\d+) (\d+) ' + NUMBER), ('cross', ' ' + NUMBER), ('on', r' (\d+) ([01])'), ('solo', r' (\d+)'), ('arm', r' (\d+)'),
    ('stopall', ''), ('play', ''), ('tap', ''), ('click', ''))]


def alive(x):
    return x is not None and x != None      # noqa: E711 - a deleted object equals None without being it


def colours(value):
    """A fill and the ink that reads on it"""
    if not value:
        return PLAIN
    r, g, b = value >> 16 & 255, value >> 8 & 255, value & 255
    return '%06x' % (value & 0xffffff), '111111' if .299 * r + .587 * g + .114 * b > 110 else 'f0f0f0'


class Scale:
    """A fader's value, 0 to 1, against dB: read off what Live itself writes beside it. notes §5"""
    STEPS = 400

    def __init__(self, param):
        self.db = []
        for i in range(self.STEPS + 1):
            m = re.search(NUMBER, param.str_for_value(i / self.STEPS).replace('\u2212', '-'))
            self.db.append(float(m.group(1)) if m else SILENT)
        top = self.db[-1]
        for i, db in enumerate(self.db):    # Live writes one decimal: the straight part exactly
            line = top - 40.0 * (1.0 - i / self.STEPS)
            if abs(db - line) < 0.06:
                self.db[i] = line
            if i and self.db[i] < self.db[i - 1]:
                self.db[i] = self.db[i - 1]

    def to_db(self, value):
        at = min(max(value, 0.0), 1.0) * self.STEPS
        i = min(int(at), self.STEPS - 1)
        return self.db[i] + (self.db[i + 1] - self.db[i]) * (at - i)

    def to_value(self, db):
        if db <= self.db[0]:
            return 0.0
        for i in range(self.STEPS):
            if self.db[i + 1] >= db:
                room = self.db[i + 1] - self.db[i]
                return (i + ((db - self.db[i]) / room if room > 0 else 0.0)) / self.STEPS
        return 1.0


class Track:
    """One track as last looked at"""

    def __init__(self, live, kind, parent):
        self.live, self.kind, self.parent = live, kind, parent
        self.mixer = live.mixer_device
        self.sends = list(self.mixer.sends) if kind in 'cg' else []
        self.sounds = kind in 'rm' or live.has_audio_output
        self.arms = kind == 'c' and live.can_be_armed
        self.slots, self.clips = [], {}


class LiveSet:
    def __init__(self, song, server, log=print, clock=time.monotonic):
        self.song, self.server, self.log, self.clock = song, server, log, clock
        self.tracks, self.scenes = [], []       # as the page was last told: what its numbers mean
        self.looking = None
        self.rest_until = self.state_at = 0.0
        self.volume = self.send = None
        self.due = self.now = -1
        self.told = {}

    def complain(self, what, e):
        """Once for each kind of fault"""
        text = '%s: %s: %s' % (what, type(e).__name__, e)
        if self.told.get(what) != text:
            self.told[what] = text
            self.log('SetPad, ' + text)

    def tick(self):
        for line in self.server.take():
            try:
                self.obey(line)
            except Exception as e:
                self.complain(line.split(' ')[0], e)
        if self.server.pages == 0:
            self.looking, self.rest_until = None, 0.0
            return
        now = self.clock()
        self.look(now)
        if self.tracks and now - self.state_at >= STATE_S - 0.005:
            self.state_at = now
            self.server.publish(False, json.dumps(self.state(), separators=(',', ':')))

    # ---- names, colours and clips, a little at a time: notes §4

    def look(self, now):
        if self.looking is None:
            if now < self.rest_until:
                return
            self.looking = self.look_round()
        until = now + (LATER_S if self.tracks else FIRST_S)
        try:
            while self.clock() < until:
                next(self.looking)
            return
        except StopIteration:
            pass
        except Exception as e:                  # something went while it was being looked at
            self.complain('look', e)
        self.looking = None
        self.rest_until = self.clock() + REST_S

    def look_round(self):
        song = self.song
        lives, returns, scenes = list(song.tracks), list(song.return_tracks), list(song.scenes)
        if self.volume is None:
            self.volume = Scale(song.master_track.mixer_device.volume)
        if self.send is None and returns and lives:
            self.send = Scale(lives[0].mixer_device.sends[0])
        yield
        found, layout, place = [], [], []
        for live in lives + returns + [song.master_track]:
            i = len(found)
            kind = 'm' if i == len(lives) + len(returns) else 'r' if i >= len(lives) else 'g' if live.is_foldable else 'c'
            group = live.group_track if kind in 'cg' else None
            up = place.index(group) if alive(group) else -1
            place.append(live)
            t = Track(live, kind, up)
            found.append(t)
            if kind in 'cg':
                t.slots = list(live.clip_slots)
                for s, slot in enumerate(t.slots):
                    if kind == 'g':
                        if slot.controls_other_clips:
                            t.clips[s] = 1
                    elif slot.has_clip:
                        clip = slot.clip
                        t.clips[s] = [clip.name, *colours(clip.color), 1]
                    if s % 16 == 15:
                        yield
            layout.append({'k': kind, 'up': up, 'shut': int(kind == 'g' and bool(live.fold_state)), 'name': live.name,
                           'c': colours(live.color), 'slots': t.clips})
            yield
        rows = [[s.name, *colours(s.color), 0] for s in scenes]
        if list(song.tracks) != lives or list(song.return_tracks) != returns or list(song.scenes) != scenes:
            self.rest_until = 0.0               # changed on the way: from the top
            return
        if self.scenes != scenes:
            self.due = self.now = -1
        self.tracks, self.scenes = found, scenes
        name = getattr(song, 'name', '') or 'Untitled'
        self.server.publish(True, json.dumps({'name': name, 'page': self.server.page_id, 'scenes': rows, 'tracks': layout}, separators=(',', ':')))

    # ---- what moves

    def scenes_now(self, running):
        """The scene waiting and the scene playing: Live tells only the first. notes §6"""
        due = -1
        for i, s in enumerate(self.scenes):
            if s.is_triggered:
                due = i
                break
        if self.due >= 0 and due < 0 and running:
            self.now = self.due
        if not running:
            self.now = -1
        self.due = due

    def state(self):
        song = self.song
        running = song.is_playing
        self.scenes_now(running)
        beats = song.get_current_beats_song_time()
        chosen = song.view.selected_scene
        sel = self.scenes.index(chosen) if chosen in self.scenes else -1
        return {'tempo': round(song.tempo, 2), 'beat': 0, 'place': '%d. %d' % (beats.bars, beats.beats), 'run': int(running), 'click': int(song.metronome),
                'sel': sel, 'cross': round(song.master_track.mixer_device.crossfader.value, 2), 'now': self.now, 'due': self.due, 'say': '',
                't': [self.track_state(t) for t in self.tracks]}

    def track_state(self, t):
        live = t.live
        if not alive(live):
            return [-1, -1, 0, SILENT, SILENT, 0, 0, 0, 0, []]
        playing = waiting = -1
        phase = 0.0
        if t.kind in 'cg':
            playing, waiting = live.playing_slot_index, live.fired_slot_index
        if t.kind == 'c' and 0 <= playing < len(t.slots) and t.slots[playing].has_clip:
            clip = t.slots[playing].clip
            a, b = (clip.loop_start, clip.loop_end) if clip.looping else (clip.start_marker, clip.end_marker)
            phase = min(max((clip.playing_position - a) / (b - a), 0.0), 1.0) if b > a else 0.0
        level = live.output_meter_level if t.sounds else 0.0
        plain = t.kind != 'm'
        return [playing, waiting, round(phase, 2), round(self.volume.to_db(level)) if level > 0 else SILENT,
                round(self.volume.to_db(t.mixer.volume.value), 1), int(plain and not live.mute), int(plain and live.solo),
                int(t.arms and live.arm), round(t.mixer.panning.value, 2),
                [round(self.send.to_db(s.value), 1) if s.is_enabled else None for s in t.sends] if self.send else []]

    # ---- what is asked

    def obey(self, line):
        for name, form in ORDERS:
            m = form.match(line)
            if m:
                getattr(self, 'do_' + name)(*[float(a) if '.' in a or name in ('vol', 'pan', 'send', 'cross') else int(a) for a in m.groups()])
                return

    def track(self, t, kinds='cgrm'):
        """The track the page means by this number, whatever has moved since; None if it has gone or is not that kind"""
        t = int(t)
        if t < len(self.tracks) and self.tracks[t].kind in kinds and alive(self.tracks[t].live):
            return self.tracks[t]
        return None

    def do_clip(self, t, s):
        t = self.track(t, 'cg')
        if t and s < len(t.slots) and s in t.clips and alive(t.slots[s]) and (t.kind == 'g' or t.slots[s].has_clip):
            t.slots[s].fire()                   # an empty one would record or stop

    def do_stop(self, t):
        t = self.track(t, 'cg')
        if t:
            t.live.stop_all_clips()

    def do_scene(self, s):
        if s < len(self.scenes) and alive(self.scenes[s]):
            self.song.view.selected_scene = self.scenes[s]
            self.scenes[s].fire()

    def put(self, param, value):
        if param.is_enabled:                    # not one a macro holds
            param.value = min(max(value, param.min), param.max)

    def do_vol(self, t, db):
        t = self.track(t)
        if t and self.volume:
            self.put(t.mixer.volume, self.volume.to_value(db))

    def do_pan(self, t, v):
        t = self.track(t, 'cgr')
        if t:
            self.put(t.mixer.panning, v)

    def do_send(self, t, i, db):
        t, i = self.track(t, 'cg'), int(i)
        if t and self.send and i < len(t.sends):
            self.put(t.sends[i], 0.0 if db <= -66.0 else self.send.to_value(db))

    def do_cross(self, v):
        self.put(self.song.master_track.mixer_device.crossfader, v)

    def do_on(self, t, on):
        t = self.track(t, 'cgr')
        if t:
            t.live.mute = not on

    def do_solo(self, t):
        self.turn(self.track(t, 'cg'), 'solo', self.song.exclusive_solo, list(self.song.tracks) + list(self.song.return_tracks))

    def do_arm(self, t):
        t = self.track(t, 'c')
        if t and t.arms:
            self.turn(t, 'arm', self.song.exclusive_arm, [x for x in self.song.tracks if x.can_be_armed])

    def turn(self, t, what, alone, others):
        if t:
            on = not getattr(t.live, what)
            if on and alone:                    # as Live's own buttons do by its Preferences
                for x in others:
                    if x != t.live and getattr(x, what):
                        setattr(x, what, False)
            setattr(t.live, what, on)

    def do_stopall(self):
        self.song.stop_all_clips()

    def do_play(self):
        if self.song.is_playing:
            self.song.stop_playing()
        else:
            self.song.start_playing()

    def do_tap(self):
        self.song.tap_tempo()

    def do_click(self):
        self.song.metronome = not self.song.metronome
