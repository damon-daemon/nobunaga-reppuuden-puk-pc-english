"""Japanese lettering in the picture files -> English (tl/gfx.txt).

Picture files (*.nb8): count, then {offset, size, width, height} per picture (offsets from the end of the table), then 8-bit
pixels, top row first; colours = palette.nb8 (0x300, count, then 256 x R G B flags); 0 = transparent (magenta).
  ButtonCG   buttons, 4 states side by side: normal, pressed (1 px down and right), under the mouse, disabled; 2 states in
             some (then 2 empty places). WinTitle  window headings (we widen them: the game takes the width from the table).
  MainBk     window backgrounds with labels. WarWin  the same for battles. MarkerCG, MainCmd, MainEtc  marks.
Erasing: buttons = the most common pixel of all buttons with the same frame, else pixels of the same row without lettering;
panels = the piece of texture nearby that fits best round the label.
Letters: Noto Sans (SIL Open Font License), drawn at 8 x size and reduced; narrower or smaller where the room is short.

usage: gfx.py build            changed files -> build/
       gfx.py sheet DIR [FILE] changed pictures, old and new (local check)
       gfx.py check            English that had to be squeezed most or does not fit"""
import collections, functools, os, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

TL = os.path.join(paths.TL, 'gfx.txt')
FONTS = '/usr/share/fonts/noto/NotoSans-%sSemiBold.ttf'
FILES = ('ButtonCG', 'WinTitle', 'MarkerCG', 'MainCmd', 'MainEtc', 'MainBk', 'WarWin')
OVERLAY = {23, 24, 27, 33, 34, 40, 48, 52, 65, 213, 214, 215, 216, 217, 218, 219, 220}       # icon with lettering over its lower part
SHIFTED = range(282, 288)               # drawn with states of unequal width: put on the empty faces of 263
S = 8
WHITE = (248, 248, 248)
PAL = np.frombuffer(paths.read('palette.nb8'), np.uint8)[4:].reshape(256, 4)[:, :3].astype(int)
USABLE = np.array([i for i in range(10, 246)])
problems = []


def load(name):
    d = paths.read(name + '.nb8')
    n = struct.unpack_from('<I', d)[0]
    out = []
    for i in range(n):
        off, size, w, h = struct.unpack_from('<4I', d, 4 + 16 * i)
        assert size == w * h
        out.append(np.frombuffer(d, np.uint8, size, 4 + 16 * n + off).reshape(h, w).copy())
    assert save(out) == d, name
    return out


def save(pics):
    head, off = struct.pack('<I', len(pics)), 0
    for p in pics:
        head += struct.pack('<4I', off, p.size, p.shape[1], p.shape[0])
        off += p.size
    return head + b''.join(p.tobytes() for p in pics)


def load_tl():
    out = []
    for ln in open(TL, encoding='utf-8'):
        if '\t' in ln and ln[0] != '#':
            k, en = ln.rstrip('\n').split('\t')
            k, *rest = k.split(' ')
            f, n = k.split(':')
            out.append((f, int(n), rest, en))
    return out


# ---------------------------------------------------------------- letters
@functools.lru_cache(None)
def font(face, cap):
    path = FONTS % face
    b = ImageFont.truetype(path, 200).getbbox('H')
    f = ImageFont.truetype(path, round(200 * cap * S / (b[3] - b[1])))
    return f, f.getbbox('H')


@functools.lru_cache(None)
def mask(text, face, cap, sx):
    """coverage 0..1; row 2 = top of the capitals"""
    f, H = font(face, cap)
    w = f.getbbox(text)[2]
    m = Image.new('L', (w + S, S * (cap + 6)), 0)
    ImageDraw.Draw(m).text((0, 2 * S - H[1]), text, fill=255, font=f)
    m = np.asarray(m.resize((max(1, round(m.width * sx / S)), cap + 6), Image.BOX)).astype(float) / 255
    x = np.nonzero(m.max(0) > .15)[0]
    return np.minimum(1, m[:, x[0]:x[-1] + 1] * 1.2)


def fit(text, room, cap, where):
    tries = [('Condensed', cap, 1), ('Condensed', cap, .92), ('ExtraCondensed', cap, 1), ('ExtraCondensed', cap, .92), ('ExtraCondensed', cap - 1, .95),
             ('ExtraCondensed', cap - 1, .86), ('ExtraCondensed', cap - 1, .78)]
    for i, t in enumerate(tries):
        m = mask(text, *t)
        if m.shape[1] <= room:
            break
    else:
        problems.append('%s %r: %d px > %d' % (where, text, m.shape[1], room))
    if i == len(tries) - 1:
        problems.append('%s %r: narrowest letters' % (where, text))
    return m, t[1]


