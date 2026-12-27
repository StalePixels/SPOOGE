# The sound

The data of every sound comes from the player's file. The player code is yours. Start with a table in `docs/map.md`: each sound, when it plays, its priority, its format, and its time.

## AY music

Write a player in C for the original's own music format. It reads the original's patterns, envelopes and note table from RAM, and runs once for each interrupt of the original, which is 50 times a second. ChaseHQ's `src/game/tune.c` is one.

At 60 Hz, keep the 50 a second with a fraction, or the music is too fast.

The Next has three AY chips. Put the music on one and the effects on another, and neither has to stop for the other. Port 0xFFFD selects the chip and then the register, so an interrupt between the two writes of another player goes wrong. Let one function in the interrupt write all of the sound.

## Beeper sounds

The original holds the speaker on and off for exact times, and the CPU can do nothing else. Two ways, by what the game does during the sound:

- **The original stops for the sound.** Do the same. Set the CPU to a lower speed for the loop, switch interrupts off, and use the original's T-states. UrbanUpstart's `src/game/sound.c` runs one sound at 3.5 MHz with the original's timing and its tones at 14 MHz.
- **The game goes on, or must go on, during the sound.** Make samples from it before play. A routine adds up the on and off times of the original's loop, with the arguments from the original's table, and writes one level for each sample period. ChaseHQ's `src/game/effects.c` does it.

A sound that takes its noise from the Spectrum's ROM can read the Next's own ROM.

## Samples and speech

The original's speech is most often one bit or four bits for each sample. Take the rate from the T-states of its loop. Play it on a DAC, at a rate that something other than the main loop keeps:

- `lib/gitinit2gameshit/docs/sound.md` has a player that uses the zxnDMA. Its rules say what other DMA copies must do meanwhile.
- In ChaseHQ the copper writes a sample to the DAC on every second line, and the frame interrupt puts the next frame's samples in the copper's list (`src/game/sound.c`, `viewset.c`). DMA copies then stay free for the picture.

An AY's volume steps are not even. Turn a 4-bit volume into a DAC level with a table.

## Rules

- Keep the original's priorities: which sound stops which, and which are lost.
- The rules ask for a sound by its number and go on. The interrupt plays it.
- Pause, the end of a scene, and a load each leave silence.
- Check a tune by the values that go to the AY registers in each frame, and a sound by its length and its number of changes. Compare them with the original's. Ask the user to listen, because no check of numbers finds an ugly sound.
