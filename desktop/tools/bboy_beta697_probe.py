#!/usr/bin/env python3
"""B-Boy FM-1_992: read-only, fixed-site USB fingerprint diagnostic.

This is a standalone *host* tool. It does not modify firmware, authorise
storage, or expose an arbitrary-address read interface. The device firmware
may read 32 bytes at one of three compiled-in VM locations per request.
"""
from __future__ import annotations
import argparse
import datetime as dt
import importlib
import os
from pathlib import Path
import secrets
import sys
import time

MAGIC = (0x7D, 0x42, 0x42, 0x01)
CAPS_REQUEST = MAGIC + (0x01,)
CAPS_REPLY = MAGIC + (0x41,)
PROBE_REQUEST = MAGIC + (0x02,)
PROBE_REPLY = MAGIC + (0x42,)
SITES = (0xA0000, 0xB4000, 0xC8000)
SAMPLE_BYTES = 32
TIMEOUT_S = 3.0

class ProtocolError(Exception):
    pass


def get_nonce():
    return secrets.randbelow(128), secrets.randbelow(128)


def checksum_valid(data):
    """Wire check: sum of all payload bytes, including checksum, is 0x7f mod 128."""
    return bool(data) and all(isinstance(x, int) and 0 <= x < 128 for x in data) and (sum(data) & 0x7f) == 0x7f


def decode_u32_7(chunk):
    if len(chunk) != 5 or any(x < 0 or x >= 128 for x in chunk):
        raise ProtocolError("bad 5-byte base-128 uint32 field")
    value = sum(x << (7 * i) for i, x in enumerate(chunk))
    if value > 0xffffffff:
        raise ProtocolError("base-128 value exceeds uint32")
    return value


def parse_caps(data, nonce):
    data = tuple(data)
    if len(data) != 37 or data[:5] != CAPS_REPLY:
        raise ProtocolError("unexpected GET_CAPS reply length or opcode")
    if data[5:7] != tuple(nonce):
        raise ProtocolError("GET_CAPS nonce mismatch")
    if not checksum_valid(data):
        raise ProtocolError("GET_CAPS checksum invalid")
    fields = {
        "flash_ok": data[7], "codec": data[8], "slots": data[9],
        "writes_enabled": data[10],
        "flash_bytes": decode_u32_7(data[11:16]),
        "rom_sample_bytes": decode_u32_7(data[16:21]),
        "vm_start": decode_u32_7(data[21:26]),
        "vm_end": decode_u32_7(data[26:31]),
        "verified_writable_bytes": decode_u32_7(data[31:36]),
    }
    expect = {"flash_ok":1, "codec":1, "slots":3,
              "writes_enabled":0, "flash_bytes":0x100000,
              "rom_sample_bytes":230400, "vm_start":0x97000,
              "vm_end":0xED000, "verified_writable_bytes":0}
    if fields != expect:
        raise ProtocolError(f"GET_CAPS safety gate failed: {fields!r}")
    return fields


def parse_probe(data, nonce, site):
    data = tuple(data)
    if len(data) != 18 or data[:5] != PROBE_REPLY:
        raise ProtocolError("unexpected probe reply length or opcode")
    if data[5:7] != tuple(nonce) or data[7] != site:
        raise ProtocolError("probe site/nonce mismatch")
    if not checksum_valid(data):
        raise ProtocolError("probe checksum invalid")
    status, flash_ok, ff, zero = data[8:12]
    if status not in (0, 1, 2, 3) or flash_ok not in (0, 1):
        raise ProtocolError("invalid status/JEDEC flags")
    if ff > SAMPLE_BYTES or zero > SAMPLE_BYTES or ff + zero > SAMPLE_BYTES:
        raise ProtocolError("impossible byte counts")
    fingerprint = decode_u32_7(data[12:17])
    if status != 0 and (ff != 0 or zero != 0 or fingerprint != 0):
        raise ProtocolError("error reply unexpectedly contains sampled data")
    if status == 0 and flash_ok != 1:
        raise ProtocolError("successful read without JEDEC match")
    return {"site":site,"address":SITES[site],"status":status,
            "flash_ok":flash_ok,"ff":ff,"zero":zero,"fnv32":fingerprint}


def make_request(opcode, nonce, site=None):
    if opcode not in (1, 2) or len(nonce) != 2 or any(not 0 <= x < 128 for x in nonce):
        raise ValueError("invalid bounded request")
    if opcode == 1 and site is None:
        return list(CAPS_REQUEST + tuple(nonce))
    if opcode == 2 and site in (0, 1, 2):
        return list(PROBE_REQUEST + tuple(nonce) + (site,))
    raise ValueError("probe only supports the three fixed sites")


def select_ports(mido, given_in=None, given_out=None):
    ins, outs = mido.get_input_names(), mido.get_output_names()
    def pick(names, chosen, typ):
        if chosen is not None:
            if chosen not in names:
                raise ProtocolError(f"{typ} '{chosen}' not found; available: {names!r}")
            name = chosen
        else:
            matches = [name for name in names if "felucca" in name.casefold() or "fm-1" in name.casefold()]
            if len(matches) != 1:
                raise ProtocolError(f"Select exactly one {typ} port using --{typ}; candidates: {matches!r}; available: {names!r}")
            name = matches[0]
        if not any(x in name.casefold() for x in ("felucca", "fm-1", "mvave", "m-vave")):
            raise ProtocolError(f"Refusing unrelated {typ} port: {name!r}")
        return name
    return pick(ins, given_in, "input"), pick(outs, given_out, "output")


