#!/usr/bin/env python3
"""
FM-1 Firmware Preflight v0.1
Offline safety checker for M-VAVE FM-1 .fwsc packages.

This tool NEVER talks to an FM-1. It only reads a local firmware file.
"""
from pathlib import Path
import sys, struct, hashlib, binascii

GOLDEN_OUTER = {
    "USR": "627c1ad2e56312f970edd94b4a706303538fd2125d90bfe9656b886691501831",
    "isd_config.ini": "cb5cc5994cd5efadcaa2712c909560d1df41a47a05f7f80c63a21a0f937900a8",
    "ota.bin": "ef1f2db89b011fa53e71df363f0122de0ea896618c53fb53e8da676322004541",
    "script.ver": "f07497b6844bae44314748ab2368267792d3da810601c81e98059f9e9ad85742",
    "blimit.bin": "6c59d72b341ab24e6e54466937c9587fbfcff1f72eec7525148e14ae4bc5f093",
    "tail.bin": "79d4bbc325be8b2f49492a9e8bf712e3cfe4e7c55e874dced1445ed65616843b",
}
GOLDEN_UBOOT = "730e54f0a439f58d147be4364ad21e19566945ada9d3a7bbc8371dce5068d3ef"
GOLDEN_ISD_INNER = "0952afd96f533dd0fba72a8fab9cb4a4336f55424a1a89eecb13ff8a51a0eff0"
EXPECTED_CHIP = "AC791N"

def crc16(d, init=0):
    return binascii.crc_hqx(d, init)

def enc(buff, off, size, key=0xffff):
    for i in range(size):
        buff[off+i] ^= key & 0xff
        key = ((key << 1) ^ (0x1021 if key & 0x8000 else 0)) & 0xffff

def nt(b):
    return b.split(b"\0",1)[0].decode("ascii","replace")


def descramble_bankcb(data, base, key=0xffff):
    bankcount = 1
    index = 0
    while index < bankcount:
        hdroff = base + index * 16
        enc(data, hdroff, 16, key)
        hdr, hcrc = struct.unpack_from("<14sH", data, hdroff)
        if crc16(hdr) != hcrc:
            raise ValueError("UBOOT bank header CRC mismatch")
        bankid, banksize, bankload, bankoff, bankcrc = struct.unpack("<HHIIH", hdr)
        if index == 0:
            bankcount = bankid
        enc(data, base + bankoff, banksize, key)
        index += 1

def parse_outer(path):
    raw = Path(path).read_bytes()
    pos=0; hdr=bytearray()
    for _ in range(20):
        block=raw[pos:pos+0x30]
        if len(block) != 0x30: raise ValueError("truncated FWSC header")
        pos += 0x30
        hdr += block[:0x2f]
    skew = pos-len(hdr)
    enc(hdr,0,0x40)
    hcrc,lcrc,imgsize,nents,_,_,chip = struct.unpack_from("<HHIHHI48s",hdr,0)
    if crc16(hdr[2:0x40]) != hcrc: raise ValueError("UFW header CRC mismatch")
    hs=0x40+nents*0x50
    if len(hdr)<hs: raise ValueError("FWSC transformed header shorter than entry table")
    if crc16(hdr[0x40:hs]) != lcrc: raise ValueError("UFW entry-list CRC mismatch")
    entries={}
    for off in range(0x40,hs,0x50):
        enc(hdr,off,0x50)
        typ,idx,dcrc,_,foff,size,size2,_,name = struct.unpack_from("<HHHHIII44s16s",hdr,off)
        name=nt(name)
        data=raw[foff+skew:foff+skew+size]
        if len(data)!=size: raise ValueError(f"{name}: truncated payload")
        if typ in (0,100,255) and crc16(data) != dcrc:
            raise ValueError(f"{name}: payload CRC mismatch")
        entries[name]={"type":typ,"index":idx,"size":size,"data":data,
                       "sha256":hashlib.sha256(data).hexdigest()}
    return nt(chip), nents, entries

def jlfs_entry(buf, off, database=0):
    hc,h = struct.unpack_from("<H30s",buf,off)
    if crc16(h)!=hc: raise ValueError(f"JLFS header CRC mismatch at 0x{off:X}")
    dcrc,eoff,esize,flags,resvd,index,name=struct.unpack("<HIIBBH16s",h)
    return {"name":nt(name),"offset":eoff,"size":esize,"flags":flags,"index":index,
            "data_offset":database+eoff}

