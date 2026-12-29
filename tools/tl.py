"""Translation files for MESSAGE.nb8 / BFILEMSG.nb8: show, apply, check, stats; english_blocks() is for build.py.

The unit is a segment (msgfile.segments): a run of Japanese text, inline calls, printed values and kana mode switches
between structural codes (keywords, conditions, jumps). The English replaces the whole segment; the structure around
it is kept byte for byte.

tl/msg/mBB.txt (MESSAGE block BB) and tl/msg/bBB.txt (BFILEMSG) hold the English, one record per segment:

    # comment (a line starting with #; English text never does)
    @<id>            segment 0 of message <id> (= block * 1000 + index)
    @<id>.<n>        segment n
    English text, possibly over several physical lines (joined with spaces).

  \\n          forced line break (Japanese line breaks are dropped)
  \\s          a space (for a space at the start/end of a segment; plain edge spaces are stripped)
  =           (whole record) keep the Japanese of this segment
  {C21}       call message 21 (block 0: names, titles, grammar words): may move or be dropped, not added
  {v0234}     print a value (`02 34`, hex after the 02: object 02, field '4' = a name): may move or be dropped, not added
  %s %d       printf fields: same ones in the same order; no other '%'

Kana mode switches (`1B K/H/k`) inside a segment are dropped from the English; the last one is kept at the end so the
state after the segment stays the same. Text right after a value that the interpreter would read as part of it gets a
`1B H` in between. A segment without a record takes the English of a segment with the same Japanese.

usage (BLOCK = m12, b03):
    tl.py show  BLOCK [from] [to] [--todo]   # Japanese segments (indexes inside the block)
    tl.py apply BLOCK batch.txt              # validate a batch, merge it into tl/msg
    tl.py check                              # validate everything
    tl.py stats
"""
import os, re, sys, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import latin, msgfile, paths, text

TL_MSG = os.path.join(paths.TL, 'msg')
LETTER = {'MESSAGE': 'm', 'BFILE': 'b'}
SEG_MAX = 400                      # bytes per segment
MSG_LIMIT = 0x1FE - 1              # expansion buffer of one message (EXE 0x56051b, as on the PS1)
NAME_B = 16                        # guessed bytes of a printed value / %s
_TOK = re.compile(r'\{C(\d+)\}|\{v([0-9a-f]{2,})\}')
_FIELD = re.compile(r'%[-0-9]*[sdu]')
_REC = re.compile(r'@(\d+)(?:\.(\d+))?\s*$')


# ---------------------------------------------------------------- Japanese side
def tok_str(kind, b):
    if kind == 'call':
        return '{C%d}' % (b[2] | b[3] << 8)
    if kind == 'print':
        return '{v%s}' % b[1:].hex()
    return text.decode(b)                     # mode switch: {1B}K etc.


def readable(s):
    """Display form of a segment string: half-width kana are drawn as hiragana, as katakana
    between {1B}K or {1B}k and {1B}H; mode switches removed."""
    out, kata = [], False
    for part in re.split(r'(\{1B\}.)', s):
        if part.startswith('{1B}'):
            kata = part[-1] in 'Kk'
            continue
        def conv(m):
            t = unicodedata.normalize('NFKC', m.group())
            return ''.join(chr(ord(c) - 0x60) if not kata and 'ァ' <= c <= 'ヶ' else c for c in t)
        out.append(re.sub('[ｦ-ﾟ]+', conv, part))
    return ''.join(out)


def seg_str(pieces):
    return ''.join(text.decode(v) if k == 'text' else tok_str(k, v) for k, v in pieces)


def jp_block(ents, b):
    """{(id, n): (pieces, Japanese string)} of block b (its entry list)."""
    out = {}
    for i, e in enumerate(ents):
        n = 0
        for kind, v in msgfile.segments(e):
            if kind == 'seg':
                out[(b * 1000 + i, n)] = (v, seg_str(v))
                n += 1
    return out


def load():
    """{(file, block): entry list} without the copied blocks"""
    return {(w, b): ents for w in msgfile.FILES for b, ents in enumerate(msgfile.load(w)) if (w, b) not in msgfile.COPIES}


# ---------------------------------------------------------------- tl files
def tl_path(key):
    return os.path.join(TL_MSG, '%s%02d.txt' % (LETTER[key[0]], key[1]))


