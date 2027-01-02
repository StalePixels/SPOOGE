/* The start-up, then the menu of test/menu_page.c in place of the game.
 *
 * run.py compares the screens, the variables of the items, and what is in the
 * registers before and after the menu. */
#include <stdint.h>
#include <arch/zxn.h>
#include <intrinsic.h>

#include "mem/mem.h"
#include "palette/palette.h"
#include "spooge.h"
#include "text_reader/text_reader.h"
#include "start/where.h"

volatile uint16_t test_stage;           /* 0xA501 before the menu, 0xA502 after it */
uint8_t test_before[11], test_after[11];
uint8_t test_palette[512];
uint8_t cheat_lives, cheat_time = 2, theme;
text_file_t readme = { 60 }, guide = { 61 };
orig_read_t guide_read = { 1, 0, 0, 61, 0 };

static void state(uint8_t *to)
{
    static const uint8_t registers[] = { 0x69, 0x6B, 0x6C, 0x6E, 0x6F, 0x50, 0x51, 0x52, 0x53, 0x56, 0x57 };
    uint8_t n;

    for (n = 0; n != sizeof(registers); ++n)
        to[n] = ZXN_READ_REG(registers[n]);
}

int main(void)
{
    intrinsic_di();
    ZXN_NEXTREG(REG_TURBO_MODE, 0x03);      /* 28 MHz */
    sp_far8(boot_run, SPO_PAGE_BOOT);
    state(test_before);
    test_stage = 0xA501;
    START_CALL(front_page);
    state(test_after);
    sp_pal_9bit_save(RPC_SELECT_TILEMAP_PALETTE_0, 0, test_palette, 0);
    test_stage = 0xA502;
    for (;;)
        ;
}
