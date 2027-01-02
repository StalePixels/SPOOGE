#!/usr/bin/env python3
"""Makes games with spooge.py, builds them, and runs them in the emulator.

usage: test/run.py [NAME ...]

NAME is a job, as in test/README.md. With none, every job. The exit status is 0
when every check of every job passed.
"""
import concurrent.futures
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import traceback
import zlib

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
sys.path.insert(1, HERE)
import data  # noqa: E402
from data import read, write  # noqa: E402

sys.path.insert(1, TOP)
import spooge  # noqa: E402


def setting(name, what):
    """The path in an environment variable."""
    if not os.environ.get(name):
        raise SystemExit(f'set {name} to {what}')
    return os.path.abspath(os.environ[name])


HARNESS = setting('PINESY_HARNESS', 'the folder of pinesy-harness')
sys.path.insert(2, HARNESS)
import mkimage  # noqa: E402

RUNS = setting('SPOOGE_RUNS', 'a folder for the games and the results')
IMAGES = setting('PINESY_HARNESS_IMAGES', 'a folder for the clones of the SD card')
SPOOGE = os.path.join(TOP, 'spooge.py')
AT_ONCE = 8                     # emulators that must keep real speed
PORT = 0xB5A7                   # in game.cfg; each job writes its own in its NEX
BLOCK = 4096
BAR = 192

emulators = threading.Semaphore(AT_ONCE)


# --- the games ------------------------------------------------------------

