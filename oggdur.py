"""Duration of an Ogg Vorbis blob from its last granule position."""
import struct
def duration(blob):
    rate = struct.unpack_from('<I', blob, blob.find(b'\x01vorbis') + 12)[0]
    i = blob.rfind(b'OggS')
    gran = struct.unpack_from('<q', blob, i + 6)[0]
    return gran / rate
