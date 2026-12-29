#!/usr/bin/env python3
"""orig/ = the game files as the disc's own SETUP.DAT installs them (SZDD files expanded), checked against tools/files.tsv.
usage: setup.py [folder of the disc, default original/cd] [--write]     (--write: make files.tsv from this copy; once)"""
import hashlib, sys
from pathlib import Path
root = Path(__file__).resolve().parent.parent
args = [a for a in sys.argv[1:] if a != '--write']
src, dst = Path(args[0] if args else root/'original/cd')/'NOBU8DVD', root/'orig'
dst.mkdir(exist_ok=True)

def szdd(d):
    assert d[:8] == b'SZDD\x88\xf0\x27\x33', d[:8]
    size, buf, pos, i, out = int.from_bytes(d[10:14], 'little'), bytearray(b' '*4096), 4080, 14, bytearray()
    n = len(d)
    while i < n and len(out) < size:
        flags = d[i]; i += 1
        for b in range(8):
            if i >= n or len(out) >= size: break
            if flags >> b & 1:
                c = d[i]; i += 1; out.append(c); buf[pos] = c; pos = (pos+1) & 4095
            else:
                if i + 1 >= n: break
                p, l = d[i] | (d[i+1] & 0xf0) << 4, (d[i+1] & 15) + 3; i += 2
                for k in range(l):
                    c = buf[(p+k) & 4095]; out.append(c); buf[pos] = c; pos = (pos+1) & 4095
    out = out[:size]; assert len(out) == size, (len(out), size)
    return bytes(out)

have = {p.name.upper(): p for p in src.iterdir()}
rows = []
for line in (src/'SETUP.DAT').read_bytes().decode('cp932').splitlines()[1:]:
    line = line.split(',')[0].strip()
    if not line or '=' in line or line[0] in ';#[': continue
    a, _, b = (x.strip() for x in line.partition('>'))
    if a.upper() not in have: print('not on the disc:', a); continue
    data = have[a.upper()].read_bytes()
    if b: data = szdd(data)
    (dst/(b or a)).write_bytes(data)
    rows.append('%s\t%d\t%s' % (b or a, len(data), hashlib.sha1(data).hexdigest()))
rows.sort()
tsv = root/'tools/files.tsv'
if '--write' in sys.argv: tsv.write_text('\n'.join(rows) + '\n')
bad = sorted(set(tsv.read_text().splitlines()) ^ set(rows))
if bad: print('\n'.join(bad))
print(len(rows), 'files installed,', 'NOT the known release' if bad else 'all match the known release')
sys.exit(bool(bad))
