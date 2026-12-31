"""Waveform-compare each mapped Steam voice with its PS2 Best counterpart."""
import sys, os, subprocess, csv
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
import rbb

from config import W
SR = 16000
_banks = {}

def pcm(args, data=None):
    out = subprocess.run(['ffmpeg', '-v', 'error'] + args + ['-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         input=data, capture_output=True, check=True).stdout
    return np.frombuffer(out, np.int16).astype(np.float32)

def ps2_pcm(f, local):
    if f not in _banks:
        _banks[f] = rbb.RBB(os.path.join(W, 'ps2iso', 'VOICE', f'VOICE{f:X}.RBB'))
    return pcm(['-f', 'vag', '-i', '-'], rbb.to_vag(_banks[f].raw(local)))

def work(row):
    sid, pak, name, f, local = row
    a = ps2_pcm(int(f), int(local))
    b = pcm(['-i', os.path.join(W, 'steam_voice', pak, name)])
    n = min(len(a), len(b))
    if n < SR // 10:
        return sid, 0.0, 0.0
    N = 1 << (len(a) + len(b) - 1).bit_length()
    r = np.fft.irfft(np.fft.rfft(a, N) * np.conj(np.fft.rfft(b, N)), N)
    best = float(r.max() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
    gain = float(np.sqrt(np.mean(b ** 2) / max(np.mean(a ** 2), 1e-9)))
    return sid, best, gain

if __name__ == '__main__':
    rows, seen = [], set()
    for r in csv.DictReader(open(os.path.join(W, 'map.tsv'), encoding='utf-8'), delimiter='\t'):
        if r['ps2_file'] != '' and r['steam_id'] not in seen:
            seen.add(r['steam_id'])
            rows.append((r['steam_id'], r['pak'], r['name'], r['ps2_file'], r['ps2_local']))
    with Pool(os.cpu_count()) as p, open(os.path.join(W, 'compare.tsv'), 'w') as o:
        o.write('steam_id\tcorr\tgain\n')
        for i, (sid, c, g) in enumerate(p.imap(work, rows, chunksize=16)):
            o.write(f'{sid}\t{c:.3f}\t{g:.3f}\n')
            if i % 1000 == 0: print(i, len(rows), flush=True)
