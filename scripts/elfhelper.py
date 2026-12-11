#!/usr/bin/env python3
"""Shared ELF helper for fs9 binary patches (reads va->off mapping from an ELF blob)."""
import struct


class Elf:
    def __init__(self, data):
        # keep a writable bytearray for write_word; expose immutable view via word()
        if not isinstance(data, bytearray):
            data = bytearray(data)
        self.data = data
        assert data[:4] == b'\x7fELF', 'not an ELF'
        # parse program headers (64-bit little endian)
        e_phoff = struct.unpack_from('<Q', data, 0x20)[0]
        e_phentsize = struct.unpack_from('<H', data, 0x36)[0]
        e_phnum = struct.unpack_from('<H', data, 0x38)[0]
        self.loads = []
        for i in range(e_phnum):
            off = e_phoff + i * e_phentsize
            p_type, p_flags = struct.unpack_from('<II', data, off)
            p_offset, p_vaddr, p_paddr, p_filesz = struct.unpack_from('<QQQQ', data, off + 8)
            if p_type == 1:  # PT_LOAD
                self.loads.append((p_offset, p_vaddr, p_filesz))

    def va_to_offset(self, va):
        for (off, vaddr, filesz) in self.loads:
            if vaddr <= va < vaddr + filesz:
                return off + (va - vaddr)
        raise ValueError(f'va {hex(va)} not mapped')

    def word(self, va):
        o = self.va_to_offset(va)
        return struct.unpack_from('<I', self.data, o)[0]

    def write_word(self, va, word):
        o = self.va_to_offset(va)
        struct.pack_into('<I', self.data, o, word)


def ldrb_w(rt, rn, imm12):
    """LDRB Wt, [Xn, #imm12] (unsigned offset)."""
    assert 0 <= rt < 32 and 0 <= rn < 32 and 0 <= imm12 < 0x1000
    return 0x39400000 | (imm12 << 10) | (rn << 5) | rt