@functools.lru_cache(None)
def nearest(rgb):
    return int(USABLE[np.argmin((((PAL[USABLE] - np.array(rgb)) ** 2) * (3, 4, 2)).sum(1))])


def blend(px, x0, y0, m, col, force=None):
    """px (indices) <- colour col with coverage m at x0, y0"""
    H, W = px.shape
    for y, x in np.argwhere(m > .12):
        X, Y = x0 + x, y0 + y
        if 0 <= X < W and 0 <= Y < H:
            a = m[y, x]
            if px[Y, X] == 0 and force is None:             # on transparent: all or nothing
                if a >= .45:
                    px[Y, X] = nearest(tuple(col))
                continue
            c = PAL[px[Y, X]] * (1 - a) + np.array(col) * a
            px[Y, X] = nearest(tuple(int(v) // 4 * 4 for v in c))


def write(px, m, x, top, col=WHITE, shadow=(0, 0, 0), halo=False):
    """top = row of the capitals' top"""
    if shadow is not None:
        near = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b] if halo else [(1, 0), (0, 1), (1, 1)]
        h, w = m.shape
        s = np.zeros((h + 2, w + 2))
        for a, b in near:
            s[1 + b:1 + b + h, 1 + a:1 + a + w] = np.maximum(s[1 + b:1 + b + h, 1 + a:1 + a + w], m)
        blend(px, x - 1, top - 3, s if halo else s * .85, shadow)
    blend(px, x, top - 2, m, col)


# ---------------------------------------------------------------- erasing
def lum(px):
    return PAL[px] @ (.3, .59, .11)


def grow(m, *steps):
    o = m.copy()
    H, W = m.shape
    for dx, dy in steps:
        o[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)] |= m[max(0, -dy):H - max(0, dy), max(0, -dx):W - max(0, dx)]
    return o


ROUND = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]


def fill(px, box, bad):
    """replace the pixels of bad (whole-picture mask) inside box by texture from nearby, about 24 px at a time"""
    H, W = px.shape
    x0, y0, x1, y1 = box
    rgb = PAL[px].astype(np.int32)
    n = max(1, round((x1 - x0) / 24))
    for k in range(n):
        a, b = x0 + (x1 - x0) * k // n, x0 + (x1 - x0) * (k + 1) // n
        R = (max(0, a - 3), max(0, y0 - 3), min(W, b + 3), min(H, y1 + 3))
        hole = bad[R[1]:R[3], R[0]:R[2]]
        if not hole.any():
            continue
        known, best = ~hole, None
        ref = rgb[R[1]:R[3], R[0]:R[2]]
        idx = np.nonzero(known)

        def cost(dx, dy):
            if R[1] + dy < 0 or R[3] + dy > H or R[0] + dx < 0 or R[2] + dx > W or (abs(dx) < 4 and abs(dy) < 4):
                return None
            src = (slice(R[1] + dy, R[3] + dy), slice(R[0] + dx, R[2] + dx))
            if (bad[src] & hole).any():
                return None
            d = ref[idx][::3] - rgb[idx[0] + R[1] + dy, idx[1] + R[0] + dx][::3]
            return (d * d).sum() + 40 * (abs(dx) + abs(dy)), dx, dy
        first = sorted(c for dy in [*range(-110, -30, 5), *range(-30, 31, 2), *range(35, 111, 5)] for dx in range(-60, 61, 2) for c in [cost(dx, dy)] if c)[:6]
        near = [c for _, x, y in first for a_, b_ in ROUND for c in [cost(x + a_, y + b_)] if c]
        if near:
            _, dx, dy = min(near)
            best = (0, (slice(R[1] + dy, R[3] + dy), slice(R[0] + dx, R[2] + dx)))
        if best is None:                                    # no free piece: same row
            rows(px, (a, y0, b, y1), bad)
        else:
            t = px[R[1]:R[3], R[0]:R[2]]
            t[hole] = px[best[1]][hole]


