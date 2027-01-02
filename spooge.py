#!/usr/bin/env python3
"""Makes a ZX Spectrum Next project that enhances a classic game.

usage: spooge.py new GAMENAME FILENAME [FILENAME ...]
       spooge.py add FILENAME
       spooge.py lib list
       spooge.py lib add FUNCTION [FUNCTION ...] [--in PAGE]
       spooge.py upgrade [--dry-run | --yes [--write-conflicts]]

new makes the folder GAMENAME with a program in it. The program finds the
original files on the SD card, checks them, and shows the original loading
screen. FILENAME is the name of an original file, 4 at most: in the current
folder, on the SD card, and on the server when there is a download. Each file
must be in the current folder. new copies it to original/ in the game, and
writes its size and CRC32 in game.cfg. For a .z80 snapshot it also writes the
size of the memory in it, and the RAM pages for that memory.
add adds an original file to the game in the current folder. The file must be in
original/. add writes the same settings as new.
lib add copies functions of SPO/OGE's library to src/ of the game in the current
folder, and adds them, and the functions of the framework that they call, to the
game's file lists. lib list names them. docs/library.md describes each one.
PAGE is a page or bank of the game, for the functions that are not in main
memory. sp.py bank add makes one.
upgrade brings the game in the current folder to the version of this SPO/OGE. It
shows each change and asks before it writes. --dry-run only shows, and --yes does
not ask. With a conflict, --yes writes nothing without --write-conflicts.
docs/upgrade.md describes it.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, 'template')
LIBRARY = os.path.join(HERE, 'library')
UPGRADE = ([], ['--dry-run'], ['--yes'], ['--yes', '--write-conflicts'], ['--write-conflicts', '--yes'])
PAGES = (('boot', 40), ('disk', 41))
MAKEFILE_EDITS = (
    ('\n# banks.mk has rules of its own', '\ninclude spooge.mk\n\n# banks.mk has rules of its own'),
    ('\t-I$(SP_LIB_ABS)/src ', '\t-Isrc -I$(SP_LIB_ABS)/src '),
    ('\n$(OUT_DIR)/$(NAME).nex: ', '\n$(SPOOGE_LINKED): '))
sys.path.insert(1, os.path.join(TEMPLATE, 'tools'))
import config  # noqa: E402
import originals  # noqa: E402
import upgrade  # noqa: E402
from upgrade import SUBMODULE, Failed  # noqa: E402

FRAMEWORK = os.path.join(HERE, SUBMODULE)
SP = os.path.join(FRAMEWORK, 'tools', 'sp.py')


def run(argv, cwd):
    done = subprocess.run(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if done.returncode:
        raise Failed(f"{' '.join(argv)}:\n{done.stdout.strip()}")
    return done.stdout.strip()


def read(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write(path, text):
    """Replaces the whole file, or leaves it as it was."""
    with open(path + '.sp-tmp', 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(path + '.sp-tmp', path)


def snapshot_page(pages, used):
    """The first page for an unpacked snapshot: the highest that is free in 1 MB,
    or after it when there is no room. used has the pages of other snapshots."""
    for first in [*range(96 - pages, config.FIRST_PAGE - 1, -1), *range(96, config.LAST_PAGE + 2 - pages)]:
        if not used & set(range(first, first + pages)):
            return first
    raise Failed('there is no room for the memory of this snapshot')


def file_section(n, name, folder, used):
    """The section of game.cfg for an original file in a folder. used has the
    pages of the snapshots before it, and gets those of this one."""
    problem = config.name_problem(name)
    if problem:
        raise Failed(problem)
    path = os.path.join(folder, name)
    if not os.path.isfile(path):
        raise Failed(f'{path} is missing')
    with open(path, 'rb') as f:
        data = f.read()
    if not data:
        raise Failed(f'{path}: the file is empty')
    snapshot = ''
    if originals.is_snapshot(name):
        try:
            unpacked = len(originals.unpack(data))
        except originals.SnapshotError as e:
            raise Failed(f'{path}: {e}')
        pages = unpacked // config.PAGE
        page = snapshot_page(pages, used)
        used.update(range(page, page + pages))
        snapshot = f'unpacked = {unpacked}\npage = {page}\n'
    return (f'\n[file{n}]\nname = {name}\nsize = {len(data)}\ncrc32 = 0x{zlib.crc32(data):08X}\n'
            f'{snapshot}nbn_path =\n')


def edit(path, changes):
    """Replaces texts that are each once in the file."""
    text = read(path)
    for old, new in changes:
        if text.count(old) != 1:
            raise Failed(f'{os.path.basename(path)} of sp.py new has no {old!r}: this framework is not the one '
                         'that SPO/OGE is for')
        text = text.replace(old, new)
    write(path, text)


def make_game(name, folder, files, cfg):
    """The whole project, in folder/name."""
    pin = run(['git', 'rev-parse', 'HEAD'], FRAMEWORK)
    run([sys.executable, SP, 'new', name, '--empty'], folder)
    game = os.path.join(folder, name)
    run(['git', 'checkout', '-q', '--detach', pin], os.path.join(game, SUBMODULE))
    run(['git', 'add', SUBMODULE], game)
    for page, number in PAGES:
        run([sys.executable, SP, 'bank', 'add', page, str(number), '--page'], game)
    for part in ('src', 'tools', 'gfx'):
        shutil.copytree(os.path.join(TEMPLATE, part), os.path.join(game, part), dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('__pycache__', '.DS_Store'))
    shutil.copy(os.path.join(TEMPLATE, 'spooge.mk'), game)
    path = os.path.join(game, 'Makefile')
    edit(path, MAKEFILE_EDITS)
    write(path, upgrade.set_marker(read(path), upgrade.marker(upgrade.version())))
    for source, target in (('gitignore', '.gitignore'), ('AGENTS.md', 'AGENTS.md')):
        path = os.path.join(game, target)
        write(path, read(path).rstrip('\n') + '\n' + read(os.path.join(TEMPLATE, source)))
    write(os.path.join(game, 'README.md'), read(os.path.join(TEMPLATE, 'README.md')).replace('@NAME@', name))
    write(os.path.join(game, 'game.cfg'), cfg)
    os.mkdir(os.path.join(game, 'original'))
    for file in files:
        shutil.copy(file, os.path.join(game, 'original'))


def new(name, files):
    if not os.path.isfile(SP):
        raise Failed(f'{SUBMODULE} is missing. Run make in {HERE}')
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', name):
        raise Failed(f'{name!r}: a GAMENAME has letters, digits and _, and starts with a letter')
    if os.path.lexists(name):
        raise Failed(f'{name} is there already')
    if len(files) > config.FILES_MAX:
        raise Failed(f'a game has at most {config.FILES_MAX} files')
    cfg = read(os.path.join(TEMPLATE, 'game.cfg')).replace('@TITLE@', name)
    used = set()
    cfg += ''.join(file_section(n, file, '', used) for n, file in enumerate(files, 1))
    config.Config(cfg)
    # Made beside its place and then moved, so a failure leaves nothing.
    work = tempfile.mkdtemp(prefix=f'.{name}-', dir='.')
    try:
        make_game(name, work, files, cfg)
        os.rename(os.path.join(work, name), name)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f'{name}: run make in it. game.cfg has the settings')


def in_game():
    if not os.path.isfile('game.cfg') or not os.path.isfile('spooge.mk'):
        raise Failed("this is not a game's folder: game.cfg or spooge.mk is missing")


def library():
    return json.loads(read(os.path.join(LIBRARY, 'library.json')))


def page_list(page):
    """The file list of a page or bank that sp.py bank add made."""
    names = re.findall(r'(?m)^SP_(?:BANK|PAGE)_NAMES :=(.*)$', read('banks.mk'))
    if page not in ' '.join(names).split():
        raise Failed(f"the game has no page or bank {page}. It has: {' '.join(' '.join(names).split())}")
    return os.path.join('src', page, page + '.lst')


def lib_add(names, page=None):
    """Checks everything first, so that a refusal changes nothing."""
    in_game()
    known, order, todo = library(), [], list(names)
    while todo:
        name = todo.pop(0)
        if name not in known:
            raise Failed(f"the library has no function {name}. It has: {' '.join(known)}")
        if name not in order:
            order.append(name)
            todo += known[name].get('calls', [])
    lists = {where: os.path.join('src', *path) for where, path in (
        ('main', ('main.lst',)), ('disk', ('disk', 'disk.lst')), ('boot', ('boot', 'boot.lst')))}
    paged = [name for name in order if 'page' in known[name]]
    if paged:
        if not page:
            raise Failed(f'{paged[0]} goes in a page or a bank: give its name with --in. To make a page, run '
                         f'{SUBMODULE}/tools/sp.py bank add NAME NUMBER --page')
        lists.setdefault(page, page_list(page))
    old = {where: read(path) for where, path in lists.items()}
    lines, copies, framework = {where: [] for where in lists}, [], []
    for name in order:
        part = known[name]
        header = part.get('build')
        if header and header not in read('spooge.mk'):
            raise Failed(f'{name}: spooge.mk of this game does not make {header}. Run spooge.py upgrade first')
        for kind in ('main', 'disk', 'boot', 'page'):
            where = page if kind == 'page' else kind
            for file in part.get(kind, []):
                copies.append(file)
                line = file if where == 'main' else '../' + file
                if kind == 'page':
                    for other in sorted(glob.glob(os.path.join('src', '*', '*.lst'))):
                        if other != lists[page] and line in read(other).split():
                            raise Failed(f'{file} is in {other} already. Give that page or bank with --in')
                if line not in old[where].split():
                    lines[where].append(line)
        copies += part.get('with', [])
        framework += [(f, page if 'page' in part else 'main') for f in part.get('framework', [])]
    def added(file):
        """Is this file from an earlier lib add? The game may have changed it. A
        header is in no list, but a file beside it is."""
        entries = [os.path.normpath(os.path.join('' if where == 'main' else where, e)) for where in lists
                   for e in old[where].split()]
        if file.endswith('.h'):
            return os.path.dirname(file) in map(os.path.dirname, entries)
        return file in entries

    new = []
    for file in copies:
        target = os.path.join('src', file)
        if not os.path.lexists(target):
            new.append(file)
        elif not added(file) and read(target) != read(os.path.join(LIBRARY, file)):
            raise Failed(f'{target} is there already, and is another file')
    sp = os.path.join(SUBMODULE, 'tools', 'sp.py')
    try:
        for function, where in dict.fromkeys(framework):
            run([sys.executable, sp, 'lib', 'add', function, where], '.')
    except Failed:
        for where, path in lists.items():
            write(path, old[where])
        raise
    for file in new:
        os.makedirs(os.path.dirname(os.path.join('src', file)), exist_ok=True)
        shutil.copy(os.path.join(LIBRARY, file), os.path.join('src', file))
        print(f'src/{file}: new')
    for where, path in lists.items():
        if lines[where]:
            write(path, read(path).rstrip('\n') + '\n' + '\n'.join(lines[where]) + '\n')
            print(f"{path}: {' '.join(lines[where])}")
    if not new and not any(lines.values()):
        print(f"{' '.join(names)}: in the game already")


def add(name):
    in_game()
    text = read('game.cfg')
    cfg = config.Config(text)
    count = cfg.count
    if count == config.FILES_MAX:
        raise Failed(f'a game has at most {config.FILES_MAX} files')
    text = text.rstrip('\n') + '\n' + file_section(
        count + 1, name, 'original', {page for f in cfg.files for page in range(f.page, f.page + f.pages)})
    config.Config(text)
    write('game.cfg', text)
    print(f'{name}: [file{count + 1}] in game.cfg')


def main():
    args = sys.argv[1:]
    try:
        if len(args) >= 3 and args[0] == 'new':
            new(args[1], args[2:])
        elif len(args) == 2 and args[0] == 'add':
            add(args[1])
        elif args == ['lib', 'list']:
            print('\n'.join(library()))
        elif len(args) >= 3 and args[:2] == ['lib', 'add']:
            page = None
            if len(args) >= 5 and args[-2] == '--in':
                page = args.pop()
                args.pop()
            lib_add(args[2:], page)
        elif args[:1] == ['upgrade'] and args[1:] in UPGRADE:
            in_game()
            sys.exit(upgrade.upgrade('--dry-run' in args, '--yes' in args, '--write-conflicts' in args))
        else:
            sys.exit(__doc__)
    except (Failed, config.ConfigError, OSError) as e:
        sys.exit(f'spooge.py: {e}')


if __name__ == '__main__':
    main()