def command(argv, cwd):
    done = subprocess.run(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if done.returncode:
        raise RuntimeError(f"{' '.join(argv)}:\n{done.stdout}")
    return done.stdout


class Game:
    """A game from spooge.py, with changes to its game.cfg, and its build."""

    def __init__(self, name, files, settings=(), pictures=False, own_main=False, add=(),
                 tables=data.TABLES, library=False, menu=None):
        self.name, self.files = name, [*files, *add]
        self.settings, self.pictures, self.own_main, self.add = settings, pictures, own_main, add
        self.tables, self.library, self.menu = tables, library, menu
        self.folder = os.path.join(RUNS, 'games', name, name)
        self.lock = threading.Lock()
        self.stages = {}

    def cfg_set(self, section, key, value):
        path = os.path.join(self.folder, 'game.cfg')
        text = read(path).decode()
        new, n = re.subn(rf'(?ms)(^\[{section}\]\n(?:(?!^\[).)*?^{key} =)[^\n]*', rf'\g<1> {value}', text)
        if n != 1:
            raise RuntimeError(f'game.cfg has no [{section}] {key}')
        write(path, new.encode())

    def make(self):
        """The output of make has one line for each step, and no warning."""
        for line in command(['make'], self.folder).splitlines():
            if not re.match(r'  (CFG|PACK|CC|LINK|NEX) |Bank \d+(, \d+ (gap|head|tail) bytes free)+$', line):
                raise RuntimeError(f'{self.name}: make says: {line}')

    def once(self, stage, work):
        """Does the work once, whichever job is first."""
        with self.lock:
            if stage not in self.stages:
                try:
                    work()
                    self.stages[stage] = None
                except Exception as e:
                    self.stages[stage] = e
            if self.stages[stage]:
                raise RuntimeError(f'{stage} of {self.name}: {self.stages[stage]}')

    def build(self, variant='blank'):
        """The game, as it is made, or with a mask for every picture (art)."""
        self.once('build', self.build_now)
        if variant == 'art':
            self.once('art', self.art_now)
        return self

    def build_now(self):
        above = os.path.dirname(self.folder)
        shutil.rmtree(above, ignore_errors=True)
        os.makedirs(above)
        names = [f for f in self.files if f not in self.add]
        for f in names:
            shutil.copy(ORIGINALS[f], os.path.join(above, f))
        command([sys.executable, SPOOGE, 'new', self.name, *names], above)
        for f in self.add:
            shutil.copy(ORIGINALS[f], os.path.join(self.folder, 'original', f))
            command([sys.executable, SPOOGE, 'add', f], self.folder)
        for setting in self.settings:
            self.cfg_set(*setting)
        if self.pictures:
            write(os.path.join(self.folder, 'gfx', 'pictures.json'), data.tables_text(self.tables).encode())
        if self.library:
            for name, content in OWN_FILES.items():
                write(os.path.join(self.folder, 'gfx', 'own', name), content)
            names = [n for n, part in spooge.library().items() if 'page' not in part]
            command([sys.executable, SPOOGE, 'lib', 'add', *names], self.folder)
            for function in ('sp_irq_im2_on', 'sp_irq_isr'):
                command([sys.executable, 'lib/gitinit2gameshit/tools/sp.py', 'lib', 'add', function, 'main'], self.folder)
            shutil.copy(os.path.join(HERE, 'library.c'), os.path.join(self.folder, 'src', 'main.c'))
        if self.menu:
            self.menu_add()
        if self.own_main:
            shutil.copy(os.path.join(HERE, 'main.c'), os.path.join(self.folder, 'src', 'main.c'))
        self.make()
        self.nex = {'blank': read(self.nex_path)}
        self.map = os.path.join(self.folder, 'build', 'debug', 'tmp', self.name + '.map')
        self.program = os.path.getsize(os.path.join(self.folder, 'build', 'debug', 'tmp', 'linked.nex'))
        self.cfg = data.config.load(os.path.join(self.folder, 'game.cfg'))
        self.expected = {}
        if self.pictures:
            self.expected['blank'] = data.Expected(self.folder, ORIGINALS, None)

    def menu_add(self):
        """The menu and the reader, in a page or a bank of their own."""
        def sp(*argv):
            command([sys.executable, 'lib/gitinit2gameshit/tools/sp.py', *argv], self.folder)
        if self.menu == 'page':
            sp('bank', 'add', 'start', '31', '--page')
            call = 'sp_far8(f, 31)'
        else:
            sp('bank', 'add', 'start', '16')
            sp('lib', 'add', 'sp_far16', 'main')
            call = 'sp_far16(f, SP_BANK16(16))'
        command([sys.executable, SPOOGE, 'lib', 'add', 'start_menu', 'text_reader', '--in', 'start'], self.folder)
        sp('lib', 'add', 'sp_pal_9bit_save', 'main')
        source = os.path.join(self.folder, 'src')
        write(os.path.join(source, 'start', 'where.h'), f'void *front_page(void);\n#define START_CALL(f) {call}\n'.encode())
        shutil.copy(os.path.join(HERE, 'menu_page.c'), os.path.join(source, 'start'))
        shutil.copy(os.path.join(HERE, 'menu.c'), os.path.join(source, 'main.c'))
        path = os.path.join(source, 'start', 'start.lst')
        write(path, read(path) + b'menu_page.c\n')

    def art_now(self):
        # make compares times in whole seconds
        time.sleep(1.1)
        drawn = data.art(self.folder)
        self.make()
        self.nex['art'] = read(self.nex_path)
        self.expected['art'] = data.Expected(self.folder, ORIGINALS, drawn)

    @property
    def nex_path(self):
        return os.path.join(self.folder, 'build', 'debug', self.name + '.nex')

    def with_port(self, nex, port):
        """The NEX with another server port. The one of game.cfg is in the
        program once."""
        old, program = struct.pack('<H', PORT), nex[:self.program]
        if program.count(old) != 1:
            raise RuntimeError(f'{self.name}: the port is in the NEX {program.count(old)} times')
        return program.replace(old, struct.pack('<H', port)) + nex[self.program:]


LOCAL = [('server', 'host', '127.0.0.1'), ('server', 'port', PORT)]
FOLDERS = {'GUIDE.TXT': '/texts', 'GAME.TAP': '/test files/first one', 'GAME B.DSK': '/disks/side a+b', 'EVEN.BIN': '/even', 'ODD.DAT': '/odd'}
PATHS = {name: f'{folder}/{name}' for name, folder in FOLDERS.items()}
PATH = PATHS['GAME.TAP']
COLOURS = {'background': 0x01, 'text': 0x9E, 'title': 0xFC, 'bar': 0x1C, 'bar_background': 0x49, 'error': 0xE1,
           'key': 0x77}
TAP, DSK, EVEN, ODD, GUIDE = 'GAME.TAP', 'GAME B.DSK', 'EVEN.BIN', 'ODD.DAT', 'GUIDE.TXT'

# real files: the folder on the public server, and the variable with the same
# file on this computer
LIVE = {
    'Chase HQ.dsk': ('/pub/sinclair/games/c/ChaseH.Q..dsk.zip_CONTENTS', 'SPOOGE_LIVE_DSK'),
    'URBANUPS.TAP': ('/pub/sinclair/games/u/UrbanUpstart.tap.zip_CONTENTS', 'SPOOGE_LIVE_TAP'),
}
LIVE_SCREEN = 227               # in URBANUPS.TAP


def place(pieces):
    return ' '.join(f'{offset}:{length}' for offset, length in pieces)


# gfx/own/ of the games with the library
OWN_FILES = {'small.bin': bytes(range(1, 101)), 'big-file.bin': bytes((i * 7 + (i >> 8)) & 255 for i in range(20000))}

GAMES = {g.name: g for g in (
    # as spooge.py makes it
    Game('own', [TAP]),
    Game('get', [TAP], [*LOCAL, ('file1', 'nbn_path', FOLDERS[TAP]), ('game', 'title', 'A Game: 100% "Test" \\\\ ??='),
                        *(('colours', key, f'0x{value:02X}') for key, value in COLOURS.items())]),
    Game('disk', [TAP, DSK], [*LOCAL, ('file2', 'nbn_path', FOLDERS[DSK]), ('file3', 'nbn_path', FOLDERS[EVEN]),
                              ('loading', 'file', 2), ('loading', 'place', place(data.DSK_SCREEN))],
         pictures=True, own_main=True, add=[EVEN, ODD]),
    Game('tape', [TAP, DSK], [('loading', 'place', f'{data.TAP_SCREEN}:{data.SCREEN}')], pictures=True, own_main=True),
    Game('loose', [TAP, EVEN, ODD], [*LOCAL, ('file1', 'size', ''), ('file2', 'crc32', ''), ('file3', 'size', ''),
                                     ('file3', 'crc32', ''), ('file3', 'nbn_path', FOLDERS[ODD])]),
    # .z80 files of each form. The first one is not checked, so that a broken one gets as far as the unpacking
    Game('snap', list(data.SNAPSHOTS), [
        ('file1', 'size', ''), ('file1', 'crc32', ''), ('loading', 'place', f'0:{data.SCREEN}'),
        *((f'file{n}', 'page', page) for n, page in enumerate((130, 136, 142, 148), 1))],
         pictures=True, own_main=True, tables=data.SNAPSHOT_TABLES),
    Game('lib', [TAP], library=True),
    Game('libpics', [TAP, DSK], [('loading', 'place', f'{data.TAP_SCREEN}:{data.SCREEN}')], pictures=True, library=True),
    # the second file is optional, and the third one is not
    Game('extra', [TAP, GUIDE, EVEN], [*LOCAL, ('file2', 'nbn_path', FOLDERS[GUIDE] + '\noptional = yes')], own_main=True),
    Game('menupage', [TAP, GUIDE], [('loading', 'place', f'{data.TAP_SCREEN}:{data.SCREEN}'), ('file2', 'nbn_path', '\noptional = yes')], menu='page'),
    Game('menubank', [TAP, GUIDE], [('loading', 'place', f'{data.TAP_SCREEN}:{data.SCREEN}'), ('file2', 'nbn_path', '\noptional = yes')], menu='bank'),
    # the server of game.cfg as spooge.py writes it
    Game('live', list(LIVE), [*((f'file{n}', 'nbn_path', path) for n, (path, _) in enumerate(LIVE.values(), 1)),
                              ('loading', 'file', 2), ('loading', 'place', f'{LIVE_SCREEN}:{data.SCREEN}')]),
)}


# --- a job ----------------------------------------------------------------

def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class Screen:
    """What the start-up shows until its texts change."""

    def __init__(self, fields):
        self.title, self.status, self.name, *self.credits = fields[:5]
        self.title_attr, self.status_attr = map(int, fields[5:7])
        self.bars, self.times, self.counts, self.attrs = [], [], [], set()


class Events:
    """The events.txt of a run."""

    def __init__(self, path):
        self.screens, self.errors, self.colours, self.fallback, self.off, self.ended = [], [], None, None, None, False
        self.steps = {}
        for line in read(path).decode('latin-1').splitlines():
            when, what, *fields = line.split('\t')
            if what == 'screen':
                self.screens.append(Screen(fields))
                self.screens[-1].start = float(when)
            elif what == 'bar':
                s = self.screens[-1]
                s.bars.append(int(fields[0]))
                s.times.append(float(when))
                s.counts.append(fields[1])
                s.attrs.add(int(fields[2]))
            elif what == 'error':
                self.errors.append((self.screens[-1].status, float(when), int(fields[1])))
            elif what == 'colours':
                self.colours, self.fallback = bytes.fromhex(fields[0]), int(fields[1], 16)
            elif what == 'off':
                self.off = fields
            elif what == 'step':
                self.steps[fields[0]] = float(when)
            elif what == 'end':
                self.ended = True

    @property
    def shown(self):
        return [(s.status, s.name) if s.name else s.status for s in self.screens]

    def of(self, status):
        return [s for s in self.screens if s.status == status]


class Job:
    def __init__(self, name):
        self.name, self.lines, self.passed = name, [], True
        self.folder = os.path.join(RUNS, 'jobs', name)
        self.image = os.path.join(IMAGES, f'{name}-{os.getpid()}.img')
        self.server = self.game = None
        self.port, self.count = PORT, 0
        shutil.rmtree(self.folder, ignore_errors=True)
        os.makedirs(self.folder)

    def check(self, what, good, detail=''):
        self.passed &= bool(good)
        self.lines.append(f"  {'ok    ' if good else 'FAILED'} {what}" + (f': {detail}' if detail and not good else ''))
        return good

    def same(self, what, got, want):
        return self.check(what, got == want, f'{got!r}, not {want!r}')

    # the server
    def serve(self, files, *faults):
        """Starts the job's own server for {path on the server: local file}."""
        self.stop_server()
        self.log = os.path.join(self.folder, f'server-{self.count}.log')
        argv = [sys.executable, os.path.join(HERE, 'nbnserver.py'), *faults, '--']
        for path, local in files.items():
            argv += [path, local]
        with open(self.log, 'w') as f:
            self.server = subprocess.Popen(argv, stdout=f, stderr=subprocess.STDOUT)
        for _ in range(200):
            first = read(self.log).split(b'\n')
            if len(first) > 1:
                self.port = int(first[0].split()[1])
                return
            time.sleep(0.05)
        raise RuntimeError(f'the server did not start: {self.log}')

    def stop_server(self):
        if self.server:
            self.server.terminate()
            self.server.wait()
            self.server = None

    def seen(self, word):
        return [line for line in read(self.log).decode().splitlines() if line.split(' ')[0] == word]

    # the card
    def card(self, game, files=None, variant='blank', before=(), change=lambda nex: nex):
        """A new SD card with the game in /game, and {name: bytes}."""
        self.game = GAMES[game].build(variant)
        nex = self.game.nex[variant]
        if self.game.cfg.port == PORT:
            nex = self.game.with_port(nex, self.port)
        os.makedirs(IMAGES, exist_ok=True)
        mkimage.make_image(self.image, [*before, 'CD "/game"', f'.nexload {game}.nex'])
        mkimage.hdf('mkdir', self.image, '/game')
        self.there = {}
        self.put(f'{game}.nex', change(nex))
        for name, content in (files or {}).items():
            self.put(name, content)

    def put(self, name, content):
        local = os.path.join(self.folder, 'to-card')
        write(local, content)
        mkimage.hdf('rm', self.image, '/game/' + name, check=False)
        mkimage.hdf('put', self.image, local, '/game/' + name)
        self.there[name] = content

    def remove(self, name):
        mkimage.hdf('rm', self.image, '/game/' + name)
        del self.there[name]

    def on_card(self):
        """{name: bytes} of /game."""
        out = {}
        for line in mkimage.hdf('ls', self.image, '/game').stdout.splitlines():
            name = line.split('\t', 1)[1]
            local = os.path.join(self.folder, 'from-card')
            mkimage.hdf('get', self.image, '/game/' + name, local)
            out[name] = read(local)
        return out

    def card_same(self, what, **new):
        """The card has the files that were put there, the new ones, and
        nothing else, each byte for byte."""
        self.there.update(new.pop('files', {}))
        got = self.on_card()
        wrong = [f'{n} is there' for n in got if n not in self.there] + \
                [f'{n} is missing' for n in self.there if n not in got] + \
                [f'{n} is different ({len(got[n])} bytes)' for n in got if n in self.there and got[n] != self.there[n]]
        self.check(what, not wrong, '; '.join(wrong))

    # a run
    def run(self, name, steps, network=True, seconds=90, mame=''):
        self.count += 1
        scenario = os.path.join(self.folder, f'{self.count}-{name}.scn')
        lines = ['autostart REM the card has its own', f'seconds {seconds}', f'timeout {seconds + 60}']
        # only a run with no network can be faster than the machine
        lines += [] if network else ['no-network', 'mame -nothrottle']
        lines += [f'mame {mame}'] if mame else []
        write(scenario, '\n'.join(lines + ['']).encode())
        env = dict(os.environ, PINESY_HARNESS_RUNS=os.path.join(self.folder, 'runs'), PINESY_HARNESS_IMAGES=IMAGES,
                   PINESY_HARNESS_PROBE=os.path.join(HERE, 'probe.lua'), SPOOGE_MAP=self.game.map,
                   SPOOGE_STEPS=steps, SPOOGE_TITLE=self.game.cfg.title, SPOOGE_PAGES='%d-%d' % data.PAGES)
        with emulators:
            done = subprocess.run([sys.executable, os.path.join(HARNESS, 'run.py'), scenario, '--image', self.image],
                                  env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.out = os.path.realpath(os.path.join(self.folder, 'runs', f'{self.count}-{name}', 'latest'))
        write(os.path.join(self.folder, f'{self.count}-{name}.log'), done.stdout.encode())
        self.lines.append(f'  run {name}')
        events = Events(os.path.join(self.out, 'events.txt'))
        self.check('the run ends, with every step done', done.returncode == 0 and events.ended,
                   f'exit {done.returncode}, shown {events.shown}, {self.out}')
        self.screens_right(events)
        return events

    def steps(self, name, lines):
        """A run with the steps of pinesy-harness, and no probe. Returns True when
        every step is complete."""
        self.count += 1
        scenario = os.path.join(self.folder, f'{self.count}-{name}.scn')
        write(scenario, '\n'.join(['autostart REM the card has its own', 'no-network', 'mame -nothrottle',
                                   f'map {self.game.map}', 'steps', *lines, '']).encode())
        env = dict(os.environ, PINESY_HARNESS_RUNS=os.path.join(self.folder, 'runs'), PINESY_HARNESS_IMAGES=IMAGES)
        env.pop('PINESY_HARNESS_PROBE', None)
        with emulators:
            done = subprocess.run([sys.executable, os.path.join(HARNESS, 'run.py'), scenario, '--image', self.image],
                                  env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.out = os.path.realpath(os.path.join(self.folder, 'runs', f'{self.count}-{name}', 'latest'))
        write(os.path.join(self.folder, f'{self.count}-{name}.log'), done.stdout.encode())
        self.lines.append(f'  run {name}')
        return self.check('the run ends, with every step done', done.returncode == 0,
                          f'exit {done.returncode}, {self.out}\n{done.stdout[-2500:]}')

    def dumped(self, name):
        return read(os.path.join(self.out, f'dump-{name}.bin'))

    def screens_right(self, e):
        """What is true of every screen, in every run."""
        cfg = self.game.cfg
        self.check('every screen has the title, and the two credit lines during a download only', e.screens and all(
            s.title == cfg.title and s.credits == (['Powered by NextBestNetwork', 'Built with SPO/OGE']
                                                   if s.status in ('Connecting', 'Downloading') else ['', ''])
            for s in e.screens), [(s.status, s.credits) for s in e.screens])
        if not e.colours:
            return self.check('the colours', False, 'no screen')
        c = cfg.colours

        def paper_ink(attr):
            return tuple(e.colours[attr:attr + 2])
        back = c['background']
        want = {(back, c['title'])}
        self.same('the title has its colour', {paper_ink(s.title_attr) for s in e.screens}, want)
        errors = {status for status, _, _ in e.errors}
        self.check('the status and the errors have their colours', all(
            paper_ink(s.status_attr) == (back, c['error' if s.status in errors else 'text']) for s in e.screens))
        self.same('the background', e.fallback, back)
        if e.errors:
            self.same('ENTER has its colours', {paper_ink(a) for *_, a in e.errors}, {(c['key'], back)})
        bars = {paper_ink(a) for s in e.screens for a in s.attrs}
        if bars:
            self.same('the bar has its colours', bars, {(c['bar_background'], c['bar'])})

    def shown(self, e, *want):
        self.same('the start-up shows ' + ', '.join(w if isinstance(w, str) else w[0] for w in want), e.shown,
                  list(want))

    def errors(self, e, text, n):
        self.same(f'{n} times {text!r}', [status for status, *_ in e.errors], [text] * n)

    def filled(self, screen, size):
        """A bar that goes up, to its end."""
        bars = screen.bars
        self.check(f'the bar of {screen.status} goes up', len(bars) > 1 and bars == sorted(bars), bars)
        self.same(f'the bar of {screen.status} ends full', (bars[-1:], screen.counts[-1:]),
                  ([BAR], [f'{-(-size // 1024)}K / {-(-size // 1024)}K']))

    def left_full(self, e, size):
        """The last bar of the start-up, which stays in memory."""
        self.same('the last bar is full', e.off, [str(BAR), f'{-(-size // 1024)}K / {-(-size // 1024)}K'])

    def close(self):
        self.stop_server()
        if os.path.exists(self.image):
            os.remove(self.image)


# --- the jobs ---------------------------------------------------------------

def generator(j):
    """spooge.py itself, with no emulator."""
    def refused(what, says, argv, cwd=j.folder):
        def settings():
            path = os.path.join(cwd, 'game.cfg')
            return read(path) if os.path.exists(path) else None

        before, cfg = sorted(os.listdir(cwd)), settings()
        done = subprocess.run([sys.executable, SPOOGE, *argv], cwd=cwd, capture_output=True, text=True)
        j.check(what, done.returncode == 1 and says in done.stderr and sorted(os.listdir(cwd)) == before
                and settings() == cfg,
                f'exit {done.returncode}, {done.stderr.strip()}, {sorted(set(os.listdir(cwd)) - set(before))}')

    names = [TAP, DSK, EVEN, ODD]
    for f in names:
        shutil.copy(ORIGINALS[f], j.folder)
    fifth, bad = 'FIFTH.BIN', 'WHAT?.TAP'
    write(os.path.join(j.folder, fifth), b'5')
    write(os.path.join(j.folder, bad), b'?')
    refused('a path', 'cannot be in a file name', ['new', 'none', ORIGINALS[TAP]])
    refused('five files', 'at most 4 files', ['new', 'none', *names, fifth])
    refused('a name that FAT cannot hold', 'cannot be in a file name', ['new', 'none', bad])
    refused('new with a missing file', 'spooge.py: NOWHERE.TAP is missing', ['new', 'none', TAP, 'NOWHERE.TAP'])
    own = GAMES['own'].build()
    refused('add of a missing file', 'spooge.py: original/NOWHERE.TAP is missing', ['add', 'NOWHERE.TAP'], own.folder)
    text = re.sub(r'(?m)^(host|port) = .*', r'\1 =', read(os.path.join(own.folder, 'game.cfg')).decode())
    cfg = data.config.Config(text.replace('nbn_path =', 'nbn_path = /a folder'))
    j.same('an empty host and port are the default, and nbn_path alone makes the download',
           (cfg.host, cfg.port, cfg.downloads, cfg.files[0].request),
           ('cdn.nextbestnetwork.com', 48128, True, f'/a folder/{TAP}'))
    game = GAMES['disk'].build()
    refused('add of a fifth file', 'at most 4 files', ['add', fifth], game.folder)
    for n, (f, name) in enumerate(zip(game.cfg.files, game.files), 1):
        content = read(ORIGINALS[name])
        j.same(f'[file{n}] of game.cfg', (f.name, f.size, f.crc32), (name, len(content), zlib.crc32(content)))
        j.check(f'original/{name}', read(os.path.join(game.folder, 'original', name)) == content)
    j.same('the submodules of a game', command(['git', 'submodule', 'status'], game.folder).split()[:2],
           [command(['git', 'rev-parse', 'HEAD'], os.path.join(TOP, 'lib', 'gitinit2gameshit')).strip(),
            'lib/gitinit2gameshit'])
    j.same('a game with no pictures has nothing after the program', len(own.nex['blank']), own.program)
    j.check('a game with no download has no network code', b'_sp_esp_' not in read(own.map))
    j.check('a game with a download has it', b'_sp_esp_' in read(GAMES['get'].build().map))
    snapshots(j, refused)


def tools(j):
    """spooge.py lib add, dis.py, leaks.py and z80.h, with no emulator."""
    def call(what, status, says, argv, cwd):
        done = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
        j.check(what, done.returncode == status and says in done.stdout + done.stderr,
                f'exit {done.returncode}, {(done.stdout + done.stderr).strip()}')

    above = os.path.join(j.folder, 'game')
    os.makedirs(above)
    code = bytes.fromhex('cd0a80 dd360512 18fe 00 dd34ff c9')        # at 0x8000: a call, a loop, and a subroutine
    secret = bytes((i * i * 7 + i * 3 + 5) & 255 for i in range(64))
    write(os.path.join(above, 'ONE.BIN'), b'12345' + code + secret)
    command([sys.executable, SPOOGE, 'new', 'one', 'ONE.BIN'], above)
    game = os.path.join(above, 'one')

    def sources():
        return {os.path.relpath(os.path.join(d, f), game): read(os.path.join(d, f))
                for d, _, files in os.walk(os.path.join(game, 'src')) for f in files}
    lib = [sys.executable, SPOOGE, 'lib']
    before = sources()
    call('lib add refuses a name that is not there', 1, 'has no function nothing', [*lib, 'add', 'orig8', 'nothing'], game)
    write(os.path.join(game, 'src', 'orig', 'orig8.c'), b'mine')
    call('lib add refuses a file that is there', 1, 'is there already', [*lib, 'add', 'orig8'], game)
    os.remove(os.path.join(game, 'src', 'orig', 'orig8.c'))
    j.check('a refusal changes nothing', sources() == before)
    call('lib add outside a game', 1, 'not a game', [*lib, 'add', 'orig8'], above)
    call('lib list', 0, 'orig8\n', [*lib, 'list'], above)
    call('lib add', 0, 'orig/orig8.c: new', [*lib, 'add', 'orig8'], game)
    main = read(os.path.join(game, 'src', 'main.lst')).decode().split()
    j.check('the list has the function and what it calls', {'orig/orig8.c', 'orig/orig_memory.c'} <= set(main), main)
    once = sources()
    call('lib add again', 0, 'in the game already', [*lib, 'add', 'orig8'], game)
    j.check('which changes nothing', sources() == once)
    path = os.path.join(game, 'src', 'orig', 'orig8.c')
    write(path, read(path) + b'/* mine */\n')
    call('lib add of another one keeps a changed file', 0, 'orig16.c: new', [*lib, 'add', 'orig16'], game)
    j.check('the changed file is there', read(path).endswith(b'/* mine */\n'))

    sp = [sys.executable, 'lib/gitinit2gameshit/tools/sp.py', 'bank', 'add']
    once = sources()
    call('lib add of a function for a page, with no page', 1, 'give its name with --in', [*lib, 'add', 'start_menu'], game)
    call('lib add with a page that is not there', 1, 'no page or bank front', [*lib, 'add', 'start_menu', '--in', 'front'], game)
    j.check('a refusal changes nothing', sources() == once)
    command([*sp, 'front', '31', '--page'], game)
    command([*sp, 'other', '16'], game)
    call('lib add in a page', 0, 'src/front/front.lst: ../start_menu/start_menu.c', [*lib, 'add', 'start_menu', '--in', 'front'], game)
    once = sources()
    call('lib add in another bank, of a file that is in the page', 1, 'is in src/front/front.lst already',
         [*lib, 'add', 'text_reader', '--in', 'other'], game)
    j.check('a refusal changes nothing', sources() == once)
    call('lib add of the reader in the same page', 0, 'text_reader.c: new', [*lib, 'add', 'text_reader', '--in', 'front'], game)
    for page, file in (('front', '../text_reader/text_reader.c'), ('disk', '../text_reader/readme_load.c'),
                       ('boot', '../text_screen/text_screen.c')):
        entries = read(os.path.join(game, 'src', page, page + '.lst')).decode().split()
        j.same(f'{page}.lst has {file} once', entries.count(file), 1)

    dis = [sys.executable, 'tools/dis.py']
    call('dis.py with no block', 1, 'give a --block', dis, game)
    call('dis.py', 0, '5 instructions, 13 bytes', [*dis, '--block', f'5:{len(code)}:0x8000', '8000'], game)
    listing = read(os.path.join(game, 'build', 'map', 'code.lst')).decode()
    for line in ('call $800a', 'ld (ix+5),$12', 'L8007:  ; from 8007', 'no code 8009-8009 (1)', 'L800a:  ; from 8000',
                 'inc (ix-1)'):
        j.check(f'the listing has {line}', line in listing, listing)

    nex = os.path.join(j.folder, 'some.nex')
    leaks = [sys.executable, 'tools/leaks.py']
    call('leaks.py with no NEX', 1, 'no NEX', leaks, game)
    write(nex, bytes(200) + secret[:15] + bytes(50))
    call('leaks.py with nothing of the original', 0, 'nothing of the original', [*leaks, nex], game)
    write(nex, bytes(200) + secret[10:26])
    call('leaks.py finds 16 bytes', 1, 'the first at 200 from 29', [*leaks, nex], game)
    write(nex, b'')
    write(os.path.join(game, 'docs', 'map.md'), secret)
    call('leaks.py finds them in a file for git', 1, 'docs/map.md', [*leaks, nex], game)

    shutil.copy(os.path.join(HERE, 'z80test.c'), j.folder)
    command([os.environ.get('CC', 'cc'), '-Wall', '-Wextra', '-Werror', '-O2', '-I', os.path.join(game, 'tools'), 'z80test.c',
             '-o', 'z80test'], j.folder)
    call('z80.h', 0, 'right', [os.path.join(j.folder, 'z80test')], j.folder)


def tree(folder):
    """{path: bytes} of a game, without the framework, git and the build."""
    out = {}
    for d, dirs, files in os.walk(folder):
        dirs[:] = [n for n in dirs if n not in ('lib', '.git', 'build', '__pycache__')]
        for f in files:
            out[os.path.relpath(os.path.join(d, f), folder)] = read(os.path.join(d, f))
    return out


def older(game, state):
    """Gives a new game the files of an older state, and takes out the version line."""
    now = spooge.upgrade.states()[-1]
    for path in now.files():
        target, old = os.path.join(game, spooge.upgrade.in_game(path)), state.read(path)
        if path in spooge.upgrade.PARTS:
            write(target, read(target).replace(now.read(path).encode(), old.encode()))
        elif path.startswith('template/') and old is None:
            os.remove(target)
        elif path.startswith('template/'):
            write(target, old.encode())
    path = os.path.join(game, 'Makefile')
    write(path, re.sub(rb'(?m)^# SPOOGE .*\n', b'', read(path)))


def upgrade(j):
    """spooge.py upgrade, with no emulator."""
    def call(what, status, says, argv, cwd, tool=SPOOGE, **more):
        done = subprocess.run([sys.executable, tool, *argv], cwd=cwd, capture_output=True, text=True, **more)
        out = done.stdout + done.stderr
        j.check(what, done.returncode == status and all(s in out for s in says), f'exit {done.returncode}, {out.strip()}')
        return out

    def change(game, path, f):
        path = os.path.join(game, path)
        write(path, f(read(path)))

    def copy(name, source):
        folder = os.path.join(j.folder, name, 'one')
        os.makedirs(os.path.dirname(folder))
        shutil.copytree(source, folder, symlinks=True)
        return folder

    line = b'\n# SPOOGE 0.2.0: '
    up = ['upgrade', '--yes']
    above = os.path.join(j.folder, 'new')
    os.makedirs(above)
    write(os.path.join(above, 'ONE.BIN'), b'12345')
    command([sys.executable, SPOOGE, 'new', 'one', 'ONE.BIN'], above)
    new = os.path.join(above, 'one')
    fresh = tree(new)
    makefile = fresh['Makefile'].split(b'\n')
    at = next(i for i, text in enumerate(makefile) if text.startswith(b'# SPOOGE 0.2.0: '))
    j.check("the version line is before the framework's", makefile[at + 1].startswith(b'# gitinit2gameshit '), makefile[:6])
    call('a new game is current', 0, ['is at SPO/OGE 0.2.0. Nothing to do'], up, new)
    call('a wrong option', 1, ['usage'], ['upgrade', '--write-conflicts'], new)
    call('upgrade outside a game', 1, ['not a game'], up, above)

    olds = [s for s in spooge.upgrade.states() if s.version == '0.1.0']
    for n, state in enumerate(olds, 1):
        game = copy(f'plain{n}', new)
        older(game, state)
        before = tree(game)
        call(f'state {n}: --dry-run', 0, ['0.1.0 -> 0.2.0', 'Nothing was written'], ['upgrade', '--dry-run'], game)
        call(f'state {n}: the answer is no', 1, ['Nothing was written'], ['upgrade'], game, input='n\n')
        j.check(f'state {n}: nothing changed', tree(game) == before)
        call(f'state {n}: the answer is yes', 0, ['is at SPO/OGE 0.2.0'], ['upgrade'], game, input='y\n')
        now = tree(game)
        j.same(f'state {n}: the files of a new game', sorted(f for f in {*now, *fresh} if now.get(f) != fresh.get(f)), [])
        j.check(f'state {n}: a tool can run', os.access(os.path.join(game, 'tools', 'pack.py'), os.X_OK))
        call(f'state {n}: a second run', 0, ['Nothing to do'], up, game)
        j.check(f'state {n}: which changes nothing', tree(game) == now)

    game = copy('merge', new)
    older(game, olds[0])
    command([sys.executable, SPOOGE, 'lib', 'add', 'orig8'], game)
    change(game, 'tools/config.py', lambda t: t + b'# mine\n')
    change(game, 'src/boot/boot.lst', lambda t: t + b'mine.c\n')
    change(game, '.gitignore', lambda t: t.replace(b'# The original files.', b'/mine/\n\n# The original files.'))
    change(game, 'AGENTS.md', lambda t: t.replace(b'finished PNGs.', b'finished PNGs of mine.') + b'\n## Mine\n\nText.\n')
    change(game, 'src/main.c', lambda t: b'/* mine */\n' + t)
    change(game, 'src/orig/orig8.c', lambda t: t + b'/* mine */\n')
    change(game, 'game.cfg', lambda t: t.replace(b'title = one', b'title = mine'))
    os.remove(os.path.join(game, 'tools', 'masks.py'))
    before = tree(game)
    call('changes that merge', 0, ['tools/masks.py is not in the game', 'is at SPO/OGE 0.2.0'], up, game)
    now = tree(game)
    j.same('a changed tool', now['tools/config.py'], fresh['tools/config.py'] + b'# mine\n')
    j.same('a changed list', sorted(now['src/boot/boot.lst'].split()), sorted(fresh['src/boot/boot.lst'].split() + [b'mine.c']))
    j.check('.gitignore', b'/src/disk/own.h\n' in now['.gitignore'] and b'/mine/\n' in now['.gitignore'], now['.gitignore'])
    j.same('AGENTS.md', now['AGENTS.md'], fresh['AGENTS.md'].replace(b'finished PNGs.', b'finished PNGs of mine.') + b'\n## Mine\n\nText.\n')
    for path in ('src/main.c', 'src/orig/orig8.c', 'game.cfg', 'README.md', 'gfx/pictures.json'):
        j.check(f'{path} is as it was', now[path] == before[path])
    j.check('a deleted file stays deleted', 'tools/masks.py' not in now)
    j.check('no other library function', not any(p.startswith('src/own/') for p in now))

    game = copy('conflict', new)
    older(game, olds[1])
    was, will = (s.read('template/src/spooge.h').splitlines() for s in (olds[1], spooge.upgrade.states()[-1]))
    lost = next(text for text in was if text not in will).encode()
    change(game, 'src/spooge.h', lambda t: t.replace(lost, lost + b' /* mine */'))
    before = tree(game)
    call('a conflict in --dry-run', 0, ['with conflicts at src/spooge.h:', '/* mine */'], ['upgrade', '--dry-run'], game)
    call('a conflict with --yes', 1, ['has conflicts at src/spooge.h:', 'Nothing was written'], up, game)
    j.check('a conflict writes nothing', tree(game) == before)
    call('--write-conflicts', 0, ['stays at SPO/OGE 0.1.0'], [*up, '--write-conflicts'], game)
    j.check('the conflict is in the file', b'<<<<<<< yours' in read(os.path.join(game, 'src', 'spooge.h')))
    j.check('the version is the old one', b'\n# SPOOGE 0.1.0: ' in read(os.path.join(game, 'Makefile')))
    before = tree(game)
    call('upgrade with the conflict still there', 1, ['is not finished', 'src/spooge.h:'], up, game)
    j.check('which changes nothing', tree(game) == before)
    change(game, 'src/spooge.h', lambda t: re.sub(rb'(?s)<<<<<<< yours\n.*?=======\n(.*?)>>>>>>> [^\n]*\n', rb'\1', t))
    call('upgrade after the conflict', 0, ['is at SPO/OGE 0.2.0'], up, game)
    now = tree(game)
    j.same('which ends at the files of a new game', sorted(f for f in {*now, *fresh} if now.get(f) != fresh.get(f)), [])

    game = copy('own', new)
    older(game, olds[1])
    write(os.path.join(game, 'gfx', 'own', 'mine.bin'), b'1')
    change(game, 'Makefile', lambda t: t + b'# gfx/own/mine.bin\n')
    before = tree(game)
    says = ['Files: gfx/own/mine.bin\n', 'Move them', f"Makefile:{before['Makefile'].count(10)}"]
    for what, argv in (('--dry-run', ['upgrade', '--dry-run']), ('--yes', up), ('--write-conflicts', [*up, '--write-conflicts'])):
        call(f'gfx/own/ with {what}', 1, says, argv, game)
        j.check('which writes nothing', tree(game) == before)
    os.rename(os.path.join(game, 'gfx', 'own'), os.path.join(game, 'data'))
    call('after the move', 0, ['is at SPO/OGE 0.2.0'], up, game)

    game = copy('ahead', new)
    change(game, 'Makefile', lambda t: re.sub(rb'(?m)^# SPOOGE .*\n', b'', t))
    write(os.path.join(game, 'gfx', 'own', 'mine.bin'), b'1')
    change(game, 'AGENTS.md', lambda t: t.replace(b'has data of our own', b'has data of mine'))
    want = dict(tree(game), Makefile=fresh['Makefile'])
    call('a game that has everything new', 0, ['is at SPO/OGE 0.2.0'], up, game)
    j.check('only the version line is new', tree(game) == want)

    # SPO/OGE in a folder with no git and no framework, then at a later version
    other = os.path.join(j.folder, 'unpacked')
    for part in ('bases', 'library', 'template'):
        shutil.copytree(os.path.join(TOP, part), os.path.join(other, part), ignore=shutil.ignore_patterns('__pycache__'))
    for part in ('VERSION', 'spooge.py', 'upgrade.py'):
        shutil.copy(os.path.join(TOP, part), other)
    tool = os.path.join(other, 'spooge.py')
    game = copy('nogit', new)
    older(game, olds[0])
    call('SPO/OGE with no git', 0, ['is at SPO/OGE 0.2.0'], up, game, tool)
    j.check('the files of a new game', tree(game) == fresh)
    write(os.path.join(other, 'VERSION'), b'0.3.0\n')
    for path in ('library/orig/orig8.c', 'template/tools/pack.py'):
        write(os.path.join(other, 'bases', '0.2.0', path), read(os.path.join(other, path)))
        change(other, path, lambda t: t + b'\n\n\n\nnew\n')
    write(os.path.join(other, 'bases', '0.2.0', 'absent'), b'template/tools/extra.py\n')
    write(os.path.join(other, 'template', 'tools', 'extra.py'), b'extra\n')
    for name, at in (('later', '0.2.0'), ('steps', '0.1.0')):
        game = copy(name, new)
        if at == '0.1.0':
            older(game, olds[1])
        command([sys.executable, SPOOGE, 'lib', 'add', 'orig8'], game)
        change(game, 'src/orig/orig8.c', lambda t: b'/* mine */\n' + t)
        call(f'from {at} to 0.3.0', 0, ['is at SPO/OGE 0.3.0'], up, game, tool)
        j.same('a changed library function gets the new lines', read(os.path.join(game, 'src/orig/orig8.c')),
               b'/* mine */\n' + read(os.path.join(other, 'library/orig/orig8.c')))
        j.check('and the tools do too', read(os.path.join(game, 'tools/pack.py')) == read(os.path.join(other, 'template/tools/pack.py'))
                and read(os.path.join(game, 'tools/extra.py')) == b'extra\n')
    call('a game that is newer than SPO/OGE', 1, ['Use a newer SPO/OGE'], up, game)

    # the framework's own tool, on a Makefile of framework 0.1.1
    sp_upgrade = spooge.upgrade.framework_tool()
    results = []
    for order in ('framework first', 'SPO/OGE first'):
        game = copy(order.split()[0], new)
        older(game, olds[1])
        path = os.path.join(game, 'Makefile')
        write(path, sp_upgrade.makefile_0_1_1('one', 'nex', '0.1.1').encode())
        spooge.edit(path, spooge.MAKEFILE_EDITS)
        tools = [('lib/gitinit2gameshit/tools/sp_upgrade.py', ['--yes'], b'\n# gitinit2gameshit ' + read(os.path.join(TOP, 'lib/gitinit2gameshit/VERSION')).strip() + b': '), (SPOOGE, up, line)]
        for tool, argv, says in tools if order == 'framework first' else tools[::-1]:
            call(f'{order}: {os.path.basename(tool)}', 0, [], argv, game, tool)
            j.same(f'{order}: one line of each tool', read(path).count(says), 1)
        results.append(tree(game))
        for tool, argv, _ in tools:
            call(f'{order}: {os.path.basename(tool)} again', 0, ['Nothing to do'], argv, game, tool)
        j.check(f'{order}: which changes nothing', tree(game) == results[-1])
    j.same('each order gives the same game', sorted(f for f in results[0] if results[0][f] != results[1].get(f)), [])
    j.check('which has the Makefile of a new one', results[0]['Makefile'] == fresh['Makefile'])

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        builds = [os.path.join(j.folder, name, 'one') for name in ('new', 'plain1', 'plain2', 'plain3')]
        list(pool.map(lambda folder: command(['make'], folder), builds))
    nexes = [read(os.path.join(folder, 'build', 'debug', 'one.nex')) for folder in builds]
    for n, nex in enumerate(nexes[1:], 1):
        j.check(f'state {n}: the NEX of a new game', nex == nexes[0])


def snapshots(j, refused):
    """What spooge.py and the tools of a game do with a .z80."""
    originals = data.originals_tool
    for name, content in data.SNAPSHOTS.items():
        shutil.copy(ORIGINALS[name], j.folder)
        j.check(f'originals.py unpacks {name}', originals.unpack(content) == data.MEMORY[name])
    for what, content in data.broken().items():
        write(os.path.join(j.folder, 'BROKEN.Z80'), content)
        refused(f'a broken snapshot, {what}', 'spooge.py: BROKEN.Z80: ', ['new', 'none', 'BROKEN.Z80'])
    game = GAMES['snap'].build()
    j.same('the size of the memory in game.cfg', [f.unpacked for f in game.cfg.files], [49152] * 3 + [131072])
    used, pages = set(), []
    for n in (6, 6, 6, 16, 16, 16, 16):
        pages.append(spooge.snapshot_page(n, used))
        used.update(range(pages[-1], pages[-1] + n))
    j.same('the first pages that spooge.py gives', pages, [90, 84, 78, 62, 96, 112, 128])
    text = read(os.path.join(game.folder, 'game.cfg')).decode()
    for what, old, new, says in (
            ('two snapshots on one page', 'page = 136', 'page = 135', '[file2] page: page 135 is also one of [file1]'),
            ('a page after the last', 'page = 148', 'page = 209', '[file4] page: '),
            ('no page', 'page = 130', 'page =', '[file1] page: is empty'),
            ('another size of memory', 'unpacked = 131072', 'unpacked = 65536', '[file4] unpacked: is 65536'),
            ('a loading screen after the end', f'place = 0:{data.SCREEN}', f'place = 49000:{data.SCREEN}',
             'is after the end of PACKED.Z80')):
        try:
            data.config.Config(text.replace(old, new))
            said = 'nothing'
        except data.config.ConfigError as e:
            said = str(e)
        j.check(f'game.cfg with {what}', says in said, said)
    for what, old, new, says in (
            ('a wrong optional', '[file1]\n', '[file1]\noptional = maybe\n', "[file1] optional: 'maybe' is not yes or no"),
            ('an optional file with the loading screen', '[file1]\n', '[file1]\noptional = yes\n', 'has the loading screen'),
            ('optional files only', '\nname = ', '\noptional = yes\nname = ', 'at least one file')):
        try:
            data.config.Config(text.replace(old, new))
            said = 'nothing'
        except data.config.ConfigError as e:
            said = str(e)
        j.check(f'game.cfg with {what}', says in said, said)
    j.check('CFG_OPTIONAL is in a game with an optional file only', [b'CFG_OPTIONAL' in read(os.path.join(
        GAMES[name].build().folder, 'src', 'config.h')) for name in ('own', 'get', 'extra')] == [False, False, True])
    j.check('a game with no snapshot has no code for one', not re.search(rb'_snapshot_|_expand', read(
        GAMES['own'].map) + read(GAMES['get'].map)))
    j.check('a game with one has it', b'_snapshot_unpack' in read(game.map))


def own(j):
    """No download in game.cfg, on one card that changes between the runs."""
    good = read(ORIGINALS[TAP])
    j.card('own')
    local_errors(j, network=False, missing=True)
    j.put(TAP, good)
    e = j.run('present', 'off', network=False)
    j.shown(e, ('Checking', TAP))
    j.left_full(e, len(good))
    layer2_off(j)
    j.card_same('the card is as it was')


def local_errors(j, network, missing=False):
    good = read(ORIGINALS[TAP])
    cases = [('missing', None, 'is missing', [])] if missing else []
    cases += [('short', good[:-1], 'is the wrong size', []), ('long', good + b'\0', 'is the wrong size', []),
              ('crc', data.other(good), 'is not the right file', [('Checking', TAP)])]
    for name, content, reason, first in cases:
        if content is not None:
            j.put(TAP, content)
        e = j.run(name, 'error 1 enter error 2', network=network)
        text = f'{TAP} {reason}'
        j.errors(e, text, 2)
        j.same('nothing else shows', [s for s in e.shown if s != text and s not in first], [])
        j.card_same('the card is as it was')


def layer2_off(j):
    regs = read(os.path.join(j.out, 'dump-start-regs.txt')).decode()
    j.check('Layer 2 is off', int(re.search('69=(..)', regs)[1], 16) & 0x80 == 0, regs)


def keep(j):
    """A download is possible, but the file on the card is never replaced."""
    j.serve({PATH: ORIGINALS[TAP]})
    j.card('get')
    local_errors(j, network=True)
    j.same('the server saw no link', j.seen('link'), [])


def first(j):
    good = read(ORIGINALS[TAP])
    j.serve({PATH: ORIGINALS[TAP]})
    j.card('get')
    e = j.run('first', 'off')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('Checking', TAP))
    j.filled(e.of('Downloading')[0], len(good))
    j.left_full(e, len(good))
    layer2_off(j)
    j.card_same('the file is the one of the server', files={TAP: good})
    j.same('GET asks for the name in nbn_path', j.seen('GET'), [f'GET {PATH}'])
    e = j.run('second', 'off')
    j.shown(e, ('Checking', TAP))
    j.card_same('the card is as it was')
    j.same('the second run has no link', len(j.seen('link')), 2)


def bar_goes_back(j, screen, block, size, times=1):
    """The bar goes back to where the block starts, and moves again."""
    bars = screen.bars
    back = [i for i in range(1, len(bars)) if bars[i] < bars[i - 1]]
    start = (block - 1) * BLOCK * BAR // size
    j.same(f'the bar goes back to the start of block {block}', [bars[i] for i in back], [start] * times)
    j.check('and moves again', len(back) == times and all(max(bars[i:i + 4]) > start for i in back), bars)


def damage(j):
    """A block arrives damaged once. Then the link closes inside a block."""
    good = read(ORIGINALS[TAP])
    j.serve({PATH: ORIGINALS[TAP]}, 'damage=4', 'drop=9')
    j.card('get')
    e = j.run('drop', 'error 1 enter off', seconds=120)
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('The download stopped', TAP), ('Connecting', TAP),
            ('Downloading', TAP), ('Checking', TAP))
    j.errors(e, 'The download stopped', 1)
    one, two = (e.of('Downloading') + [None, None])[:2]
    if one and two and e.errors:
        # the first half of block 9 arrives, and the new try goes back
        start = 8 * BLOCK * BAR // len(good)
        end = next((i for i, b in enumerate(one.bars) if b > start), len(one.bars))
        one.bars, tail = one.bars[:end], one.bars[end:]
        bar_goes_back(j, one, 4, len(good))
        j.check('the bar stops in block 9', tail and start < max(tail) < 9 * BLOCK * BAR // len(good), tail)
        j.check('a dead link ends before the tries do', e.errors[0][1] - one.times[-1] < 15,
                f'{e.errors[0][1] - one.times[-1]:.1f} s')
        j.filled(two, len(good))
    j.same('the server sent block 4 again, and dropped block 9', (j.seen('again')[:1], j.seen('drop')),
           (['again 4'], ['drop 9']))
    j.card_same('the file is the one of the server', files={TAP: good})
    j.remove(TAP)

    # once more, to a full bar
    j.serve({PATH: ORIGINALS[TAP]}, 'damage=4')
    j.put('get.nex', j.game.with_port(j.game.nex['blank'], j.port))
    e = j.run('again', 'off')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('Checking', TAP))
    bar = (e.of('Downloading') or [None])[0]
    if bar:
        bar_goes_back(j, bar, 4, len(good))
        j.same('the bar ends full', bar.bars[-1], BAR)
    j.card_same('the file is the one of the server', files={TAP: good})


def damaged(j):
    """Block 3 is damaged on every try."""
    good = read(ORIGINALS[TAP])
    j.serve({PATH: ORIGINALS[TAP]}, 'damaged=3')
    j.card('get')
    e = j.run('damaged', 'error 1')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('The data arrived damaged', TAP))
    if e.of('Downloading'):
        bar_goes_back(j, e.of('Downloading')[0], 3, len(good), times=3)
    j.card_same('the download leaves nothing')


