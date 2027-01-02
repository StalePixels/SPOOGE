# Upgrade a game

A game has copies of SPO/OGE's code and tools. When SPO/OGE has a new version, `upgrade` puts what changed into those copies and keeps your own changes. It needs git and Python 3.9 or later.

Commit your game first, so that git can show you the result. Get the new SPO/OGE, then run `upgrade` in the folder of the game:

```
git -C path/to/SPOOGE pull
make -C path/to/SPOOGE
cd mygame
path/to/SPOOGE/spooge.py upgrade
```

It shows every change, asks, and writes only when you answer `y`. Then run `make` and your tests.

| Command | What it does |
|---|---|
| `spooge.py upgrade` | shows the changes, and asks before it writes |
| `spooge.py upgrade --dry-run` | shows the changes, and writes nothing |
| `spooge.py upgrade --yes` | writes with no question. With a conflict, it writes nothing |
| `spooge.py upgrade --yes --write-conflicts` | writes, also with conflicts |

## The version of a game

It is a line at the top of the game's `Makefile`:

```
# SPOOGE 0.2.0: the SPO/OGE version of this game (spooge.py upgrade).
```

`new` writes the line, and `upgrade` changes it. Do not edit it. A game without the line is at 0.1.0. Each version after the game's is one step, in order. When the game is at the version of this SPO/OGE, `upgrade` says so and changes nothing.

The framework has its own version, in the line that starts with `# gitinit2gameshit`, and its own tool, [`sp_upgrade.py`](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/tools.md#sp_upgradepy). `spooge.py upgrade` does not change the framework. You can run the two tools in any order.

## What changes

| Files | What happens |
|---|---|
| `spooge.mk`, and the files of SPO/OGE in `src/`, `tools/` and `gfx/` | A file that you did not change is replaced. In one that you changed, your changes and the new ones are merged |
| new files of SPO/OGE | added. The output gives their names and lengths, not their text |
| `src/boot/boot.lst`, `src/disk/disk.lst`, `src/main.lst` | new lines are added, and yours stay |
| `AGENTS.md`, `.gitignore` | only the part that SPO/OGE wrote |
| functions from `lib add` | only those that are in the game |
| `src/main.c`, `gfx/pictures.json` | only while they are as `new` made them |
| `game.cfg`, `README.md` | never. [game.cfg](game-cfg.md) has the settings that you can add |

A file of SPO/OGE that you deleted stays deleted, and the output says so when there is a new one. If you wrote a text of your own in place of SPO/OGE's part of `AGENTS.md`, it stays, and the output says that too.

## Conflicts

When you and SPO/OGE changed the same lines, `upgrade` cannot choose. It shows both:

```
<<<<<<< yours
your lines
=======
the lines of SPO/OGE
>>>>>>> SPO/OGE 0.2.0
```

Let it write them, with `y` or `--yes --write-conflicts`. Keep the lines that you want in each place, and delete the three marker lines. Then run `upgrade` again. The game stays at its old version until that run finds no conflict.

## Files in gfx/own/

`make` puts every file in `gfx/own/` in the NEX, for [`own_load`](library.md#data-of-your-own). In a game from 0.1.0, that folder can have files that the game builds in by itself. They would then be in the NEX twice, so `upgrade` stops. It names the files and the lines that use the folder, and writes nothing.

1. Move the files to another folder, such as `data/`.
2. Correct each path. `sp.py` writes `banks.mk`, so for a path in that file use its [`asset remove` and `asset add`](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/tools.md#sppy-asset-add). Look also for a path that a script puts together from parts.
3. Run `make`, then `upgrade` again.
