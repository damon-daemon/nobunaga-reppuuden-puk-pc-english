"""Project folders and the clean game files.

orig/   the game's installed files (tools/setup.py; ignored)    build/  build output (ignored)
script/ working text, Japanese + English (ignored)              tl/     our own English"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG, BUILD, SCRIPT, TL, HOOK = (os.path.join(ROOT, d) for d in ('orig', 'build', 'script', 'tl', 'hook'))
EXE_NAME = 'Nobu8.exe'
PAK_NAME = 'N8EN.PAK'
TEST_GAME = os.path.join(ROOT, 'dump', 'test', 'game')
PS1_DEFAULT = os.path.expanduser('~/Projects/nobunaga_reppuuden_puk_translation')


def orig(name):
    """Path of a file in orig/, any letter case."""
    if os.path.isdir(ORIG):
        for f in os.listdir(ORIG):
            if f.lower() == name.lower():
                return os.path.join(ORIG, f)
    raise FileNotFoundError('orig/%s missing: run tools/setup.py first' % name)


def read(name):
    with open(orig(name), 'rb') as f:
        return f.read()
