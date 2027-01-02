# Tests

```
test/run.py              every job
test/run.py damage       one job, or more
```

`run.py` makes games with `spooge.py`, builds them with `make`, and runs them in the emulator with pinesy-harness. A job prints the checks that failed. The exit status is 0 only when every check passed. You need Docker, and Python 3.9 or later.

Set these variables. `run.py` stops and names the one that is missing.

| Variable | What it is |
|---|---|
| `PINESY_HARNESS` | the folder of pinesy-harness |
| `SPOOGE_RUNS` | the originals (`files/`), the games (`games/`), and the results of each job (`jobs/NAME/`, with every check in `checks.txt`) |
| `PINESY_HARNESS_IMAGES` | the clones of the SD card. A job deletes its clone when it ends |
| `SPOOGE_LIVE_DSK`, `SPOOGE_LIVE_TAP` | for `live` only: the original files `Chase HQ.dsk` and `URBANUPS.TAP` on this computer |

Every run looks at the title, the colours and the two credit lines. No check uses a screenshot.

## Jobs

| Job | What it checks |
|---|---|
| `generator` | `spooge.py` refuses a wrong name, a path, too many files, or a missing file, for `new` and for `add`. It leaves nothing behind and does not change `game.cfg`. The size and the CRC32 in `game.cfg`. The default server. The network code is in a game with a download only, and the code for a .z80 in a game with one only. `tools/originals.py` unpacks each form of .z80, and `new` refuses each broken one. The pages that `new` gives, and what `game.cfg` refuses. |
| `live` | Two real files, a disk image and a tape, from the public NBN server: each is the same as the file on this computer. Layer 2 has the loading screen of the tape. The second run does not connect. |
| `own` | A game as `spooge.py` makes it, with no download. The file is missing, too short, too long, or has a wrong byte: the error names it, ENTER checks again, and the file does not change. With the right file the game starts. |
| `keep` | The same wrong files in a game with an `nbn_path`. The game never connects. |
| `first` | The first run downloads the file. The second run, on the same card, does not connect. |
| `damage` | A block with a wrong checksum: the bar goes back to the start of the block, moves again and ends full. The link closes inside a block: the error, then ENTER downloads the whole file. |
| `damaged` | A block that is damaged on every try. |
| `badcrc` | The server's file has the right size and a wrong byte. It never gets its name, and no TMP file stays. |
| `power` | The machine stops during a download. The next run, on the same card, downloads again. |
| `uart1` | UART 1 is selected before the start, and there is an old TMP file longer than the download. |
| `refused`, `noserver`, `nomodule` | The server refuses, nothing listens on the port, there is no WiFi module. |
| `othersize` | The server's file has another size than `game.cfg`. The download does not begin. |
| `full` | The card has room for a part of the file only. |
| `appears` | The file is on the card when its own download ends. It stays as it is, right or wrong, and the TMP file goes. |
| `loose` | An empty `size` and an empty `crc32` each turn off their own check only. |
| `four` | Four files, two of them downloads, one of those a disk image. Then the operations below, with no masks and the loading screen in two pieces. |
| `art-disk` | The operations with a mask for every picture, and the loading screen in two pieces in the disk image. |
| `art-tape`, `blank-tape` | The operations with and without masks, and the loading screen in one piece in the TAP. |
| `art-snap` | The operations with a mask for every picture, on four .z80 files: version 1 packed and plain, version 2 at 48K, version 3 at 128K with packed and plain pages. The memory of each one in its pages, and the loading screen from `0:6912`. |
| `broken` | A .z80 with no `crc32` that is cut off, damaged or of another machine: the error names it, for each kind. Then a good one, with no masks. |
| `library`, `library-pictures` | Each function of the library, in a game without pictures and in one with them: the original's bytes over the ends of pages, files of `gfx/own/` in their pages, the MMU slots and interrupts around `files_on` and `files_off`, and the pictures and frames of `spend_frame`, also when it is late. |
| `optional` | A game with an optional second file. No module, and a module that is not on a WiFi network, with three versions of its firmware: the game starts, the size of the file is 0, and a read of it fails, while the files before and after it are right. With WiFi the file is downloaded. Then it is on the card, and the game does not connect. |
| `optional-errors` | The same game with WiFi. No server, a refusal and a wrong CRC32 from the server are errors, and the download leaves nothing. A wrong file on the card is an error with no module too, and stays as it is. |
| `menu-page`, `menu-bank` | `start_menu` and `text_reader`, in an 8K page and in a 16K bank. Each kind of item by its keys, with its variable and its row, and the colours of a value, under the longest name, a short one, and one that is too long. The reader at the first line, the last line, and lines that are wrapped. `README.TXT` present, absent, empty, too large, of the largest size with any bytes, in one line, and with new lines only. An optional original file that is missing, with no download. What the menu puts back. |
| `upgrade` | `spooge.py upgrade`, with no emulator. A new game has the version line and is current. A 0.1.0 game of each state in `bases/`, with no changes, gets the files of a new game and builds to the same NEX. Changes of the game that merge, a conflict, files in `gfx/own/`, a game that has everything new, and a second run. SPO/OGE in a folder with no git and no framework. Two steps, with a changed library function. `sp_upgrade.py` before and after give the same game. |
| `tools` | `spooge.py lib add`: what it adds, and what it refuses. `dis.py`, `leaks.py` and `z80.h` on a small original. It needs no emulator, but a C compiler: `cc`, or the one in `CC`. |

The operations are reads from every file, over the ends of pages, and `load_group`, `pictures_again`, `pic_get` and `load_palette` for two groups from two files. The checks compare the RAM, the Layer 2 bytes and the hardware palette with the bytes of the originals and with what the tools of the game say.

`live` downloads from the default server of `game.cfg`, and compares with the files in `SPOOGE_LIVE_DSK` and `SPOOGE_LIVE_TAP`.

## Files

`data.py` writes the synthetic original files, with the memory of each .z80, the tables of pictures, a PNG for every picture, and the operations with the bytes that they must leave.

`main.c` is `src/main.c` of the games with pictures: the start-up, then the operations in `OPS.BIN`.

`library.c` is `src/main.c` of the games with the library. `menu.c` and `menu_page.c` are `src/main.c` and the menu of the games with `start_menu`. Their runs use the steps of pinesy-harness, and not `probe.lua`. `z80test.c` has small programs for `tools/z80.h`.

`nbnserver.py` is the server, with faults on request. Each job has its own, on a free port. `run.py` writes the port into the NEX in place of the one in `game.cfg`.

`probe.lua` runs in the emulator. It writes what the start-up shows to `events.txt`, presses ENTER, and saves the memory. It finds the program's variables through the link map. It stops the machine when its steps are complete.

`full` marks the free clusters of its card as bad. In `appears` the NEX looks for another name at first, and the probe changes the name in memory during the download.

Runs with a network keep the speed of the machine, and at most 8 emulators run at a time.
