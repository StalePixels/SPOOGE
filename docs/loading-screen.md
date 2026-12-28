# The loading screen

The program can show the original loading screen on Layer 2. You say where it is in the original file, in `game.cfg`:

```
[loading]
file = 1
place = 149:6912
```

`file` is the number of the file. `place` is `offset:length`, in bytes from the start of the file. A Spectrum screen has 6912 bytes, 6144 of pixels and then 768 of colours. When it is not in one piece, give each piece, in the order of the screen, with a space between them. The lengths must add up to 6912.

## In a TAP

A TAP is a row of blocks. Each block starts with 2 bytes for its length, low byte first, and 1 flag byte. The data comes next, and 1 checksum byte ends the block. The screen is usually a block of its own, with 6912 bytes of data.

This Python program lists the data of each block, already written as a `place`. Save it as `blocks.py`:

```python
import sys

data, at = open(sys.argv[1], 'rb').read(), 0
while at < len(data):
    length = data[at] + 256 * data[at + 1]
    print(f'{at + 3}:{length - 2}')
    at += 2 + length
```

For an invented tape, with a BASIC loader, a screen and a block of code, `python3 blocks.py GAME.TAP` prints:

```
3:17
24:100
128:17
149:6912
7065:17
7086:16384
```

The blocks of 17 bytes are the tape headers. The screen is the one with 6912 bytes, so the setting is `place = 149:6912`.

By hand, the screen's block starts at offset 146, after the blocks before it. Its length and flag take 3 bytes, and 146 + 3 is 149.

If no block has 6912 bytes, the tape has a loader of its own, or the screen is a part of a longer block. Use the search below.

## In a DSK

A DSK is an image of a disk. It starts with a header of 256 bytes. Each track then has a header of 256 bytes, followed by its sectors. The track headers are not data of the game, but they are in the file. So a screen that goes on from one track to the next is in pieces in the file.

An invented disk has 9 sectors of 512 bytes in each track, so a track has 4608 bytes of data and takes 4864 bytes in the file. The screen's file starts on track 1 with a +3DOS header of 128 bytes, and the screen comes after it.

| | Calculation | Result |
|---|---|---|
| Data of track 1 | 256 + 1 × 4864 + 256 | 5376 |
| Start of the screen | 5376 + 128 | 5504 |
| Its bytes on track 1 | 4608 - 128 | 4480 |
| Data of track 2 | 256 + 2 × 4864 + 256 | 10240 |
| The rest of the screen | 6912 - 4480 | 2432 |

```
place = 5504:4480 10240:2432
```

Real disks are often not as regular as this one. It is easier to search.

## In a .z80

A snapshot has no loading screen. It has the screen of the moment when somebody made it, and `place` can point to that. A place is in the unpacked memory ([game-cfg.md](game-cfg.md#a-z80-snapshot)), so at 48K the screen is

```
place = 0:6912
```

At 128K the screen is in bank 5, so it is `81920:6912`, or in bank 7, `114688:6912`, when the game shows that one.

## Search for it

Start the original in an emulator, stop it while the loading screen is complete, and save the screen as an SCR file. That file is the 6912 bytes. This program looks for them in a TAP or a DSK, and steps over the track headers. Save it as `find_screen.py`:

```python
import sys

data = open(sys.argv[1], 'rb').read()
screen = open(sys.argv[2], 'rb').read()[:6912]
runs = [(0, len(data))]                     # the parts of the file that hold data
if data[:8] in (b'MV - CPC', b'EXTENDED'):  # a DSK
    runs, at = [], data.find(b'Track-Info', 256)
    while at >= 0:
        head, sector, sectors = data[at:at + 256], at + 256, []
        for n in range(head[21]):
            info = head[24 + 8 * n:32 + 8 * n]
            size = info[6] + 256 * info[7] or 128 << info[3]
            sectors.append((info[2], sector, size))
            sector += size
        runs += [(start, size) for _, start, size in sorted(sectors)]
        at = data.find(b'Track-Info', sector)
found = b''.join(data[start:start + size] for start, size in runs).find(screen)
if found < 0:
    sys.exit('not found')
pieces, need = [], 6912
for start, size in runs:
    if found >= size:
        found -= size
    elif need:
        take = min(size - found, need)
        if pieces and sum(pieces[-1]) == start + found:
            pieces[-1][1] += take
        else:
            pieces.append([start + found, take])
        need, found = need - take, 0
print('place =', *(f'{offset}:{length}' for offset, length in pieces))
```

```
$ python3 find_screen.py GAME.DSK screen.scr
place = 5504:4480 10240:2432
```

`not found` means that the bytes are not in the file as they are on the screen, one after the other. The loader can take them from places that are not next to each other. You then have to read the loader to find the pieces. It can also unpack or unscramble them:

- A packed screen cannot be the loading screen of `game.cfg`. Leave `place` empty, and let your game unpack it and show it ([game-code.md](game-code.md#data-that-is-not-ready-to-use)).
- A scrambled screen, with each byte changed in its place, works when it has a mask, because the mask is made from the bytes in the file. With no mask it looks scrambled.

## Check it

Run `make`. It stops when the lengths do not add up, or when a piece is after the end of the file. It cannot see whether the bytes are a screen. For that, start the NEX, or look at the picture on your computer:

```
tools/masks.py png loading
```

This writes `art/loading/screen.png`, the pixels in black and white.

## In your own colours

With no mask, the program shows the screen in the Spectrum's colours. To colour it yourself, treat it as a picture with the name `loading/screen` ([pictures.md](pictures.md)). It is not in `gfx/pictures.json`. Its set is `loading`, which has all 256 indexes.

```
tools/masks.py png loading
# draw in art/loading/screen.png, then:
tools/masks.py palette loading art/loading/screen.png
tools/masks.py make loading
make
```
