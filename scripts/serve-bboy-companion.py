#!/usr/bin/env python3
"""Loopback-only no-cache Web Companion. No device, MIDI, flash or update access.

Use --check for a file-only preflight. Refuse to steal an occupied port:
a stale Companion on 8765 must be stopped explicitly by its owner.
"""
from __future__ import annotations
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
WEB=ROOT/"web"
VERSION="B-BOY / WEB 0.3.36"

class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control","no-store, max-age=0")
        self.send_header("Pragma","no-cache")
        self.send_header("X-Content-Type-Options","nosniff")
        return super().end_headers()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    p.add_argument("--port",type=int,default=8765)
    a=p.parse_args()
    if not (WEB/"index.html").is_file() or VERSION not in (WEB/"index.html").read_text():
        print("STOP: Web Companion 0.3.36 files unavailable",file=sys.stderr)
        return 1
    if a.check:
        print("PASS: Web Companion 0.3.36 local no-cache launcher preflight")
        return 0
    if not 1<=a.port<=65535:
        print("STOP: invalid local server port",file=sys.stderr)
        return 1
    try:
        with ThreadingHTTPServer(("127.0.0.1",a.port),
              partial(NoCacheHandler,directory=str(WEB))) as server:
            print(f"B-BOY WEB 0.3.36 — http://localhost:{a.port}/",flush=True)
            print("No-cache local files only; no firmware flashing.",flush=True)
            server.serve_forever()
    except OSError as e:
        print("STOP: local port is unavailable. Stop any older Companion server "
              "(Ctrl+C in its Terminal), then run this launcher again. "+str(e),
              file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("B-Boy Companion local server stopped.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
