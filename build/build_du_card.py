# SD dual-boot card for the X-Pro1 3.82: distortion-correction unlock for any manual lens.
# Camera-verified chain path (re/sdchain stub + DEFLATE of the stock loader, no ffuser.bin),
# plus 10 flag-reader patches: 2 blob1 (stage B) + 8 blob2 (HOOK_B2). Ver3.89 marker from crumbs.
# usage: build_du_card.py <FPUPDATE.DAT> <chain_crumbs.bin> <outdir>
import hashlib, os, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
S = os.environ.get('XPRO1_SRC', HERE)
sys.path.insert(0, os.path.join(S, 'ccpkg'))
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from classic_chrome.engine import chain
from classic_chrome.engine.card import Part, Card

dat, stub_path, out = sys.argv[1:4]
raw = open(dat, 'rb').read(); img = bytes(x ^ 0xff for x in raw)
loader = img[0x4025c:0x4025c + 0x40000]
assert hashlib.sha256(loader).hexdigest() == 'ff31ef67c7b024a33ea3757cbff3d9564618c9660a90bbbbfecffaf6a31f24a7', 'loader differs from 3.82'
S0 = img[0x8025c:0x8025c + 0xd7a0]

# hook-site words (blob1) must match what the runtime will find (extracted, decompressed blob1)
b1 = open(os.path.join(S, 'blob1.bin'), 'rb').read()
site = 0x972520; target = 0x854e48
exp_bl = 0xeb000000 | (((target - (site + 8)) // 4) & 0xffffff)
assert struct.unpack('<I', b1[site - 0x774000:site - 0x774000 + 4])[0] == exp_bl, 'SITE_B2 differs'
assert struct.unpack('<I', b1[0x9717b8 - 0x774000:0x9717b8 - 0x774000 + 4])[0] == 0xe12fff33, 'SITE_INIT differs'

class DUPart(Part):
    """Force the adapter/lens-present flag readers on: 2 blob1 + 8 blob2 ldr->mov r3,#1."""
    def markers(self):
        return [(0x007894b0, 0xe7933002, 0xe3a03001),
                (0x0078a4f0, 0xe7953003, 0xe3a03001)]
    def blob2_words(self):
        return [(a, 0xe7933002, 0xe3a03001, 0) for a in
                (0x00ee5b70, 0x00eebd14, 0x00eec184, 0x00eee958, 0x00ef4a44,
                 0x00f11444, 0x00f122b8, 0x00f24734)]

card = Card(base=DUPart())
ks = Ks(KS_ARCH_ARM, KS_MODE_ARM)
L = bytearray(loader)
W2R = bool(os.environ.get('W2R'))
info = chain.patch(L, S0, uiswap=True, cc_img=None, white2red=W2R,
                   extra=lambda L2, asm, bl: card.install(L2, asm, bl, 0xa400))
print('chain:', {k: v for k, v in info.items() if k != 'traps'})
print('card :', info['extra'])

# --- package: stub + raw DEFLATE of the patched loader (same format as build_sdchain.py)
c = zlib.compressobj(9, zlib.DEFLATED, -15, 9); payload = c.compress(bytes(L)) + c.flush()
stub = bytearray(open(stub_path, 'rb').read())
m = bytes(stub).find(struct.pack('<I', 0x4e494843)); cfg = m - 0x14
assert m > 0 and bytes(stub).count(struct.pack('<I', 0x4e494843)) == 1 and stub[cfg:m] == bytes(20), 'stub config block not found'
stub += bytes(-len(stub) % 4)
off = len(stub); total = off + len(payload); total += -total % 4
struct.pack_into('<5I', stub, cfg, total, off, len(payload), len(loader), zlib.crc32(bytes(L)) & 0xffffffff)
ffboot = bytes(stub) + payload + bytes(total - off - len(payload))
assert len(ffboot) < 0x10000, f'ffboot {len(ffboot)} bytes: the ROM reads only 16 bits of the length'
assert zlib.crc32(bytes(L)) & 0xffffffff == struct.unpack('<I', ffboot[cfg + 16:cfg + 20])[0], 'crc field mismatch'
ffsys = bytearray(img[0x25c:0x25c + 512])
assert hashlib.sha256(ffsys).hexdigest() == '83a3fc5e9e88e6eda0dacb8657cb4c8a83163f2df846bff250b53368e28c9a24'
ffsys[16:20] = struct.pack('<I', 0x301)
os.makedirs(out, exist_ok=True)
for n, b in (('ffsys.bin', bytes(ffsys)), ('ffboot.bin', ffboot)):
    open(os.path.join(out, n), 'wb').write(b); print(f'wrote {n} {len(b)} bytes sha256 {hashlib.sha256(b).hexdigest()}')
print(f'stub {off} B, payload {len(payload)} B (loader 0x40000, crc {zlib.crc32(loader) & 0xffffffff:#010x})')

# --- verify: inflate back, check every patch word is in the tables
back = zlib.decompressobj(-15)
L2 = back.decompress(ffboot[off:off + len(payload)]) + back.flush()
assert L2 == bytes(L), 'round-trip mismatch'
pats = [struct.pack('<3I', a, old, 0xe3a03001) for a, old in
        ((0x007894b0, 0xe7933002), (0x0078a4f0, 0xe7953003))] + \
       [struct.pack('<4I', a, 0xe7933002, 0xe3a03001, 0) for a in
        (0x00ee5b70, 0x00eebd14, 0x00eec184, 0x00eee958, 0x00ef4a44, 0x00f11444, 0x00f122b8, 0x00f24734)]
allok = True
for p in pats:
    i = bytes(L2).find(p)
    allok &= i >= 0
    print(f'{"OK     " if i >= 0 else "MISSING"} {p[:4].hex()} at {i:#x}' if i >= 0 else f'MISSING {p[:4].hex()}')
# Ver3.89 marker is applied inline by chain.patch at stage B (built into chain.py MARKER)
print('ALL TABLE WORDS PRESENT' if allok else 'VERIFY FAILED')