def parse_tl(path):
    """-> {(id, n): English or '='}"""
    out, key, buf = {}, None, []

    def flush():
        if key is not None:
            out[key] = ' '.join(x.strip() for x in buf if x.strip())
    if not os.path.exists(path):
        return out
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if ln.startswith('#'):
            continue
        m = _REC.match(ln)
        if m:
            flush()
            key, buf = (int(m.group(1)), int(m.group(2) or 0)), []
            if key in out:
                raise ValueError('%s: @%d.%d twice' % (path, *key))
        elif key is not None:
            buf.append(ln)
        elif ln.strip():
            raise ValueError('%s: text before the first @ line: %r' % (path, ln))
    flush()
    return out


def write_tl(key, recs):
    os.makedirs(TL_MSG, exist_ok=True)
    with open(tl_path(key), 'w', encoding='utf-8') as f:
        for (mid, n) in sorted(recs):
            f.write('@%d%s\n%s\n\n' % (mid, '.%d' % n if n else '', recs[(mid, n)]))


# ---------------------------------------------------------------- English side
def encode(s):
    return s.replace('\\n', '\n').replace('\\s', ' ').encode('ascii')


def english_pieces(en, jp_pieces=()):
    """English string -> segment pieces; the last mode switch of the Japanese segment is
    appended."""
    out, pos = [], 0
    for m in _TOK.finditer(en):
        if m.start() > pos:
            out.append(('text', encode(en[pos:m.start()])))
        if m.group(1):
            v = int(m.group(1))
            out.append(('call', bytes([0x01, 0x43, v & 0xFF, v >> 8])))
        else:
            out.append(('print', b'\x02' + bytes.fromhex(m.group(2))))
        pos = m.end()
    if pos < len(en) or not out:
        out.append(('text', encode(en[pos:])))
    for j in range(len(out) - 1, 0, -1):
        if out[j][0] == 'text' and out[j - 1][0] == 'print' and _absorbs(out[j - 1][1], out[j][1]):
            out.insert(j, SEPARATOR)
    modes = [p for p in jp_pieces if p[0] == 'mode']
    return out + modes[-1:]


SEPARATOR = ('mode', b'\x1bH')    # (hiragana mode: no effect on ASCII)


def _absorbs(value, txt):
    """True if the interpreter would read the start of txt as part of the printed value
    (a field byte after an object without one, a digit after a number)."""
    try:
        return msgfile.tokens(value + txt)[0] != ('print', value)
    except (msgfile.GrammarError, IndexError):
        return True


def check_seg(jp, en, jp_pieces=()):
    """Errors of one English segment against its Japanese string."""
    errs = []
    plain = _TOK.sub('', en)
    bad = sorted(set(c for c in plain.replace('\\n', '').replace('\\s', '') if not (' ' <= c <= '~') or c in '{}\\'))
    if bad:
        errs.append('characters not allowed: %s' % ''.join(bad))
    if _FIELD.findall(plain) != _FIELD.findall(_TOK.sub('', jp)):
        errs.append('printf fields %s, Japanese has %s' % (_FIELD.findall(plain), _FIELD.findall(_TOK.sub('', jp))))
    if '%' in _FIELD.sub('', plain):
        errs.append("bare '%' (write 'percent')")
    jt = [m.group() for m in _TOK.finditer(jp)]
    for t in set(m.group() for m in _TOK.finditer(en)):
        if en.count(t) > jt.count(t):
            errs.append('%s used %d times, Japanese has %d' % (t, en.count(t), jt.count(t)))
    if errs:
        return errs
    pieces = english_pieces(en, jp_pieces)
    b = msgfile.seg_bytes(pieces)
    if len(b) > SEG_MAX:
        errs.append('%d bytes > %d' % (len(b), SEG_MAX))
    # the interpreter must read the bytes back as the same tokens
    try:
        back = [p for p in msgfile.tokens(b) if p[0] != 'text']
    except (msgfile.GrammarError, IndexError) as x:
        back = [('error', str(x))]
    if back != [p for p in pieces if p[0] != 'text']:
        errs.append('bytes not read back as written: %s' % b.hex(' '))
    return errs


# The game does not wrap (seen: the speech bubble grows to the longest line). Wrap in pixels of the DLL's Latin font
# (latin.py): as wide as the widest Japanese line, at least MIN_PX. Japanese of one line = maybe a label: not wrapped.
MIN_PX, VAR_PX, CALL_PX = 256, 72, 40       # VAR: a name or number put in by the program; CALL: a called word


