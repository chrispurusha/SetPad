# SetPad - a stand-in for Live's object model, as much of it as SetPad uses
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
import math
import time


class Param:
    def __init__(self, value, lo=0.0, hi=1.0, top=6.0):
        self.value, self.min, self.max, self.top, self.is_enabled = value, lo, hi, top, True

    def str_for_value(self, v):                 # near enough Live's: straight to -18, then ever steeper
        if v <= 0:
            return '-inf dB'
        db = self.top - 40 * (1 - v)
        return '%.1f dB' % (db if v >= .4 else db - 95 * (.4 - v) ** 1.6 * 1.2)


class Mixer:
    def __init__(self, sends):
        self.volume, self.panning, self.crossfader = Param(.85), Param(0.0, -1.0), Param(0.0, -1.0)
        self.sends = [Param(0.0, top=0.0) for _ in range(sends)]


class Clip:
    looping, loop_start, loop_end, start_marker, end_marker = True, 0.0, 16.0, 0.0, 16.0

    def __init__(self, song, name, color):
        self.song, self.name, self.color = song, name, color

    @property
    def playing_position(self):
        return self.song.beats() % 16


class Slot:
    controls_other_clips = False

    def __init__(self, track, index, clip=None):
        self.track, self.index, self.clip, self.fires = track, index, clip, 0

    has_clip = property(lambda self: self.clip is not None)

    def fire(self):
        self.fires += 1
        self.track.song.start_playing()
        for t in [self.track] + [k for k in self.track.song.tracks if k.group_track is self.track]:
            if t.clip_slots[self.index].has_clip:
                t.fired_slot_index = self.index
                t.fired_at = time.monotonic()


class Track:
    solo = mute = arm = False
    playing_slot_index = fired_slot_index = -1
    fold_state, has_audio_output, fired_at = 0, True, 0

    def __init__(self, song, name, color, group=None, foldable=False, sends=2):
        self.song, self.name, self.color, self.group_track, self.is_foldable = song, name, color, group, foldable
        self.can_be_armed, self.mixer_device, self.clip_slots = not foldable, Mixer(sends), []

    @property
    def output_meter_level(self):
        return .5 + .3 * abs(math.sin(time.monotonic() * 3 + len(self.name))) if self.playing_slot_index >= 0 else 0.0

    def stop_all_clips(self):
        for t in [self] + [k for k in self.song.tracks if k.group_track is self]:
            t.playing_slot_index = -1


class Scene:
    is_triggered = False

    def __init__(self, song, name, color=None):
        self.song, self.name, self.color = song, name, color

    def fire(self):
        for s in self.song.scenes:
            s.is_triggered = s is self
        self.at = time.monotonic()
        i = self.song.scenes.index(self)
        for t in self.song.tracks:
            t.clip_slots[i].fire()


class View:
    selected_scene = None


class Time:
    def __init__(self, beats):
        self.bars, self.beats = int(beats // 4) + 1, int(beats % 4) + 1


class Song:
    tempo, is_playing, metronome, exclusive_solo, exclusive_arm, name = 123.0, False, False, True, True, 'A made-up set'
    taps = 0

    def __init__(self, tracks=20, scenes=12):
        self.view, self.started = View(), 0.0
        self.tracks, self.scenes = [], [Scene(self, 'Scene %d' % s if s % 3 else '', 0x5a8fd0 if s % 2 else None) for s in range(scenes)]
        group = None
        for t in range(tracks):
            if t % 10 == 0:
                group = Track(self, 'Group %d' % t, 0xd08040, foldable=True)
                self.tracks.append(group)
            else:
                self.tracks.append(Track(self, '%d Track \u00e9 "%d"' % (t, t), 0x4080c0 + t * 9973 & 0xffffff, group))
        for t in self.tracks:
            t.clip_slots = [Slot(t, s, None if t.is_foldable or (t.name.__hash__() + s * 7) % 5 < 2 else Clip(self, 'Clip %d' % s, 0x30a060 + s * 70001 & 0xffffff))
                            for s in range(scenes)]
        for g in self.tracks:
            if g.is_foldable:
                for s, slot in enumerate(g.clip_slots):
                    slot.controls_other_clips = any(k.group_track is g and k.clip_slots[s].has_clip for k in self.tracks)
        self.return_tracks = [Track(self, 'A Delay', 0x808080, sends=2), Track(self, 'B Reverb', 0x606060, sends=2)]
        self.master_track = Track(self, 'Main', 0x909090, sends=0)
        self.view.selected_scene = self.scenes[0]

    def beats(self):
        return (time.monotonic() - self.started) * self.tempo / 60 if self.is_playing else 0.0

    def get_current_beats_song_time(self):
        return Time(self.beats())

    def start_playing(self):
        if not self.is_playing:
            self.is_playing, self.started = True, time.monotonic()

    def stop_playing(self):
        self.is_playing = False

    def stop_all_clips(self):
        for t in self.tracks:
            t.playing_slot_index = -1

    def tap_tempo(self):
        self.taps += 1

    def run(self):                              # launches begin half a second after they are asked for
        now = time.monotonic()
        for t in self.tracks:
            if t.fired_slot_index >= 0 and now - t.fired_at > .5:
                t.playing_slot_index, t.fired_slot_index = t.fired_slot_index, -1
        for s in self.scenes:
            if s.is_triggered and now - s.at > .5:
                s.is_triggered = False
