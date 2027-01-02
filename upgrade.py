"""spooge.py upgrade: brings a game to the version of this SPO/OGE.

The version of a game is the marker line in its Makefile. A Makefile without the
line is at 0.1.0. template/ and library/ have the files of this version, and
bases/ those of the older ones. Each version after the game's is one step: what
changed in SPO/OGE's files goes into the game's. docs/upgrade.md describes it.

A folder bases/VERSION or bases/VERSION-N has the files that are different in the
state after it, and the list `absent` of those that only the state after it has.
"""
import collections
import difflib
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SUBMODULE = 'lib/gitinit2gameshit'
BASES = os.path.join(HERE, 'bases')
UNMARKED = '0.1.0'              # a Makefile with no marker line
FIRST_MARKED = '0.2.0'
AGAIN = 'run spooge.py upgrade again'
MARKER = re.compile(r'(?m)^# SPOOGE (\d+\.\d+\.\d+):.*$')
PENDING = re.compile(r'(?m)^# SPOOGE \d+\.\d+\.\d+:.* Upgrading to (\d+\.\d+\.\d+):')
FRAMEWORK_MARKER = re.compile(r'(?m)^# gitinit2gameshit \d+\.\d+\.\d+:.*$')
# The game writes its own text in these, so they change only while they are as
# SPO/OGE made them.
STARTERS = ('template/src/main.c', 'template/gfx/pictures.json')
# new writes these for one game. No version changes them.
OF_THE_GAME = ('template/README.md', 'template/game.cfg', 'library/library.json')
# new puts these at the end of a file of sp.py.
PARTS = {'template/AGENTS.md': 'AGENTS.md', 'template/gitignore': '.gitignore'}


class Failed(Exception):
    pass


def version():
    with open(os.path.join(HERE, 'VERSION'), encoding='utf-8') as f:
        return f.read().strip()


def key(text):
    return tuple(int(n) for n in re.split('[.-]', text))


def marker(v, pending=None):
    line = f'# SPOOGE {v}: the SPO/OGE version of this game (spooge.py upgrade).'
    return f'{line} Upgrading to {pending}: fix the conflicts, then {AGAIN}.' if pending else line


def set_marker(makefile, line):
    """The Makefile with this marker line: in place of the old one, or before
    the framework's, or else after the comment at the top. sp_upgrade.py puts its
    line at the end of that comment, so this order stays."""
    if MARKER.search(makefile):
        return MARKER.sub(lambda m: line, makefile, count=1)
    other = FRAMEWORK_MARKER.search(makefile)
    at = other.start() if other else re.match(r'(?:#.*\n)*', makefile).end()
    return makefile[:at] + line + '\n' + makefile[at:]


def framework_tool():
    """sp_upgrade.py of the framework: the merge, the diffs and the writing."""
    for folder in (os.path.join(HERE, SUBMODULE), os.path.abspath(SUBMODULE)):
        tools = os.path.join(folder, 'tools')
        if os.path.isfile(os.path.join(tools, 'sp_upgrade.py')):
            sys.path.insert(1, tools)
            import sp_upgrade
            return sp_upgrade
    raise Failed(f'{SUBMODULE} is missing. Run make in {HERE}, or git submodule update --init in the game')


def load(path):
    """The text of a file, or None when it is not there."""
    if not os.path.lexists(path):
        return None
    try:
        with open(path, encoding='utf-8', newline='') as f:
            return f.read()
    except UnicodeDecodeError:
        raise Failed(f'{path} is not a text file')


# --- the files of SPO/OGE at each version -----------------------------------

class State:
    """template/ and library/ at one version. Some versions have more than one."""

    def __init__(self, folders, v):
        self.folders, self.version = folders, v     # its own folder, then those of the states after it
        self.absent = [set((load(os.path.join(f, 'absent')) or '').split()) for f in folders]
        self.texts = {}

    def read(self, path):
        if path not in self.texts:
            self.texts[path] = self.find(path)
        return self.texts[path]

    def find(self, path):
        for folder, absent in zip(self.folders, self.absent):
            if path in absent:
                return None
            text = load(os.path.join(folder, path))
            if text is not None:
                return text
        return None

    def files(self):
        names = {os.path.relpath(os.path.join(d, n), f) for f in self.folders for part in ('template', 'library')
                 for d, dirs, found in os.walk(os.path.join(f, part)) if os.path.basename(d) != '__pycache__'
                 for n in found if n != '.DS_Store'}
        return sorted(n for n in names if n not in OF_THE_GAME and self.read(n) is not None)


