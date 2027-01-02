/* Small programs for tools/z80.h, with the registers, flags and times that they
 * must leave. */
#include <stdio.h>

#include "z80.h"

static uint8_t port_in(uint16_t port) { return (uint8_t)(port >> 8); }
static uint16_t last_port;
static uint8_t last_value;
static void port_out(uint16_t port, uint8_t v) { last_port = port; last_value = v; }

static int wrong;

static void run(const char *name, const uint8_t *code, int n, int steps, uint64_t time)
{
    memcpy(mem + 0x8000, code, (size_t)n);
    pc = 0x8000;
    now = 0;
    while (steps--)
        step();
    if (now != time) {
        printf("%s: %d T-states, not %d\n", name, (int)now, (int)time);
        wrong = 1;
    }
}

static void same(const char *name, int got, int want)
{
    if (got != want) {
        printf("%s: %04x, not %04x\n", name, got, want);
        wrong = 1;
    }
}

#define RUN(name, steps, time, ...) do { static const uint8_t c[] = { __VA_ARGS__ }; \
        run(name, c, sizeof c, steps, time); } while (0)

int main(void)
{
    sp = 0xFF00;
    RUN("daa", 3, 18, 0x3E, 0x19, 0xC6, 0x28, 0x27);
    same("19 + 28 in BCD", r8[A], 0x47);
    r8[F] = 0;
    RUN("ldir", 6, 10 + 10 + 10 + 21 + 21 + 16, 0x21, 0, 0x80, 0x11, 0, 0x90, 0x01, 3, 0, 0xED, 0xB0);
    same("ldir", mem[0x9002], 0x80);
    same("ldir, bc", PAIR(B), 0);
    ix = 0x9000;
    RUN("set 0,(ix+1)", 1, 23, 0xDD, 0xCB, 1, 0xC6);
    same("set", mem[0x9001], 1);
    RUN("rl (ix+1),b", 1, 23, 0xDD, 0xCB, 1, 0x10);
    same("a copy in b", r8[B], mem[0x9001]);
    RUN("bit 1,(ix+1)", 1, 20, 0xDD, 0xCB, 1, 0x4E);
    RUN("rrd", 3, 7 + 10 + 18, 0x3E, 0x12, 0x21, 1, 0x80, 0xED, 0x67);
    same("rrd, a", r8[A], 0x12);
    same("rrd, parity", r8[F] & FP, FP);
    RUN("outi", 3, 10 + 10 + 16, 0x01, 0xFE, 2, 0x21, 0, 0x80, 0xED, 0xA3);
    same("outi, port", last_port, 0x01FE);
    same("outi, value", last_value, 0x01);
    RUN("ini", 3, 10 + 10 + 16, 0x01, 0xFE, 7, 0x21, 0, 0x91, 0xED, 0xA2);
    same("ini", mem[0x9100], 7);
    RUN("rom", 2, 7 + 13, 0x3E, 5, 0x32, 0, 0);
    same("rom", mem[0], 0);

    /* the ULA: the first cycle of the picture waits 6 T-states */
    RUN("nop", 1, 4, 0);
    mem[0x4000] = 0;
    pc = 0x4000;
    now = 14335;
    step();
    same("contention", (int)now, 14335 + 6 + 4);

    /* EI, HALT, an interrupt in IM 2 */
    reg_i = 0x90;
    mem[0x90FF] = 0x34;
    mem[0x9100] = 0x82;
    RUN("halt", 3, 8 + 4 + 4, 0xED, 0x5E, 0xFB, 0x76);
    same("halted", halted, 1);
    same("interrupt", interrupt(), 1);
    same("im 2", pc, 0x8234);
    same("its time", (int)now, 16 + 19);
    same("the way back", rd16(sp), 0x8004);
    same("no second interrupt", interrupt(), 0);
    RUN("ei", 1, 4, 0xFB);
    same("no interrupt right after EI", interrupt(), 0);
    if (!wrong)
        printf("right\n");
    return wrong;
}
