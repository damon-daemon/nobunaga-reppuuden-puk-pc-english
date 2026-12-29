"""Build build/koeidev.dll (our DLL: EXE strings, names, resources, font) and build/N8EN.PAK (diffs of the changed data files: messages, pictures
by gfx.py, help by hlp.py). The full English data files in build/ hold Koei data: never commit, never ship as is.

usage: build.py [--test] [--text]      --text = no pictures, no help (the slow parts: keeps those of the last build); --test installs into the
                              test copy (dump/test/game) as a player does (install.py)"""
import os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gfx, hlp, install, msgfile, n8pak, paths, tl


def pictures():
    return gfx.build(), gfx.problems


def main():
    slow = '--text' not in sys.argv
    with ProcessPoolExecutor(2) as pool:
        build(pool.submit(pictures) if slow else None, pool.submit(hlp.build) if slow else None)


def build(pics, helps):
    blocks, done, errs = tl.english_blocks()
    print('%d segments in English' % done)
    if errs:
        sys.exit('\n'.join(errs))
    os.makedirs(paths.BUILD, exist_ok=True)
    for w, name in msgfile.FILES.items():
        data = msgfile.build(w, blocks[w])
        assert [msgfile.parse_block(b) for b in msgfile.ls11.unpack(data)] == blocks[w]
        with open(os.path.join(paths.BUILD, name), 'wb') as f:
            f.write(data)
        print(name, len(data), 'bytes; largest block', max(len(msgfile.build_block(b)) for b in blocks[w]))
    here = os.path.dirname(os.path.abspath(__file__))
    jobs = [subprocess.Popen([sys.executable, os.path.join(here, t)]) for t in ('names.py', 'patchgen.py', 'rsrc.py')]
    names, problems = pics.result() if pics else ([], [])
    for name in names:
        print('picture file', name)
    helps, errs = helps.result() if helps else ([], [])
    if errs:
        sys.exit('\n'.join(errs))
    for name, data in helps:
        print('help file', name, len(data))
        with open(os.path.join(paths.BUILD, name), 'wb') as f:
            f.write(data)
    if problems:
        print('\n'.join(problems))
    if any([j.wait() for j in jobs]):
        sys.exit('a generator failed')
    subprocess.run([os.path.join(paths.HOOK, 'build.sh')], check=True)
    names = list(msgfile.FILES.values()) + [f + '.nb8' for f in gfx.FILES] + [f[:-3] + e for f in hlp.FILES for e in ('hlp', 'cnt')]
    n8pak.make(os.path.join(paths.BUILD, paths.PAK_NAME), [(n, open(os.path.join(paths.BUILD, n), 'rb').read()) for n in names])
    if '--test' in sys.argv:
        install.install(paths.TEST_GAME)


if __name__ == '__main__':
    main()
