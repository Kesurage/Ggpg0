#!/usr/bin/env python3
"""ELF reader for ARM64 .so in our APK: sections, symbols, xrefs.

Used to locate convert_texture / CGLMTex code inside libtogl.so so the
upstream PR#461 lightmap-upload fix can be applied at binary level.
"""
import struct
import sys
import zipfile


class Elf:
    def __init__(self, data):
        self.d = data
        assert data[:4] == b'\x7fELF' and data[4] == 2, 'not ELF64'
        self.e_shoff = struct.unpack('<Q', data[0x28:0x30])[0]
        self.e_shentsize, self.e_shnum, self.e_shstrndx = struct.unpack('<HHH', data[0x3a:0x40])

    def cstr(self, off):
        end = self.d.index(b'\0', off)
        return self.d[off:end].decode('utf-8', 'replace')

    def sections(self):
        shstr_hdr = self.e_shoff + self.e_shstrndx * self.e_shentsize
        shstr_off = struct.unpack('<Q', self.d[shstr_hdr + 0x18:shstr_hdr + 0x20])[0]
        out = {}
        for i in range(self.e_shnum):
            b = self.e_shoff + i * self.e_shentsize
            nm, typ, flags, addr, off, size, link, info, align, entsize = \
                struct.unpack('<IIQQQQIIQQ', self.d[b:b + 64])
            out[self.cstr(shstr_off + nm)] = dict(
                addr=addr, off=off, size=size, typ=typ, link=link,
                entsize=entsize, index=i)
        return out

    def symbols(self, secname):
        secs = self.sections()
        s = secs[secname]
        strtab = secs['.dynstr'] if secname == '.dynsym' else secs['.strtab']
        out = {}
        for i in range(s['size'] // s['entsize']):
            o = s['off'] + i * s['entsize']
            st_name, st_info, st_other, st_shndx, st_value, st_size = \
                struct.unpack('<IBBHQQ', self.d[o:o + 24])
            if st_name:
                n = self.cstr(strtab['off'] + st_name)
                if n:
                    out[n] = (st_value, st_size)
        return out

    def vaddr_to_offset(self, vaddr):
        for name, s in self.sections().items():
            if s['typ'] == 8:  # SHT_NOBITS
                continue
            if s['addr'] <= vaddr < s['addr'] + s['size']:
                return s['off'] + (vaddr - s['addr'])
        raise ValueError(f'vaddr {hex(vaddr)} not mapped')

    def offset_to_vaddr(self, off):
        for name, s in self.sections().items():
            if s['typ'] == 8:
                continue
            if s['off'] <= off < s['off'] + s['size']:
                return s['addr'] + (off - s['off'])
        raise ValueError(f'offset {hex(off)} not mapped')

    def find_str_vaddr(self, needle):
        """All vaddrs whose bytes equal needle (in mapped data sections)."""
        hits = []
        for name, s in self.sections().items():
            if s['typ'] == 8 or name.startswith('.debug'):
                continue
            blob = self.d[s['off']:s['off'] + s['size']]
            start = 0
            while True:
                i = blob.find(needle, start)
                if i < 0:
                    break
                hits.append((name, s['addr'] + i))
                start = i + 1
        return hits


if __name__ == '__main__':
    apk, lib = sys.argv[1], sys.argv[2]
    z = zipfile.ZipFile(apk)
    data = z.read('lib/arm64-v8a/' + lib)
    e = Elf(data)
    secs = e.sections()
    print('sections:')
    for n, s in secs.items():
        if n in ('.text', '.rodata', '.data', '.dynsym', '.dynstr', '.symtab', '.strtab'):
            print(f'  {n:10s} addr={hex(s["addr"]):>10s} off={hex(s["off"]):>10s} size={hex(s["size"])}')
    for tab in ('.dynsym', '.symtab'):
        if tab in secs:
            syms = e.symbols(tab)
            print(f'{tab}: {len(syms)} symbols')
            for n, (v, sz) in syms.items():
                if any(k in n.lower() for k in
                       ['convert_texture', 'glmtex', 'lightmap', 'lock', 'upload']):
                    print(f'  {n} @ {hex(v)} size={sz}')
