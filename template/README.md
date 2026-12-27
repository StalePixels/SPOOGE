# @NAME@

A ZX Spectrum Next program that uses the original files of a classic game. At start-up it finds them on the SD card, or downloads them, checks them, and shows the original loading screen. Then `src/main.c` has the game.

## Build

You need Docker, git and Python 3.9 or later. After a clone, get the framework:

```
git submodule update --init
```

```
make            build/debug/@NAME@.nex
make release    build/release/@NAME@.nex
```

The NEX and the original files go in the same folder on the SD card.

## Settings

`game.cfg` has the title, the colours of the start-up screen, the server, the original files, and the place of the loading screen. Its comments say what each value is. `make` stops at a wrong one and names it.

The original files are in `original/`, which git ignores. The tools read them there. The build does not need them.

## Pictures

`gfx/pictures.json` says where the pictures and the data of the original are. `tools/masks.py` makes masks from your own versions of the pictures, and `make` adds the masks to the NEX. [gfx/README.md](gfx/README.md) describes both.
