# The engine

Build it from `docs/map.md`, for the Next, and not from the original's routines. Use C, assembly or both. Go back to the original's code only when the map has a hole, and then fill the hole in the map.

## Order of work

1. Draw one screen of the game from the loaded data, with pictures as they are.
2. Let the player's thing move under the original's controls.
3. Add the rules one at a time, each with its numbers from the map.
4. Add title, menus, panel, scores, levels and endings.
5. Compare with the original, and correct.

Build and run after each step.

## Files

- Main memory has what must always be there: the loop, the shared state, the interrupt handler, and what changes MMU slots. Rules, drawing, sound and menus each have a bank.
- Keep the rules apart from the drawing, in other files. The rules change the state and never the screen. The drawing reads the state and never changes it. Part 6 needs this, and so does every test.
- Give state variables plain names that are not `static` when a test must read them. The link map then has their addresses.
- Data that differs from level to level comes from the original's tables. The code has no table of its own for what the file already has.
- Write no text of the original in a source file. Print it from the loaded data. For a BASIC program, take a string by its line and its place in the line.

`orig8`, `orig16`, `orig_copy` and `ORIG` read the original by its own addresses. Add them with `spooge.py lib add`: `SPOOGE/docs/library.md` has them, and also `files_on` for a file call in a game that maps its own pages over the ROM.

If the data is changed in place on the disk, put your own function around `load_group` that undoes it. If data is packed, load it to spare pages, then unpack it to where the game reads it.

## Time

The original does its work once a pass, at a rate that its own speed sets. Keep that rate, whatever the Next can do.

- A **step** is one fiftieth of a second. A **pass** is a fixed number of steps, from the map.
- Decisions happen once a pass, by the original's rules: collisions, scores, random numbers, what an enemy does next.
- Movement is spread over the steps of the pass. The sum over a pass is the original's exactly, so carry the remainder.
- Count frames in the interrupt. Before each picture, run as many steps as frames have gone by, up to a small limit. When a picture takes too long, the game stays on time.
- At 60 Hz, use a fraction of a step for each frame, with its remainder.
- When the original has no clock, and its speed is how long its code takes, count that time with `SPEND` and `spend_frame` from `SPOOGE/docs/library.md`.

If the original's movement is itself the look of the game, such as whole character cells in a puzzle, keep it.

## Compare with the original

Choose by what the game is. Do the strongest one that you can. `tools/z80.h` of the project runs the original's own code in a test on your computer, and counts its T-states. Do not write another Z80.

- **Same input, same state.** Give both programs the same keys and the same random seed, the original in an emulator of its own machine. At fixed points, compare what the player and the rules can see: position, score, lives, flags, text. In a text game, do this for each command of whole games.
- **Same formula, same table.** For an action game, take each formula of the map and compare the results of your code with values that you work out in Python, over the whole range of the input.
- **Same time.** Measure how long the original takes for a fixed thing, such as one level of the clock, a jump or a scripted scene. Yours takes the same.

Correct a difference where it starts. Keep a fault of the original, and write in a comment that it is one.
