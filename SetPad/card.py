# SetPad - the page for the computer itself: the addresses, as codes for the iPad's camera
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
import os
import socket
import struct
import sys

from .qr import qr_svg


def link_kind(sock, name, own):
    """How good a link is, 0 for one not to offer, and what to call it"""
    import fcntl
    if name.startswith('bridge'):
        return (0 if own else 1), 'Shared'
    if not name.startswith('en'):
        return 0, ''
    try:                                        # SIOCGIFMEDIA: struct ifmediareq
        got = fcntl.ioctl(sock, 0xc02c6938, struct.pack('16s28x', name.encode()))
        current, _, status = struct.unpack_from('iii', got, 16)
    except OSError:
        return 0, ''
    if status & 1 and not status & 2:
        return 0, ''
    if current & 0xe0 == 0x80:
        return (0 if own else 2), 'Wi-Fi'
    return (3 if own else 4), 'Wired'


def addresses():
    """[(kind, address)], the best for a stage first: wired, then Wi-Fi"""
    if sys.platform != 'darwin':
        try:
            return [('Network', a) for a in socket.gethostbyname_ex(socket.gethostname())[2] if not a.startswith('127.')]
        except OSError:
            return []
    import fcntl
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        for _, name in socket.if_nameindex():
            try:                                # SIOCGIFADDR
                got = fcntl.ioctl(s, 0xc0206921, struct.pack('16s16x', name.encode()))
            except OSError:
                continue
            a = socket.inet_ntoa(got[20:24])
            rank, kind = link_kind(s, name, a.startswith('169.254.'))
            if rank:
                found.append((-rank, kind, a))
    return [(kind, a) for _, kind, a in sorted(found, key=lambda f: f[0])]


def version():
    """What do-release wrote beside this file, or nothing"""
    try:
        with open(os.path.join(os.path.dirname(__file__), 'version.txt'), encoding='ascii') as f:
            return ' ' + f.read().strip()
    except (OSError, ValueError):
        return ''


def page(port, key, pages):
    boxes = ''
    for kind, a in addresses():
        url = 'http://%s:%d/?k=%s' % (a, port, key)
        boxes += '<section><h2>%s</h2>%s<p>%s</p></section>' % (kind, qr_svg(url), url)
    return HEAD + (boxes or '<p>This computer is on no network.</p>') + '</div><p>%d connected. Anyone with the address can play the set.</p><p>SetPad%s</p>' % (pages, version())


HEAD = '''<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>SetPad</title>
<style>body{margin:40px;background:#2a2a2a;color:#e0e0e0;font:16px -apple-system,"Segoe UI",sans-serif;text-align:center}
div{display:flex;flex-wrap:wrap;gap:40px;justify-content:center}svg{width:260px;height:260px;background:#fff}
section p{font-size:13px;color:#a7a7a7;user-select:all}h2{font-size:16px}</style>
<h1>SetPad</h1><p>Point the iPad's camera at a code. The iPad must be on the same network.</p><div>'''