def badcrc(j):
    """The server has a file of the right size with a wrong byte."""
    wrong = os.path.join(j.folder, 'wrong.tap')
    good = read(ORIGINALS[TAP])
    write(wrong, data.other(good))
    j.serve({PATH: wrong})
    j.card('get')
    e = j.run('badcrc', 'error 1')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('Checking', TAP), f'{TAP} is not the right file')
    if e.of('Downloading'):
        j.filled(e.of('Downloading')[0], len(good))
    j.card_same('the download leaves nothing')


def power(j):
    """The power goes off in the download. Then a TMP file of another size."""
    good = read(ORIGINALS[TAP])
    j.serve({PATH: ORIGINALS[TAP]})
    j.card('get')
    e = j.run('poweroff', 'bar 96')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP))
    left = j.on_card()
    j.check('only the TMP file is there', sorted(left) == ['GAME.TMP', 'get.nex'], sorted(left))
    e = j.run('afterpower', 'off')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('Checking', TAP))
    j.card_same('the file is the one of the server, and the TMP file is gone', files={TAP: good})
    j.same('the server saw two downloads', len(j.seen('GET')), 2)


def uart1(j):
    """UART 1 is selected before the start, and a longer TMP file is there."""
    good = read(ORIGINALS[TAP])
    j.serve({PATH: ORIGINALS[TAP]})
    # bit 6 of port 0x153B selects UART 1
    j.card('get', {'GAME.TMP': b'old' * 30000}, before=['OUT 5435,64'])
    e = j.run('uart1', 'off')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('Checking', TAP))
    del j.there['GAME.TMP']
    j.card_same('the file is the one of the server, and the TMP file is gone', files={TAP: good})


