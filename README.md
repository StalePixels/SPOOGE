# SPO/OGE

Stale Pixels Old/Original Game Enhancer. It makes the start of a ZX Spectrum Next program that enhances a classic game.

The program that you get finds the original game's files on the SD card, or downloads them from an NBN server. It checks the size and the CRC32 of each one, shows the original loading screen on Layer 2, and goes on to an empty game. That is where you start. The game can read graphics and data from the original files, with 256-colour masks of your own over the pictures. The original itself is never in the NEX or in git.

The program is in C for z88dk, on the framework [Git Init to Games Hit](https://github.com/StalePixels/gitinit2gameshit).

## Get it

You need git, make, Python 3.9 or later, and Docker for the builds. Clone this repository, or unpack its zip, then run `make` once. It gets the framework.

```
git clone https://github.com/StalePixels/SPOOGE.git
cd SPOOGE
make
```

## Make a game

```
path/to/SPOOGE/spooge.py new mygame GAME.TAP
cd mygame
make
```

`new` makes the folder `mygame` in the current folder, as a git repository with the framework as its only submodule. The name has letters, digits and `_`, and starts with a letter. Put one to four original files in the current folder and give their names, not their paths. A file has the same name on the SD card and on the server. `new` copies each file to `mygame/original/`, which git ignores, and writes its size and CRC32 in `game.cfg`. If a file is missing, `new` stops and makes nothing.

`make` builds `build/debug/mygame.nex`. Put it on the SD card in one folder with the original files, under the same names.

In the folder of a game, `spooge.py add FILENAME` adds another original file. Put the file in `original/` first. `add` writes its size and CRC32 in `game.cfg`. If the file is missing, `add` stops and changes nothing.

## Then

Open `game.cfg`. It has the title, the colours, the place of the loading screen in the original, and in `nbn_path` the folder of each file on the server. With no `nbn_path` there is no download: the player puts the file on the card. The program never overwrites a file that is on the card.

`gfx/README.md` in the game describes the pictures and the masks. The game holds copies of all the code and tools, so you can change any of it, and a later version of SPO/OGE does not change your game.

## Licence

[MIT](LICENSE). The original games belong to their owners.
