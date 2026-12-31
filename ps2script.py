"""PS2 Kanon Best SCRIPT.PAK reader: yields text ops with voice refs."""
import struct, sys

def scripts(path):
    d = open(path, 'rb').read()
    top = struct.unpack_from('<16I', d, 0)
    sub = struct.unpack_from('<56I', d, 0x40)
    offs = sorted(set([x for x in top[1:]] + [x for x in sub if 0 < x < len(d)]))
    for k, o in enumerate(offs):
        end = offs[k + 1] if k + 1 < len(offs) else len(d)
        yield k, o, d[o:end]

def ops(blob):
    p = 0
    while p + 4 <= len(blob):
        op, l = struct.unpack_from('<HH', blob, p)
        if l < 4:
            p += 4  # zero padding between concatenated scripts
            continue
        yield p, op, blob[p:p + l]
        p += l

def texts(path):
    for k, o, blob in scripts(path):
        for p, op, ins in ops(blob):
            if op == 0x11:
                f0, f1, f2 = struct.unpack_from('<III', ins, 4)
                raw = ins[16:].split(b'\0')[0]
                yield dict(script=k, pos=o + p, file=f0, f1=f1, idx=f2,
                           text=raw.decode('cp932', 'replace'))

if __name__ == '__main__':
    import collections
    c = collections.defaultdict(list)
    for t in texts(sys.argv[1]):
        c[t['file']].append(t['idx'])
    for f, v in sorted(c.items()):
        print(f, len(v), min(v), max(v), len(set(v)))
