# SPO/OGE

A generator of ZX Spectrum Next projects that enhance a classic game. Everything a game needs is copied into it from `template/`. The game then has the framework as its only submodule and no link to this repository. `spooge.py upgrade` brings it to a later version.

| Path | What it is |
|---|---|
| `spooge.py` | the generator: `new`, `add`, `lib` and `upgrade` |
| `upgrade.py` | `spooge.py upgrade`, and the version line in a game's `Makefile` |
| `VERSION` | the version of SPO/OGE |
| `bases/` | the files of `template/` and `library/` in older versions, which `upgrade` merges from |
| `docs/` | how to use SPO/OGE, for the person who makes a game. `README.md` has the order |
| `Makefile` | gets the framework, in a clone or in an unpacked zip |
| `template/src/` | the C code of a game: start-up in page `boot`, the original's files and pictures in page `disk` |
| `template/tools/` | `config.py` for `game.cfg`, `originals.py` for the bytes of an original as the game sees them, `pack.py` and `pictures.py` for `gfx/pictures.json`, `masks.py` for the masks, `dis.py`, `z80.h` and `leaks.py` for reading and testing the original |
| `library/` | the functions that `lib add` copies into a game. `library.json` has the files of each one, the list that each file goes in, and what it calls |
| `template/spooge.mk` | the build rules that a game's `Makefile` includes |
| `template/game.cfg`, `README.md`, `AGENTS.md`, `gitignore` | texts for a game. `AGENTS.md` and `gitignore` go at the end of the files that `sp.py new` writes |
| `test/` | the tests, on a generated game |
| `lib/gitinit2gameshit` | the framework. A game gets the same commit |

Read the framework's `AGENTS.md` before you change `template/src/`.

## Rules

- No picture, code or data of an original game goes into this repository or into a game's.
- `lib/gitinit2gameshit` is a pinned dependency. Do not edit it.
- `spooge.py` makes a game with `sp.py`, then changes its `Makefile` in four places: the include of `spooge.mk`, `-Isrc`, the name of the file that the link writes, and the version line before the framework's. The version line is never in `spooge.mk`. Keep it that small: `sp_upgrade.py` of the framework merges its own changes into that file. New build rules go in `spooge.mk`.
- Only D. changes `VERSION`.
- Before you change a file of `template/` or `library/` for the first time after a version, copy it to the same path in `bases/VERSION/`, for example `bases/0.2.0/template/tools/pack.py`. For a new file, add its path to the list `bases/VERSION/absent`. Without this, `upgrade` takes the old text for a change of the game. `template/README.md`, `template/game.cfg` and `library/library.json` need no copy, because `upgrade` does not use them. A folder in `bases/` has only what is different in the state after it, so do not change or delete an older one.
- `upgrade` changes the files that a game has from `library/`. It adds no new one, so a function that gets another file, or calls another function, needs code for that in `Upgrade.step`.
- A failure of `spooge.py` leaves nothing behind. `new` works in a temporary folder and moves the finished game to its place.
- `src/config.h`, `src/disk/pics.h` and `src/disk/regions.h` are the contract between the tools and the C code. Change both sides together. The program reads the flags and the record layouts of `pack.py` in `src/disk/disk.h` and `src/disk/group.c`.
- `template/src/boot/snapshot.c` and `template/tools/originals.py` unpack a .z80 in the same way, and refuse the same files. Change both together.
- Code that only some games need is under a `CFG_` flag of `src/config.h`. A game without a download or a .z80 has none of it in its NEX.
- A function that only some games need goes in `library/`, with an entry in `library.json` and a section in `docs/library.md`. Hardware code that needs no original goes in the framework.
- `own.h` in a game has the places of the files in `gfx/own/`. They come after the masks, and `pack.py` works them out from the tables only.
- The tools use Python's standard library only, and run on Python 3.9.
- `make` here works with GNU Make 3.81, and so does `spooge.mk`.

`.zip-commit` holds a `$Format` line that `git archive` replaces with the commit, so that a zip can get its own commit and the pinned submodules. Do not write a commit in it.
