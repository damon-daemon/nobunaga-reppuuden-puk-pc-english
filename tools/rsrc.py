"""Menus, dialogs and string tables of Nobu8.exe (.rsrc) in English. Ported from the Suikoden Tendou PC project.

tl/rsrc.txt      KEY<TAB>English   KEY = M<menu>.<n> (n-th text), D<dialog>.t (title) / .<item>, S<string id>
                 an entry without English takes that of another entry with the same Japanese; "-" = keep.
                 D<dialog>.<item>@   x,y,cx,cy in dialog units: another place for the item (D<dialog>.@ = cx,cy of the dialog)
script/rsrc.txt  KEY<TAB>Japanese<TAB>English  (local, git-ignored)

The English does not fit into .rsrc: our DLL holds the changed resources (build/rsrc.h) and hands them out in LoadResource /
SizeofResource (MFC's way), LoadStringA and LoadMenuA (hook/rsrc.c).
Nearly all controls are drawn by the game itself (pictures, tooltips), so sizes are left alone; `check` lists the texts that
need more room than the control has, in case Windows draws them.

  rsrc.py          write build/rsrc.h
  rsrc.py export | todo | check"""
import os, re, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

BASE = 0x400000
TL, WORK = os.path.join(paths.TL, 'rsrc.txt'), os.path.join(paths.SCRIPT, 'rsrc.txt')
JA = re.compile(r'[\u3000-\u9fff\uff01-\uff9f]')
CHAR_DU = 4.1                           # mean width of a letter in dialog units (guess; a bit wide on purpose)


def sections():
    d = open(paths.orig(paths.EXE_NAME), 'rb').read()
    pe = struct.unpack_from('<I', d, 60)[0]
    n, opt = struct.unpack_from('<H', d, pe + 6)[0], struct.unpack_from('<H', d, pe + 20)[0]
    vs, rva, rs, off = next(struct.unpack_from('<IIII', d, pe + 32 + opt + 40 * i) for i in range(n)
                            if d[pe + 24 + opt + 40 * i:].startswith(b'.rsrc'))
    return d, vs, rva, off


def resources():
    """-> {(type, name): (va of the data entry, rva, bytes)}"""
    d, _, rva, off = sections()
    out = {}

    def walk(o, path):
        a, b = struct.unpack_from('<HH', d, off + o + 12)
        for i in range(a + b):
            k, v = struct.unpack_from('<II', d, off + o + 16 + 8 * i)
            if k >> 31:
                q = off + (k & 0x7fffffff)
                k = d[q + 2:q + 2 + 2 * struct.unpack_from('<H', d, q)[0]].decode('utf-16le')
            if v >> 31:
                walk(v & 0x7fffffff, path + (k,))
            else:
                r, n = struct.unpack_from('<II', d, off + v)
                out[path[:2]] = (BASE + rva + v, r, d[r - rva + off:r - rva + off + n])
    walk(0, ())
    return out


def z(s):
    return s.encode('utf-16le') + b'\0\0'


def sz(d, p):
    e = p
    while d[e:e + 2] != b'\0\0':
        e += 2
    return d[p:e].decode('utf-16le'), e + 2


def field(d, p):
    """menu / class / title: (ordinal bytes or str, next)"""
    return (d[p:p + 4], p + 4) if d[p:p + 2] == b'\xff\xff' else sz(d, p)


def raw(f):
    return f if isinstance(f, bytes) else z(f)


def read_menu(d):
    p, out = 4, []
    while p < len(d):
        fl = struct.unpack_from('<H', d, p)[0]
        p += 2
        i = None
        if not fl & 0x10:
            i = struct.unpack_from('<H', d, p)[0]
            p += 2
        t, p = sz(d, p)
        out.append([fl, i, t])
        depth_end = fl & 0x80
        if p >= len(d) or (depth_end and not d[p:].strip(b'\0')):
            break
    return out


