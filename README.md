# SPO/OGE

Stale Pixels Old/Original Game Enhancer. It makes the start of a ZX Spectrum Next program that enhances a classic game.

The program that you get finds the original game's files on the SD card, or downloads them from an NBN server. It checks the size and the CRC32 of each one, shows the original loading screen on Layer 2, and goes on to an empty game. That is where you start. The game can read graphics and data from the original files, with 256-colour masks of your own over the pictures. The original itself is never in the NEX or in git.

The program is in C for z88dk, on the framework [Git Init to Games Hit](https://github.com/StalePixels/gitinit2gameshit).

## Start

You need git, make, Python 3.9 or later, and Docker for the builds.

```
git clone https://github.com/StalePixels/SPOOGE.git
cd SPOOGE
make
```

Then go to the folder that has your original file, here `GAME.TAP`:

```
path/to/SPOOGE/spooge.py new mygame GAME.TAP
cd mygame
make
```

Put `build/debug/mygame.nex` and `GAME.TAP` in one folder on the SD card, and start the NEX.

The game holds copies of all the code and tools, so you can change any of it, and a later version of SPO/OGE does not change your game.

## Documentation

Read these in order for a first game:

1. [Start a game](docs/start.md): get SPO/OGE, make a game from one or more original files, and run it.
2. [game.cfg](docs/game-cfg.md): every setting, and the download.
3. [What the player sees](docs/start-up.md): the start-up, and the cause of each error.
4. [The loading screen](docs/loading-screen.md): find it in a TAP or a DSK.
5. [Pictures](docs/pictures.md): take one from the original, colour it, and build it in. The reference is [gfx/README.md](template/gfx/README.md).
6. [In the game](docs/game-code.md): where your code goes, and the calls that load and read.
7. [Memory](docs/memory.md): the page plan, more banks, and 2 MB.
8. [Data of your own](docs/own-data.md): data that stays in the NEX until the game needs it.
9. [Build and share](docs/building.md): debug and release, and what goes on the card.

## Licence

[MIT](LICENSE). The original games belong to their owners.
