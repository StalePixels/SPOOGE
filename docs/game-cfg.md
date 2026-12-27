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
| `nbn_path` | the folder on the server that has the file | no download |

A colour is one byte, `RRRGGGBB`.

An empty value turns off its own part only. With an empty `crc32`, for example, the program still checks the size.

`new` and `add` write `size` and `crc32` from your copy of the file. Leave them in. They stop the player from starting the game with another version of the original, with everything in the wrong place.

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
