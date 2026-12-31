"""Minimal LUCA PAK header reader (names + entry table)."""
import struct

def read(path):
    with open(path, 'rb') as f:
        hs, cnt, idstart, blk = struct.unpack('<4I', f.read(16))
        f.seek(0)
        h = f.read(hs)
    flags = struct.unpack_from('<I', h, 0x20)[0]
    tab = 0x38  # fixed-size extra header in these PAKs
    ents = [struct.unpack_from('<II', h, tab + 8 * i) for i in range(cnt)]
    p = tab + 8 * cnt
    names = []
    if flags & 0x200:
        for _ in range(cnt):
            e = h.index(b'\0', p)
            names.append(h[p:e].decode('ascii'))
            p = e + 1
    return dict(idstart=idstart, blk=blk, flags=flags,
                entries=[(o * blk, s) for o, s in ents], names=names)
