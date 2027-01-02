# Memory

A NEX has all the RAM to itself, in 8K pages. The framework's [mem.md](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/mem.md) explains pages, banks and the memory that NextZXOS uses. 16K bank `n` is pages `2n` and `2n + 1`.

## The page plan

This is the RAM after `boot_run` has returned. `src/spooge.h` has the names of the pages that SPO/OGE uses.

| Pages | Banks | What is there |
|---|---|---|
| 0, 1, 4, 5, 10, 11 | 0, 2, 5 | main memory. Your code and data are in 4 and 5, at 0x8000. The start-up is finished with the 6K at 0x4000 and with page 11. The NextZXOS system variables are in page 10 too, and file calls need them |
| 2, 3, 6 to 9, 12 to 17 | 1, 3, 4, 6 to 8 | reserved by NextZXOS. Read the framework's page before you use them |
| 18 to 23 | 9 to 11 | Layer 2, with the loading screen |
| **24 to 27** | 12, 13 | free |
| 28, 29 | 14 | where the original files and the NEX are on the card. **Keep them**: every read needs them |
| 30 | | the start-up writes the loading screen here. Free after that, for data |
| **31** | | free, for data or an 8K page of code |
| **32 to 39** | 16 to 19 | free |
| 40, 41 | 20 | the code of `boot` and `disk`. **Keep 41** while you use the calls of `disk.h`, and 40 until `start_menu` and `text_reader` of the library have finished |
| 42 | | the index of the pictures. **Keep it** while you use `pic_get`, `load_group` or `load_palette` |
| **43** | | free, for data or an 8K page of code |
| **44 to 47** | 22, 23 | free |
| **48 to 95** | 24 to 47 | free. `gfx/pictures.json` can use these |
| 90 to 95, or 80 to 95 | 45 to 47, or 40 to 47 | the memory of a .z80, with the `page` that `new` writes. In a game with no .z80 they are free, as above |
| **96 to 223** | 48 to 111 | free, on a Next with 2 MB only. `gfx/pictures.json` can use these too |

## The pages of a snapshot

The unpacked memory of a .z80 takes 6 pages at 48K and 16 at 128K, from `page` in `game.cfg` on. The start-up fills them, before the loading screen shows. Every read of that file copies from them.

The game can use the pages for something else when it has read all that it needs. From then on, `orig_read` of that file gives wrong bytes with no error, and so does `load_group` of a region with a piece in it. `pictures_again` still works while the region is in RAM. The pages get the snapshot back only at the next start.

Until then, give your regions, groups and code other pages.

## Add a bank for code

```
python3 lib/gitinit2gameshit/tools/sp.py bank add play 16
python3 lib/gitinit2gameshit/tools/sp.py bank add menu 31 --page
```

The first makes a 16K bank, the second an 8K page. Each gets a folder in `src/` with a list of its files. [game-code.md](game-code.md#load-and-draw) has an example, and the framework's [getting-started.md](https://github.com/StalePixels/gitinit2gameshit/blob/main/docs/getting-started.md#add-a-bank-and-call-code-in-it) has the steps in detail.

`sp.py` knows the banks of your code, but not the rest of the page plan. It accepts banks 14, 15 and 21, where the start-up can write over your code. It also does not read `gfx/pictures.json` or `game.cfg`. Choose a free bank from the table, and give your regions and groups other pages.

`python3 lib/gitinit2gameshit/tools/sp.py size` shows how full each bank and page is.

## Use all 2 MB

The NEX header says how much RAM the program needs. z88dk asks for 2 MB by itself when your code is in bank 48 or higher. It does not know about pages that only your data uses, such as those in `gfx/pictures.json` or `page` in `game.cfg`. When any of them is above 95, add `--nex-2mb` to the link line in the `Makefile`:

```make
		-o$(NAME) -create-app -subtype=nex -Cz"--clean --fullsize --main-fence 0xC000 --nex-2mb"
```

The game then needs a Next with 2 MB, so tell your players.
