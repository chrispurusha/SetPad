# SetPad - a QR code, of up to 106 bytes: versions 1 to 5, the lowest correction, one block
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


def _tables():
    exp, log, x = [0] * 512, [0] * 256, 1
    for i in range(255):
        exp[i] = exp[i + 255] = x
        log[x] = i
        x = x << 1 ^ (0x11d if x & 128 else 0)
    return exp, log


EXP, LOG = _tables()


def _mul(a, b):
    return EXP[LOG[a] + LOG[b]] if a and b else 0


def _correction(data, n):
    gen = [1]
    for i in range(n):
        gen = [_mul(a, EXP[i]) ^ b for a, b in zip([0] + gen, gen + [0])]   # lowest power last
    gen = gen[::-1] if gen[0] != 1 else gen
    rest = list(data) + [0] * n
    for i in range(len(data)):
        k = rest[i]
        for j, g in enumerate(gen):
            rest[i + j] ^= _mul(g, k)
    return rest[-n:]


MASKS = [lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3, lambda r, c: (r // 2 + c // 3) % 2,
         lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2]


def _penalty(m):
    n, total = len(m), 0
    for rows in (m, list(zip(*m))):
        for row in rows:
            run = 1
            for i in range(1, n + 1):
                if i < n and row[i] == row[i - 1]:
                    run += 1
                else:
                    total += run - 2 if run >= 5 else 0
                    run = 1
            text = ''.join(map(str, row))
            total += 40 * sum(text.startswith(p, i) for p in ('10111010000', '00001011101') for i in range(n - 10))
    total += 3 * sum(m[r][c] == m[r][c + 1] == m[r + 1][c] == m[r + 1][c + 1] for r in range(n - 1) for c in range(n - 1))
    dark = sum(map(sum, m)) * 100 // (n * n)
    return total + 10 * (abs(dark - 50) // 5)


def qr_cells(text):
    data = text.encode()
    version = next(v for v in WORDS if len(data) + 2 <= WORDS[v][0])
    room, extra = WORDS[version]
    bits = '0100' + format(len(data), '08b') + ''.join(format(b, '08b') for b in data) + '0000'
    words = [int(bits[i:i + 8].ljust(8, '0'), 2) for i in range(0, len(bits), 8)][:room]
    words += [(0xec, 0x11)[i % 2] for i in range(room - len(words))]
    stream = ''.join(format(w, '08b') for w in words + _correction(words, extra)) + '0' * 7
    n = 17 + 4 * version
    base = [[None] * n for _ in range(n)]
    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
        for r in range(r0 - 1, r0 + 8):
            for c in range(c0 - 1, c0 + 8):
                if 0 <= r < n and 0 <= c < n:
                    d = max(abs(r - r0 - 3), abs(c - c0 - 3))
                    base[r][c] = int(d in (0, 1, 3))
    for i in range(8, n - 8):
        base[6][i] = base[i][6] = 1 - i % 2
    if version > 1:
        for r in range(n - 9, n - 4):
            for c in range(n - 9, n - 4):
                base[r][c] = int(max(abs(r - n + 7), abs(c - n + 7)) != 1)
    spots = [[(8, i) for i in (0, 1, 2, 3, 4, 5, 7, 8)] + [(i, 8) for i in (7, 5, 4, 3, 2, 1, 0)],
             [(n - 1 - i, 8) for i in range(7)] + [(8, n - 8 + i) for i in range(8)]]
    for r, c in spots[0] + spots[1] + [(n - 8, 8)]:
        base[r][c] = 1
    free, up, c = [], True, n - 1
    while c > 0:
        if c == 6:
            c -= 1
        for r in (range(n - 1, -1, -1) if up else range(n)):
            free += [(r, k) for k in (c, c - 1) if base[r][k] is None]
        up, c = not up, c - 2
    best = None
    for k, mask in enumerate(MASKS):
        m = [row[:] for row in base]
        for (r, c), b in zip(free, stream):
            m[r][c] = int(b) ^ (mask(r, c) == 0)
        form = rest = (1 << 3 | k) << 10        # correction level L is 01
        for i in range(14, 9, -1):
            rest ^= 0x537 << (i - 10) if rest >> i & 1 else 0
        form = (form | rest) ^ 0x5412
        for spot in spots:
            for i, (r, c) in enumerate(spot):
                m[r][c] = form >> (14 - i) & 1
        score = _penalty(m)
        if best is None or score < best[0]:
            best = (score, m)
    return best[1]


def qr_svg(text):
    m = qr_cells(text)
    n = len(m) + 8
    path = ''.join('M%d %dh1v1h-1z' % (c + 4, r + 4) for r, row in enumerate(m) for c, on in enumerate(row) if on)
    return '<svg viewBox="0 0 %d %d" shape-rendering="crispEdges"><path d="%s"/></svg>' % (n, n, path)