def refused(j):
    j.serve({PATH: ORIGINALS[TAP]}, 'refuse')
    j.card('get')
    text = ('The server does not have the file', TAP)
    e = j.run('refused', 'error 1 enter error 2')
    j.shown(e, ('Connecting', TAP), text, ('Connecting', TAP), text)
    j.card_same('nothing is written')


def noserver(j):
    j.port = free_port()
    j.card('get')
    e = j.run('noserver', 'error 1')
    j.shown(e, ('Connecting', TAP), ('Cannot connect to the server', TAP))
    j.card_same('nothing is written')


def nomodule(j):
    j.card('get')
    e = j.run('nomodule', 'error 1', network=False, mame='-rs232_esp ""')
    j.shown(e, ('Connecting', TAP), ('No answer from the WiFi module', TAP))
    j.card_same('nothing is written')


def othersize(j):
    """The server's file is a byte longer than game.cfg says."""
    longer = os.path.join(j.folder, 'longer.tap')
    write(longer, read(ORIGINALS[TAP]) + b'\0')
    j.serve({PATH: longer})
    j.card('get')
    e = j.run('othersize', 'error 1')
    j.shown(e, ('Connecting', TAP), f'{TAP} is the wrong size')
    j.card_same('nothing is written')


def full(j):
    """The card has room for a part of the file."""
    j.serve({PATH: ORIGINALS[TAP]})
    j.card('get')
    fill_card(j.image, 2)      # of 16K each
    e = j.run('full', 'error 1')
    j.shown(e, ('Connecting', TAP), ('Downloading', TAP), ('The SD card is full', TAP))
    j.card_same('the TMP file is gone')


