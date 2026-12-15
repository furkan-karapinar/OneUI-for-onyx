#!/usr/bin/env python3
"""Redirect Samsung AidlHalWrapper Seh-extension methods of libvibratorservice.so
to the base HalWrapper versions ("unsupported"). The host vibrator HAL has no
Samsung ISehVibrator extension; getSehHal() returns null and system_server
crashed in supportsHapticEngine (2026-12-13, Infinity X host).
usage: patch_vibratorservice.py <in.so> <out.so>"""
import os, subprocess, sys, struct
src, dst = sys.argv[1:3]
syms = {}
for line in subprocess.run([os.environ.get('NM', 'nm'), '-D', '--defined-only', src], capture_output=True, text=True).stdout.splitlines():
    p = line.split()
    if len(p) == 3 and p[1] == 'T': syms[p[2]] = int(p[0], 16)
dis = subprocess.run([os.environ.get('LLVM_OBJDUMP', 'llvm-objdump'), '-d', '--no-show-raw-insn', src], capture_output=True, text=True).stdout
users, cur = set(), None
for l in dis.splitlines():
    if l.endswith('>:') and '<' in l: cur = l.split('<', 1)[1][:-2]
    elif 'getSehHalEv@plt' in l and cur and cur.startswith('_ZN7android8vibrator14AidlHalWrapper'): users.add(cur)
data = bytearray(open(src, 'rb').read())
n = 0
for s in sorted(users):
    base = s.replace('_ZN7android8vibrator14AidlHalWrapper', '_ZN7android8vibrator10HalWrapper', 1)
    if base not in syms: print('skip (no base):', s); continue
    a, b = syms[s], syms[base]  # .text file offset == vaddr in this lib (checked below)
    # BTI is enforced: an indirect call must land on a BTI-compatible
    # instruction, so keep "bti c" first and branch from the next slot.
    data[a:a+4] = struct.pack('<I', 0xd503245f)
    data[a+4:a+8] = struct.pack('<I', 0x14000000 | (((b - a - 4) >> 2) & 0x3ffffff)); n += 1
    print(f'{a:#x} -> {b:#x}  {base}')
open(dst, 'wb').write(data); print('patched', n)
