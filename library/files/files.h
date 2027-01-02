/* File calls in a game that has its own pages where the ROM and the system
 * variables of NextZXOS are.
 *
 *     files_on();
 *     load_group(GROUP_LEVEL2);
 *     files_off();
 *
 * docs/library.md of SPO/OGE describes both functions. */
#ifndef FILES_H
#define FILES_H

/* Turns interrupts off, then maps the ROM and pages 10 and 11 in MMU0 to MMU3,
 * as every file call and every load of disk/disk.h needs them. The game must
 * not write over the system variables in page 10, at 0x5B00 to 0x5FFF. */
void files_on(void);

/* Puts the game's pages and its interrupts back. One pair can be inside
 * another: only the outer one does something. */
void files_off(void);

#endif
