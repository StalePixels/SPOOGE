# game.cfg

`game.cfg` has the settings of the game. `make` checks it, stops at a wrong value and names it, and builds the settings into the NEX. The player never sees the file.

A number is decimal, or hexadecimal with `0x`. A comment has a line of its own that starts with `#`. A `#` after a value is part of the value. Texts have printable ASCII characters only.

## The keys

| Section and key | What it does | Default, when it is empty |
|---|---|---|
| `[game]` `title` | the top line of the start-up screen, 40 characters at most. `new` writes the name of the game | the line is blank |
| `[colours]` `background` | the background of the start-up screen | `0x00` |
| `text` | the status, the file name and the count | `0xB6` |
| `title` | the title | `0xFF` |
| `bar` | the full part of the bar | `0xF8` |
| `bar_background` | the rest of the bar | `0x24` |
| `error` | an error | `0xF0` |
| `key` | the background of the word ENTER. Its letters have the colour `background` | `0xB6` |
| `[server]` `host` | the NBN server | `cdn.nextbestnetwork.com` |
| `port` | its port | `48128` |
| `[loading]` `file` | the number of the original file that has the loading screen | `1` |
| `place` | where the loading screen is in that file ([loading-screen.md](loading-screen.md)) | no loading screen |
| `[file1]` to `[file4]` `name` | the name of the original file, on the card and on the server | `make` stops |
| `size` | its size in bytes | the size is not checked |
| `crc32` | its CRC32, 8 hexadecimal digits | the CRC32 is not checked |
| `unpacked` | for a .z80 only: the size of the memory in it, `49152` at 48K or `131072` at 128K | `make` stops |
| `page` | for a .z80 only: the first 8K page of RAM for that memory, from 48 | `make` stops |
| `nbn_path` | the folder on the server that has the file | no download |
| `optional` | `yes`: with no WiFi, the game starts without the file | `no` |

A colour is one byte, `RRRGGGBB`.

An empty value turns off its own part only. With an empty `crc32`, for example, the program still checks the size.

`new` and `add` write `size` and `crc32` from your copy of the file. Leave them in. They stop the player from starting the game with another version of the original, with everything in the wrong place.

## A .z80 snapshot

A .z80 is the memory of a Spectrum at one moment, usually packed. A file with a name that ends in `.z80`, in any case, is a snapshot. The start-up unpacks it to RAM, and from then on a place in this file is a place in the unpacked memory. This is so in `place`, in `gfx/pictures.json`, in `tools/masks.py` and in `orig_read`.

| Machine | A place is | RAM |
|---|---|---|
| 48K | the address less 0x4000 | 6 pages |
| 128K | bank `n` at `n` × 16384, plus the offset in the bank | 16 pages |

`size`, `crc32` and the download are about the file itself, as it is on the card.

`new` and `add` write `unpacked` and `page`. They take the highest pages in 1 MB: 90 to 95 for a first snapshot at 48K, and 80 to 95 at 128K. You can change `page`. `make` stops when two snapshots share a page. It does not compare these pages with your code or with `gfx/pictures.json` ([memory.md](memory.md#the-pages-of-a-snapshot)).

Versions 1, 2 and 3 of the format work, for a 48K and a 128K machine, also with an Interface I or an M.G.T. interface. `new` stops at any other file and says why. The registers in the snapshot are not used, and the game never runs it.

## The download

`nbn_path` is a folder. The program puts a `/` and the `name` after it, and asks the server for that. So `name` must be the name of the file on the server, letter for letter. Spaces are allowed in both, and need no quotes.

These two files are on the default server. It shows what is in a zip as a folder, with `_CONTENTS` after the zip's name.

```
[file1]
name = Chase HQ.dsk
nbn_path = /pub/sinclair/games/c/ChaseH.Q..dsk.zip_CONTENTS
```

```
[file1]
name = URBANUPS.TAP
nbn_path = /pub/sinclair/games/u/UrbanUpstart.tap.zip_CONTENTS
```

With no `nbn_path` there is no download, and the player puts the file on the card. When no file has an `nbn_path`, `make` leaves the network code out of the NEX.

The program downloads a file only when the card does not have it. It never overwrites an original file that is on the card, even a wrong one. The player gets an error and decides.

During a download the file has the ending `.TMP`: `GAME.TAP` is `GAME.TMP` until it is complete and checked. The program does replace or delete a file with that name.

## An optional file

A file with `optional = yes` is one that the game can do without, such as a text with the instructions:

```
[file2]
name = GUIDE.TXT
size = 6380
crc32 = 0x3C03C96B
nbn_path = /a folder
optional = yes
```

The program treats it as every other file, with one difference. When the file is not on the card and the Next has no WiFi, the game starts without it. No WiFi means that no module answers, or that the module is not on a network. The program tries again at the next start.

With WiFi, a download that fails is an error, as for every file. A wrong file on the card is always an error. With no `nbn_path`, the game starts when the file is missing.

At least one file must not be optional. The file with the loading screen must not be either.

In the game, `orig_maps[1].size` is 0 when `[file2]` is not there, and every read of it returns `SPO_READ`. Do not use the file in `gfx/pictures.json` for a picture that the game always needs.
