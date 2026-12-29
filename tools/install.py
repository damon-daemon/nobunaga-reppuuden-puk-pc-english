"""Install the build into a game folder as a player does, or --restore it: koeidev.dll -> koeidevj.dll, then ours + N8EN.PAK.

usage: install.py [FOLDER, default dump/test/game] [--log] | install.py FOLDER --restore      (--log: the DLL then writes TEXTLOG.TXT)"""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

j = os.path.join


def find(d, name):
    """name in d, any letter case (the path to use if there is none)"""
    return j(d, next((f for f in os.listdir(d) if f.lower() == name.lower()), name))


def same(p, q):
    return open(p, 'rb').read() == open(q, 'rb').read()


def install(d, log=False):
    real, kept = find(d, 'koeidev.dll'), find(d, 'koeidevj.dll')
    if not os.path.exists(kept):
        if not same(real, paths.orig('koeidev.dll')):
            sys.exit('koeidev.dll in %s is not the original' % d)
        os.rename(real, kept)
    shutil.copyfile(j(paths.BUILD, 'koeidev.dll'), real)
    shutil.copyfile(j(paths.BUILD, paths.PAK_NAME), j(d, paths.PAK_NAME))
    if log:
        open(j(d, 'TEXTLOG.TXT'), 'w').close()
    print('installed in', d)


def restore(d):
    real, kept = find(d, 'koeidev.dll'), find(d, 'koeidevj.dll')
    if not os.path.exists(kept):
        return print('nothing installed')
    os.replace(kept, real)
    for f in (paths.PAK_NAME, 'TEXTLOG.TXT'):
        if os.path.exists(j(d, f)):
            os.remove(j(d, f))
    shutil.rmtree(j(d, 'english'), ignore_errors=True)
    print('restored')


if __name__ == '__main__':
    folder = next((a for a in sys.argv[1:] if not a.startswith('--')), paths.TEST_GAME)
    restore(folder) if '--restore' in sys.argv else install(folder, '--log' in sys.argv)