def parse_flash_top(flash):
    b=bytearray(flash)
    # descramble flash header
    h=bytearray(b[:32]); enc(h,0,32)
    if crc16(h[2:]) != int.from_bytes(h[:2],"little"):
        raise ValueError("flash header CRC mismatch")
    # Restore PID/VID fields that are not ENC-transformed in storage.
    h = h[:4] + b[4:8] + h[8:16] + b[16:32]
    _,_,vid,flashsz,fsver,_,_,_,pid=struct.unpack("<HH4sIBBBB16s",h)
    pid=nt(pid)
    # top JLFS entry headers use key FFFF
    top=[]
    for off in (32,64,96,128):
        enc(b,off,32)
        top.append(jlfs_entry(b,off,0))
    return pid,fsver,flashsz,b,top

def main():
    if len(sys.argv)!=2:
        print("Usage: python3 preflight.py <candidate.fwsc>")
        return 2
    p=Path(sys.argv[1])
    print("FM-1 FIRMWARE PREFLIGHT v0.1")
    print("============================")
    print("File:",p)
    try:
        chip,n,entries=parse_outer(p)
    except Exception as e:
        print("FAIL: outer package:",e); return 1

    failures=[]
    def check(ok,msg):
        print(("PASS: " if ok else "FAIL: ")+msg)
        if not ok: failures.append(msg)

    check(chip==EXPECTED_CHIP, f"target chip is {EXPECTED_CHIP} (found {chip})")
    check(n==8, f"outer entry count is 8 (found {n})")
    check("flash.bin" in entries, "flash.bin present")

    for name,want in GOLDEN_OUTER.items():
        got=entries.get(name,{}).get("sha256")
        check(got==want, f"protected outer {name} unchanged")

    if "flash.bin" in entries:
        try:
            pid,fsver,flashsz,b,top=parse_flash_top(entries["flash.bin"]["data"])
            check(pid.startswith("AC791N_STORY"), f"PID AC791N_STORY (found {pid})")
            check(fsver==16, f"flash filesystem version 16 (found {fsver})")
            check(flashsz==0xFF000, f"flash span 0xFF000 (found 0x{flashsz:X})")
            names=[x["name"] for x in top]
            check(names[:3]==["uboot.boot","isd_config.ini","app_dir_head"],
                  "top flash entries begin uboot.boot / isd_config.ini / app_dir_head")
            key=[x for x in top if x["name"]=="key_mac"]
            check(bool(key) and key[0]["offset"]==0xFF000 and key[0]["size"]==0x1000,
                  "key_mac reservation remains 0xFF000 + 0x1000")
            u=[x for x in top if x["name"]=="uboot.boot"][0]
            ih=[x for x in top if x["name"]=="isd_config.ini"][0]
            # UBOOT's internal bank contents are ENC-scrambled in flash.bin.
            # Descramble exactly as the JieLi loader tools do before comparing
            # against the frozen known-good stock UBOOT hash.
            descramble_bankcb(b, u["data_offset"], 0xffff)
            uhash=hashlib.sha256(bytes(b[u["data_offset"]:u["data_offset"]+u["size"]])).hexdigest()
            ihash=hashlib.sha256(bytes(b[ih["data_offset"]:ih["data_offset"]+ih["size"]])).hexdigest()
            check(uhash==GOLDEN_UBOOT,"stock UBOOT preserved byte-for-byte")
            check(ihash==GOLDEN_ISD_INNER,"stock inner isd_config.ini preserved byte-for-byte")
            apph=[x for x in top if x["name"]=="app_dir_head"][0]
            check(apph["offset"]==0x4000,"app_dir_head remains at 0x4000")
        except Exception as e:
            print("FAIL: flash image:",e); failures.append(str(e))

    print()
    if failures:
        print("RESULT: REJECT")
        print(f"{len(failures)} safety check(s) failed.")
        return 1
    print("RESULT: OUTER/BOOT PREFLIGHT PASS")
    print("This is necessary, not sufficient, for hardware flashing.")
    print("A candidate must also pass embedded layout/resource and build-specific checks.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