def read_dialog(d):
    ex = d[:4] == b'\1\0\xff\xff'      # DIALOGEX: help id, exstyle, style; weight / italic / charset; items with help id, 32-bit id
    if ex:
        h, xs, st, n = struct.unpack_from('<IIIH', d, 4)
        g, p = {'help': h, 'style': (st, xs), 'n': n, 'rect': list(struct.unpack_from('<4h', d, 18))}, 26
    else:
        g = {'help': None, 'style': struct.unpack_from('<II', d), 'n': struct.unpack_from('<H', d, 8)[0],
             'rect': list(struct.unpack_from('<4h', d, 10))}
        p = 18
    for k in ('menu', 'cls', 'title'):
        g[k], p = field(d, p)
    g['font'] = None
    if g['style'][0] & 0x40:
        size = struct.unpack_from('<H', d, p)[0]
        g['face'] = d[p + 2:p + 6] if ex else b''
        name, p = sz(d, p + (6 if ex else 2))
        g['font'] = (size, name)
    g['items'] = []
    for _ in range(g['n']):
        p += -p % 4
        if ex:
            h, xs, st, x, y, cx, cy, i = struct.unpack_from('<III4hI', d, p)
        else:
            h, (st, xs, x, y, cx, cy, i) = None, struct.unpack_from('<II4hH', d, p)
        c, q = field(d, p + (24 if ex else 18))
        t, q = field(d, q)
        n = struct.unpack_from('<H', d, q)[0]
        g['items'].append({'help': h, 'style': (st, xs), 'rect': [x, y, cx, cy], 'id': i, 'cls': c, 'text': t, 'extra': d[q:q + 2 + n]})
        p = q + 2 + n
    return g


def pack_menu(m):
    return bytes(4) + b''.join(struct.pack('<H', f) + (b'' if i is None else struct.pack('<H', i)) + z(t) for f, i, t in m)


def pack_dialog(g):
    ex = g['help'] is not None
    if ex:
        out = struct.pack('<HHIIIH4h', 1, 0xffff, g['help'], g['style'][1], g['style'][0], g['n'], *g['rect'])
    else:
        out = struct.pack('<IIH4h', *g['style'], g['n'], *g['rect'])
    out += raw(g['menu']) + raw(g['cls']) + raw(g['title'])
    if g['font']:
        out += struct.pack('<H', g['font'][0]) + g['face'] + z(g['font'][1])
    for c in g['items']:
        out += bytes(-len(out) % 4)
        if ex:
            out += struct.pack('<III4hI', c['help'], c['style'][1], c['style'][0], *c['rect'], c['id'])
        else:
            out += struct.pack('<II4hH', *c['style'], *c['rect'], c['id'])
        out += raw(c['cls']) + raw(c['text']) + c['extra']
    return out


def texts():
    """-> [(key, Japanese)] of every text"""
    out = []
    for (t, name), (_, _, d) in resources().items():
        if t == 4:
            out += [('M%s.%d' % (name, i), x[2]) for i, x in enumerate(read_menu(d))]
        elif t == 5:
            g = read_dialog(d)
            out += [('D%s.t' % name, g['title'])]
            out += [('D%s.%d' % (name, i), c['text']) for i, c in enumerate(g['items'])]
        elif t == 6:
            out += [('S%d' % i, s) for i, s in strings(name, d)]
    return [(k, s) for k, s in out if isinstance(s, str) and JA.search(s)]


def strings(block, d):
    p, out = 0, []
    for i in range(16):
        n = struct.unpack_from('<H', d, p)[0]
        out.append(((block - 1) * 16 + i, d[p + 2:p + 2 + 2 * n].decode('utf-16le')))
        p += 2 + 2 * n
    return out


def esc(s):
    return s.replace('\n', '\\n').replace('\t', '\\t').replace('\r', '\\r')


def load():
    out = {}
    if os.path.exists(TL):
        for ln in open(TL, encoding='utf-8'):
            if '\t' in ln and ln[0] != '#':
                k, e = ln.rstrip('\n').split('\t', 1)
                out[k] = e.replace('\\n', '\n').replace('\\t', '\t').replace('\\r', '\r')
    return out


def resolve():
    """-> ({key: English}, [keys without])"""
    tl, jp = load(), texts()
    mem, out, todo = {}, {}, []
    for k, s in jp:
        if tl.get(k):
            mem.setdefault(s, tl[k])
    for k, s in jp:
        e = tl.get(k) or mem.get(s)
        if e is None:
            todo.append((k, s))
        elif e != '-':
            out[k] = e
    return out, todo


def width(s):
    return int(max(len(x) for x in s.replace('&', '').split('\n')) * CHAR_DU) + 2


def kind(c):
    """'label' (left-aligned static), 'check' (check box / radio button), 'button' or None"""
    st = c['style'][0]
    if c['cls'] == b'\xff\xff\x82\0':
        return 'label' if st & 0x1f in (0, 11, 12) else 'static'
    if c['cls'] == b'\xff\xff\x80\0':
        return 'check' if st & 0xf in (2, 3, 4, 5, 6, 9) else 'group' if st & 0xf == 7 else 'button'