def request_reply(mido, input_port, output_port, request, opcode, nonce, site=None):
    # Drain stale messages. No firmware update commands ever sent by this tool.
    list(input_port.iter_pending())
    output_port.send(mido.Message("sysex", data=request))
    deadline = time.monotonic() + TIMEOUT_S
    prefix = CAPS_REPLY if opcode == 1 else PROBE_REPLY
    while time.monotonic() < deadline:
        for msg in input_port.iter_pending():
            if msg.type != "sysex":
                continue
            data = tuple(msg.data)
            if data[:5] != prefix:
                continue
            if len(data) < 7 or data[5:7] != tuple(nonce):
                continue
            if opcode == 1:
                return parse_caps(data, nonce)
            return parse_probe(data, nonce, site)
        time.sleep(0.01)
    raise ProtocolError(f"No valid reply to opcode 0x{opcode:02X} within {TIMEOUT_S}s. No further reads sent.")


def report_text(started, port_in, port_out, caps, results, warning=None):
    lines = [
        "FM-1 B-BOY BETA 6.9.7 / FM-1_992 — READ-ONLY PHYSICAL VM FINGERPRINTS",
        "=======================================================================",
        f"UTC: {started}", f"MIDI IN: {port_in}", f"MIDI OUT: {port_out}",
        "Host: bounded non-commercial SysEx GET_CAPS/GET_FINGERPRINT only",
        "Hardware: THREE 32-byte FLASH READS MAX; ZERO WRITES / ERASES requested",
        "STOP: these fingerprints do NOT show that flash sectors are vacant or writable",
        "",
    ]
    if caps:
        lines.extend((
            f"GET_CAPS JEDEC: {caps['flash_ok']}; declared flash: {caps['flash_bytes']} bytes",
            f"GET_CAPS VM: 0x{caps['vm_start']:05X}..0x{caps['vm_end']:05X}",
            f"GET_CAPS existing sample ROM: {caps['rom_sample_bytes']} bytes",
            f"GET_CAPS authorised writable sample storage: {caps['verified_writable_bytes']} bytes",
            "",
        ))
    reasons = {0:"READ OK",1:"JEDEC NOT VERIFIED — NO READ",2:"MUSIC ACTIVE — NO READ",3:"FLASH READ FAILED"}
    for r in results:
        lines.append(f"SITE {r['site']} @ 0x{r['address']:05X}: {reasons[r['status']]}; JEDEC={r['flash_ok']}; FF={r['ff']}/32; ZERO={r['zero']}/32; FNV32=0x{r['fnv32']:08X}")
    if warning:
        lines.append(f"STOPPED: {warning}")
    lines.extend(("",f"Reads completed: {sum(r['status']==0 for r in results)} of 3", "Not a free-space measurement. Authorised persistent sample bytes: ZERO."))
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",help="Exact Felucca input MIDI port")
    parser.add_argument("--output",help="Exact Felucca output MIDI port")
    parser.add_argument("--report",default="hardware/ac791n/build/Beta697_Physical_Flash_Probe.txt")
    args = parser.parse_args(argv)
    started = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    try:
        mido = importlib.import_module("mido")
        importlib.import_module("rtmidi")
    except ImportError as exc:
        print("STOP: Python MIDI packages missing. Use same Python as Companion v0.9 (mido + python-rtmidi).", file=sys.stderr)
        print("More info:",exc,file=sys.stderr)
        return 2
    try:
        iname,oname = select_ports(mido,args.input,args.output)
    except ProtocolError as exc:
        print(f"STOP: {exc}",file=sys.stderr)
        return 2
    print("FM-1_992 READ-ONLY DIAGNOSTIC")
    print(f"MIDI IN: {iname}\nMIDI OUT: {oname}")
    print("Preconditions: install FM-1_992, verify normal music and Companion v0.9 identity + storage report.")
    print("STOP sequencer, release every key, stop any sampler preview; close Companion to free MIDI ports.")
    print("Only three fixed firmware read sites are permitted. No writes/erases or storage authorisation.")
    if input("Type YES to send read-only capability check and three 32-byte probes: ").strip() != "YES":
        print("Cancelled; no USB messages sent.")
        return 0
    results=[];caps=None;problem=None
    try:
        with mido.open_input(iname) as midi_in, mido.open_output(oname) as midi_out:
            nonce=get_nonce()
            caps=request_reply(mido,midi_in,midi_out,make_request(1,nonce),1,nonce)
            print("GET_CAPS OK: identity chip/storage safety gates verified, no writable space authorised.")
            for site in range(len(SITES)):
                nonce=get_nonce()
                result=request_reply(mido,midi_in,midi_out,make_request(2,nonce,site),2,nonce,site)
                results.append(result)
                print(f"SITE {site} @ 0x{result['address']:05X}: status={result['status']}, FF={result['ff']}, ZERO={result['zero']}, fingerprint={result['fnv32']:08X}")
                if result["status"]:
                    raise ProtocolError(f"site {site} returned status={result['status']}; aborting remaining requests")
    except (OSError,RuntimeError,ProtocolError) as exc:
        problem = str(exc)
        print("STOP:",problem,file=sys.stderr)
    report=Path(args.report)
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(report_text(started,iname,oname,caps,results,problem),encoding="utf-8")
    print("Saved:",report.resolve())
    return 0 if not problem and len(results)==3 else 1

if __name__ == "__main__":
    raise SystemExit(main())
