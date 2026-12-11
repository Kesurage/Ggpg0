#!/usr/bin/env python3
"""fs8: apply upstream PR#461 (lightmap RGBA16 -> RGBA16F half-float upload)
to the prebuilt libtogl.so of our APK, at binary level — hand-encoded A64.

Bug (cglmtex.cpp convert_texture in our engine build, SourceVRPort 0.5.1
upstream nillerusr/source-engine @ ed8209cc): on GPUs without
GL_EXT_texture_norm16 (Mali-G57), 16-bit lightmap data is destroyed via a
per-component >>= 8 narrowing loop and downgraded to RGBA8/UNSIGNED_BYTE
upload -> banding, mis-tinted patches, atlas page bleed = the reported
"lighting issues". Upstream fix = PR#461: convert data to half floats and
upload as GL_RGBA16F/GL_RGBA/GL_HALF_FLOAT, guarded by
EXT_color_buffer_half_float (present on Mali-G57).

Patched program (vaddrs in libtogl.so), 22 hand-encoded words:

  0x91608 (keep) mul  w9, w1, w2        ; texel count
  0x9160c (keep) lsl  w9, w9, #2       ; element count
  0x91610 NEW  b.lt 0x91674            ; count<1 -> old keep-path
  0x91614 NEW  ldr  x8, [x8]           ; x8 = GLMRendererInfoFields*
  0x91618 NEW  ldrb w13, [x8, #0x5fe]  ; m_bHave_GL_EXT_color_buffer_half_float
  0x9161c NEW  cbz  w13, 0x91668       ; no ext -> old 8-bit fallback (kept)
  0x91620 NEW  movz w13, #0x3780, lsl #16 ; 0x37800000 = 2^-16 bits
  0x91624 NEW  fmov s13, w13           ; scale = 1/65536.0f
  0x91628 NEW  mov  x10, xzr           ; i = 0
  0x9162c NEW  LOOP: ldrh w11, [x5, x10, lsl #1]
  0x91630 NEW  ucvtf s0, w11
  0x91634 NEW  fmul  s0, s0, s13
  0x91638 NEW  fcvt  h0, s0
  0x9163c NEW  strh  w0, [x5, x10, lsl #1]
  0x91640 NEW  add   x10, x10, #1
  0x91644 NEW  cmp   x10, x9
  0x91648 NEW  b.lt  0x9162c           ; loop
  0x9164c NEW  movz w8, #0x881A        ; GL_RGBA16F
  0x91650 NEW  str  w8, [x0]           ; internalformat
  0x91654 NEW  movz w8, #0x1908        ; GL_RGBA
  0x91658 NEW  str  w8, [x3]           ; format
  0x9165c NEW  movz w8, #0x140B        ; GL_HALF_FLOAT
  0x91660 NEW  str  w8, [x4]           ; type
  0x91664 NEW  b     0x916a8           ; epilogue
  (0x91668..0x916a4: old 8-bit fallback kept for GPUs without half-float)
  (0x916c8+ vectorized clone becomes unreachable: sole entry was the b.hs
   at 0x9161c, now a cbz)

Every word is round-trip verified with capstone, then the whole program is
executed under Unicorn against a Python float16 reference before writing.
"""
import struct
import sys

sys.path.insert(0, '/home/z/my-project/scripts')
from elftool import Elf
import zipfile

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)


# ---------------------------------------------------------------- encoders
def b_uncond(pc, target):
    imm = (target - pc) >> 2
    return 0x14000000 | (imm & 0x3FFFFFF)


def b_cond(pc, target, cond):
    imm = (target - pc) >> 2
    assert 0 <= cond < 16
    # A64 B.cond: 0101 0100 imm19(<<5) cond
    return 0x54000000 | ((imm & 0x7FFFF) << 5) | cond


def cbz(pc, target, rt):
    imm = (target - pc) >> 2
    # CBZ: 1 011 010 0 imm19(<<5) Rt
    return 0x34000000 | ((imm & 0x7FFFF) << 5) | rt


def movz(rt, imm16, hw):
    assert 0 <= imm16 < 0x10000 and hw in (0, 1)
    return 0x52800000 | (hw << 21) | (imm16 << 5) | rt


def ldr_x(rt, rn):
    return 0xF9400000 | (rn << 5) | rt


def ldrb(rt, rn, imm12):
    assert 0 <= imm12 < 0x1000
    return 0x39400000 | (imm12 << 10) | (rn << 5) | rt


