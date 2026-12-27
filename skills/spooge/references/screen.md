# Sprites and the frame rate

The examples here are from ChaseHQ. The files are in its `src/game/`.

# Part 5: sprites

Layer 2 has the world that stands still or scrolls as a whole. Hardware sprites have what moves on it. The tilemap has text and digits that change. `lib/gitinit2gameshit/docs/sprite.md` has the hardware.

## From masked pictures to tiles

A finished picture has one byte for each pixel. A sprite is 16x16. Cut each picture into tiles when the scene loads, not while it plays, and keep the tiles in RAM (`tiles.c`).

- A thing with up to 15 colours gets 4-bit tiles of 128 bytes. More colours need 8-bit tiles of 256 bytes. Pattern RAM is 16K: it holds 128 of the first or 64 of the second.
- 4-bit tiles take 16 entries of the sprite palette. Things share a group of 16 when their colours fit in it together. Copy the colours from the Layer 2 palette, so that there is one source.
- In 4-bit tiles, the transparent value is the low four bits of the transparent index. Keep that value free in each group.
- Leave out a tile that is wholly transparent.
- For each picture keep a list: the place of each tile in it, and the page and offset of its pixels.

Mirrored things use the mirror bits of the sprite, and need no tiles of their own.

## Pattern RAM is a cache

A game has more tiles than pattern RAM. For each picture:

1. Go through the things in view, nearest first, and give each tile that is in view a sprite.
2. A tile that is in pattern RAM keeps its slot. Mark the slot as used by this picture.
3. A tile that is not there gets a slot that this picture does not use. List it for the upload.
4. After the beam leaves the play area, upload the listed tiles and then all attributes, by DMA (`send` in `things.c`).

Clear the table of slots when a scene brings new tiles. If the tables say that a tile is in a slot and it is not, the wrong picture shows, so let the test compare them.

## Size and scaling

The hardware makes a sprite 2, 4 or 8 times larger, and nothing between. Smooth scaling is work done before the scene:

- Choose a row of sizes, each some percent smaller than the last. Draw each thing at each size on the hidden Layer 2 and cut the tiles from there (`scenery.c`, `sprite.c`).
- Make each size from the nearest larger picture that the original has. Its small pictures are drawn for their size and look better than a reduced large one.
- During play, a table turns a distance into a size.
- When the tiles do not fit in their pages, take a larger step between sizes and make them again.

A long thing that looks the same all along, such as a beam, is one column of tiles with hardware scaling.

## Order and edges

- The lowest sprite number is on top when bit 6 of NextReg 0x15 is 1. So number the nearest thing first.
- The clip window cuts at the edges of the play area. Leave out tiles that are wholly outside, before you give them a sprite.
- A thing behind the ground or a wall is cut at a row. Leave out the tiles below it. For the tile across the cut, upload a copy with the rows under the cut transparent.
- Write every sprite with five attribute bytes. A hidden sprite keeps bit 6 of attribute 3. Without that bit it has four bytes, and every sprite after it reads its bytes from the wrong place.
- Hide the sprites that the last picture had and this one does not have.

## The limits

- 128 sprites. Count tiles, not things. The nearest come first, so the farthest are lost first.
- There is a limit to what the hardware draws in one line. Bit 1 of port 0x303B says that a line had too many. Reading the port clears it.
- Pattern RAM limits the different tiles in one picture. Build the scene with the most, and count.

When a scene is over a limit: use fewer colours, give a large flat thing to Layer 2, or repeat tiles. Never let things flicker unless the original does.

# Part 6: the frame rate

The aim is a new picture on every frame. A frame is 312 video lines at 50 Hz and about 262 at 60 Hz, so measure work in lines.

## Measure first

Read the video line from NextRegs 0x1E and 0x1F, or let the emulator's script take the time when the program reaches a function. For each picture record: the lines from one flip to the moment when the next picture is ready, the frames since the last flip, and the sprites that found no slot. ChaseHQ's `test-game/auto.lua` does this.

Then build the worst case: a scene with the most of everything that the rules allow, held still by writing the state each frame (`test-game/worst.lua`). Work on that. An average over easy scenes hides the frames that a player notices.

Time each part of the picture by itself, and start with the one that takes most.

## What makes it fast

In this order. Each point gives more than those after it.

1. **28 MHz.** SPO/OGE's `main` sets it.
2. **Rules in steps, apart from the drawing** ([game.md](game.md#time)). A slow picture then costs smoothness and never speed. Put work that happens once a pass, such as the panel, in a picture without a pass.
3. **Two Layer 2 buffers.** Draw on the hidden one and flip. No drawing races the beam, and nothing is drawn twice to hide it. A panel that never changes is drawn once in both. The sprites have no second set, so change them right after the flip, while the beam is below the play area (`show_picture` in `run.c`).
4. **Work before the scene starts.** Tables for division, projection and size. Rows of the background at each width. Tiles at each size. Play then reads and copies. With 2 MB there is room.
5. **Draw what changed.** What stands still stays in both buffers. A scrolled background is a copy with another start, or a scroll register. A full redraw is the last choice.
6. **DMA copies.** `sp_dma_copy` and `sp_dma_fill` of the framework for a block. For many short runs in one picture, a routine that keeps the fixed part of the DMA program and sends only addresses and lengths (`road.c`).
7. **Assembly, where the measurement says so.** An inner loop that runs for each pixel, row or tile: unroll it, or let the program write the code for a row once and call it for each row (`sprite.c`). Follow the framework's rules for assembly, and keep the C version beside it as a comment.

**A DMA length of 0 means 64K.** It writes over all memory that is mapped. The framework's functions refuse 0, and your own DMA programs do not. So compare every computed length with 0 before the start, also one that wraps: 256 in one byte is 0. A run of 256 needs its high byte set to 1.

Two more faults that are hard to find later:

- An interrupt handler that changes an MMU slot puts it back. So does a function that a bank calls.
- Stop the copper before you load a palette if its list writes palette entries. The two share one index register.

If the busiest scene still takes more than a frame, look for work that can move to point 4 before you write more assembly.
