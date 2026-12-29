"""Reuse the English of our PS1 release (~/Projects/nobunaga_reppuuden_puk_translation; only read).

PC and PS1 messages differ in number, so they are matched by their Japanese (kana width, spaces and line breaks
ignored; numbers of calls / jumps outside block 0 too):
  1. whole entries: of several PS1 entries with the same Japanese, the one whose neighbours fit best;
  2. entries without a twin: single segments; a segment with different English in the PS1 release is only listed.
Records already in tl/msg win.

usage: ps1tm.py stats | import [-v]     -v lists the ambiguous and rejected segments"""
import collections, json, os, re, subprocess, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import msgfile, paths, tl

# runs inside the PS1 project's tools/ (its own modules): [block, index, [[kind, hex | [[kind, hex], ..], English], ..]]
_DUMP = r'''
import json, sys
import msgfile, tl
blocks = tl.load_blocks()
tls = {b: tl.parse_tl(tl.tl_path(b)) for b in range(msgfile.NBLOCKS)}
tm = tl.memory({b: tl.jp_block(blocks, b) for b in tls}, tls)
out = []
for b, ents in enumerate(blocks):
    for i, e in enumerate(ents):
        n, items = 0, []
        for kind, v in msgfile.segments(e):
            if kind == 'seg':
                en = tls[b].get((b * 1000 + i, n), tm.get(tl.seg_str(v)))
                items.append([kind, [[k, x.hex()] for k, x in v], en]); n += 1
            else:
                items.append([kind, v.hex(), None])
        out.append([b, i, items])
json.dump(out, sys.stdout)
'''
SPAN = 6                           # neighbours looked at on each side


def norm_text(b):
    s = unicodedata.normalize('NFKC', b.decode('cp932', 'backslashreplace'))
    s = ''.join(chr(ord(c) - 0x60) if 'ァ' <= c <= 'ヶ' else c for c in s)
    return ''.join(c for c in s if c not in ' \n\r\u3000\u3099\u309a')


def norm_code(v):
    """Code bytes with the ids of calls / jumps to other blocks than 0 blanked"""
    if v[:1] == b'\1' and v[1:2] in b'CJ' and len(v) == 4 and (v[2] | v[3] << 8) >= 1000:
        return '<%s*>' % chr(v[1])
    return '<%s>' % v.hex()


def norm_seg(pieces):
    return ''.join(norm_text(v) if k == 'text' else '' if k == 'mode' else norm_code(v) for k, v in pieces)


def norm_entry(items):
    return '|'.join(norm_seg(it[1]) if it[0] == 'seg' else norm_code(it[1]) for it in items)


def ps1():
    root = paths.PS1_DEFAULT
    py = os.path.join(root, '.venv', 'bin', 'python')
    r = subprocess.run([py if os.path.exists(py) else sys.executable, '-B', '-c', _DUMP], stdout=subprocess.PIPE,
                       cwd=os.path.join(root, 'tools'), check=True)
    out = collections.defaultdict(list)
    for b, i, items in json.loads(r.stdout):
        out[b].append([[k, [(a, bytes.fromhex(x)) for a, x in v] if k == 'seg' else bytes.fromhex(v), en]
                       for k, v, en in items])
    return out


def recall(en, src, dst):
    """English with the ids of calls outside block 0 changed from those of the PS1 segment to the PC one's"""
    ids = lambda ps: [v[2] | v[3] << 8 for k, v in ps if k == 'call']
    m = {a: b for a, b in zip(ids(src), ids(dst)) if a >= 1000}
    return re.sub(r'\{C(\d+)\}', lambda x: '{C%d}' % m.get(int(x.group(1)), int(x.group(1))), en)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ('stats', 'import'):
        sys.exit(__doc__)
    ps = ps1()
    keys = {b: [norm_entry(it) for it in ents] for b, ents in ps.items()}
    where, segs = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    first = {}
    for b, ks in keys.items():
        for i, k in enumerate(ks):
            where[k].append((b, i))
            for kind, v, en in ps[b][i]:
                if kind == 'seg' and en is not None:
                    segs[norm_seg(v)][en] += 1
                    first.setdefault((norm_seg(v), en), v)
    T, notes = collections.Counter(), []
    for key, ents in tl.load().items():
        w, b = key
        items = [msgfile.segments(e) for e in ents]
        mine = [norm_entry(it) for it in items]
        recs, t = tl.parse_tl(tl.tl_path(key)), collections.Counter()

        def fit(i, at):
            c, j = at
            return sum(0 <= i + d < len(mine) and 0 <= j + d < len(keys[c]) and mine[i + d] == keys[c][j + d]
                       for d in range(-SPAN, SPAN + 1) if d)
        for i, it in enumerate(items):
            cand = where.get(mine[i], [])
            best = max(cand, key=lambda at: fit(i, at)) if cand else None
            src = [x for x in ps[best[0]][best[1]] if x[0] == 'seg'] if best else None
            for n, (_, v) in enumerate(x for x in it if x[0] == 'seg'):
                k, jp = (b * 1000 + i, n), tl.seg_str(v)
                t['all'] += 1
                if src:
                    pv, en, how = src[n][1], src[n][2], 'entry'
                else:
                    c = segs.get(norm_seg(v), {})
                    if len(c) > 1:
                        t['ambiguous'] += 1
                        notes.append('%s%d.%d ambiguous: %s -> %s' % (tl.LETTER[w], *k, tl.readable(jp)[:60], list(c)[:6]))
                        continue
                    en = next(iter(c), None)
                    pv, how = first.get((norm_seg(v), en)), 'segment'
                if en is None:
                    t['none'] += 1
                    continue
                en = recall(en, pv, v)
                errs = [] if en == '=' else tl.check_seg(jp, en, v)
                if errs:
                    t['rejected'] += 1
                    notes.append('%s%d.%d rejected: %s: %s' % (tl.LETTER[w], *k, en[:80], errs))
                    continue
                t[how] += 1
                recs.setdefault(k, en)
        if sys.argv[1] == 'import' and recs:
            tl.write_tl(key, recs)
        print('%s%02d' % (tl.LETTER[w], b), dict(t))
        T += t
    if '-v' in sys.argv:
        print('\n'.join(notes))
    print('total', dict(T))


if __name__ == '__main__':
    main()
