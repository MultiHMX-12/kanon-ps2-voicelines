"""Build PS2 Best replacement voices for the Steam PAKs.

Output (same layout idea as upstream textbox-files/<n>/parts-done):
  <out>/ps2/{voice,voice1,sysvoice}-done/<steam entry name>     non-Shiori lines Steam re-recorded
  <out>/shiori/{voice,voice1,sysvoice}-done/<steam entry name>  Shiori (PS2 bank 2) lines
Lines where Steam already ships the PS2 audio (corr >= 0.8) are skipped.
"""
import sys, os, csv, subprocess
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
import rbb, lucapak

from config import W, GAME as _G
GAME = os.path.join(_G, 'voice')
PEAK = 10 ** (-0.3 / 20)
_banks = {}

def encode(job):
    f, local, dests = job
    if f not in _banks:
        _banks[f] = rbb.RBB(os.path.join(W, 'ps2iso', 'VOICE', f'VOICE{f:X}.RBB'))
    pcm = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'vag', '-i', '-', '-af',
                          'aresample=44100:resampler=soxr:precision=28', '-f', 's16le', '-'],
                         input=rbb.to_vag(_banks[f].raw(local)), capture_output=True, check=True).stdout
    a = np.frombuffer(pcm, np.int16).astype(np.float64)
    pk = np.abs(a).max() or 1
    a = np.clip(np.round(a * (PEAK * 32767 / pk)), -32768, 32767).astype('<i2').tobytes()
    first = dests[0]
    os.makedirs(os.path.dirname(first), exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', '44100', '-ac', '1', '-i', '-',
                    '-c:a', 'libvorbis', '-q:a', '6', '-f', 'ogg', first], input=a, check=True)
    data = open(first, 'rb').read()
    for d in dests[1:]:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        open(d, 'wb').write(data)
    return len(dests)

def main(out):
    corr = {r['steam_id']: float(r['corr']) for r in csv.DictReader(open(os.path.join(W, 'compare.tsv')), delimiter='\t')}
    sysnames = set(lucapak.read(os.path.join(GAME, 'SYSVOICE.PAK'))['names'])
    jobs, seen = {}, set()
    for r in csv.DictReader(open(os.path.join(W, 'map.tsv'), encoding='utf-8'), delimiter='\t'):
        sid = r['steam_id']
        if r['ps2_file'] == '' or sid in seen: continue
        seen.add(sid)
        f, local = int(r['ps2_file']), int(r['ps2_local'])
        set_ = 'shiori' if f == 2 else 'ps2'
        if set_ == 'ps2' and corr[sid] >= 0.8: continue   # Steam already uses the PS2 take
        dests = [os.path.join(out, set_, r['pak'].lower() + '-done', r['name'])]
        if 'voicetest_' + r['name'] in sysnames:
            dests.append(os.path.join(out, set_, 'sysvoice-done', 'voicetest_' + r['name']))
        jobs.setdefault((f, local), []).extend(dests)
    todo = [(f, l, d) for (f, l), d in jobs.items()]
    n = 0
    with Pool(os.cpu_count()) as p:
        for i, k in enumerate(p.imap_unordered(encode, todo, chunksize=8)):
            n += k
            if i % 500 == 0: print(i, len(todo), flush=True)
    print('wrote', n, 'files from', len(todo), 'PS2 voices')

if __name__ == '__main__':
    main(sys.argv[1])
