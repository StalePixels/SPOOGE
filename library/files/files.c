#include <stdint.h>
#include <arch/zxn.h>

#include "irq/irq.h"
#include "mem/mem.h"
#include "files/files.h"

#define ROM 0xFF

static uint8_t depth, interrupts;
static uint8_t pages[4];

void files_on(void)
{
    uint8_t n;

    if (depth++)
        return;
    interrupts = sp_irq_save();
    for (n = 0; n != 4; ++n)
        pages[n] = sp_mmu_slot_get(n);
    ZXN_WRITE_MMU0(ROM);
    ZXN_WRITE_MMU1(ROM);
    ZXN_WRITE_MMU2(10);
    ZXN_WRITE_MMU3(11);
}

void files_off(void)
{
    uint8_t n;

    if (--depth)
        return;
    for (n = 0; n != 4; ++n)
        sp_mmu_slot_map(n, pages[n]);
    sp_irq_restore(interrupts);
}