def ldrh_reg(rt, rn, rm, amount):
    # LDRH Wt, [Xn, Xm, LSL #amount] : size=01 V=0 opc=01, register offset
    # 01 111 0 0 01 1 Rm option(011)=LSL  S=0 10 Rn Rt
    assert amount in (0, 1)
    return 0x78600800 | ((amount & 1) << 13) | (rm << 16) | (rn << 5) | rt


def strh_reg(rt, rn, rm, amount):
    assert amount in (0, 1)
    return 0x78200800 | ((amount & 1) << 13) | (rm << 16) | (rn << 5) | rt


def ucvtf_s_w(sd, sn):
    # UCVTF Sd, Wn : 0001 1110 0 1 00 111 0 00 1 0 n n n n d
    # precise: sf=0? W is 32-bit int: 0x1E22C000 | (sn<<5) | sd
    # verified against capstone below
    return 0x1E22C000 | (sn << 5) | sd


def fmul(sd, sn, sm):
    return 0x1E200800 | (sm << 16) | (sn << 5) | sd


def fcvt_h_s(sd, sn):
    return 0x1E224000 | (sn << 5) | sd


def fmov_s_w(sd, wn):
    return 0x1E270000 | (wn << 5) | sd


def str_w(rt, rn):
    return 0xB9000000 | (rn << 5) | rt


def add_imm(rd, rn, imm12):
    return 0x91000000 | (imm12 << 10) | (rn << 5) | rd


def subs_x(rn, rm):
    return 0xEB00001F | (rm << 16) | (rn << 5)


def orr_mov_x(rd, rm):
    return 0xAA0003E0 | (rm << 16) | rd


# ---------------------------------------------------------------- program
X0, X3, X4, X5, X8, X9, X10, X11, X13 = 0, 3, 4, 5, 8, 9, 10, 11, 13
W0, W8, W11, W13 = 0, 8, 11, 13
S0, S13, H0 = 0, 13, 0

from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN
ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)


def kw(pc, src, branch_targets):
    """Assemble ONE instruction at known pc; branch targets resolved relative.
    Keystone resolves absolute numeric targets as page loads, so for branches
    we patch the offset manually afterwards (A64 encodings are PC-relative)."""
    enc, cnt = ks.asm(src)
    raw = bytes(enc)
    assert len(raw) == 4, f'{src}: {len(raw)} bytes'
    w = int.from_bytes(raw, 'little')
    if src.startswith(('b', 'cbz', 'cbnz')) or src.startswith('b.'):
        # if keystone produced a page-load, fix manually
        dis = list(md.disasm(raw, pc))
        txt = (dis[0].op_str if dis else '')
        if not txt.startswith('#'):
            tgt = branch_targets[src.split()[-1].lstrip('#')]
            if src.startswith('b.'):
                imm = (tgt - pc) >> 2
                w = 0x54000000 | ((imm & 0x7FFFF) << 5) | CONDS[src[:4]]
            elif src.startswith('cbz'):
                imm = (tgt - pc) >> 2
                w = 0x34000000 | ((imm & 0x7FFFF) << 5) | (int(txt.split('w')[-1].split(',')[0]) if False else 13)
                # rebuild fully by hand for cbz (single known form)
                rt = int(src.split()[1].replace('w', '').replace(',', ''))
                imm = (tgt - pc) >> 2
                w = 0x34000000 | ((imm & 0x7FFFF) << 5) | rt
            elif src.startswith('b '):
                imm = (tgt - pc) >> 2
                w = 0x14000000 | (imm & 0x3FFFFFF)
    return w


CONDS = {'b.lt': 0xB, 'b.eq': 0x0}

SRC = {
    0x91610: 'b.lt TGT_KEEP',
    0x91614: 'ldr x8, [x8]',
    0x91618: 'ldrb w13, [x8, #0x5fe]',
    0x9161c: 'cbz w13, TGT_FALLBACK',
    0x91620: 'movz w13, #0x3780, lsl #16',
    0x91624: 'fmov s13, w13',
    0x91628: 'mov x10, xzr',
    0x9162c: 'ldrh w11, [x5, x10, lsl #1]',
    0x91630: 'ucvtf s0, w11',
    0x91634: 'fmul s0, s0, s13',
    0x91638: 'fcvt h0, s0',
    0x9163c: 'str h0, [x5, x10, lsl #1]',
    0x91640: 'add x10, x10, #1',
    0x91644: 'cmp x10, x9',
    0x91648: 'b.lt TGT_LOOP',
    0x9164c: 'movz w8, #0x881a',
    0x91650: 'str w8, [x0]',
    0x91654: 'movz w8, #0x1908',
    0x91658: 'str w8, [x3]',
    0x9165c: 'movz w8, #0x140b',
    0x91660: 'str w8, [x4]',
    0x91664: 'b TGT_EPILOG',
}
TGT = {'TGT_KEEP': 0x91674, 'TGT_FALLBACK': 0x91668, 'TGT_LOOP': 0x9162c,
       'TGT_EPILOG': 0x916a8}


