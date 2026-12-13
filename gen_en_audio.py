# -*- coding: utf-8 -*-
"""为英文讲稿生成英语音频 + 逐句时间戳。
读 en_data.json，拼接每讲的英文句子，整段 TTS，抓 SentenceBoundary。
输出 en_audio/<key>.mp3 + en_audio_meta.json。
中文小字幕按句序对应（en_cn_pairs.json）。
用法：
  gen_en_audio.py --voice en-US-ChristopherNeural --demo
  gen_en_audio.py --voice en-US-ChristopherNeural
"""
import os, re, json, asyncio, argparse, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import edge_tts

HERE = os.path.dirname(__file__)
AUD = os.path.join(HERE, 'en_audio')
os.makedirs(AUD, exist_ok=True)
DATA = json.load(open(os.path.join(HERE, 'en_data.json'), encoding='utf-8'))
RATE = '-8%'

def norm(s):
    return re.sub(r'\s+', ' ', s or '').strip()

def build_doc(ci, ki):
    """返回 [(en句, cn句, section)]"""
    c = DATA['courses'][ci]
    n = len(c['cards'])
    if ki == 0:
        return [(s, '', 'guide') for s in re.split(r'(?<=[.!?])\s+', c['guide_en']) if s.strip()]
    if ki == n + 1:
        return [(s, '', 'recap') for s in re.split(r'(?<=[.!?])\s+', c['recap_en']) if s.strip()]
    card = c['cards'][ki - 1]
    out = [(card['hook_en'], card['hook_cn'], 'hook')]
    for en, cn in zip(card['sents_en'], card['sents_cn']):
        out.append((en, cn, 'body'))
    for p in card['points']:
        out.append((p['en'], p['cn'], 'points'))
    out.append((card['outro_en'], card['outro_cn'], 'outro'))
    return out

async def synth(ci, ki, doc, voice):
    full = ' '.join(norm(en) for en, _, _ in doc if en)
    if not full:
        return None
    mp3 = os.path.join(AUD, f'{ci:02d}_{ki:02d}.mp3')
    comm = edge_tts.Communicate(full, voice, rate=RATE)
    bounds = []
    with open(mp3, 'wb') as f:
        async for ch in comm.stream():
            if ch['type'] == 'audio':
                f.write(ch['data'])
            elif ch['type'] == 'SentenceBoundary':
                bounds.append({'start': ch['offset']/1e7,
                               'end': (ch['offset']+ch['duration'])/1e7,
                               'text': norm(ch['text'])})
    if not bounds:
        return None
    # 边界句即展示句；中文按句序对应（边界数可能≠doc数，按比例取最近中文）
    sents = []
    for i, b in enumerate(bounds):
        frac = i / max(1, len(bounds))
        di = min(len(doc)-1, int(frac*len(doc)))
        cn = doc[di][1] if di < len(doc) else ''
        sec = doc[di][2] if di < len(doc) else 'body'
        sents.append({'en': b['text'], 'cn': cn, 'section': sec,
                      'start': round(b['start'], 3), 'end': round(b['end'], 3)})
    dur = max(b['end'] for b in bounds)
    return {'audio': f'{ci:02d}_{ki:02d}.mp3', 'duration': round(dur, 2), 'sents': sents}

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voice', default='en-US-ChristopherNeural')
    ap.add_argument('--demo', action='store_true')
    ap.add_argument('--concurrency', type=int, default=6)
    args = ap.parse_args()

    mp = os.path.join(HERE, 'en_audio_meta.json')
    meta = json.load(open(mp, encoding='utf-8')).get('items', {}) if os.path.exists(mp) else {}
    tasks = []
    for ci, c in enumerate(DATA['courses']):
        n = len(c['cards'])
        for ki in range(n+2):
            if args.demo and not (ci == 11 and ki == 3):
                continue
            key = f'{ci}_{ki}'
            f = os.path.join(AUD, f'{ci:02d}_{ki:02d}.mp3')
            if key in meta and os.path.exists(f) and os.path.getsize(f) > 2000:
                continue
            tasks.append((ci, ki))
    print(f'待生成 {len(tasks)} 条（已有 {len(meta)}）| {args.voice}', flush=True)
    sem = asyncio.Semaphore(args.concurrency)
    done = [0]
    async def one(ci, ki):
        async with sem:
            doc = build_doc(ci, ki)
            try:
                r = await asyncio.wait_for(synth(ci, ki, doc, args.voice), timeout=90)
            except Exception as e:
                print(f'  失败 {ci}_{ki}: {e}', flush=True); return
            if r: meta[f'{ci}_{ki}'] = r
            done[0] += 1
            if done[0] % 10 == 0 or done[0] == len(tasks):
                print(f'  {done[0]}/{len(tasks)}', flush=True)
                json.dump({'voice': args.voice, 'rate': RATE, 'items': meta},
                          open(mp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    await asyncio.gather(*[one(ci, ki) for ci, ki in tasks])
    json.dump({'voice': args.voice, 'rate': RATE, 'items': meta},
              open(mp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('写出', mp, '条目', len(meta), flush=True)

asyncio.run(main())