def rows(px, box, bad):
    """fill from pixels of the same row and the rows next to it, without the darkest (frame, shadow)"""
    x0, y0, x1, y1 = box
    old, L = px.copy(), lum(px)
    inner = L[y0:y1, x0:x1][~bad[y0:y1, x0:x1]]
    if not len(inner):
        return
    lo, hi = max(np.percentile(inner, 20), np.median(inner) * .6), min(np.percentile(inner, 96), np.median(inner) * 1.6)
    for y in range(y0, y1):
        for d in range(0, y1 - y0):
            a, b = max(y0, y - d), min(y1, y + d + 1)
            ok = ~bad[a:b, x0:x1] & (L[a:b, x0:x1] >= lo) & (L[a:b, x0:x1] <= hi)
            if ok.sum() >= 14:
                break
        good = old[a:b, x0:x1][ok]
        if len(good):
            for i, x in enumerate(x for x in range(x0, x1) if bad[y, x]):
                px[y, x] = good[(i * 7 + y * 5) % len(good)]


# ---------------------------------------------------------------- buttons
def cells(n, p):
    """-> number of states with lettering, cell width"""
    two = n in range(101, 122)
    return (2 if two else 4), p.shape[1] // 4


def text_mask(c):
    """lettering of a cell on a textured face: clearly brighter than its row"""
    h, w = c.shape
    L = lum(c)
    e = 3
    L2 = L[e:h - e, e:w - e]
    base = np.percentile(L2, 40, axis=1)[:, None]
    m = np.zeros((h, w), bool)
    m[e:h - e, e:w - e] = L2 > np.maximum(base + 45, 135)
    return m