def _px(s, half=8):
    s = _TOK.sub(lambda m: '\x02' if m.group(1) else '\x01', _FIELD.sub('\x02', s))
    n = s.count('\x01') * VAR_PX + s.count('\x02') * CALL_PX
    s = re.sub('[\x01\x02]', '', s)
    return n + latin.width(s) + (half - 8) * sum('ｦ' <= c <= 'ﾟ' for c in s)


def wrap(jp, en, soft='\\n'):
    """English with '\\n' at the line ends; soft = what stands for our own breaks (MESSAGE: ' \\n', which hook/font.c may reflow
    once the names are known; a break written in tl/ stays)"""
    lines = re.sub(r'\{1B\}.|[ﾞﾟ]', '', jp).split('\n')       # ｶﾞ is drawn as one character
    if len(lines) < 2:
        return en
    width, paras = max([MIN_PX] + [_px(ln, 16) for ln in lines]), []
    for para in en.split('\\n'):
        cur, out = [], []
        for w in para.split(' '):
            if cur and _px(' '.join(cur + [w])) > width:
                out.append(' '.join(cur))
                cur = []
            cur.append(w)
        paras.append(soft.join(out + [' '.join(cur)]))
    return '\\n'.join(paras)


def memory(jps, tls):
    """{Japanese string: English} from every explicit record."""
    tm = {}
    for key, recs in tls.items():
        for k, en in recs.items():
            if en != '=' and k in jps[key]:
                tm.setdefault(jps[key][k][1], en)
    return tm


def measure(entry, block0, memo, depth=0):
    """Longest expansion of an entry in bytes, roughly (PS1 project, tools/overflow.py)."""
    best, pre, cur, open_, select = 0, 0, 0, True, False
    for kind, v in msgfile.tokens(entry):
        if kind == 'struct':
            if v == b'\x05\x05\x05':
                best, cur, open_ = max(best, cur), pre, not select
            else:
                open_ = False
                select |= v[:2] == b'\x01S'       # 01 S: only one of the following variants is printed
            continue
        n = 0
        if kind == 'text':
            half = re.sub(rb'[\x81-\x9f\xe0-\xfc].', b'', v, flags=re.S)      # half-width kana come out as 2 bytes
            n = len(v) + sum(0xA6 <= c <= 0xDF for c in half) + NAME_B * len(re.findall(rb'%[-0-9]*[sdu]', v))
        elif kind == 'print':
            n = NAME_B
        elif kind == 'call':
            c = v[2] | v[3] << 8
            if c not in memo:
                memo[c] = 0
                memo[c] = measure(block0[c], block0, memo, depth + 1) if c < len(block0) and depth < 8 else 0
            n = memo[c]
        cur += n
        pre += n if open_ else 0
    return max(best, cur)


# The game keeps block 0 and the current block in one buffer: block 0 at 0, the other at BLOCK_AT. BUFFER = the size
# after our patch (patchgen.py NUMBERS; the original 0x8000 is too small for the English).
BLOCK_AT, BUFFER = 0x2e19, 0x10000


def block_errors(blocks):
    out = []
    for w, bs in blocks.items():
        for b, ents in enumerate(bs):
            n, top = len(msgfile.build_block(ents)), BUFFER - BLOCK_AT if b else BLOCK_AT
            if n > top:
                out.append('%s block %d: %d bytes, the game has room for %d' % (LETTER[w], b, n, top))
    return out


