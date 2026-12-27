#!/usr/bin/env python3
"""Lists the blocks of a TZX, with the place of the data in each one.

usage: tzx.py FILE.tzx

A line is: offset of the block in the file, its ID, then what is in it. A place
is offset:length in the file, as game.cfg and gfx/pictures.json want it. It is
all of the block's data, with a flag byte and a checksum when there are any.
Exit status 1: the file is not a TZX, or the list stopped before its end.
The layouts are those of the TZX specification, revision 1.20.
"""
import sys

# ID: name, bytes before the variable part, and the number that gives its
# length: offset and size of that number, and what one of it takes.
BLOCKS = {
    0x10: ('standard data', 4, 2, 2, 1), 0x11: ('turbo data', 18, 15, 3, 1), 0x12: ('tone', 4),
    0x13: ('pulses', 1, 0, 1, 2), 0x14: ('pure data', 10, 7, 3, 1), 0x15: ('recording', 8, 5, 3, 1),
    0x18: ('CSW recording', 4, 0, 4, 1), 0x19: ('generalized data', 4, 0, 4, 1), 0x20: ('pause', 2),
    0x21: ('group', 1, 0, 1, 1), 0x22: ('group end', 0), 0x23: ('jump', 2), 0x24: ('loop', 2), 0x25: ('loop end', 0),
    0x26: ('call', 2, 0, 2, 2), 0x27: ('return', 0), 0x28: ('select', 2, 0, 2, 1), 0x2A: ('stop if 48K', 4, 0, 4, 1),
    0x2B: ('signal level', 4, 0, 4, 1), 0x30: ('text', 1, 0, 1, 1), 0x31: ('message', 2, 1, 1, 1),
    0x32: ('archive info', 2, 0, 2, 1), 0x33: ('hardware', 1, 0, 1, 3), 0x34: ('emulation info', 8),
    0x35: ('custom info', 20, 16, 4, 1), 0x40: ('snapshot', 4, 1, 3, 1), 0x5A: ('glue', 9)}


def main():
    with open(sys.argv[1], 'rb') as f:
        tape = f.read()
    if tape[:8] != b'ZXTape!\x1a' or len(tape) < 10:
        sys.exit('not a TZX')

    def number(offset, size):
        return int.from_bytes(tape[offset:offset + size], 'little')

    at = 10
    while at < len(tape):
        kind, body = tape[at], at + 1
        if kind not in BLOCKS:
            sys.exit(f'{at}: stopped, unknown block {kind:02X}')
        name, head, *length = BLOCKS[kind]
        end = body + head
        if length and end <= len(tape):
            end += number(body + length[0], length[1]) * length[2]
        if end > len(tape):
            sys.exit(f'{at}: stopped, block {kind:02X} ({name}) is cut off')
        data, note = body + head, ''
        if kind in (0x11, 0x14):
            zero = body + (6 if kind == 0x11 else 0)
            note = f'bits {number(zero, 2)} and {number(zero + 2, 2)} T-states'
        elif kind == 0x12:
            note = f'{number(body + 2, 2)} pulses of {number(body, 2)} T-states'
        elif kind == 0x15:
            note = 'one bit for each sample, not bytes of the game'
        elif kind == 0x18:
            data, note = body + 14, 'pulse lengths, not bytes of the game'
        elif kind == 0x19:
            if end < body + 18:
                sys.exit(f'{at}: stopped, block 19 is too short')
            pilots, pulses, signs = number(body + 6, 4), tape[body + 10], tape[body + 11] or 256
            symbols, data_pulses, data_signs = number(body + 12, 4), tape[body + 16], tape[body + 17] or 256
            data = body + 18 + (((2 * pulses + 1) * signs + 3 * pilots) if pilots else 0)
            data += (2 * data_pulses + 1) * data_signs if symbols else 0
            if data > end:
                sys.exit(f'{at}: stopped, block 19 is too short')
            note = f'{symbols} symbols of {(data_signs - 1).bit_length()} bits'
        elif kind in (0x21, 0x30, 0x31):
            note = ascii(tape[data:end].decode('latin-1'))
        place = f'{data}:{end - data}' if kind in (0x10, 0x11, 0x14, 0x15, 0x18, 0x19) else ''
        print(f'{at:7} {kind:02X} {name:16} {place:14} {note}'.rstrip())
        at = end


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main()