def states():
    """Every state, the oldest first. The last one is this SPO/OGE."""
    names = sorted((n for n in os.listdir(BASES) if re.fullmatch(r'\d+\.\d+\.\d+(-\d+)?', n)), key=key)
    folders = [os.path.join(BASES, n) for n in names] + [HERE]
    versions = [n.split('-')[0] for n in names] + [version()]
    return [State(folders[i:], v) for i, v in enumerate(versions)]


def in_game(path):
    """The path in a game of a file of SPO/OGE."""
    if path in PARTS:
        return PARTS[path]
    part, name = path.split('/', 1)
    return name if part == 'template' else 'src/' + name


def distance(a, b):
    """The lines that only one of two texts has."""
    a, b = (collections.Counter((t or '').splitlines()) for t in (a, b))
    return sum(((a - b) + (b - a)).values())


def entries(text):
    return [line.strip() for line in text.splitlines() if line.strip() and not line.startswith('#')]


def merge_entries(ours, base, new):
    """For a file with one entry in each line, in any order: the game's, with the
    entries that SPO/OGE added, and without those that it took out."""
    have, old, wanted = entries(ours), entries(base), entries(new)
    gone = set(old) - set(wanted)
    lines = [line for line in ours.splitlines() if line.strip() not in gone]
    before = None
    for entry in wanted:
        if entry not in old and entry not in have:
            at = [line.strip() for line in lines].index(before) + 1 if before in have else len(lines)
            lines.insert(at, entry)
            have.append(entry)
        before = entry
    return '\n'.join(lines) + '\n'


# --- the upgrade ------------------------------------------------------------