def buttons(pics, tl, name='ButtonCG'):
    items = {n: en for f, n, _, en in tl if f == name}
    groups, cell = collections.defaultdict(list), {}
    for n in items:
        p = pics[n]
        states, w = cells(n, p) if name == 'ButtonCG' else (2, p.shape[1] // 2)
        rowsn = 4 if '/' in items[n] and n == 129 else 1
        h = p.shape[0] // rowsn
        for r in range(rowsn):
            for s in range(states):
                if n in SHIFTED and name == 'ButtonCG':
                    continue
                c = p[r * h:r * h + h, s * w:s * w + w]
                cell[n, r, s] = c.copy()
                ring = np.ones((h, w), bool)
                ring[3:h - 3, 3:w - 3] = False
                groups[s, h, w, c[ring].tobytes()].append((n, r, s))
    blank, info, letters, wide = {}, {}, {}, {}
    last = {k[:2]: max(q[2] for q in cell if q[:2] == k[:2]) for k in cell}
    for n, r in last:                               # lettering: same place in all states (pressed: 1 px down and right)
        push = lambda s: 1 if s == 1 and last[n, r] == 3 else 0
        own = [np.roll(text_mask(cell[n, r, s]), (-push(s),) * 2, (0, 1)) for s in range(last[n, r] + 1)]
        core = own[2] if last[n, r] == 3 else own[0]
        every = np.logical_or.reduce([o for o in own if o.mean() < .4] or [core])
        for s in range(last[n, r] + 1):
            letters[n, r, s] = np.roll(core, (push(s),) * 2, (0, 1))
            m = grow(np.roll(every, (push(s),) * 2, (0, 1)), *ROUND, (2, 2), (2, 1), (1, 2), (2, 0), (0, 2))
            m[:3] = m[-2:] = False
            m[:, :3] = m[:, -2:] = False
            if name == 'ButtonCG' and (n in range(163, 171) or n in (129, 159)):      # light bevel: not lettering
                m[:4] = m[-4 if n == 129 else -5:] = False
                m[:, :4] = m[:, -5:] = False
            wide[n, r, s] = m
    for g in groups.values():                       # same frame = same face: most common pixel without lettering
        a = np.stack([cell[k] for k in g])
        b = np.stack([wide[k] for k in g])
        f, hole = a[0].copy(), np.zeros(a[0].shape, bool)
        for y, x in np.argwhere(b[0] | (a != a[0]).any(0)):
            v = a[~b[:, y, x], y, x]
            if len(v):
                f[y, x] = np.bincount(v).argmax()
            else:
                hole[y, x] = True
        h, w = f.shape
        if hole.any():
            rows(f, (3, 3, w - 2, h - 2), hole)
        for k in g:
            blank[k] = f
    for n in (159, 163, 165, 166, 167, 168, 169, 170):   # pressed: next to nothing of the face is free of lettering
        if name == 'ButtonCG' and (n, 0, 1) in blank:
            blank[n, 0, 1] = blank[164, 0, 1]
    for k in cell:
        n, r, s = k
        m, c = letters[k], cell[k]
        if m.any():
            v, L = PAL[c[m]], lum(c[m])
            off = s == last[n, r]
            col = tuple(int(x) for x in np.median(v if off and last[n, r] else v[L >= np.percentile(L, 60)], 0))
        else:
            col = WHITE
        if s in (0, 1, 2) and not (last[n, r] == 1 and s == 1) and n not in SCEN:
            col = tuple(max(v, 200) if min(col) > 150 else v for v in col)
        if name == 'ButtonCG' and n in (10, 123, 140, 181, 182, 185, 186, 223, 225, 240, 277, 280):
            col = WHITE                             # white with a black outline in all states
        if n in SCEN:
            col = [(236, 226, 208), WHITE, (252, 242, 196), (152, 152, 144)][s]
        info[k] = col
    for n, en in items.items():
        p = pics[n]
        states, w = cells(n, p) if name == 'ButtonCG' else (2, p.shape[1] // 2)
        parts = en.split('/') if n == 129 else [en]
        h = p.shape[0] // len(parts)
        for r, t in enumerate(parts):
            for s in range(states):
                k = (263, 0, s) if n in SHIFTED and name == 'ButtonCG' else (n, r, s)
                c = (cell[k] if n in OVERLAY and name == 'ButtonCG' else blank[k]).copy()
                push = 1 if s == 1 and states == 4 else 0
                off = s == 3 or (states == 2 and s == 1)
                if name == 'ButtonCG' and n in OVERLAY:
                    base = np.median(PAL[c[24:h - 2, 2:w - 2]].reshape(-1, 3), 0) * (.25 if not off else .5)
                    c[24 + push:h - 2 + push, 2 + push:w - 3 + push] = nearest(tuple(int(v) for v in base))
                    m, cap = fit(t, w - 5, 9, 'ButtonCG:%d' % n)
                    write(c, m, (w - m.shape[1]) // 2 + push, 27 + push, (150, 150, 150) if off else WHITE)
                else:
                    lines = t.split('|')
                    room = w - (5 if w <= 24 else 6 if w <= 40 else 6 if w <= 48 else 8)
                    for i, ln in enumerate(lines):
                        m, cap = fit(ln, room, 10 if w >= 88 else 9, '%s:%d' % (name, n))
                        mid = h // 2 + (0 if len(lines) == 1 else (-6 if i == 0 else 7))
                        write(c, m, (w - m.shape[1]) // 2 + push, mid - (cap + 1) // 2 + push, info[k],
                              (0, 0, 0) if not off else tuple(int(v) for v in np.percentile(PAL[c].reshape(-1, 3), 15, axis=0) * .6))
                p[r * h:r * h + h, s * w:s * w + w] = c


SCEN = set(range(244, 256)) | set(range(263, 272)) | set(SHIFTED)


# ---------------------------------------------------------------- headings, marks, panels
def titles(pics, tl):
    a, T = [p for p in pics], 32
    face = np.zeros((24, T), np.uint8)
    for y in range(24):
        for x in range(T):
            v = np.concatenate([p[y, x::T] for p in a])
            v = v[lum(v) < 45] if 4 <= y < 21 and (lum(v) < 45).any() else v
            face[y, x] = np.bincount(v).argmax()
    for f, n, _, en in tl:
        if f == 'WinTitle':
            m, cap = fit(en, 170, 10, 'WinTitle:%d' % n)
            w = max(pics[n].shape[1], (m.shape[1] + 6 + 7) // 8 * 8)
            p = np.tile(face, (1, w // T + 1))[:, :w].copy()
            write(p, m, 3, 8, (232, 232, 232))
            pics[n] = p


def marks(name, pics, tl):
    for f, n, _, en in tl:
        if f != name:
            continue
        p = pics[n]
        h, w = p.shape
        where = '%s:%d' % (name, n)
        if name == 'MainCmd':                       # one word over a field of the map
            old = p.copy()
            red = np.bincount(old[24:32, 20:44][old[24:32, 20:44] != 0]).argmax() if (old[24:32] != 0).any() else 0
            v = PAL[old[1:18, 16:48][old[1:18, 16:48] != 0]]
            sat = v[(v.max(1) > 190)]
            col = tuple(int(x) for x in np.median(sat, 0)) if len(sat) else WHITE
            for y in range(0, 19):
                for x in range(14, 50):
                    if old[y, x] != red:
                        p[y, x] = 0
            m, cap = fit(en, 44, 9, where)
            write(p, m, (w - m.shape[1]) // 2, 7, col, halo=True)
        elif name == 'MainEtc':
            p[3:27, 4:w - 4] = nearest((0, 0, 0))
            m, cap = fit(en, 170, 11, where)
            x = (w - m.shape[1]) // 2
            for r, c in ((3, (0, 0, 90)), (2, (10, 10, 170)), (1, (40, 60, 240))):
                s = np.pad(m, r + 1) > .3
                s = grow(s, *[(a, b) for a in range(-r, r + 1) for b in range(-r, r + 1) if a * a + b * b <= r * r + 1])
                blend(p, x - r - 1, 9 - 2 - r - 1, s.astype(float), c)
            write(p, m, x, 9, WHITE, None)
        elif n in (48, 49, 50, 51):                 # icon, then a plate from x = 24
            c = p[:, 24:]
            bad = grow(text_mask(c), *ROUND, (2, 2), (2, 1), (1, 2))
            bad[:4] = bad[-4:] = False
            bad[:, :4] = bad[:, -4:] = False
            rows(c, (4, 4, c.shape[1] - 4, h - 4), bad)
            m, cap = fit(en, c.shape[1] - 8, 9, where)
            write(c, m, (c.shape[1] - m.shape[1]) // 2, 8)
        elif n in (20, 39, 54):                     # two states, flat face
            for s, t in enumerate(en.split('/') if '/' in en else [en, en]):
                c = p[:, s * w // 2:(s + 1) * w // 2]
                if n == 20:
                    for y in range(2, h - 2):
                        v = c[y, 2:-2]
                        v = v[(lum(v) > 40) & (lum(v) < 130)]
                        c[y, 2:-2] = np.bincount(v).argmax() if len(v) else c[y, 3]
                    dark = False
                else:
                    dark = s == 1
                    c[2:-2, 2:-2] = np.bincount(c[2:-2, 2:-2].ravel()).argmax()
                m, cap = fit(t, w // 2 - 5, 9, where)
                write(c, m, (w // 2 - m.shape[1]) // 2, (h - cap) // 2, (20, 20, 20) if dark else WHITE, None if dark else (0, 0, 0))


def panels(name, pics, tl):
    todo = collections.defaultdict(list)
    for f, n, a, en in tl:
        if f == name:
            todo[n].append((a, en))
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        for n, p, pr in ex.map(panel, [(name, n, pics[n], labels) for n, labels in todo.items()]):
            pics[n] = p
            problems.extend(pr)


def panel(job):
    """one background with its [(box and flags, English)]"""
    name, n, p, labels = job
    problems.clear()
    H, W = p.shape
    bad = np.zeros((H, W), bool)
    boxes = []
    for a, en in labels:
        b = [int(v) for v in a[0].split(',')]
        b = [max(0, b[0]), max(0, b[1]), min(W, b[2]), min(H, b[3])]
        boxes.append(b)
        v = PAL[p[b[1]:b[3], b[0]:b[2]]]
        if 'y' in a:
            t = (v[..., 0] > 110) & (v[..., 2] < v[..., 0] * .72)
        else:
            t = (v.min(2) > 135) & (v.max(2) - v.min(2) < 45)
        m = np.zeros((H, W), bool)
        m[b[1]:b[3], b[0]:b[2]] = t
        if 'x' in a:                            # long line: the box = its lettering
            L = lum(p[b[1]:b[3], b[0]:b[2]])
            m[b[1]:b[3], b[0]:b[2]] = (L > np.percentile(L, 60) + 25) & (v.max(2) - v.min(2) < 60)
            m = grow(m, *ROUND)
        g = grow(m, *ROUND, (2, 1), (1, 2), (2, 2))
        if name == 'WarWin' and p.shape[1] <= 64 or (name == 'MainBk' and n in (76, 80)):
            g[1:-1, 1:-1] |= m.any()            # small strip: everything
        bad |= g
    strip = name == 'WarWin' and W <= 64 or (name == 'MainBk' and n in (76, 80))
    orig = p.copy()
    for (a, en), b in zip(labels, boxes):
        if strip:
            dark = orig[lum(orig) < 70]
            for y in range(b[1], b[3]):
                v = orig[y][lum(orig[y]) < 60]
                p[y, b[0]:b[2]] = np.resize(v if len(v) > 6 else dark, b[2] - b[0])
        elif 'x' in a:                              # grain of the same rows, 30 px at a time
            for x in range(b[0], b[2], 30):
                rows(p, (x, b[1], min(b[2], x + 30), b[3]), bad)
        else:
            fill(p, (max(0, b[0] - 1), max(0, b[1] - 1), min(W, b[2] + 1), min(H, b[3] + 1)), bad)
    lefts = sorted(b[0] for (a, en), b in zip(labels, boxes) if en and not set(a[1:]) & {'C', 'R', 'x'})
    for (a, en), b in zip(labels, boxes):
        if not en:
            continue
        al = ([f for f in a[1:] if f in 'LRC'] or ['C' if 'c' in a else 'L'])[0]
        lim = {f[0]: int(f[2:]) for f in a[1:] if '=' in f}
        x, r = (b[0], b[2]) if 'x' in a or strip else (b[0] + 1, b[2] - 2)
        if al == 'L' and 'x' not in a and not strip:         # labels under each other start at the same column
            x = min(v for v in lefts if b[0] - 6 <= v <= b[0]) + 1
        lo, hi = lim.get('l', x if 'x' in a or strip else x - 8), lim.get('r', r if 'x' in a or strip else r + 5)
        lo, hi = max(lo, 1), min(hi, W - 2)
        m, cap = fit(en, hi - lo, 10 if r - x > 150 else 9, '%s:%d' % (name, n))
        w = m.shape[1]
        X = x if al == 'L' else r - w if al == 'R' else (x + r - w) // 2
        X = max(lo, min(X, hi - w))
        write(p, m, X, (b[1] + b[3] - cap) // 2, (250, 220, 60) if 'y' in a else WHITE, halo='y' in a)
    return n, p, list(problems)


def make(only=None):
    """-> {file: (old pictures, new pictures)}"""
    tl, out = load_tl(), {}
    for f in FILES:
        if only and f != only:
            continue
        old = load(f)
        new = [p.copy() for p in old]
        if f == 'ButtonCG':
            buttons(new, tl)
        elif f == 'WinTitle':
            titles(new, tl)
        elif f in ('MainBk', 'WarWin'):
            panels(f, new, tl)
        else:
            if f == 'MarkerCG':
                plain = [t for t in tl if t[0] == f and t[1] not in (20, 39, 48, 49, 50, 51, 54)]
                buttons(new, plain, f)
            marks(f, new, tl)
        out[f] = (old, new)
    return out


def make_all():
    return make()


def build():
    os.makedirs(paths.BUILD, exist_ok=True)
    names = []
    for f, (old, new) in make_all().items():
        names.append(os.path.basename(paths.orig(f + '.nb8')))
        with open(os.path.join(paths.BUILD, names[-1]), 'wb') as o:
            o.write(save(new))
    return names


def sheet(out, only=None):
    for f, (old, new) in (make_all() if not only else make(only)).items():
        pairs = [(i, a, b) for i, (a, b) in enumerate(zip(old, new)) if a.shape != b.shape or (a != b).any()]
        W, page, x, y, rh = 1500, 0, 0, 0, 0
        im = Image.new('RGB', (W, 1400), (70, 90, 140))
        d = ImageDraw.Draw(im)
        for i, a, b in pairs + [(None, None, None)]:
            both = i is not None and max(a.shape[1], b.shape[1]) * 2 + 12 <= W
            w = 0 if i is None else a.shape[1] + b.shape[1] + 6 if both else b.shape[1]
            h = 0 if i is None else max(a.shape[0], b.shape[0]) if both else a.shape[0] + b.shape[0] + 2
            if x + w > W:
                x, y, rh = 0, y + rh + 14, 0
            if i is None or y + h + 14 > im.height:
                im.crop((0, 0, W, y + rh + 14)).save(os.path.join(out, 'new_%s_%d.png' % (f, page)))
                if i is None:
                    break
                page, x, y, rh = page + 1, 0, 0, 0
                im.paste((70, 90, 140), (0, 0, W, im.height))
            d.text((x, y), str(i), fill=(255, 255, 0))
            for q, (px, py) in ((a, (x, y + 12)), (b, (x + a.shape[1] + 6, y + 12) if both else (x, y + 14 + a.shape[0]))):
                im.paste(Image.fromarray(PAL[q].astype(np.uint8)), (px, py))
            x, rh = x + w + 14, max(rh, h)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'build':
        print('pictures: %s' % ', '.join(build()))
    elif cmd == 'sheet':
        sheet(sys.argv[2], *sys.argv[3:4])
    elif cmd == 'check':
        make_all()
    else:
        sys.exit(__doc__)
    if problems:
        print('\n'.join(dict.fromkeys(problems)))
