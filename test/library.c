/* The start-up, then a use of each function of the library in place of the game.
 *
 * run.py compares `out`, which is copied to page OUT_PAGE, and the pages that the
 * loads fill. The probe sets test_go, and reads test_done. */
#include <stdint.h>
#include <string.h>
#include <arch/zxn.h>
#include <intrinsic.h>

#include "irq/irq.h"
#include "mem/mem.h"
#include "spooge.h"
#include "orig/orig.h"
#include "own/own.h"
#include "files/files.h"
#include "spend/spend.h"

#define OUT_PAGE    223
#define ORIG_PAGE   50          /* 20000 bytes of the first file */
#define FIRST       0x5B00U     /* the address that they get */
#define GAME_PAGE   70          /* 4 pages in place of the ROM and pages 10 and 11 */

volatile uint8_t test_go;
volatile uint8_t test_done;

static orig_read_t request = { 0, 0, 20000, ORIG_PAGE, 0 };
static uint8_t vectors[63];

static struct {
    uint8_t read;
    uint8_t byte[3];            /* at 0, 8191 and 8192 */
    uint16_t word[2];           /* at 8191 and 16383 */
    uint8_t copied[300];        /* from 8100 */
    uint8_t window[6];          /* 8189 to 8194, with slots 2 and 3 */
    uint8_t slot7;              /* is slot 7 as it was? */
    uint8_t loads[3];
    uint8_t inside[4];          /* MMU0 to MMU3 between files_on and files_off */
    uint8_t nested[4];          /* and after an inner pair */
    uint8_t load;               /* own_load there */
    uint8_t quiet;              /* no interrupt came there */
    uint8_t outside[4];
    uint8_t alive;              /* interrupts come again */
    uint8_t hz60;
    uint32_t length;
    uint8_t pictures, ticks;    /* 3 frames and 100 T-states */
    uint32_t left;
    uint8_t late_pictures, late_ticks;
} out;

static void slots(uint8_t *to)
{
    uint8_t n;

    for (n = 0; n != 4; ++n)
        to[n] = sp_mmu_slot_get(n);
}

static void ticks_wait(uint8_t n)
{
    uint8_t from = spend_ticks;

    while ((uint8_t)(spend_ticks - from) < n)
        ;
}

static void orig_test(void)
{
    uint8_t old = sp_mmu_slot_get(7), n;

    out.read = (uint8_t)(uint16_t)sp_far8_ptr(orig_read, &request, SPO_PAGE_DISK);
    orig_memory(ORIG_PAGE, FIRST);
    out.byte[0] = orig8(FIRST);
    out.byte[1] = orig8(FIRST + 8191);
    out.byte[2] = orig8(FIRST + 8192);
    out.word[0] = orig16(FIRST + 8191);
    out.word[1] = orig16(FIRST + 16383);
    orig_copy(out.copied, FIRST + 8100, sizeof(out.copied));
    orig_window(2, FIRST + 8189, 2);
    for (n = 0; n != 6; ++n)
        out.window[n] = *ORIG(FIRST + 8189 + n);
    ZXN_WRITE_MMU2(10);
    ZXN_WRITE_MMU3(11);
    out.slot7 = sp_mmu_slot_get(7) == old;
}

static void files_test(void)
{
    uint8_t n, from;

    for (n = 0; n != 4; ++n)
        sp_mmu_slot_map(n, GAME_PAGE + n);
    files_on();
    from = spend_ticks;
    slots(out.inside);
    files_on();
    files_off();
    slots(out.nested);
    out.load = own_load(OWN_SMALL, 65);
    out.quiet = spend_ticks == from;
    files_off();
    slots(out.outside);
    ticks_wait(2);
    out.alive = 1;
}

static void spend_test(void)
{
    uint8_t from;

    spend_start(SPEND_48K);
    out.hz60 = sp_video_is_60hz();
    out.length = spend_length;
    from = spend_ticks;
    SPEND(3 * spend_length + 100);
    while (spend_frame())
        ++out.pictures;
    out.ticks = spend_ticks - from;
    out.left = spent;

    spend_start(SPEND_48K);
    from = spend_ticks;
    SPEND(5 * spend_length);
    while (spend_frame())
        if (!out.late_pictures++)
            ticks_wait(3);
    out.late_ticks = spend_ticks - from;
}

int main(void)
{
    uint8_t *table = vectors + (0x20 - ((uint8_t)(uint16_t)vectors & 0x1F)), old;

    intrinsic_di();
    ZXN_NEXTREG(REG_TURBO_MODE, 0x03);      /* 28 MHz */
    sp_far8(boot_run, SPO_PAGE_BOOT);
    while (!test_go)
        ;
    orig_test();
    out.loads[0] = own_load(OWN_SMALL, 60);
    out.loads[1] = own_load(OWN_BIG_FILE, 61);
    out.loads[2] = own_load(OWN_COUNT, 60);
    sp_irq_im2_on(table, spend_tick);
    files_test();
    spend_test();
    intrinsic_di();
    old = sp_mmu_slot_get(7);
    ZXN_WRITE_MMU7(OUT_PAGE);
    memcpy(SP_PTR(0xE000), &out, sizeof(out));
    ZXN_WRITE_MMU7(old);
    test_done = 1;
    for (;;)
        ;
}
