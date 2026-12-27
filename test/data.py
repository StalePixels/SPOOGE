"""The synthetic original files, the tables of pictures, and what the
operations of test/main.c must leave in RAM. No byte is of a real game."""
import json
import os
import random
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
sys.path[1:1] = [os.path.join(TOP, 'template', 'tools'), os.path.join(TOP, 'lib', 'gitinit2gameshit', 'tools')]
import config  # noqa: E402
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


def originals(folder):
    """Writes the files. Returns the path of each one."""
    files = {'GAME.TAP': tap(1), 'GAME B.DSK': dsk(2), 'EVEN.BIN': random.Random(3).randbytes(8192),
             'ODD.DAT': random.Random(4).randbytes(12345)}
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
        self.files = {n: read(paths[f.name]) for n, f in enumerate(cfg.files, 1)}
        self.drawn = drawn
        self.ops = []
        self.ram = []               # (what, page, offset, bytes)

        screen = b''.join(self.files[n][offset:offset + length] for n, offset, length in tables.loading.pieces)
        self.layer2 = drawn['loading/screen'] if drawn else spectrum(screen)
        palettes = os.path.join(game, 'gfx', 'palettes')
        self.start_palette = (read(os.path.join(palettes, 'loading.nxp')) if drawn else
                              b''.join(bytes([i, i & 3 != 0]) for i in range(256)))
        self.end_palette = self.start_palette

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
        table = [(1, 12345, 9001, 0, 3), (2, 350001, 17001, 2, 8001), (2, 7, 1, 7, 100)]
        if 4 in size:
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


def tables_text():
    return json.dumps(TABLES, indent=1)
