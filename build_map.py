"""Map Steam voice ids -> PS2 Best voice (RBB file, local index) by script text."""
import sys, os, re, unicodedata, bisect, difflib, collections, json
sys.path.insert(0, os.path.dirname(__file__))
from steamscript import messages
from ps2script import texts
import lucapak, rbb, oggdur

from config import W, GAME

FIX = {'來': '栞'}  # cp932 decode quirk in the PS2 font table
def norm(s):
    s = re.sub(r'\$/.*?\$\]', '', s)          # steam ruby reading
    s = re.sub(r'\$A\(\d+\)', '', s)
    s = s.replace('$N', '祐一').replace('$C', '相沢')
    s = unicodedata.normalize('NFKC', s)
    s = re.sub(r'\$[a-zA-Z\[\]]', '', s)
    s = re.sub(r'^0', '', s)
    for a, b in FIX.items(): s = s.replace(a, b)
    s = re.sub(r'\([ぁ-ゖァ-ヺー]+\)', '', s)  # PS2 inline readings
    m = re.match(r'^(?:【(.*?)】|@(.*?)@)', s)
    spk = (m.group(1) or m.group(2)) if m else None
    if m: s = s[m.end():]
    body = ''.join(c for c in s if c.isalnum())
    return spk, body

GENERIC = {None, '少女', '女の子', '声', '女生徒', '女子生徒', '男子生徒', '女性', '男'}
BANK = {'名雪': 0, 'あゆ': 1, '栞': 2, '舞': 3, '真琴': 4, '秋子': 5, '香里': 6,
        '佐祐理': 7, '天野': 8, '北川': 9, '久瀬': 10}
def compat(a, b):
    return a == b or a in GENERIC or b in GENERIC

def ok(s, p):
    """Can steam line s plausibly use PS2 line p's voice?"""
    if s['spk'] in BANK and p['file'] != '' and p['file'] != BANK[s['spk']]:
        return False
    if s['spk'] is None:          # untagged: often Yuuichi (PSP) - be strict
        return p['spk'] is None or same(s, p)
    return compat(s['spk'], p['spk'])

def load():
    names = {}
    for pak in ('VOICE', 'VOICE1'):
        p = lucapak.read(os.path.join(GAME, 'voice', pak + '.PAK'))
        for i, n in enumerate(p['names']):
            names[p['idstart'] + i] = (pak, n)
    st = []
    for s in sorted(os.listdir(os.path.join(W, 'steam_script'))):
        if s.startswith(('seen', 'event')):
            for m in messages(os.path.join(W, 'steam_script', s)):
                if m['b']:
                    spk, body = norm(m['jp'])
                    st.append(dict(scr=s, b=m['b'], spk=spk, body=body, jp=m['jp'],
                                   pak=names[m['b']][0], name=names[m['b']][1]))
    ps = []
    for t in texts(os.path.join(W, 'ps2iso', 'SCRIPT.PAK')):
        if t['file'] < 12:  # 12 = narration
            spk, body = norm(t['text'])
            voiced = 0 < t['idx'] < 120000
            bank = t['idx'] // 10000 if voiced else ''
            ps.append(dict(file=bank, local=t['idx'] - bank * 10000 if voiced else '',
                           spk=spk, body=body, jp=t['text'], pos=t['pos']))
    banks = {}
    for p in ps:
        p['dur'] = None
        if p['file'] != '':
            f = p['file']
            if f not in banks:
                banks[f] = rbb.RBB(os.path.join(W, 'ps2iso', 'VOICE', f'VOICE{f:X}.RBB'))
            p['dur'] = rbb.nsamples(banks[f].raw(p['local'])) / 48000
    paks = {}
    for s in st:
        if s['pak'] not in paks:
            paks[s['pak']] = (lucapak.read(os.path.join(GAME, 'voice', s['pak'] + '.PAK')),
                              open(os.path.join(GAME, 'voice', s['pak'] + '.PAK'), 'rb'))
        meta, fh = paks[s['pak']]
        o, n = meta['entries'][s['b'] - meta['idstart']]
        fh.seek(o)
        s['dur'] = oggdur.duration(fh.read(n))
    return st, ps

