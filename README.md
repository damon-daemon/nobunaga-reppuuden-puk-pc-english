# Nobunaga no Yabou: Reppuuden with Power-Up Kit (PC, Windows) — English Translation

A fan translation of **信長の野望・烈風伝 with パワーアップキット** for Windows (Koei, DVD-ROM version,
2000) into English. *Reppuuden* is the eighth *Nobunaga's Ambition*: you lead a clan in Sengoku-era
Japan, develop your castles and the land around them, win over officers, deal with the other
daimyo and the imperial court, and fight field battles and sieges to unify the country. It was
never released in English; the Power-Up Kit adds scenarios, shorter games with a goal, editors and
more.

> **This is a full machine translation.** The game's text was translated from Japanese by an AI
> model, not by a human translator, and it has not been proofread by a fluent Japanese speaker.
> Much of it is shared with our translation of the PlayStation version
> ([nobunaga-reppuuden-puk-english](https://github.com/damon-daemon/nobunaga-reppuuden-puk-english)).
> Expect occasional mistranslations, awkward phrasing and inconsistent terms. Corrections are
> welcome.

> **This is a beta.** All of the game's text is in English. The commands, ploys, diplomacy, court
> missions, field battles, a siege, the editors and the endings have been seen in game, mostly in
> short test runs from saved games, not in a full playthrough. Many events have not been seen.
> Expect some text that is squeezed, cut short or wrapped oddly.

This repository contains the English text and the tools that build the patch. It does **not**
contain the game or any of its data — you need your own copy of the game.

## Screenshots

| | | |
|:-:|:-:|:-:|
| ![Main menu](docs/screenshots/01_menu.png) | ![Scenario select](docs/screenshots/02_scenario.png) | ![Clan choice](docs/screenshots/03_clan.png) |
| Main menu | Scenario select | Clan choice |
| ![Main map](docs/screenshots/04_map.png) | ![Officers](docs/screenshots/05_officer.png) | ![Ploys](docs/screenshots/06_commands.png) |
| Main map | Officer list and card | Command menu |
| ![War council](docs/screenshots/07_council.png) | ![Battle](docs/screenshots/08_battle.png) | ![Help](docs/screenshots/09_help.png) |
| War council | Field battle | Help |

## What's translated

- All message text: dialogue, events, the scenario introductions, officer biographies, endings
- The program's own text: menu bar, windows, lists, labels, settings, editors, battle screens, the
  chronicle
- Names of officers, princesses, clans, castles, provinces, treasures, court titles and posts,
  drawn in English at run time
- Text drawn into graphics: buttons, window headings, panel labels, map and battle marks
- Both help files (game help and start-up help), with contents and index
- A proportional English font with word wrap; list columns are laid out for the English text
- Names you type yourself (new officers, treasures, editors) can use Latin letters

Not translated: the title logo, the movies (with the staff credits at the end), and the
screenshots in the help files.

## Known issues

- **Not tested on a real Windows system**, only under Wine on Linux.
- Name boxes start with a Japanese name. Empty the box before you type Latin letters: the game
  refuses a name that mixes both.
- Officers that the game makes up itself may have a Japanese given name.
- Some 420 small castles have readings that were not checked against a source.
- Some labels are abbreviated to fit narrow boxes.
- The help is in the old WinHelp format. Windows Vista and later come without a viewer for it, so
  the Help menu may not open there. The Japanese help has the same problem. In Wine the help opens
  on a nearly empty page: use the index (the second button).
- Buttons that Windows itself draws, such as Cancel in a message box, are in the language of your
  Windows.

Bug reports with a screenshot and where it happened are welcome.

## Installing (players)

The patch is made for the **DVD-ROM version "with Power-Up Kit"** of 2000 (`Nobu8.exe` dated
25 February 2000, 4,989,440 bytes). With another release the game stays in Japanese.

1. Install the game from your disc.
2. Open the game folder (the one with `Nobu8.exe`) and **rename `koeidev.dll` to `koeidevj.dll`**.
   Don't skip this: the game does not start without it. When updating from an older version of this
   patch, `koeidevj.dll` is already there: skip this step.
3. Copy `koeidev.dll` and `N8EN.PAK` from the zip into the game folder.
4. Start the game as usual, with the disc in the drive. On the first start the patch writes the
   translated data files (23 MB) into a new folder `english` in the game folder, so the game folder
   must be writable.

Apart from the renamed `koeidev.dll`, the game's own files stay as they are.

If the game is still in Japanese, it is another release. If only part of the text is in English,
the folder is not writable, `N8EN.PAK` is missing or a data file was changed by another patch. If
Windows reports that `koeidevj.dll` is missing, step 2 was skipped: delete `koeidev.dll`, install
the game again and start over at step 2.

To uninstall: delete `koeidev.dll`, `N8EN.PAK` and the `english` folder, then rename `koeidevj.dll`
back to `koeidev.dll`.

**Linux (Wine):** the patch needs no DLL override. The game itself wants a Japanese locale, Japanese
fonts and its disc in a CD drive. Get the Japanese game running first, then add the patch.

## How it works

The patch is two files:

- `koeidev.dll` takes the place of a small library of the game and passes its calls on to the
  original (`koeidevj.dll`). When the game starts, it applies the translation in memory: English
  text, names, font, menus and windows. `Nobu8.exe` is not changed on disk. It also fixes a bug of
  the original game ("ErrorCode[5057]" in scenes at the palace).
- `N8EN.PAK` holds the changes to the data files as differences against the originals. On the first
  start the DLL checks the originals and writes the English copies to `english\`.

## Building from source

Requirements: Python 3.10+, clang, lld-link and llvm-dlltool (LLVM), the Noto Sans fonts (in
`/usr/share/fonts/noto`), and the files of the game disc.

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/setup.py DISC             # unpacks the game files to orig/ and checks them
.venv/bin/python tools/build.py                  # build/koeidev.dll + build/N8EN.PAK
.venv/bin/python tools/install.py GAME_FOLDER    # optional: install for testing (--restore undoes it)
.venv/bin/python tools/package.py 0.9.0          # release/Nobunaga_Reppuuden_PUK_PC_English_v0.9.0.zip
```

`tools/setup.py` checks every game file against `tools/files.tsv` (size and SHA-1). `orig/`,
`script/`, `build/` and `release/` are never committed.

## Repository layout

| Path | Contents |
|---|---|
| `tl/msg/` | English for the message files (`mNN` = `MESSAGE.nb8`, `bNN` = `BFILEMSG.nb8`), one file per block |
| `tl/exestr.txt`, `exestr_refs.tsv` | English for the program's own strings, by address |
| `tl/names.txt` | Names, by a hash of the Japanese name |
| `tl/rsrc.txt` | Menus, dialogs, string tables |
| `tl/gfx.txt`, `hlp_*.txt` | Labels in graphics; the help files |
| `tools/setup.py`, `build.py`, `install.py`, `package.py` | Set up from the disc, build, test-install, package a release |
| `tools/tl.py`, `msgfile.py`, `text.py`, `ls11.py`, `latin.py`, `ps1tm.py` | Message text: show, check, wrap, build; import from our PS1 translation |
| `tools/exestr.py`, `patchgen.py`, `names.py`, `rsrc.py` | Program strings, names, menus and dialogs -> run-time patches |
| `tools/gfx.py`, `hlp.py`, `n8pak.py` | Graphics; help files; data file differences |
| `hook/` | The DLL: start-up (`main.c`), font (`font.c`), names (`names.c`), menus and dialogs (`rsrc.c`), data files (`datafiles.c`), patches (`exepatch.c`) |

## Credits

- Translation and hacking: [damon-daemon](https://github.com/damon-daemon)
- Nobunaga no Yabou: Reppuuden with Power-Up Kit © Koei Tecmo. This is an unofficial fan project,
  not affiliated with or endorsed by Koei Tecmo. Please support the official releases.

## License

The tools, documentation and English translation text in this repository are released under the
[MIT License](LICENSE). This covers only original work in this repository: the game itself and
all of its content (code, Japanese text, graphics, audio) are copyright Koei Tecmo and are not
included or licensed here.
