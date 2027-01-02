# What the player sees

`boot_run`, the first call in `src/main.c`, is the start-up. It returns when every original file is on the card, checked and open. Only an [optional file](game-cfg.md#an-optional-file) can be missing. This page has its screens in order, and the cause of each error.

## The steps

The title from `game.cfg` is at the top of each screen. The program takes the files in the order of `game.cfg`, one at a time.

1. **The card.** The program looks for the file in the folder of the NEX and compares its size. This has no screen of its own.
2. **Connecting.** The file is not on the card and has an `nbn_path`. The program talks to the WiFi module and then to the server.
3. **Downloading.** A bar and a count, such as `84K / 164K`. When a block arrives damaged, the bar goes back to the start of that block and the program asks for it again.
4. **Checking.** The CRC32 of the file, with the bar again. It runs at every start, not only after a download. With no `crc32` in `game.cfg`, this step is not there.
5. **Unpacking.** A .z80 goes to its pages in RAM. This has no screen of its own.
6. **The loading screen.** After the last file, the text goes off and Layer 2 shows the original loading screen. It stays until your game draws something else. With no `place` in `game.cfg`, the screen is empty, in the colour `background`.

The bottom lines, "Powered by NextBestNetwork" and "Built with SPO/OGE", are there while the program connects and downloads.

## The errors

An error is in the colour `error`, with "ENTER Retry" under it. ENTER starts again from the first file. So the player can switch WiFi on or change the card, then press ENTER.

Errors about a file start with its name:

| Text | Cause |
|---|---|
| `GAME.TAP is missing` | The file is not in the folder of the NEX, and it has no `nbn_path`. An optional file does not give this error. |
| `GAME.TAP is the wrong size` | The size is not the `size` in `game.cfg`, or the file is empty. During a download: the server's file has another size. The program then saves nothing. |
| `GAME.TAP is not the right file` | The size is right and the CRC32 is not the one in `game.cfg`. It is another version of the game, or the file is damaged. A download with this error is deleted. A file that was on the card stays. |
| `GAME.TAP cannot be read` | The card gave an error, or the file is in too many pieces on it. `.DEFRAG GAME.TAP` in NextZXOS puts it in one piece. |
| `GAME.Z80 cannot be unpacked` | The snapshot is damaged, its machine is not a 48K or a 128K, or its memory has another size than `unpacked`. With a `crc32` in `game.cfg`, a wrong file already stops at the check before this. |

The others are about the download, the card or the NEX:

| Text | Cause |
|---|---|
| `No answer from the WiFi module` | The Next has no WiFi module, or the module does not answer at 115200 baud. For an optional file, the game starts. |
| `Cannot connect to the server` | The Next is not on a WiFi network, the server is off, or `host` or `port` is wrong. For an optional file with no WiFi network, the game starts. |
| `The server does not have the file` | The server's answer was not a file. Compare `nbn_path` and `name` with the server. |
| `The download stopped` | No more data came. |
| `The data arrived damaged` | A block was wrong each time the program asked for it. |
| `The SD card is full` | There is no room for the file. |
| `Cannot write to the SD card` | NextZXOS could not make, write or rename the file. |
| `Cannot read the program file` | The program cannot read the data at the end of its own NEX. The card gave an error, the NEX is in too many pieces (`.DEFRAG` helps here too), or something other than NextZXOS's `.nexload` started it and closed the file. |

A failed download leaves no file. After a power cut a `.TMP` file can stay, and the next download replaces it.

The texts are in `src/boot/ui.c`, and the results that they belong to are in `src/spooge.h`.