def grow(name, g, done):
    """widen the texts whose English needs more room; -> warnings"""
    warn = []
    for i, c in enumerate(g['items']):
        k = kind(c)
        if i not in done or k is None or not isinstance(c['text'], str):
            continue
        x, y, cx, cy = c['rect']
        need = width(c['text']) + {'check': 12, 'button': 6, 'group': 8}.get(k, 0)
        lines = max(1, cy // 8) if k in ('label', 'static') else 1
        if need <= cx * lines:
            continue
        if k in ('label', 'check'):
            right = g['rect'][2] - 4
            for j, o in enumerate(g['items']):
                ox, oy, ow, oh = o['rect']
                if j != i and ox >= x + 4 and oy < y + cy and oy + oh > y and not (ox <= x and ox + ow >= x + cx):
                    right = min(right, ox - 1)
                if j != i and kind(o) == 'group' and ox <= x and oy <= y and ox + ow >= x + cx and oy + oh >= y + cy:
                    right = min(right, ox + ow - 3)
            c['rect'][2] = cx = max(cx, min(need, right - x))
        if need > cx * lines:
            warn.append('D%s.%d %s: needs about %d, has %d: %s' % (name, i, k, need, cx, esc(c['text'])))
    return warn


def build():
    """-> ({name: menu template}, {id: dialog template}, {id: string}, warnings)"""
    en, todo = resolve()
    tl = load()
    menus, dialogs, strs, warn = {}, {}, {}, ['%s: no English' % k for k, _ in todo]
    for (t, name), (_, _, d) in sorted(resources().items(), key=str):
        if t == 4:
            m = read_menu(d)
            assert pack_menu(m) == d.ljust(len(pack_menu(m)), b'\0')[:len(pack_menu(m))], name
            for i, x in enumerate(m):
                x[2] = en.get('M%s.%d' % (name, i), x[2])
            menus[name] = pack_menu(m)
        elif t == 5:
            g = read_dialog(d)
            assert pack_dialog(g) == d[:len(pack_dialog(g))], name
            g['title'] = en.get('D%s.t' % name, g['title'])
            done = set()
            for i, c in enumerate(g['items']):
                if 'D%s.%d' % (name, i) in en:
                    c['text'] = en['D%s.%d' % (name, i)]
                    done.add(i)
                if 'D%s.%d@' % (name, i) in tl:
                    c['rect'] = [int(v) for v in tl['D%s.%d@' % (name, i)].split(',')]
            if 'D%s.@' % name in tl:
                g['rect'][2:] = [int(v) for v in tl['D%s.@' % name].split(',')]
            warn += grow(name, {**g, 'items': [{**c, 'rect': c['rect'][:]} for c in g['items']]}, done)
            dialogs[name] = pack_dialog(g)
        elif t == 6:
            for i, s in strings(name, d):
                strs[i] = en.get('S%d' % i, s)
    return menus, dialogs, strs, warn


def header():
    """text of build/rsrc.h: RES[] = (type, id, va of the data entry, size, data) of every changed resource"""
    menus, dialogs, strs, _ = build()
    out, tab = ['/* generated by tools/rsrc.py: do not edit */'], []
    for (t, name), (ent, _, d) in sorted(resources().items(), key=str):
        if t == 4:
            b = menus[name]
        elif t == 5:
            b = dialogs[name]
        elif t == 6:
            b = b''.join(struct.pack('<H', len(x)) + x.encode('utf-16le') for x in (strs[(name - 1) * 16 + i] for i in range(16)))
        else:
            continue
        if b == d[:len(b)]:
            continue
        out.append('static const __declspec(align(4)) u8 R%d_%d[] = {%s};' % (t, name, ','.join(map(str, b))))
        tab.append('{%d, %d, 0x%x, %d, R%d_%d}' % (t, name, ent, len(b), t, name))
    out.append('static const struct res RES[] = {\n%s\n};' % ',\n'.join(tab))
    return '\n'.join(out) + '\n'


def export():
    tl = load()
    with open(WORK, 'w', encoding='utf-8') as f:
        f.writelines('%s\t%s\t%s\n' % (k, esc(s), esc(tl.get(k, ''))) for k, s in texts())


def main():
    a = (sys.argv + [''])[1]
    if a == '':
        os.makedirs(paths.BUILD, exist_ok=True)
        with open(os.path.join(paths.BUILD, 'rsrc.h'), 'w') as f:
            f.write(header())
        w = build()[3]
        print('build/rsrc.h: %d warnings (rsrc.py check)' % len(w))
    elif a == 'export':
        export()
    elif a == 'todo':
        seen = set()
        for k, s in resolve()[1]:
            if s not in seen:
                print('%s\t%s' % (k, esc(s)))
            seen.add(s)
    elif a == 'check':
        w = build()[3]
        print('\n'.join(w + ['%d warnings' % len(w)]))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