def english_blocks():
    """-> ({file: blocks with the English in}, segments done, errors)"""
    blocks = {w: msgfile.load(w) for w in msgfile.FILES}
    todo = load()
    tls = {key: parse_tl(tl_path(key)) for key in todo}
    jps = {key: jp_block(ents, key[1]) for key, ents in todo.items()}
    tm, errs, done, touched = memory(jps, tls), [], 0, []
    for key, ents in todo.items():
        w, b = key
        errs += ['%s @%d.%d: no such segment' % (LETTER[w], *k) for k in tls[key] if k not in jps[key]]
        for i, e in enumerate(ents):
            items, n, changed = msgfile.segments(e), 0, False
            for j, (kind, v) in enumerate(items):
                if kind != 'seg':
                    continue
                k = (b * 1000 + i, n)
                n += 1
                jp = jps[key][k][1]
                en = tls[key].get(k, tm.get(jp))
                if en is None or en == '=':
                    continue
                es = check_seg(jp, en, v)
                if es:
                    errs += ['%s @%d.%d: %s' % (LETTER[w], *k, x) for x in es]
                    continue
                items[j] = ('seg', english_pieces(wrap(jp, en, ' \\n' if w == 'MESSAGE' else '\\n') if b or w != 'MESSAGE' else en, v))
                changed = True
                done += 1
            if changed:
                blocks[w][b][i] = msgfile.join_segments(items)
                touched.append((w, b, i))
    memo, block0 = {}, blocks['MESSAGE'][0]
    memo_jp, block0_jp = {}, todo[('MESSAGE', 0)]
    for w, b, i in touched:
        n = measure(blocks[w][b][i], block0, memo)
        if n > MSG_LIMIT and n > measure(todo[(w, b)][i], block0_jp, memo_jp):
            errs.append('%s %d: up to %d bytes into a buffer of %d' % (LETTER[w], b * 1000 + i, n, MSG_LIMIT + 1))
    for (w, b), (w2, b2) in msgfile.COPIES.items():
        blocks[w][b] = blocks[w2][b2]
    errs += block_errors(blocks)
    return blocks, done, errs


# ---------------------------------------------------------------- commands
def key_of(s):
    return next(w for w, c in LETTER.items() if c == s[0]), int(s[1:])


def show(key, a=0, z=None, todo=False):
    blocks = load()
    jps = {k: jp_block(e, k[1]) for k, e in blocks.items()}
    tls = {k: parse_tl(tl_path(k)) for k in blocks}
    tm, calls = memory(jps, tls), set()
    for (mid, n), (pieces, s) in sorted(jps[key].items()):
        i = mid % 1000
        if i < a or (z is not None and i > z) or (todo and ((mid, n) in tls[key] or s in tm)):
            continue
        print('@%d%s\n%s\n' % (mid, '.%d' % n if n else '', readable(s).replace('\n', '\\n')))
        calls.update(int(m.group(1)) for m in _TOK.finditer(s) if m.group(1))
    if calls:
        print('# calls:')
    for c in sorted(calls):
        k = ('MESSAGE' if c < 1000 else key[0], c // 1000)
        segs = [s for (mid, n), (_, s) in sorted(jps.get(k, {}).items()) if mid == c]
        print('#   {C%d} = %s' % (c, ' | '.join(readable(s).replace('\n', '\\n') for s in segs)[:200]))


def apply(key, batch):
    jp = jp_block(load()[key], key[1])
    new, errs = parse_tl(batch), []
    for k, en in new.items():
        if k not in jp:
            errs.append('@%d.%d: no such segment' % k)
        elif en != '=':
            errs += ['@%d.%d: %s' % (*k, x) for x in check_seg(jp[k][1], en, jp[k][0])]
    if errs:
        sys.exit('\n'.join(errs) + '\n%d errors, nothing written' % len(errs))
    recs = parse_tl(tl_path(key))
    recs.update(new)
    write_tl(key, recs)
    print('%d records merged (%d in file)' % (len(new), len(recs)))


def stats():
    blocks = load()
    jps = {k: jp_block(e, k[1]) for k, e in blocks.items()}
    tls = {k: parse_tl(tl_path(k)) for k in blocks}
    tm, tot, done = memory(jps, tls), 0, 0
    for key in blocks:
        n = len(jps[key])
        d = sum(1 for k, (_, s) in jps[key].items() if k in tls[key] or s in tm)
        tot, done = tot + n, done + d
        print('%s%02d: %5d / %5d' % (LETTER[key[0]], key[1], d, n))
    print('total: %5d / %5d (%.1f%%)' % (done, tot, 100.0 * done / max(tot, 1)))


def main():
    a = sys.argv[1:]
    if a and a[0] == 'show':
        nums = [int(x) for x in a[2:] if not x.startswith('--')]
        show(key_of(a[1]), nums[0] if nums else 0, nums[1] if len(nums) > 1 else None, '--todo' in a)
    elif a and a[0] == 'apply':
        apply(key_of(a[1]), a[2])
    elif a and a[0] == 'check':
        _, done, errs = english_blocks()
        print('\n'.join(errs + ['%d segments translated, %d errors' % (done, len(errs))]))
        sys.exit(bool(errs))
    elif a and a[0] == 'stats':
        stats()
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