def same(s, p):
    return p['dur'] is not None and abs(s['dur'] - p['dur']) < 0.02

def main():
    st, ps = load()
    byb = collections.defaultdict(list)
    for i, p in enumerate(ps): byb[p['body']].append(i)
    res = [None] * len(st)
    # pass 1: unique exact body matches
    for i, s in enumerate(st):
        if s['spk'] == '祐一': continue
        c = [k for k in byb.get(s['body'], []) if ok(s, ps[k])]
        if len(c) == 1: res[i] = (c[0], 'exact')
    # pass 2: ambiguous exact -> nearest to neighbours' PS2 positions
    def anchors(i):
        lo = next((res[j][0] for j in range(i - 1, max(-1, i - 40), -1) if res[j]), None)
        hi = next((res[j][0] for j in range(i + 1, min(len(st), i + 40)) if res[j]), None)
        return lo, hi
    for i, s in enumerate(st):
        c = [k for k in byb.get(s['body'], []) if ok(s, ps[k])]
        if res[i] or len(c) < 2 or s['spk'] == '祐一': continue
        lo, hi = anchors(i)
        ref = lo if lo is not None else hi
        if ref is None: continue
        inside = [k for k in c if (lo is None or k > lo) and (hi is None or k < hi)] or c
        ident = [k for k in inside if same(s, ps[k])]
        pool = ident or inside
        res[i] = (min(pool, key=lambda k: abs(k - ref)), 'exact-ctx')
    # pass 3: fuzzy within neighbour window, same speaker preferred
    for i, s in enumerate(st):
        if res[i] or s['spk'] == '祐一' or not s['body']: continue
        lo, hi = anchors(i)
        a = (lo or 0) - 5; b = (hi if hi is not None else len(ps)) + 5
        a = max(a, 0); b = min(b, len(ps))
        if b - a > 400: a, b = max(0, (lo or hi or 0) - 200), min(len(ps), (lo or hi or 0) + 200)
        best = (0, None)
        for k in range(a, b):
            if not ok(s, ps[k]): continue
            r = difflib.SequenceMatcher(None, s['body'], ps[k]['body']).ratio()
            if r > best[0]: best = (r, k)
        if best[1] is not None and best[0] >= 0.5:
            p = ps[best[1]]

            need = 0.8 if s['spk'] is None else (0.5 if s['spk'] == p['spk'] else 0.6)
            if best[0] < need: continue
            res[i] = (best[1], f'fuzzy{best[0]:.2f}')
    out = os.path.join(W, 'map.tsv')
    used = collections.Counter(r[0] for r in res if r and ps[r[0]]['file'] != '')
    with open(out, 'w', encoding='utf-8') as f:
        f.write('steam_id\tpak\tname\tscript\tspeaker\tps2_file\tps2_local\tmatch\taudio\tsteam_jp\tps2_jp\n')
        for s, r in zip(st, res):
            p = ps[r[0]] if r else None
            f.write('\t'.join(map(str, [s['b'], s['pak'], s['name'], s['scr'], s['spk'],
                    p['file'] if p else '', p['local'] if p else '', r[1] if r else 'none',
                    ('same' if same(s, p) else f"diff{p['dur'] / s['dur']:.2f}") if p and p['dur'] else '',
                    s['jp'], p['jp'] if p else ''])) + '\n')
    unv = sum(1 for r in res if r and ps[r[0]]['file'] == '')
    print('matched to PS2-unvoiced lines:', unv)
    print('audio:', collections.Counter(('shiori' if s['spk'] == '栞' else 'other', same(s, ps[r[0]]))
          for s, r in zip(st, res) if r and ps[r[0]]['dur']))
    kinds = collections.Counter((r[1][:5] if r else 'none') for r in res)
    nonyu = [r for s, r in zip(st, res) if s['spk'] != '祐一']
    print('steam voiced', len(st), 'non-yuuichi', len(nonyu), kinds)
    print('non-yuuichi unmatched', sum(1 for r in nonyu if not r))
    print('ps2 lines reused >1:', sum(1 for v in used.values() if v > 1), 'ps2 voiced unused:',
          sum(1 for p in ps if p['file'] != '') - len(used))

if __name__ == '__main__':
    main()