def fill_card(image, leave):
    """Marks the free clusters of the card's FAT32 partition as bad, except the
    first `leave`, so no file can use them."""
    with open(image, 'r+b') as f:
        def at(offset, n):
            f.seek(offset)
            return f.read(n)
        start = struct.unpack('<I', at(0x1C6, 4))[0] * 512
        boot = at(start, 512)
        reserved, copies, fat = struct.unpack_from('<HB', boot, 14) + struct.unpack_from('<I', boot, 36)
        total, info = struct.unpack_from('<I', boot, 32)[0], struct.unpack_from('<H', boot, 48)[0]
        clusters = (total - reserved - copies * fat) // boot[13]
        table = bytearray(at(start + reserved * 512, fat * 512))
        free = [n for n in range(2, clusters + 2) if struct.unpack_from('<I', table, n * 4)[0] & 0x0FFFFFFF == 0]
        for n in free[leave:]:
            struct.pack_into('<I', table, n * 4, 0x0FFFFFF7)
        for copy in range(copies):
            f.seek(start + (reserved + copy * fat) * 512)
            f.write(table)
        f.seek(start + info * 512 + 488)
        f.write(struct.pack('<II', leave, free[0]))


def appears(j):
    """The final name is on the card when the download gets there. The NEX looks
    for another name at first, and the probe puts the right one in memory
    during the download."""
    good = read(ORIGINALS[TAP])
    j.serve({PATH: ORIGINALS[TAP]})

    def other_name(nex):
        # the name of the file, not the end of its path on the server
        new, n = re.subn(rb'(?<!/)' + re.escape(TAP.encode()) + rb'\0', b'GONE.TAP\0', nex)
        if n != 1:
            raise RuntimeError(f'the name is in the NEX {n} times')
        return new
    for name, content, last in (('wrong', data.other(good), 'error 1'), ('right', good, 'off')):
        if name == 'wrong':
            j.card('get', {TAP: content}, change=other_name)
        else:
            j.put(TAP, content)
        e = j.run(name, f'bar 96 name {TAP} {last}')
        want = [('Connecting', 'GONE.TAP'), ('Downloading', 'GONE.TAP'), ('Checking', TAP)]
        # the check of the TMP file, then the one of the file that is there
        j.shown(e, *want, *([f'{TAP} is not the right file'] if name == 'wrong' else []))
        j.card_same('the file that appeared is as it was, and the TMP file is gone')


