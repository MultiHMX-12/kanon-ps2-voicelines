"""PS2 Kanon Best .RBB voice bank reader + PS-ADPCM (VAG) decoder."""
import struct
import numpy as np

class RBB:
    def __init__(self, path):
        self.f = open(path, 'rb')
        h = self.f.read(0x100000)
        assert h[:4] == b'siff'
        p = 8
        chunks = {}
        while True:
            tag = h[p:p + 4]; size = struct.unpack_from('<I', h, p + 4)[0]
            chunks[tag] = (p + 8, size)
            p += 8 + size
            if tag == b'GAP0': break
        self.base = (p + 0x7ff) & ~0x7ff
        o, n = chunks[b'RIDX']
        self.idx = [struct.unpack_from('<II', h, o + 8 * i) for i in range(n // 8)]

    def __len__(self): return len(self.idx)

    def raw(self, i):
        off, size = self.idx[i]
        self.f.seek(self.base + off)
        return self.f.read(size & 0x7fffffff)

COEF = [(0, 0), (60, 0), (115, -52), (98, -55), (122, -60)]

def decode(adpcm):
    out = []
    s1 = s2 = 0
    for p in range(0, len(adpcm) - 15, 16):
        sf, fl = adpcm[p], adpcm[p + 1]
        if fl == 7: break
        shift, filt = sf & 15, min(sf >> 4, 4)
        c1, c2 = COEF[filt]
        for b in adpcm[p + 2:p + 16]:
            for nib in (b & 15, b >> 4):
                v = (nib - 16 if nib > 7 else nib) << 12
                v >>= shift
                v += (s1 * c1 + s2 * c2 + 32) >> 6
                v = max(-32768, min(32767, v))
                s2, s1 = s1, v
                out.append(v)
        if fl & 1: break
    return np.array(out, dtype=np.int16)

def nsamples(adpcm):
    n = 0
    for p in range(0, len(adpcm) - 15, 16):
        fl = adpcm[p + 1]
        if fl == 7: break
        n += 28
        if fl & 1: break
    return n

def to_vag(adpcm, rate=48000, name=b'kanon'):
    """Wrap raw PS-ADPCM in a VAGp header (big-endian) so ffmpeg can read it."""
    n = len(adpcm)
    hdr = b'VAGp' + struct.pack('>IIII', 0x20, 0, n, rate) + b'\0' * 12 + name[:16].ljust(16, b'\0')
    return hdr + b'\0' * 16 + adpcm
