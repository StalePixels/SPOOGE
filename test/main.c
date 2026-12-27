/* The start-up, then the operations of OPS.BIN in place of the game.
 *
 * run.py writes OPS.BIN, a record of 16 bytes for each operation, and compares
 * the RAM pages that the operations leave. The first byte of a record is the
 * operation, and then its result. The probe reads test_done, and sets test_go
 * when it has read what the start-up leaves. */
#include <errno.h>
#include <stdint.h>
#include <string.h>
#include <arch/zxn.h>
#include <arch/zxn/esxdos.h>
#include <intrinsic.h>

#include "mem/mem.h"
#include "spooge.h"

#define OPS_MAX     48
#define OPS_PAGE    223         /* where the records go, with the results */

typedef struct {
    uint8_t op;
    uint8_t arg[15];
} op_t;

static op_t ops[OPS_MAX];
volatile uint8_t test_go;
volatile uint8_t test_done;

/* arg: from page, to page, pages */
static void copy(const uint8_t *arg)
{
    uint8_t i;

    for (i = 0; i < arg[2]; ++i) {
        ZXN_WRITE_MMU6(arg[0] + i);
        ZXN_WRITE_MMU7(arg[1] + i);
        memcpy(SP_PTR(0xE000), SP_PTR(0xC000), 8192);
    }
}

/* arg: page, pages, value */
static void fill(const uint8_t *arg)
{
    uint8_t i;

    for (i = 0; i < arg[1]; ++i) {
        ZXN_WRITE_MMU7(arg[0] + i);
        memset(SP_PTR(0xE000), arg[2], 8192);
    }
}

static uint8_t run(op_t *o)
{
    void *group;

    switch (o->op) {
    case 'R':                   /* orig_read_t */
        return (uint8_t)(uint16_t)sp_far8_ptr(orig_read, o->arg, SPO_PAGE_DISK);
    case 'G':                   /* group */
        return load_group(o->arg[0]);
    case 'A':                   /* group */
        group = (void *)(uint16_t)o->arg[0];
        return (uint8_t)(uint16_t)sp_far8_ptr(pictures_again, group, SPO_PAGE_DISK);
    case 'P':                   /* set, palette */
        return load_palette(o->arg[0], o->arg[1]);
    case 'I':                   /* picture; its record goes to arg + 2 */
        pic_get(*(uint16_t *)o->arg, (pic_t *)(o->arg + 2));
        return 0;
    case 'C':
        copy(o->arg);
        return 0;
    case 'F':
        fill(o->arg);
        return 0;
    }
    return 0xFF;
}

int main(void)
{
    uint8_t h, i, old6, old7;

    intrinsic_di();
    ZXN_NEXTREG(REG_TURBO_MODE, 0x03);      /* 28 MHz */
    sp_far8(boot_run, SPO_PAGE_BOOT);
    while (!test_go)
        ;
    errno = 0;
    h = esx_f_open("OPS.BIN", ESX_MODE_R | ESX_MODE_OPEN_EXIST);
    if (!errno) {
        esx_f_read(h, ops, sizeof(ops));
        esx_f_close(h);
    }
    old6 = ZXN_READ_REG(REG_MMU6);
    old7 = ZXN_READ_REG(REG_MMU7);
    for (i = 0; i < OPS_MAX && ops[i].op; ++i) {
        ops[i].op = run(&ops[i]);
        ZXN_WRITE_MMU6(old6);
        ZXN_WRITE_MMU7(old7);
    }
    ZXN_WRITE_MMU7(OPS_PAGE);
    memcpy(SP_PTR(0xE000), ops, sizeof(ops));
    ZXN_WRITE_MMU7(old7);
    test_done = 1;
    for (;;)
        ;
}