def loose(j):
    """An empty size and an empty crc32 each turn off their own check only."""
    tap_, even, odd = (read(ORIGINALS[n]) for n in (TAP, EVEN, ODD))
    download = os.path.join(j.folder, 'any.bin')
    write(download, b'any size, any data' * 700)
    j.serve({PATHS[ODD]: download})
    j.card('loose', {TAP: tap_ + b'\0', EVEN: data.other(even)})
    e = j.run('no-size', 'error 1')
    j.shown(e, ('Checking', TAP), f'{TAP} is not the right file')
    j.put(TAP, tap_)
    e = j.run('no-crc', 'off')
    j.shown(e, ('Checking', TAP), ('Connecting', ODD), ('Downloading', ODD))
    j.card_same('the download is the file of the server', files={ODD: read(download)})
    j.put(EVEN, even[:-1])
    e = j.run('size', 'error 1', network=False)
    j.shown(e, ('Checking', TAP), f'{EVEN} is the wrong size')
    j.card_same('the card is as it was')


def pictures_right(j, variant):
    want = j.game.expected[variant]
    ram = read(os.path.join(j.out, 'pages.bin'))
    for what, page, offset, content in want.ram:
        at = (page - data.PAGES[0]) * data.PAGE + offset
        got = ram[at:at + len(content)]
        j.check(what, got == content, f'{sum(a != b for a, b in zip(got, content))} of {len(content)} bytes differ, '
                f'from {next((i for i, (a, b) in enumerate(zip(got, content)) if a != b), -1)}, page {page}')
    j.check('the loading screen in Layer 2',
            read(os.path.join(j.out, 'dump-start-ram.bin'))[:len(want.layer2)] == want.layer2)
    layer2_on(j)
    j.check('the palette of the loading screen', read(os.path.join(j.out, 'dump-start-pal.bin')) == want.start_palette)
    j.check('the palette after load_palette', read(os.path.join(j.out, 'dump-end-pal.bin')) == want.end_palette)


def layer2_on(j):
    regs = dict(r.split('=') for r in read(os.path.join(j.out, 'dump-start-regs.txt')).decode().split())
    j.same('Layer 2 shows bank 9 at 256 x 192, and the tilemap is off',
           (regs['12'], int(regs['69'], 16) >> 7, int(regs['70'], 16) & 0x30, int(regs['6b'], 16) >> 7),
           ('09', 1, 0, 0))


def pictures_job(game, variant):
    """Every file on the card, and the operations of test/main.c."""
    def job(j):
        g = GAMES[game].build(variant)
        files = {name: read(ORIGINALS[name]) for name in g.files}
        j.card(game, {**files, 'OPS.BIN': g.expected[variant].ops_file()}, variant=variant)
        e = j.run('ops', 'off done', network=False)
        j.shown(e, *(('Checking', f.name) for f in g.cfg.files if f.crc32 is not None))
        maps_open(j)
        pictures_right(j, variant)
        j.card_same('the card is as it was')
    return job


