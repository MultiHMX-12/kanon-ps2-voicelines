"""Steam (LUCA) Kanon script reader: MESSAGE ops (0x24)."""
import struct, os

def messages(path):
    d = open(path, 'rb').read()
    p = 0
    while p + 4 <= len(d):
        l, op, fl = struct.unpack_from('<HBB', d, p)
        if l == 0:
            break
        if op == 0x24:
            mid, a, b, n = struct.unpack_from('<HHHH', d, p + 4)
            jp = d[p + 12:p + 12 + 2 * n].decode('utf-16le', 'replace')
            yield dict(pos=p, mid=mid, a=a, b=b, jp=jp, raw=d[p:p + l])
        p += l + (l & 1)