class Upgrade:
    """Everything that an upgrade changes. write() puts it on the disk."""

    def __init__(self, tool, start, pending):
        self.tool, self.start = tool, start
        self.target = version()
        self.states = states()
        self.last = self.states[-1]
        self.old, self.text = {}, {}
        self.modes = {}                 # of the new files: the file to copy the mode from
        self.notes, self.steps = [], []
        self.stop = None
        at = pending or start
        for v in dict.fromkeys(s.version for s in self.states):
            if key(at) < key(v):
                self.step(at, v)
                self.steps.append(v)
                at = v
                # A later step changes the files that this one wrote.
                if self.conflicts():
                    self.target = v
                    break
        self.set('Makefile', set_marker(self.get('Makefile'), marker(start, self.target) if self.conflicts()
                                        else marker(self.target)))

    def get(self, path):
        if path not in self.text:
            self.old[path] = self.text[path] = load(path)
        return self.text[path]

    def set(self, path, text):
        self.get(path)
        self.text[path] = text

    def changed(self):
        """The Makefile is last: it has the version, so a write that fails in the
        middle can run again."""
        return sorted((p for p in self.text if self.text[p] != self.old[p]), key=lambda p: (p == 'Makefile', p))

    def conflicts(self):
        return {p: self.tool.conflict_ranges(self.text[p]) for p in self.changed()
                if self.tool.conflict_ranges(self.text[p])}

    def step(self, at, v):
        if at == UNMARKED:
            self.stop = own_folder(self.get('spooge.mk'))
        found = [s for s in self.states if s.version == at or (at == UNMARKED and s.version == FIRST_MARKED)]
        to = [s for s in self.states if s.version == v][-1]
        files = to.files()
        # The newest state wins when two fit as well.
        fit = min(reversed(found), key=lambda s: sum(distance(self.get(in_game(f)), s.read(f)) for f in files
                                                     if f.startswith('template/') and f not in STARTERS + tuple(PARTS)))
        if not self.steps:
            self.fit = fit
        found.sort(key=lambda s: s is not fit)
        in_lists = {os.path.normpath(os.path.join(d, e)) for d, _, names in os.walk('src') for n in names
                    if n.endswith('.lst') for e in entries(self.get(os.path.join(d, n)) or '')}
        for path in files:
            if path.startswith('library/') and not self.has(path, in_lists):
                continue
            self.merge(path, found, to)

    def has(self, path, in_lists):
        """Is this file of the library in the game? A header is in no list, but a
        file beside it is."""
        target = in_game(path)
        if self.get(target) is None:
            return False
        return target in in_lists or (target.endswith('.h') and os.path.dirname(target) in map(os.path.dirname, in_lists))

    def merge(self, path, found, to):
        """One file. found has the states that the game can come from, the best
        first."""
        target, new = in_game(path), to.read(path)
        ours = self.get(target)
        if path in PARTS:
            self.merge_part(path, target, ours, found, new)
            return
        if ours in (new, self.last.read(path)):
            return
        if ours is None:
            if found[0].read(path) is None:
                self.set(target, new)
                self.modes[target] = os.path.join(HERE, path)
            elif found[0].read(path) != new:
                self.notes.append(f'{target} is not in the game. The new one is not added.')
            return
        olds = [s.read(path) for s in found if s.read(path) is not None]
        if ours in olds:
            self.set(target, new)
        elif path not in STARTERS:
            base = min(olds, key=lambda old: distance(ours, old)) if olds else ''
            self.set(target, merge_entries(ours, base, new) if path.endswith('.lst') else self.merge_text(ours, base, new))

    def merge_part(self, path, target, ours, found, new):
        """The part of SPO/OGE in a file that sp.py made. In AGENTS.md the part
        starts at the first line that is SPO/OGE's, and ends before the first
        heading after it that is the game's."""
        if ours is None:
            self.notes.append(f'{target} is not in the game. The part of SPO/OGE is not added.')
            return
        if self.last.read(path) in ours or new in ours:
            return
        olds = [s.read(path) for s in found]
        for old in olds:
            if ours.count(old) == 1:
                self.set(target, ours.replace(old, new))
                return
        base = olds[0]
        if path == 'template/gitignore':
            self.set(target, merge_entries(ours, base, new))
            return
        known = {line for line in base.splitlines() if line.strip()}
        lines = ours.splitlines(True)
        if 2 * len(known & set(ours.splitlines())) < len(known):
            self.notes.append(f'{target} has a text of the game in place of the part of SPO/OGE. It does not change. '
                              'The new part is template/AGENTS.md of SPO/OGE.')
            return
        at = next(i for i, line in enumerate(lines) if len(line) > 20 and line.rstrip('\n') in known)
        end = next((i for i, line in enumerate(lines) if i > at and re.match('##? ', line) and line.rstrip('\n') not in known),
                   len(lines))
        while not lines[end - 1].strip():
            end -= 1
        self.set(target, ''.join(lines[:at]) + self.merge_text(''.join(lines[at:end]), base.lstrip('\n'), new.lstrip('\n'))
                 + ''.join(lines[end:]))

    def merge_text(self, ours, base, new):
        return self.tool.merge_file(ours, base, new, 'yours', 'SPO/OGE ' + self.target)

    def write(self):
        for path in self.changed():
            if os.path.dirname(path):
                os.makedirs(os.path.dirname(path), exist_ok=True)
            self.tool.write_text(path, self.text[path])
            if path in self.modes:
                shutil.copymode(self.modes[path], path)


def own_folder(spooge_mk):
    """A game from before gfx/own/ was SPO/OGE's can have files there that it
    builds in itself. The new spooge.mk would put them in the NEX again."""
    folder = os.path.join('gfx', 'own')
    if 'src/disk/own.h' in spooge_mk or not os.path.isdir(folder):
        return None
    files = [f'{folder}/{n}' for n in sorted(os.listdir(folder))
             if not n.startswith('.') and os.path.isfile(os.path.join(folder, n))]
    if not files:
        return None
    uses = []
    for d, dirs, names in os.walk('.'):
        dirs[:] = sorted(n for n in dirs if not n.startswith('.') and n not in ('build', 'original', '__pycache__')
                         and not (d == '.' and n == 'lib'))
        for n in sorted(names):
            path = os.path.relpath(os.path.join(d, n))
            if os.path.islink(path) or os.path.getsize(path) > 1 << 20:
                continue
            with open(path, 'rb') as f:
                data = f.read()
            if b'\0' not in data:
                uses += [f'{path}:{i}' for i, line in enumerate(data.decode('utf-8', 'replace').splitlines(), 1)
                         if re.search(r'''gfx(/|['"],\s*['"])own\b''', line)]
    text = (f'the game has files in {folder}/. The new spooge.mk adds every file in that folder to the NEX, and '
            'the game uses them in its own way already, so they would be there twice.\n  Files: ' + ' '.join(files)
            + '\n  Move them to another folder, such as data/, and correct the paths.')
    if uses:
        text += f' {folder} is in:\n    ' + '\n    '.join(uses)
    return text + f'\n  Then {AGAIN}'


