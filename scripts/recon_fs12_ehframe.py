#!/usr/bin/env python3
"""fs12 recon part 3: disassemble the fork's exposure system in libclient.so.

The fork's exposure code centers on 0x44b0d0..0x44c53c (six string xrefs).
Build stripped, no frame pointers, few dynsyms — so:
1. find the enclosing function via the .eh_frame_hdr binary-search table;
2. dump the whole function with capstone;
3. collect every cvar string it references (ConVar lookup by name) so we can
   see exactly which knobs the fork added and which upstream cvars it reads;
4. locate the per-frame async readback call (the stall) and the tonemap-scale
   clamp (the exposure crush).
"""
import struct
import sys

sys.path.insert(0, '/home/z/my-project/scripts')
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

LIB = '/home/z/my-project/work/fs11-tree/lib/arm64-v8a/libclient.so'
data = open(LIB, 'rb').read()
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)

TEXT_OFF, TEXT_VA, TEXT_SZ = 0x1e09e0, 0x1e49e0, 0x5d1b70
EHDR_VA, EHDR_OFF, EHDR_SZ = 0xabf90, 0xabf90, 0x31e6c  # va==off in first load


def va2off(va):
    return va - TEXT_VA + TEXT_OFF


def parse_eh_frame_hdr():
    # eh_frame_hdr: 1 ver, 1 eh_frame_ptr_enc, 1 fde_count_enc, 1 table_enc, then
    # encoded eh_frame_ptr, encoded fde_count, then table of (initial_loc, fde_ptr)
    b = data[EHDR_OFF:EHDR_OFF + EHDR_SZ]
    ver, ep_enc, fc_enc, tab_enc = b[0], b[1], b[2], b[3]
    assert ver == 1, ver
    pos = 4
    assert ep_enc == 0x1B, hex(ep_enc)  # DW_EH_PE_pcrel|sdata4 expected on android
    eh_frame_ptr = EHDR_VA + pos + struct.unpack('<i', b[pos:pos + 4])[0]
    pos += 4
    assert fc_enc == 0x03, hex(fc_enc)  # DW_EH_PE_udata4
    fde_count = struct.unpack('<I', b[pos:pos + 4])[0]
    pos += 4
    assert tab_enc == 0x3B, hex(tab_enc)  # DW_EH_PE_datarel|sdata4
    table = []
    for _ in range(fde_count):
        s = struct.unpack('<i', b[pos:pos + 4])[0]
        f = struct.unpack('<i', b[pos + 4:pos + 8])[0]
        table.append((eh_frame_ptr + s, eh_frame_ptr + f))
        pos += 8
    return eh_frame_ptr, table


eh_frame_ptr, table = parse_eh_frame_hdr()
print(f'eh_frame_hdr: {len(table)} FDEs, eh_frame at {eh_frame_ptr:#x}')

# FDEs: parse each to get function start + length (pc_begin via pcrel sdata4, then size)
funcs = []
for (fde_loc, fde_ptr) in table[:0x20000]:
    fo = fde_ptr  # va==off in first load for .eh_frame (0xdde00 < 0x1e09d8)
    if not (0xdde00 <= fo < 0xdde00 + 0x102bd8):
        continue
    b = data[fo:]
    length = struct.unpack('<I', b[0:4])[0]
    if length == 0 or length > 0x10000:
        continue
    cie_ptr = struct.unpack('<I', b[4:8])[0]
    if cie_ptr & (1 << 31):
        cie = fde_ptr + 4 - (cie_ptr & 0x7FFFFFFF)
    else:
        cie = fde_ptr + 4 - cie_ptr
    pos = 8
    # pc_begin encoding: usually DW_EH_PE_pcrel|sdata4 (0x1B) at some augmentation offset.
    # Augmentation data presence varies; for -g clang builds pc_begin is at offset 8
    # when no augmentation. Try: read augmentation from CIE first.
    def read_cie_aug(cie):
        cb = data[cie:]
        cl = struct.unpack('<I', cb[0:4])[0]
        p = 4 + 4  # length + id(0)
        ver = cb[p]; p += 1
        aug = b''
        while cb[p] != 0:
            aug += bytes([cb[p]]); p += 1
        p += 1
        ca = b''
        while cb[p] != 0:
            ca += bytes([cb[p]]); p += 1
        p += 1
        return ver, aug, ca
    try:
        ver, aug, ca = read_cie_aug(cie)
    except Exception:
        continue
    if aug.startswith(b'z'):
        al = struct.unpack('<U' if False else '<I', b[pos:pos + 4])[0] if ca else 0
        # parse ULEB augmentation length at fde offset 8
        val = 0; shift = 0; p = pos
        while True:
            x = b[p]; p += 1
            val |= (x & 0x7F) << shift; shift += 7
            if not (x & 0x80):
                break
        aug_end = p + val
        p = aug_end
        pc_begin_enc = b[p] if p < len(b) else None
        if pc_begin_enc is not None and p < pos + 0x40:
            p += 1
        pc_off = struct.unpack('<i', b[p:p + 4])[0]
        pc = fde_ptr + p + pc_off
        p += 4
        size = struct.unpack('<I', b[p:p + 4])[0]
        funcs.append((pc, size))
        if 0x44b000 <= pc <= 0x44b0d0 < pc + size:
            print(f'EXPOSURE FUNCTION: {pc:#x}..{pc+size:#x} (size {size:#x})')
# also print all funcs overlapping the cluster
for (pc, size) in funcs:
    if pc <= 0x44c53c and pc + size >= 0x44b0d0:
        print(f'covering func {pc:#x} size {size:#x} end {pc+size:#x}')
