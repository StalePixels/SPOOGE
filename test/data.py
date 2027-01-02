"""The synthetic original files, the tables of pictures, and what the
operations of test/main.c must leave in RAM. No byte is of a real game."""
import json
import os
import random
import re
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
sys.path[1:1] = [os.path.join(TOP, 'template', 'tools'), os.path.join(TOP, 'lib', 'gitinit2gameshit', 'tools')]
import config  # noqa: E402
import originals as originals_tool  # noqa: E402
import pack  # noqa: E402
import pictures  # noqa: E402
import sp_gfx  # noqa: E402

PAGE = 8192
SCREEN = 6912
TRACK, TRACK_DATA = 256 + 9 * 512, 9 * 512
ZX = [0x00, 0x02, 0xA0, 0xA2, 0x14, 0x16, 0xB4, 0xB6, 0x00, 0x03, 0xE0, 0xE7, 0x1C, 0x1F, 0xFC, 0xFF]
RESULTS, OP, OPS_MAX = 223, 16, 48          # as in main.c
KEPT, READS, READ_PAGES = 100, 110, 14      # RAM pages for the operations
PAGES = (48, 223)                           # that the probe saves
SPO_READ, SPO_NONE = 9, 13
L2_PALETTE = 0x10


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data)


def read(path):
    with open(path, 'rb') as f:
        return f.read()


# --- the original files

def tap(seed):
    """A header, a screen and 40000 bytes of code."""
    r = random.Random(seed)

    def block(flag, data):
        body = bytes([flag]) + data
        total = 0
        for b in body:
            total ^= b
        return struct.pack('<H', len(body) + 1) + body + bytes([total])
    return (block(0, b'\x03screen    ' + struct.pack('<HHH', SCREEN, 16384, 32768)) +
            block(255, r.randbytes(SCREEN)) + block(255, r.randbytes(40000)))


TAP_SCREEN = 21 + 3
TAP_CODE = TAP_SCREEN + SCREEN + 1 + 3


