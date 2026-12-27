#!/usr/bin/env python3
"""An NBN server that can fail on purpose.

usage: nbnserver.py [FAULT ...] -- PATH FILE [PATH FILE ...]

PATH is what GET asks for. Any other path is refused. The faults:
  damage=N   block N has a wrong checksum the first time it is sent
  damaged=N  block N has a wrong checksum every time
  drop=N     the first link that sends half of block N is then closed
  refuse     every GET answers NoFile_ERROR

Blocks count from 1. It listens on a free port of 127.0.0.1 and prints
"port N", then a line for each event.
"""
import socketserver
import struct
import sys
import threading

BLOCK = 4096
lock = threading.Lock()


def log(text):
    print(text, flush=True)


def once(name, n):
    """True one time only, for block n of the fault `name`."""
    with lock:
        if faults.get(name) != n:
            return False
        del faults[name]
        return True


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        log('link open')
        data, block = None, 0
        while line := self.rfile.readline():
            line = line.strip()
            if data is not None and line == b'!':
                block += 1
                if block > len(data) // BLOCK + 1:
                    log('complete')
                    data = None
                elif not self.send(data, block):
                    return
            elif data is not None and line == b'<' and block:
                log(f'again {block}')
                if not self.send(data, block):
                    return
            elif line.startswith(b'GET '):
                path = line[4:].decode()
                log(f'GET {path}')
                if 'refuse' in faults or path not in files:
                    log('refused')
                    self.wfile.write(b'NoFile_ERROR\r\n')
                    continue
                with open(files[path], 'rb') as f:
                    data = f.read()
                block = 0
                self.wfile.write(struct.pack('<BIIH', 2, len(data), len(data) // BLOCK, len(data) % BLOCK)
                                 + b'FILE.BIN\0')
        log('link closed')

    def send(self, data, n):
        part = data[(n - 1) * BLOCK:n * BLOCK]
        if once('drop', n):
            self.wfile.write(part[:BLOCK // 2])
            log(f'drop {n}')
            return False
        wrong = once('damage', n) or faults.get('damaged') == n
        self.wfile.write(part + bytes([sum(part) + wrong & 255]))
        return True


class Server(socketserver.ThreadingTCPServer):
    daemon_threads = True


split = sys.argv.index('--')
faults = {name: int(n or 0) for name, _, n in (word.partition('=') for word in sys.argv[1:split])}
rest = sys.argv[split + 1:]
files = dict(zip(rest[::2], rest[1::2]))
with Server(('127.0.0.1', 0), Handler) as server:
    log(f'port {server.server_address[1]}')
    server.serve_forever()