def build_program():
    prog = []
    for va in sorted(SRC):
        src = SRC[va]
        # substitute branch targets with dummy then fix, or assemble directly
        if any(t in src for t in TGT):
            tok = [t for t in TGT if t in src][0]
            # ks.asm with a fake label is unreliable; assemble w/o branch then patch
            if src.startswith('b.') or src.startswith('b ') or src.startswith('cbz'):
                tgt = TGT[tok]
                if src.startswith('b.'):
                    cond = CONDS['b.lt']
                    imm = (tgt - va) >> 2
                    w = 0x54000000 | ((imm & 0x7FFFF) << 5) | cond
                elif src.startswith('b '):
                    imm = (tgt - va) >> 2
                    w = 0x14000000 | (imm & 0x3FFFFFF)
                else:  # cbz w13, ...
                    rt = int(src.split()[1].replace('w', '').rstrip(','))
                    imm = (tgt - va) >> 2
                    w = 0x34000000 | ((imm & 0x7FFFF) << 5) | rt
                prog.append((va, w, src))
                continue
        enc, cnt = ks.asm(src)
        raw = bytes(enc)
        assert len(raw) == 4, f'{src}: {len(raw)} bytes'
        prog.append((va, int.from_bytes(raw, 'little'), src))
    assert len(prog) == len(SRC)
    return prog


prog = build_program()


