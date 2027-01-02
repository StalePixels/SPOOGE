/* The time of the original, for a game with a speed that came from how long its
 * code took. The rules add up that time in T-states, and the game then shows a
 * picture for each frame of it:
 *
 *     SPEND(1200);                    in the rules, where the original worked
 *
 *     while (spend_frame())           after a pass of the rules
 *         picture();
 *
 * docs/library.md of SPO/OGE describes each function. */
#ifndef SPEND_H
#define SPEND_H

#include <stdint.h>

/* T-states in a frame of the original's machine. */
#define SPEND_48K   69888UL
#define SPEND_128K  70908UL

extern uint32_t spent;                  /* T-states that no frame has used yet */
extern uint32_t spend_length;           /* T-states of the original in a frame of this display */
extern volatile uint8_t spend_ticks;    /* frames so far */

#define SPEND(t) (spent += (t))

/* Starts the time, with SPEND_48K or SPEND_128K. At 60 Hz a frame has five
 * sixths of it. */
void spend_start(uint32_t frame);

/* Counts a frame. Call it in the frame interrupt. */
void spend_tick(void);

/* Returns 0 when less than a frame is left in `spent`; the rest stays for the
 * next pass. Else it takes a frame from `spent`, waits until that frame begins,
 * and returns 1: show a picture. When the program is late, it takes the frames
 * that have gone by too, so a picture is left out and not time. */
uint8_t spend_frame(void);

/* Forgets how late the program is. Call it after work that is not in `spent`,
 * such as a load. */
void spend_sync(void);

#endif
