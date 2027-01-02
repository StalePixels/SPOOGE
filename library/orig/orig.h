/* The original's memory, by its own addresses, after its bytes are in RAM:
 * a region of gfx/pictures.json, or an unpacked .z80.
 *
 *     orig_memory(DATA_MAIN, 0x8000);         a region with "first": "0x8000"
 *     lives = orig8(0x9C40);
 *
 * docs/library.md of SPO/OGE describes each function. */
#ifndef ORIG_H
#define ORIG_H

#include <stdint.h>

extern uint8_t orig_page;       /* the page that has orig_first at its start */
extern uint16_t orig_first;
extern uint16_t orig_delta;     /* from an address of the original to the window */

/* Says where the original's memory is: its address `first` is the first byte of
 * page `page`. Call it first, and again for another block. */
void orig_memory(uint8_t page, uint16_t first);

/* A byte, and a word with its low byte first. */
uint8_t orig8(uint16_t address);
uint16_t orig16(uint16_t address);

/* Copies n bytes to `to`, which must be below 0xE000. */
void orig_copy(void *to, uint16_t address, uint16_t n);

/* Maps `slots` pages, from the one that has `address`, in MMU slots `slot` and
 * up, and leaves them there. ORIG(a) is then a pointer to a byte in them. Not
 * slot 6, and not a slot that holds code, the stack or data of the program. */
void orig_window(uint8_t slot, uint16_t address, uint8_t slots);

#define ORIG(a) ((uint8_t *)(uint16_t)((uint16_t)(a) + orig_delta))

#endif