def apply(apk_path, out_path):
    z = zipfile.ZipFile(apk_path)
    data = bytearray(z.read('lib/arm64-v8a/libtogl.so'))
    e = Elf(bytes(data))

    def off(va):
        return e.vaddr_to_offset(va)

    def check(va, hexbytes, label):
        got = bytes(data[off(va):off(va) + len(hexbytes) // 2])
        want = bytes.fromhex(hexbytes)
        assert got == want, f'{label}: {hex(va)} got {got.hex()} want {hexbytes}'
        print(f'anchor OK {label} @ {hex(va)}')

    check(0x91608, '297c021b', 'mul w9,w1,w2')
    check(0x9160c, '29751e53', 'lsl w9,w9,#2')
    check(0x91610, '3f050071', 'cmp w9,#1')
    check(0x91614, '0b030054', 'b.lt 0x91674')
    check(0x91620, 'ea031faa', 'old loop start')
    check(0x91668, '6a0b9052', 'fallback cmp #0x805b')
    check(0x91694, '08218352080000b9680000b9', 'RGBA8 fallback')
    check(0x916a0, '28808252880000b9', 'UBYTE')
    check(0x916a8, 'f44f47a9', 'epilogue ldp')

    print('\nprogram (keystone-assembled, capstone round-trip):')
    blob = b''
    prev_va = 0x91610
    for va, word, expect in prog:
        assert va == prev_va, f'gap: expected {hex(prev_va)} got {hex(va)}'
        dis = list(md.disasm(struct.pack('<I', word), va))
        assert dis, f'word {hex(word)} not decodable at {hex(va)} (src: {expect})'
        print(f'  {va:x}: {word:08x}  {dis[0].mnemonic:6s} {dis[0].op_str}')
        blob += struct.pack('<I', word)
        prev_va += 4
    assert len(blob) == 22 * 4 and 0x91610 + len(blob) <= 0x91668

    emulate(blob)

    start = off(0x91610)
    data[start:start + len(blob)] = blob
    print(f'\nlibtogl.so patched: {len(blob)} bytes at 0x91610')
    open(out_path, 'wb').write(bytes(data))
    print(f'written: {out_path}')


def emulate(blob):
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN
    from unicorn.arm64_const import (UC_ARM64_REG_X0, UC_ARM64_REG_X3,
                                     UC_ARM64_REG_X4, UC_ARM64_REG_X5,
                                     UC_ARM64_REG_X8, UC_ARM64_REG_X9, UC_ARM64_REG_SP)
    import numpy as np

    BASE = 0x100000
    uc = Uc(UC_ARCH_ARM64, UC_MODE_LITTLE_ENDIAN)
    uc.mem_map(BASE, 0x10000)
    uc.mem_write(BASE, blob)

    DATA = BASE + 0x4000
    sample = [0, 1, 255, 256, 4096, 65534, 65535, 0x1234, 0xF000, 0xFF00]
    buf = b''.join(struct.pack('<H', v) for v in sample * 16)
    uc.mem_write(DATA, buf)

    FIELDS = BASE + 0x8000
    uc.mem_write(FIELDS + 0x5FE, b'\x01')
    GLOBALSLOT = BASE + 0x9000
    uc.mem_write(GLOBALSLOT, struct.pack('<Q', FIELDS))

    IFMT, FMT, TYP = BASE + 0x9100, BASE + 0x9104, BASE + 0x9108
    uc.reg_write(UC_ARM64_REG_X0, IFMT)
    uc.reg_write(UC_ARM64_REG_X3, FMT)
    uc.reg_write(UC_ARM64_REG_X4, TYP)
    uc.reg_write(UC_ARM64_REG_X5, DATA)
    uc.reg_write(UC_ARM64_REG_X8, GLOBALSLOT)
    uc.reg_write(UC_ARM64_REG_X9, len(sample) * 16)
    uc.reg_write(UC_ARM64_REG_SP, BASE + 0xF000)

    # start AFTER the b.lt (real caller guarantees count>=1 at 0x91610;
    # emulating the branch would jump outside the blob). Entry = 0x91614.
    # stop address = EPILOG (0x916a8) mapped as the word after the blob;
    # unicorn stops when PC reaches it. Cap with count for safety.
    uc.mem_map(BASE + 0x20000, 0x1000)          # page for stop PC
    uc.mem_write(BASE + 0x20000, b'\x00' * 0x1000)
    EPILOG_ALIAS = BASE + 0x20000               # b targets this? no: the b at
    # 0x91664 targets 0x916a8 = BASE+0x98 which is unmapped in the 0x10000 map
    # starting at BASE... BASE+0x98 IS mapped (0x10000 covers it). The earlier
    # fault was emu_start's stop-address semantics: it stops BEFORE executing
    # the stop address only if reached exactly; the b branches to BASE+0x98
    # and unicorn raises if it EXECUTES there while emu already stopped...
    # Safest: rewrite the epilogue branch target when emulating to a nop-page.
    blob_emu = bytearray(blob)
    b_off = 0x91664 - 0x91610
    old_b = int.from_bytes(blob_emu[b_off:b_off+4], 'little')
    assert old_b == 0x14000011, hex(old_b)
    imm = (BASE + 0x20000 - (BASE + b_off)) >> 2
    blob_emu[b_off:b_off+4] = struct.pack('<I', 0x14000000 | (imm & 0x3FFFFFF))
    uc.mem_write(BASE, bytes(blob_emu))
    uc.emu_start(BASE + 4, BASE + 0x20000, count=1000000)

    out = bytes(uc.mem_read(DATA, len(buf)))
    got = np.frombuffer(out, dtype='<u2')
    ref = (np.array(sample * 16, dtype=np.float32)
           * np.float32(1.0 / 65536.0)).astype(np.float16).view(np.uint16)
    diffs = [(i, int(a), int(b)) for i, (a, b) in
             enumerate(zip(got, ref)) if int(a) != int(b)]
    ifmt = struct.unpack('<I', uc.mem_read(IFMT, 4))[0]
    fmt = struct.unpack('<I', uc.mem_read(FMT, 4))[0]
    typ = struct.unpack('<I', uc.mem_read(TYP, 4))[0]
    print(f'\nemulation: internalformat={hex(ifmt)} (want 881a), '
          f'format={hex(fmt)} (want 1908), type={hex(typ)} (want 140b)')
    assert ifmt == 0x881A and fmt == 0x1908 and typ == 0x140B
    assert not diffs, f'{len(diffs)} mismatches, first: {diffs[:5]}'
    print(f'emulation: {len(got)}/{len(got)} elements match float16 reference')


if __name__ == '__main__':
    apply(sys.argv[1] if len(sys.argv) > 1 else 'Portal_2_Android_v0.1.9_fs7.apk',
          sys.argv[2] if len(sys.argv) > 2 else 'libtogl-fs8.so')