# --- the command ------------------------------------------------------------

def left():
    """The conflicts that are still in the files of SPO/OGE in the game."""
    tool, out = framework_tool(), []
    for path in sorted({in_game(p) for s in states() for p in s.files()} | {'Makefile'}):
        out += [f'{path}:{a}-{b}' for a, b in tool.conflict_ranges(load(path) or '')]
    return out


def show(up, name):
    paint = up.tool.Paint(up.tool.use_colour(sys.stdout))
    print(f'{name}: SPO/OGE {up.start} -> {up.target}')
    for path in up.changed():
        if up.old[path] is not None:
            print('', *up.tool.diff_lines(path, up.old[path], up.text[path], paint), sep='\n')
    print()
    conflicts = up.conflicts()
    for path in up.changed():
        old, new = ((t or '').splitlines() for t in (up.old[path], up.text[path]))
        if up.old[path] is None:
            print(f'  {paint(paint.BOLD, path)}: new, {len(new)} lines')
            continue
        changes = [line[0] for line in difflib.unified_diff(old, new, n=0, lineterm='')][2:]
        state = 'no conflicts'
        if path in conflicts:
            state = paint(paint.CONFLICT, 'conflicts') + ' at lines ' + ', '.join(f'{a}-{b}' for a, b in conflicts[path])
        print(f"  {paint(paint.BOLD, path)}: {paint(paint.GREEN, '+%d' % changes.count('+'))}, "
              f"{paint(paint.RED, '-%d' % changes.count('-'))}, {state}")
    for note in up.notes:
        print('  ' + note)


def upgrade(dry_run=False, yes=False, write_conflicts=False):
    """Returns the exit status."""
    makefile = load('Makefile')
    if makefile is None:
        raise Failed('the game has no Makefile')
    here = MARKER.search(makefile)
    start = here.group(1) if here else UNMARKED
    pending = PENDING.search(makefile)
    name = os.path.basename(os.getcwd())
    if key(start) > key(version()):
        raise Failed(f'the game is at SPO/OGE {start}, and this one is {version()}. Use a newer SPO/OGE')
    if pending:
        pending = pending.group(1)
        if key(pending) > key(version()):
            raise Failed(f'the game has an upgrade to SPO/OGE {pending} that is not finished, and this one is '
                         f'{version()}. Use a newer SPO/OGE')
        conflicts = left()
        if conflicts:
            raise Failed(f"the upgrade to {pending} is not finished. Fix the conflicts at {', '.join(conflicts)}, then {AGAIN}")
    elif start == version():
        print(f'{name} is at SPO/OGE {start}. Nothing to do.')
        return 0
    tool = framework_tool()
    try:
        up = Upgrade(tool, start, pending)
    except tool.SpError as e:
        raise Failed(e)
    if up.stop and not dry_run:
        raise Failed(f'{up.stop}. Nothing was written')
    show(up, name)
    print()
    conflicts = up.conflicts()
    where = '; '.join(tool.ranges_text(path, ranges) for path, ranges in conflicts.items())
    if dry_run:
        print(f'Dry run: an upgrade from {start} to {up.target} is pending'
              + (f' (with conflicts at {where})' if conflicts else '') + '. Nothing was written.')
        if up.stop:
            sys.stdout.flush()
            raise Failed(f'this upgrade stops: {up.stop}')
        return 0
    if yes:
        if conflicts and not write_conflicts:
            raise Failed(f'the upgrade has conflicts at {where}. Nothing was written. Add --write-conflicts to write '
                         'them with conflict markers')
    else:
        question = (f'Write these files with the conflicts marked? The game stays at {start} until they are fixed. [y/N] '
                    if conflicts else f'Write these files and record SPO/OGE {up.target}? [y/N] ')
        try:
            answer = input(question)
        except EOFError:
            answer = ''
            print()
        if answer.strip().lower() not in ('y', 'yes'):
            print('Nothing was written.')
            return 1
    up.write()
    if conflicts:
        print(f'{name} stays at SPO/OGE {start} until the conflicts are fixed: {where}\nKeep the lines that you want, and '
              f'delete the <<<<<<<, ======= and >>>>>>> lines. Then {AGAIN}.')
    else:
        print(f'{name} is at SPO/OGE {up.target}.')
    return 0
