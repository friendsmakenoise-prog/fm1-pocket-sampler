#!/usr/bin/env python3
"""Regenerate Hardware Beta 3's precomputed msfa lookup tables."""
from __future__ import annotations
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "hardware" / "ac791n" / "beta3" / "bboy_msfa_tables.h"


def c_array(name: str, vals: list[int], per: int = 8) -> str:
    out = [f"static const int32_t {name}[{len(vals)}] = {{"]
    for i in range(0, len(vals), per):
        out.append("    " + ", ".join(str(v) for v in vals[i:i+per]) + ",")
    out.append("};")
    return "\n".join(out)


def main() -> None:
    n = 1024
    r = 1 << 29
    dphase = 2 * math.pi / n
    c = math.floor(math.cos(dphase) * (1 << 30) + 0.5)
    s = math.floor(math.sin(dphase) * (1 << 30) + 0.5)
    u, v = 1 << 30, 0
    sintab = [0] * (n * 2)
    for i in range(n // 2):
        val = (v + 32) >> 6
        sintab[(i << 1) + 1] = val
        sintab[((i + n // 2) << 1) + 1] = -val
        t = (u * s + v * c + r) >> 30
        u = (u * c - v * s + r) >> 30
        v = t
    for i in range(n - 1):
        sintab[i << 1] = sintab[(i << 1) + 3] - sintab[(i << 1) + 1]
    sintab[(n << 1) - 2] = -sintab[(n << 1) - 1]

    inc = 2 ** (1.0 / n)
    y = float(1 << 30)
    exp2tab = [0] * (n * 2)
    for i in range(n):
        exp2tab[(i << 1) + 1] = math.floor(y + 0.5)
        y *= inc
    for i in range(n - 1):
        exp2tab[i << 1] = exp2tab[(i << 1) + 3] - exp2tab[(i << 1) + 1]
    exp2tab[(n << 1) - 2] = (1 << 31) - 1 - exp2tab[(n << 1) - 1]

    y = (1 << (24 + 20)) / 44100.0
    inc = 2 ** (1.0 / n)
    freqlut = []
    for _ in range(n + 1):
        freqlut.append(math.floor(y + 0.5))
        y *= inc

    text = f'''/* SPDX-License-Identifier: Apache-2.0
 * Precomputed lookup tables for the FM-1 B-Boy Beta 3 msfa/DX7 core.
 * Generated from msfa Sin::init(), Exp2::init() and Freqlut::init().
 * Frequency table sample rate: 44100 Hz.
 */
#ifndef BBOY_MSFA_TABLES_H
#define BBOY_MSFA_TABLES_H
#include <stdint.h>
#define BB_MSFA_SIN_LG_N 10
#define BB_MSFA_EXP2_LG_N 10
#define BB_MSFA_FREQ_LG_N 10
{c_array("BB_MSFA_SIN_TAB", sintab)}
{c_array("BB_MSFA_EXP2_TAB", exp2tab)}
{c_array("BB_MSFA_FREQ_TAB", freqlut)}
#endif
'''
    OUT.write_text(text)
    print(OUT)


if __name__ == "__main__":
    main()