def library_job(game):
    """test/library.c: each function of the library."""
    def job(j):
        g = GAMES[game].build()
        j.card(game, {name: read(ORIGINALS[name]) for name in g.files})
        j.run('library', 'off done', network=False)
        ram = read(os.path.join(j.out, 'pages.bin'))

        def page(n, length):
            return ram[(n - data.PAGES[0]) * data.PAGE:][:length]
        original = read(ORIGINALS[g.files[0]])[:20000]
        out = list(struct.unpack_from('<B3s2H300s6sB3s4s4sBB4sBBIBBIBB', page(223, 400)))
        names = ('orig_read', 'orig8', 'orig16', 'orig16 over the end of a page', 'orig_copy', 'ORIG in a window',
                 'MMU7 is put back', 'own_load, and a number that is not there', 'files_on maps the ROM and pages 10, 11',
                 'an inner files_off does nothing', 'own_load between them', 'and no interrupt', 'files_off puts all back',
                 'and the interrupts')
        want = [0, bytes(original[i] for i in (0, 8191, 8192)), original[8191] | original[8192] << 8,
                original[16383] | original[16384] << 8, original[8100:8400], original[8189:8195], 1, bytes((0, 0, 8)),
                bytes((255, 255, 10, 11)), bytes((255, 255, 10, 11)), 0, 1, bytes((70, 71, 72, 73)), 1]
        for name, got, right in zip(names, out, want):
            j.same(name, got, right)
        hz60, length, pictures, ticks, left, late_pictures, late_ticks = out[len(want):]
        j.same('a frame of 48K', length, 69888 * 5 // 6 if hz60 else 69888)
        j.same('spend_frame: pictures, frames, and the rest', (pictures, ticks, left), (3, 3, 100))
        j.same('spend_frame when it is late: pictures and frames', (late_pictures, late_ticks), (3, 5))
        for name, first in (('small.bin', 60), ('big-file.bin', 61), ('small.bin', 65)):
            j.check(f'{name} at page {first}', page(first, len(OWN_FILES[name])) == OWN_FILES[name])
        j.card_same('the card is as it was')
    return job


def menu_rows(title, items, at, first=True):
    """The rows of a menu of start_menu that have text: {row: (text, attribute)}.
    items has (label, value)."""
    rows = {4: '    ' + title, 29: '    Q Up   A Down   O P Change', 30: '    ENTER Select' + ('' if first else '   SPACE Back')}
    for n, (label, value) in enumerate(items):
        rows[8 + 2 * n] = ('    ' + label.ljust(14) + value).rstrip()
    return rows, 8 + 2 * at


def menu_job(game):
    """start_menu and text_reader: the items by their keys, then README.TXT as it can be on a card."""
    def job(j):
        g = GAMES[game].build()
        names = {line.split()[0]: int(line.split('$')[1].split()[0], 16) for line in open(g.map) if '; addr' in line}
        guide = data.text_rows(read(ORIGINALS[GUIDE]))
        sample = (b'MY GAME\n\nA paragraph that is not wrapped, ' + b'with words that go on and on ' * 9 +
                  b'\n\nCONTROLS\n\nS  faster\nCAPS SHIFT  slower\n')
        main = [('Start', ''), ('README', ''), ('Guide', ''), ('Cheats', ''), ('Colours', 'Day')]
        night = main[:4] + [('Colours', 'Night')]
        plain = [item for item in main if item[0] != 'README']

        def dump(name):
            return ['osready', f'dump 5:0x2000 5120 {name}']

        def variables(name):
            return [f'dump 0x{names["_" + v]:04X} 1 {name}-{v}' for v in ('cheat_lives', 'cheat_time', 'theme')]

        def menu_right(name, title, items, at, first=True):
            raw = j.dumped(name)[:2560]
            rows, bar = menu_rows(title, items, at, first)
            got = {n: raw[n * 80:n * 80 + 80:2].decode('latin-1').rstrip() for n in range(32)}
            j.same(f'{name}: the menu', {n: t for n, t in got.items() if t}, rows)
            j.same(f'{name}: the bar', [n for n in range(32) if raw[n * 80 + 7] == 6], [bar])

        def text_right(name, rows, first):
            raw = j.dumped(name)
            got = []
            for n in range(2, 28):
                cells = raw[n * 160 + 14:n * 160 + 14 + 132]
                got.append((cells[::2].decode('latin-1'), cells[1] == 2, len(set(cells[1::2]))))
            want = [(t, h, 1) for t, h in rows[first:first + 26]]
            want += [(' ' * 66, False, 1)] * (26 - len(want))
            wrong = [(n, a, b) for n, (a, b) in enumerate(zip(got, want)) if a != b]
            j.check(f'{name}: the text from row {first}', not wrong, wrong[:2])
            j.same(f'{name}: nothing in the rows that 60 Hz does not show', set(raw[:160:2] + raw[31 * 160::2]), {32})

        def start(name):
            """ENTER on Start, and what the menu puts back."""
            return ['ostype {ENTER}', 'wait var _test_stage 02 a5', *variables(name), f'dump 0x{names["_test_before"]:04X} 11 before',
                    f'dump 0x{names["_test_after"]:04X} 11 after', f'dump 0x{names["_test_palette"]:04X} 512 palette']

        def started(name, *want):
            j.same(f'{name}: the variables', tuple(j.dumped(f'{name}-{v}')[0] for v in ('cheat_lives', 'cheat_time', 'theme')), want)
            j.same(f'{name}: the registers and the MMU slots are as before', j.dumped('after'), j.dumped('before'))
            j.same(f'{name}: Layer 2 shows again', j.dumped('after')[0] & 0x80, 0x80)

        begin = ['limit 90', 'wait var _test_stage 01 a5', 'limit 30']
        files = {name: read(ORIGINALS[name]) for name in g.files}
        j.card(game, {**files, 'README.TXT': sample})
        pages, last, tail = [], len(guide) - 26, []
        for n in range(3):
            pages += ['ostype p', *dump(f'page{n}')]
        for _ in range(-(-last // 25)):
            tail += ['ostype p', 'osready']
        if j.steps('items', [
                *begin, *dump('menu'), 'check nextreg 69 00 80', *variables('first'),
                'ostype q', *dump('top'),
                # the page of a text, and back
                'ostype a', 'ostype {ENTER}', *dump('readme'), 'ostype a', *dump('short'), 'ostype {SPACE}', *dump('back'),
                # a longer one: its start, lines and pages down, its end, and up again
                'ostype a', 'ostype {ENTER}', *dump('guide'), 'ostype a', *dump('line1'), 'ostype {DOWN}', *dump('line2'),
                'ostype q', 'ostype {UP}', 'ostype q', *dump('line0'), *pages, 'ostype o', *dump('pageup'), *tail, *dump('end'),
                'ostype a', *dump('over'), 'ostype q', *dump('endup'), 'ostype {SPACE}',
                # a menu in the menu: on/off, and a choice that goes round
                'ostype a', 'ostype {ENTER}', *dump('cheats'), 'ostype {ENTER}', *dump('on'), *variables('on'),
                'ostype o', *dump('off'), *variables('off'), 'ostype p', 'ostype a', 'ostype p', *dump('round'), *variables('round'),
                'ostype o', 'ostype {LEFT}', *dump('left'), *variables('left'), 'ostype {SPACE}', *dump('from'),
                # colours
                'ostype a', *dump('day'), 'ostype {ENTER}', *dump('longest'), 'ostype p', *dump('night'), 'ostype p', *dump('too-long'), 'ostype o', 'ostype a', *dump('bottom'),
                'ostype qqqq', *dump('up'), *start('end')]):
            menu_right('menu', 'TEST GAME', main, 0)
            menu_right('top', 'TEST GAME', main, 0)
            menu_right('back', 'TEST GAME', main, 1)
            text_right('readme', data.text_rows(sample), 0)
            text_right('short', data.text_rows(sample), 0)
            for name, first in (('guide', 0), ('line1', 1), ('line2', 2), ('line0', 0), ('page0', 25), ('page1', 50),
                                ('page2', 75), ('pageup', 50), ('end', last), ('over', last), ('endup', last - 1)):
                text_right(name, guide, first)
            j.same('the first line, and the last one', (guide[0], guide[-1]),
                   (('THE FIRST LINE'.ljust(66), True), ('THE LAST LINE'.ljust(66), True)))
            for name, at, lives, time_, value in (('cheats', 0, 'Off', 'Long', None), ('on', 0, 'On', 'Long', (1, 2, 0)),
                                                  ('off', 0, 'Off', 'Long', (0, 2, 0)), ('round', 1, 'On', 'Short', (1, 0, 0)),
                                                  ('left', 1, 'On', 'Normal', (1, 1, 0))):
                menu_right(name, 'CHEATS', [('Lives', lives), ('Time', time_)], at, False)
                if value:
                    j.same(f'{name}: the variables', tuple(j.dumped(f'{name}-{v}')[0] for v in ('cheat_lives', 'cheat_time', 'theme')), value)
            menu_right('from', 'TEST GAME', main, 3)
            menu_right('day', 'TEST GAME', main, 4)
            menu_right('night', 'TEST GAME', night, 4)
            menu_right('bottom', 'TEST GAME', night, 4)
            menu_right('up', 'TEST GAME', night, 0)
            menu_right('longest', 'TEST GAME', main[:4] + [('Colours', 'Twenty letters name.')], 4)
            menu_right('too-long', 'TEST GAME', main[:4] + [('Colours', 'A name that is longe')], 4)
            colours = [(8 + 4 * 8 + n) * 2 for n in range(4)]
            for name in ('day', 'longest', 'night', 'too-long'):
                raw = j.dumped(name)
                j.same(f'{name}: the attributes of the item, and of the colours under it',
                       (list(raw[16 * 80 + 1:17 * 80:2]), list(raw[17 * 80 + 1:18 * 80:2])),
                       ([0] * 3 + [6] * 35 + [0] * 2, [0] * 18 + [c for c in colours for _ in range(2)] + [0] * 14))
            started('end', 1, 1, 2)
            palette = j.dumped('palette')
            j.same('the colours are in the palette', [palette[c * 2:c * 2 + 2].hex() for c in colours], ['1000', '2001', '9200', '9201'])

        def readme(name, content, *more):
            if 'README.TXT' in j.there:
                j.remove('README.TXT')
            if content is not None:
                j.put('README.TXT', content)
            good = j.steps(name, [*begin, *dump('menu'), *more, *start('end')])
            if good:
                started('end', 0, 2, 0)
            return good
        shows = ['ostype a', 'ostype {ENTER}', *dump('text'), 'ostype {SPACE}', 'ostype q', 'osready']
        for name, content in (('absent', None), ('too-large', b'A line\n' * 1171), ('empty', b'')):
            if readme(name, content):
                menu_right('menu', 'TEST GAME', plain, 0)
        noise = bytes((i * i * 7 + (i >> 3)) & 255 for i in range(8192))
        for name, content in (('largest', noise), ('one-line', b'q' * 8192), ('new-lines', b'\n' * 8191 + b'x')):
            if readme(name, content, *shows):
                menu_right('menu', 'TEST GAME', main, 0)
                text_right('text', data.text_rows(content), 0)
        # the second original file is optional, with no download
        j.remove(GUIDE)
        if j.steps('no-guide', [*begin, *dump('menu'), *start('end')]):
            menu_right('menu', 'TEST GAME', [item for item in main if item[0] != 'Guide'], 0)
        j.card_same('the card is as it was')
    return job


EXTRA_READS = [(0, 1234, 300), (1, 5, 200), (2, 4000, 400)]       # file, offset, bytes
# the module leaves its WiFi network: AT+CWQAP to the UART
LEAVE_WIFI = [': '.join(f'OUT 4923,{c}' for c in b'AT+CWQAP\r\n'), 'PAUSE 50']


def extra_card(j, guide=None, before=()):
    """A card for the game with an optional file, and the reads of test/main.c."""
    ops = b''.join(struct.pack('<BBIHBH', ord('R'), file, pos, n, 110 + file, 0).ljust(16, b'\0') for file, pos, n in EXTRA_READS)
    files = {TAP: read(ORIGINALS[TAP]), EVEN: read(ORIGINALS[EVEN]), 'OPS.BIN': ops}
    if guide is not None:
        files[GUIDE] = guide
    j.card('extra', files, before=before)


def extra_right(j, there):
    """The sizes of the files, and what each read gives."""
    sizes = [len(read(ORIGINALS[n])) for n in j.game.files]
    j.same('orig_maps has the size of each file, and an absent one is closed', maps(j), [sizes[0], sizes[1] if there else 'closed', sizes[2]])
    at = next(int(line.split('$')[1].split()[0], 16) for line in open(j.game.map) if line.startswith('_orig_maps '))
    size = struct.unpack_from('<I', read(os.path.join(j.out, 'main.bin')), at - 0x8000 + 13 + 5)[0]
    j.same('the size of the optional file', size, sizes[1] if there else 0)
    ram = read(os.path.join(j.out, 'pages.bin'))
    results = ram[(data.RESULTS - data.PAGES[0]) * data.PAGE:][:48:16]
    j.same('the results of the reads', list(results), [0, 0 if there else data.SPO_READ, 0])
    for file, pos, n in EXTRA_READS:
        if file != 1 or there:
            j.check(f'the bytes of file {file}', ram[(110 + file - data.PAGES[0]) * data.PAGE:][:n] ==
                    read(ORIGINALS[j.game.files[file]])[pos:pos + n])


def extra(j):
    """An optional file: no module, no WiFi network, the download, and the file on the card."""
    def waited(e):
        """How long the start-up looks for the WiFi."""
        s = e.of('Connecting')[0]
        j.lines.append(f'  time   {e.screens[e.screens.index(s) + 1].start - s.start:.2f} s')
    j.serve({PATHS[GUIDE]: ORIGINALS[GUIDE]})
    without = [('Checking', TAP), ('Connecting', GUIDE), ('Checking', EVEN)]
    extra_card(j)
    for name, more in (('no-module', '-rs232_esp ""'),):
        e = j.run(name, 'off done', network=False, mame=more)
        j.shown(e, *without)
        j.errors(e, '', 0)
        waited(e)
        extra_right(j, False)
        j.card_same('the card is as it was')
    for bios in ('at11', 'at040', 'at21'):
        extra_card(j, before=LEAVE_WIFI)
        e = j.run(f'no-wifi-{bios}', 'off done', mame=f'-rs232_esp esp8266_at,bios={bios}')
        j.shown(e, *without)
        waited(e)
        extra_right(j, False)
        j.card_same('the card is as it was')
    j.same('the server saw no link', j.seen('link'), [])
    extra_card(j)
    e = j.run('download', 'off done')
    j.shown(e, ('Checking', TAP), *((s, GUIDE) for s in ('Connecting', 'Downloading', 'Checking')), ('Checking', EVEN))
    extra_right(j, True)
    j.card_same('the file is the one of the server', files={GUIDE: read(ORIGINALS[GUIDE])})
    links = len(j.seen('link'))
    e = j.run('present', 'off done')
    j.shown(e, ('Checking', TAP), ('Checking', GUIDE), ('Checking', EVEN))
    extra_right(j, True)
    j.same('with the file there, no link', len(j.seen('link')), links)
    j.card_same('the card is as it was')


def extra_errors(j):
    """An optional file with WiFi: a failed download is an error. So is a wrong file on the card."""
    good = read(ORIGINALS[GUIDE])
    wrong = os.path.join(j.folder, 'wrong.txt')
    write(wrong, data.other(good))
    connecting, downloading, checking = ((s, GUIDE) for s in ('Connecting', 'Downloading', 'Checking'))
    start = ('Checking', TAP)
    j.port = free_port()
    extra_card(j)
    text = ('Cannot connect to the server', GUIDE)
    e = j.run('no-server', 'error 1 enter error 2')
    j.shown(e, *[start, connecting, text] * 2)
    j.card_same('nothing is written')
    j.serve({PATHS[GUIDE]: ORIGINALS[GUIDE]}, 'refuse')
    extra_card(j)
    e = j.run('refused', 'error 1')
    j.shown(e, start, connecting, ('The server does not have the file', GUIDE))
    j.card_same('nothing is written')
    j.serve({PATHS[GUIDE]: wrong})
    extra_card(j)
    e = j.run('bad-crc', 'error 1')
    j.shown(e, start, connecting, downloading, checking, f'{GUIDE} is not the right file')
    j.card_same('the download leaves nothing')
    for name, content, want in (('wrong-crc', data.other(good), [checking, f'{GUIDE} is not the right file']),
                                ('wrong-size', good[:-1], [f'{GUIDE} is the wrong size'])):
        j.put(GUIDE, content)
        e = j.run(name, 'error 1', network=False, mame='-rs232_esp ""')
        j.shown(e, start, *want)
        j.card_same('the wrong file is as it was')


def broken(j):
    """A .z80 with no CRC32 in game.cfg that cannot be unpacked, then a good one."""
    g = GAMES['snap'].build()
    first = g.files[0]
    j.card('snap', {name: read(ORIGINALS[name]) for name in g.files[1:]})
    text = f'{first} cannot be unpacked'
    for name, content in data.broken().items():
        j.put(first, content)
        e = j.run(name, 'error 1', network=False)
        j.shown(e, text)
    j.card_same('the card is as it was')
    j.put(first, read(ORIGINALS[first]))
    j.put('OPS.BIN', g.expected['blank'].ops_file())
    e = j.run('good', 'off done', network=False)
    pictures_right(j, 'blank')


def maps_open(j):
    """orig_maps in main memory: a size and at least one entry for each file."""
    j.same('orig_maps has the size of each file', maps(j), [len(read(ORIGINALS[n])) for n in j.game.files])


def maps(j):
    at = next(int(line.split('$')[1].split()[0], 16) for line in open(j.game.map) if line.startswith('_orig_maps '))
    ram = read(os.path.join(j.out, 'main.bin'))
    out = []
    for n in range(len(j.game.files)):
        _, entries, _, size, _, _ = struct.unpack_from('<HHBIHH', ram, at - 0x8000 + n * 13)
        out.append(size if entries else 'closed')
    return out


def four(j):
    """Two files on the card, two downloads, one of them the disk image."""
    g = GAMES['disk'].build()
    j.serve({PATHS[n]: ORIGINALS[n] for n in (DSK, EVEN)})
    j.card('disk', {TAP: read(ORIGINALS[TAP]), ODD: read(ORIGINALS[ODD]),
                    'OPS.BIN': g.expected['blank'].ops_file()})
    e = j.run('four', 'off done', seconds=120)
    j.shown(e, ('Checking', TAP), *((s, n) for n in (DSK, EVEN) for s in ('Connecting', 'Downloading', 'Checking')),
            ('Checking', ODD))
    for s, n in zip(e.of('Downloading'), (DSK, EVEN)):
        j.filled(s, os.path.getsize(ORIGINALS[n]))
    j.same('a link for each file', len(j.seen('GET')), 2)
    maps_open(j)
    pictures_right(j, 'blank')
    j.card_same('the downloads are the files of the server', files={n: read(ORIGINALS[n]) for n in (DSK, EVEN)})


def live(j):
    """Two real files from the public server, a disk image and a tape."""
    j.card('live')
    e = j.run('download', 'off', seconds=150)
    j.shown(e, *((s, n) for n in LIVE for s in ('Connecting', 'Downloading', 'Checking')))
    for s, n in zip(e.of('Downloading'), LIVE):
        j.filled(s, os.path.getsize(ORIGINALS[n]))
    layer2_on(j)
    at = LIVE_SCREEN
    j.check('Layer 2 is the loading screen of the tape', read(os.path.join(j.out, 'dump-start-ram.bin'))[:49152] ==
            data.spectrum(read(ORIGINALS['URBANUPS.TAP'])[at:at + data.SCREEN]))
    j.card_same('the files are the ones on this computer', files={n: read(ORIGINALS[n]) for n in LIVE})
    e = j.run('again', 'off')
    j.shown(e, *(('Checking', n) for n in LIVE))
    j.card_same('the card is as it was')


JOBS = {
    'live': live,
    'four': four, 'damage': damage, 'power': power, 'appears': appears, 'keep': keep, 'damaged': damaged,
    'first': first, 'loose': loose, 'full': full, 'badcrc': badcrc, 'uart1': uart1, 'refused': refused,
    'othersize': othersize, 'noserver': noserver, 'nomodule': nomodule, 'own': own,
    'art-tape': pictures_job('tape', 'art'), 'blank-tape': pictures_job('tape', 'blank'),
    'art-disk': pictures_job('disk', 'art'), 'art-snap': pictures_job('snap', 'art'), 'broken': broken,
    'library': library_job('lib'), 'library-pictures': library_job('libpics'), 'tools': tools, 'upgrade': upgrade,
    'optional': extra, 'optional-errors': extra_errors,
    'menu-page': menu_job('menupage'), 'menu-bank': menu_job('menubank'),
    'generator': generator,
}


def job(name):
    j = Job(name)
    try:
        JOBS[name](j)
    except Exception:
        j.check('the job ends', False, '\n' + traceback.format_exc())
    finally:
        j.close()
    return j


def main():
    names = sys.argv[1:] or list(JOBS)
    unknown = [n for n in names if n not in JOBS]
    if unknown:
        sys.exit(f"no job {' '.join(unknown)}. The jobs: {' '.join(JOBS)}")
    if 'live' in names:
        ORIGINALS.update({name: setting(variable, f'the original file {name}') for name, (_, variable) in LIVE.items()})
    started = time.monotonic()
    failed = []
    with concurrent.futures.ThreadPoolExecutor(len(names)) as pool:
        for done in concurrent.futures.as_completed([pool.submit(job, n) for n in names]):
            j = done.result()
            print(f"{j.name}: {'passed' if j.passed else 'FAILED'}, {len(j.lines)} lines in {j.folder}", flush=True)
            write(os.path.join(j.folder, 'checks.txt'), '\n'.join(j.lines + ['']).encode())
            if not j.passed:
                failed.append(j.name)
                print(*(line for line in j.lines if not line.startswith('  ok')), sep='\n', flush=True)
    print(f"{len(names) - len(failed)} of {len(names)} jobs passed, {time.monotonic() - started:.0f} s")
    return 1 if failed else 0


ORIGINALS = data.originals(os.path.join(RUNS, 'files'))

if __name__ == '__main__':
    sys.exit(main())