def dsk(seed):
    """An extended disk image: 40 tracks, 2 sides, 9 sectors of 512 bytes."""
    r = random.Random(seed)
    out = b'EXTENDED CPC DSK File\r\nDisk-Info\r\n'.ljust(0x30, b'\0') + bytes([40, 2, 0, 0]) + bytes([TRACK // 256] * 80)
    out = out.ljust(256, b'\0')
    for t in range(80):
        head = b'Track-Info\r\n'.ljust(16, b'\0') + bytes([t // 2, t % 2, 0, 0, 2, 9, 0x4E, 0xE5])
        for s in range(9):
            head += struct.pack('<BBBBBBH', t // 2, t % 2, 0xC1 + s, 2, 0, 0, 512)
        out += head.ljust(256, b'\0') + r.randbytes(TRACK_DATA)
    return out


def in_track(t, at=0):
    return 256 + t * TRACK + 256 + at


# in two pieces, because a track header comes between them
DSK_SCREEN = [(in_track(11, 1000), TRACK_DATA - 1000), (in_track(12), SCREEN - TRACK_DATA + 1000)]


def other(data, seed=99):
    """The same size, other bytes."""
    changed = bytearray(data)
    changed[random.Random(seed).randrange(len(data))] ^= 0x40
    return bytes(changed)


# --- the snapshots, made from memory that this file knows

BANK = 16384


def memory(seed, banks):
    """RAM with everything that the packed form treats in its own way: bytes that
    do not pack, 0xED alone, in pairs and before a run, short and long runs, and
    runs over the ends of 8K and 16K pages. The first 6912 bytes do not pack."""
    r = random.Random(seed)
    out = bytearray(r.randbytes(SCREEN))
    while len(out) < banks * BANK:
        kind = r.randrange(8)
        if kind < 2:
            out += r.randbytes(r.randrange(1, 900))
        elif kind == 2:
            out += b'\xED' * r.randrange(1, 9) + r.randbytes(1)
        elif kind == 3:
            out += b'\xED' + r.randbytes(1) * r.randrange(4, 12)
        elif kind == 4:
            out += r.choice((b'\0', b'\xED', b'\xFF')) * r.randrange(200, 1500)
        else:
            out += r.randbytes(1) * r.randrange(1, 9)
    del out[banks * BANK:]
    for at in range(PAGE, len(out), PAGE):
        n = r.randrange(5, 300)
        out[at - n // 2:at - n // 2 + n] = r.choice((b'\0', b'\xED', b'\x37')) * n
    # the last byte of a bank is an ED alone, before the length of the next page
    for at in range(BANK, len(out), 3 * BANK):
        out[at - 3:at] = b'\x01\x02\xED'
    return bytes(out)


def packed(data):
    """The packed form: 5 or more equal bytes are a run, and 2 or more of 0xED.
    The byte after a single 0xED is never in a run."""
    out, at = bytearray(), 0
    while at < len(data):
        n = 1
        while n < 255 and data[at + n:at + n + 1] == data[at:at + 1]:
            n += 1
        if n >= 5 or (n >= 2 and data[at] == 0xED):
            out += bytes([0xED, 0xED, n, data[at]])
        else:
            n = 2 if data[at] == 0xED else 1
            out += data[at:at + n]
        at += n
    return bytes(out)


def version_1(ram, pack=True):
    head = bytearray(random.Random(7).randbytes(30))
    head[6:8] = b'\x34\x80'
    head[12] = 0x22 if pack else 0xFF
    return bytes(head) + (packed(ram) + b'\x00\xED\xED\x00' if pack else ram)


def version_2_3(ram, extra, machine, plain=(), pages=None):
    """pages: (number in the file, bank in ram)."""
    head = bytearray(random.Random(8).randbytes(32 + extra))
    head[6:8] = b'\0\0'
    head[30:32] = struct.pack('<H', extra)
    head[34] = machine
    if pages is None:
        # not in the order of the memory
        pages = [(4, 1), (5, 2), (8, 0)] if len(ram) == 3 * BANK else [(n + 3, n) for n in (5, 2, 0, 1, 7, 3, 6, 4)]
    out = bytes(head)
    for number, bank in pages:
        content = ram[bank * BANK:(bank + 1) * BANK]
        block = content if number in plain else packed(content)
        out += struct.pack('<HB', 0xFFFF if number in plain else len(block), number) + block
    return out


MEMORY = {'PACKED.Z80': memory(11, 3), 'plain.z80': memory(12, 3), 'PAGES.Z80': memory(13, 3),
          'BIG 128.z80': memory(14, 8)}
SNAPSHOTS = {
    'PACKED.Z80': version_1(MEMORY['PACKED.Z80']),
    'plain.z80': version_1(MEMORY['plain.z80'], pack=False),
    'PAGES.Z80': version_2_3(MEMORY['PAGES.Z80'], 23, 1),
    'BIG 128.z80': version_2_3(MEMORY['BIG 128.z80'], 54, 4, plain=(5, 10)),
}


def broken():
    """{what is wrong: a file in place of PACKED.Z80}"""
    ram = MEMORY['PACKED.Z80']
    good, three = SNAPSHOTS['PACKED.Z80'], version_2_3(ram, 55, 3)
    return {
        'cut': good[:9000],
        'no-mark': good[:-4],
        'run-too-long': version_1(ram[:-9] + b'\x01' * 10),
        'empty-run': good[:7000] + b'\xED\xED\x00\x00' + good[7000:],
        'plain-cut': version_1(ram, pack=False)[:-1],
        'pages-cut': three[:-1],
        'samram': version_2_3(ram, 23, 2),
        'machine': version_2_3(ram, 54, 9),
        'header': version_2_3(ram, 40, 0),
        'page-twice': version_2_3(ram, 54, 0, pages=[(4, 1), (4, 1), (8, 0)]),
        'page-rom': version_2_3(ram, 54, 0, pages=[(4, 1), (0, 2), (8, 0)]),
        'page-short': version_2_3(ram[:-9], 54, 0),
        'page-long': version_2_3(ram, 54, 0)[:86] + struct.pack('<H', len(packed(ram[BANK:2 * BANK])) + 1) +
        version_2_3(ram, 54, 0)[88:89 + len(packed(ram[BANK:2 * BANK]))] + b'\x01' +
        version_2_3(ram, 54, 0)[89 + len(packed(ram[BANK:2 * BANK])):],
    }


def seen(path):
    """The bytes of an original as the game sees them, not by the tools of the
    game."""
    return MEMORY.get(os.path.basename(path)) or read(path)


def guide():
    """A text of more than two pages, with CR LF, and each kind of line."""
    r = random.Random(5)
    words = ['lamp', 'road', 'a', 'engine', 'of', 'quarter', 'GO', 'x' * 30, '12,', 'the']
    lines = ['THE FIRST LINE', '', 'S  faster', '  A  slower', 'w' * 66, 'v' * 67, 'u' * 66 + '   ', 'y' * 200,
             '    ' + 'z' * 90, 'A LINE IN CAPITALS THAT IS LONGER THAN ONE ROW OF THE SCREEN, SO IT IS NOT A HEADING',
             'tab\there', 'caf\xe9 \x80 \xff', 'one long line with words: ' + ' '.join(r.choice(words) for _ in range(300))]
    while sum(map(len, lines)) < 20000:
        lines.append(' '.join(r.choice(words) for _ in range(r.randrange(40))))
    return '\r\n'.join(lines + ['THE LAST LINE', '']).encode('latin-1')


def text_rows(text, width=66, most=1024):
    """The rows that text_reader makes of a text: (66 characters, is it a heading)."""
    rows = []
    lines = re.split(rb'\r\n|\n|\r', text[:32767])
    if not lines[-1]:
        lines.pop()
    for raw in lines:
        line = ''.join(' ' if c < 32 else '?' if c > 127 else chr(c) for c in raw)
        parts = []
        while len(line.rstrip(' ')) > width:
            # the last space after a word, in the row or next to its end
            cut = max((i for i in range(width + 1) if line[i] == ' ' and line[:i].strip(' ')), default=-1)
            if cut < 0:
                parts.append(line[:width])
                line = line[width:]
            elif cut == width:
                parts.append(line[:width])
                line = line[width:].lstrip(' ')
            else:
                parts.append(line[:cut])
                line = line[cut + 1:]
        parts.append(line[:width])
        head = len(parts) == 1 and re.search('[A-Z]', line) and not re.search('[a-z]', line)
        rows += [(p.ljust(width), bool(head)) for p in parts]
    return rows[:most]


def originals(folder):
    """Writes the files. Returns the path of each one."""
    files = {'GAME.TAP': tap(1), 'GAME B.DSK': dsk(2), 'EVEN.BIN': random.Random(3).randbytes(8192),
             'ODD.DAT': random.Random(4).randbytes(12345), 'GUIDE.TXT': guide(), **SNAPSHOTS}
    for name, data in files.items():
        write(os.path.join(folder, name), data)
    return {name: os.path.join(folder, name) for name in files}


# --- the tables of the games with pictures

TABLES = {
    'regions': [
        {'name': 'tape', 'page': 48, 'first': '0x8000', 'pieces': [{'file': 1, 'offset': TAP_CODE, 'length': 40000}]},
        {'name': 'disk', 'page': 56, 'first': '0x4000', 'pieces':
            [{'file': 2, 'offset': in_track(60, 101), 'length': TRACK_DATA - 101}] +
            [{'file': 2, 'offset': in_track(t), 'length': TRACK_DATA} for t in range(61, 65)]}],
    'groups': [
        {'name': 'first', 'region': 'tape', 'page': 64, 'pages': 3, 'pictures': ['plain', 'masked', 'font']},
        {'name': 'second', 'region': 'disk', 'page': 72, 'pages': 10, 'pictures': ['screen', 'big']}],
    'sets': [{'name': 'common', 'first': 0, 'count': 128}, {'name': 'second', 'first': 128, 'count': 90},
             {'name': 'none', 'first': 218, 'count': 4}],
    'pictures': [
        {'id': 'plain/car', 'region': 'tape', 'address': 0x8003, 'kind': 'bitmap', 'width_bytes': 4, 'height': 24,
         'sets': ['common']},
        {'id': 'plain/ink', 'region': 'tape', 'address': 0x8100, 'kind': 'bitmap', 'width_bytes': 3, 'height': 17,
         'ink': 'black', 'sets': ['common']},
        {'id': 'plain/up', 'region': 'tape', 'address': 0x8200, 'kind': 'bitmap', 'width_bytes': 2, 'height': 15,
         'rows': 'bottom-up', 'sets': ['common']},
        {'id': 'plain/across', 'region': 'tape', 'address': 0x9F9D, 'kind': 'bitmap', 'width_bytes': 8, 'height': 40,
         'sets': ['common']},
        {'id': 'masked/man', 'region': 'tape', 'address': 0xA001, 'kind': 'bitmap', 'width_bytes': 3, 'height': 20,
         'masked': True, 'sets': ['common']},
        {'id': 'masked/up', 'region': 'tape', 'address': 0xBF01, 'kind': 'bitmap', 'width_bytes': 5, 'height': 33,
         'masked': True, 'rows': 'bottom-up', 'sets': ['common']},
        {'id': 'masked/ink', 'region': 'tape', 'address': 0xA200, 'kind': 'bitmap', 'width_bytes': 1, 'height': 9,
         'masked': True, 'ink': 'black', 'sets': ['common']},
        {'id': 'font/main', 'region': 'tape', 'address': 0xC001, 'kind': 'font', 'width_bytes': 1, 'height': 8,
         'count': 96, 'sets': ['common']},
        {'id': 'screen/full', 'region': 'disk', 'address': 0x404D, 'kind': 'screen', 'sets': ['common', 'second']},
        {'id': 'screen/part', 'region': 'disk', 'address': 0x6100, 'kind': 'screen', 'width_bytes': 8, 'height': 20,
         'sets': ['second']},
        {'id': 'big/up', 'region': 'disk', 'address': 0x7001, 'kind': 'bitmap', 'width_bytes': 32, 'height': 65,
         'masked': True, 'rows': 'bottom-up', 'sets': ['common', 'second']}],
    'data': [
        {'id': 'map', 'region': 'tape', 'address': 0x9001, 'length': 9001},
        {'id': 'text', 'region': 'disk', 'address': 0x5FFF, 'length': 4099}],
}

# The same regions from PACKED.Z80 and BIG 128.z80, over the ends of their pages.
SNAPSHOT_TABLES = {**TABLES, 'regions': [
    {**TABLES['regions'][0], 'pieces': [{'file': 1, 'offset': 9001, 'length': 40000}]},
    {**TABLES['regions'][1], 'pieces': [{'file': 4, 'offset': 5 * BANK - 101, 'length': 12000},
                                        {'file': 4, 'offset': 8191, 'length': 10939}]}]}

COLOURS = [sp_gfx.c333_to_rgb(sp_gfx.std_colour(i * 7 & 255)) for i in range(256)]
COLOURS[pictures.CLEAR] = (255, 0, 255)


def art(game):
    """A PNG for every picture, in the indexes that it may use, then the masks
    and the palettes from masks.py, and the PNGs back from the masks. Returns
    the pixels of each picture."""
    def tool(*args):
        done = subprocess.run([sys.executable, 'tools/masks.py', *args], cwd=game, capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(f"masks.py {' '.join(args)}: {done.stdout}{done.stderr}")

    tables = pictures.Tables(os.path.join(game, 'gfx', 'pictures.json'))
    drawn = {}
    for p in tables.pictures:
        allowed = sorted({i for name in p.sets for i in tables.sets[name]} | {pictures.CLEAR})
        seed = sum(map(ord, p.id))
        drawn[p.id] = bytes(allowed[(x * 3 + y * 5 + (x ^ y) + seed) % len(allowed)]
                            for y in range(p.height) for x in range(p.width))
        write(os.path.join(game, 'art', p.id + '.png'),
              sp_gfx.write_png_indexed(p.width, p.height, drawn[p.id], COLOURS, pictures.CLEAR))
    for name in ('common', 'second', 'loading'):
        tool('palette', name, 'art/loading/screen.png')
    tool('make')
    tool('png', '--art', 'art-back')
    tool('check', '--art', 'art-back')
    for name, pixels in drawn.items():
        back = sp_gfx.read_image(os.path.join(game, 'art-back', name + '.png'))
        if bytes(back.pixels) != pixels:
            raise RuntimeError(f'{name}: the PNG made from the mask is different')
    return drawn


def spectrum(data):
    """A Spectrum screen, each pixel as its colour RRRGGGBB."""
    out = bytearray()
    for y in range(192):
        line = (y & 0xC0) << 5 | (y & 7) << 8 | (y & 0x38) << 2
        for x in range(256):
            a = data[6144 + (y >> 3) * 32 + (x >> 3)]
            ink = data[line + (x >> 3)] >> (7 - (x & 7)) & 1
            out.append(ZX[(a & 7 if ink else a >> 3 & 7) | (a & 0x40) >> 3])
    return bytes(out)


class Expected:
    """The operations for a game with pictures, and all that they must leave."""

    def __init__(self, game, paths, drawn):
        cfg = config.load(os.path.join(game, 'game.cfg'))
        tables = pictures.Tables(os.path.join(game, 'gfx', 'pictures.json'))
        tables.configure(cfg)
        layout = pack.Layout(tables)
        self.files = {n: seen(paths[f.name]) for n, f in enumerate(cfg.files, 1)}
        self.drawn = drawn
        self.ops = []
        self.ram = []               # (what, page, offset, bytes)

        screen = b''.join(self.files[n][offset:offset + length] for n, offset, length in tables.loading.pieces)
        self.layer2 = drawn['loading/screen'] if drawn else spectrum(screen)
        palettes = os.path.join(game, 'gfx', 'palettes')
        self.start_palette = (read(os.path.join(palettes, 'loading.nxp')) if drawn else
                              b''.join(bytes([i, i & 3 != 0]) for i in range(256)))
        self.end_palette = self.start_palette

        for f in cfg.files:
            if f.page:
                self.ram.append((f'the memory of {f.name}', f.page, 0, MEMORY[f.name]))
        first, second = tables.groups[:2]
        self.op('G', bytes([0]))
        self.op('C', bytes([first[2], KEPT, first[3]]))
        self.op('F', bytes([first[2], first[3], 0xAA]))
        self.op('A', bytes([0]))
        self.op('G', bytes([1]))
        for r in tables.regions.values():
            self.ram.append((f'region {r.name}', r.page, 0,
                             b''.join(self.files[n][o:o + length] for n, o, length in r.pieces)))
        where = {r['name']: r for r in TABLES['regions']}
        for row in TABLES['data']:
            r = tables.regions[row['region']]
            whole = b''.join(self.files[n][o:o + length] for n, o, length in r.pieces)
            offset = row['address'] - int(where[row['region']]['first'], 16)
            # by the numbers of pics.h, as a game finds it
            define = dict(line.split()[1:3] for line in open(os.path.join(game, 'src', 'disk', 'pics.h'))
                          if line.startswith('#define ') and len(line.split()) == 3)
            name = pictures.cname(row['id'])
            at = int(define['DAT_' + name], 0)
            self.ram.append((f'data {row["id"]}', int(define['DATA_' + pictures.cname(r.name)]) + at // PAGE, at % PAGE,
                             whole[offset:offset + int(define['LEN_' + name])]))
        for n, (p, page, offset) in enumerate(layout.pictures):
            if p.group == pictures.LOADING:
                continue
            pixels = drawn[p.id] if drawn else p.plain(p.original(self.files))
            self.ram.append((f'picture {p.id}', page, offset, pixels))
            if p.group in first[4]:
                self.ram.append((f'picture {p.id} before pictures_again', KEPT + page - first[2], offset, pixels))
            flags = p.masked | p.bottom_up << 1 | p.screen << 2 | (not drawn) << 3
            self.op('I', struct.pack('<H', n), record=struct.pack('<BHHHBH', page, offset, p.width, p.height, flags,
                                                                 p.source))
        self.reads()
        for n, (name, indexes) in enumerate(tables.sets.items()):
            path = os.path.join(palettes, name + '.nxp')
            if name == pictures.LOADING:
                continue
            there = bool(drawn) and os.path.exists(path)
            self.op('P', bytes([n, L2_PALETTE]), 0 if there else SPO_NONE)
            if there:
                a, b = indexes.start * 2, indexes.stop * 2
                self.end_palette = self.end_palette[:a] + read(path) + self.end_palette[b:]

    def op(self, code, args, result=0, record=b''):
        at = len(self.ops) * OP
        self.ram.append((f'operation {len(self.ops) + 1} {code}', RESULTS, at, bytes([result])))
        if record:
            self.ram.append((f'operation {len(self.ops) + 1} {code}, the record', RESULTS, at + 1 + len(args), record))
        self.ops.append((code.encode() + args).ljust(OP, b'\0'))

    def reads(self):
        """From each file, from odd offsets, over the ends of pages. The bytes
        round them must stay as they were."""
        self.op('F', bytes([READS, READ_PAGES, 0x55]))
        ram = bytearray(b'\x55' * READ_PAGES * PAGE)
        size = {n: len(data) for n, data in self.files.items()}
        table = [(1, 12345, 9001, 0, 3), (2, size[2] - 17001, 17001, 2, 8001), (2, 7, 1, 7, 100)]
        if size.get(4, 0) > 0xFFFF:
            table += [(3, 8190, 8191, 5, 5001), (4, size[4] - 24001, 24001, 8, 8191)]
        elif 4 in size:
            table += [(3, 1, 8191, 5, 5001), (4, 777, size[4] - 777, 8, 8191)]
        for file, pos, n, page, off in table:
            self.op('R', struct.pack('<BIHBH', file - 1, pos, n, READS + page, off))
            ram[page * PAGE + off:page * PAGE + off + n] = self.files[file][pos:pos + n]
        last = max(size)
        self.op('R', struct.pack('<BIHBH', last - 1, size[last] - 100, 101, READS + 12, 0), SPO_READ)
        self.ram.append(('reads', READS, 0, bytes(ram[:12 * PAGE])))

    def ops_file(self):
        if len(self.ops) > OPS_MAX:
            raise RuntimeError('too many operations for test/main.c')
        return b''.join(self.ops).ljust(OP * OPS_MAX, b'\0')


def tables_text(tables=TABLES):
    return json.dumps(tables, indent=1)
