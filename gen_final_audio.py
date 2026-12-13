# -*- coding: utf-8 -*-
"""为双语内容生成英语音频 + 逐句时间戳（与中文小字幕对齐）。
读 final_bilingual.json，输出 en_audio/<ci>_<li>.mp3 + final_audio_meta.json。
"""
import os, json, asyncio, argparse, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import edge_tts

HERE = os.path.dirname(__file__)
AUD = os.path.join(HERE, 'en_audio')
os.makedirs(AUD, exist_ok=True)
DATA = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))
RATE = '-8%'

async def synth(ci, li, units, voice):
    full = ' '.join(u['en'] for u in units if u.get('en'))
    if not full: return None
    mp3 = os.path.join(AUD, f'{ci:02d}_{li:02d}.mp3')
    comm = edge_tts.Communicate(full, voice, rate=RATE)
    bounds = []
    with open(mp3, 'wb') as f:
        async for ch in comm.stream():
            if ch['type'] == 'audio': f.write(ch['data'])
            elif ch['type'] == 'SentenceBoundary':
                bounds.append({'start': ch['offset']/1e7, 'end': (ch['offset']+ch['duration'])/1e7,
                               'text': ch['text'].strip()})
    if not bounds: return None
    # 用TTS边界句作展示句，中文按位置比例对应（避免字幕重复则按顺序推进）
    doc = []
    n = len(bounds)
    for i, b in enumerate(bounds):
        ui = round(i/max(1,n-1)*(len(units)-1)) if n > 1 else 0
        u = units[ui]
        doc.append({'en': b['text'], 'cn': u['cn'], 'section': u['section'],
                    'start': round(b['start'],3), 'end': round(b['end'],3)})
    dur = max(b['end'] for b in bounds)
    return {'audio': f'{ci:02d}_{li:02d}.mp3', 'duration': round(dur,2), 'doc': doc}

async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voice', default='en-US-AriaNeural')
    ap.add_argument('--concurrency', type=int, default=6)
    ap.add_argument('--course', type=int, default=-1)
    args = ap.parse_args()
    mp = os.path.join(HERE, 'final_audio_meta.json')
    meta = json.load(open(mp, encoding='utf-8')).get('items', {}) if os.path.exists(mp) else {}
    tasks = []
    for ci, c in enumerate(DATA['courses']):
        if args.course >= 0 and ci != args.course: continue
        for li, lec in enumerate(c['lectures']):
            key = f'{ci}_{li}'
            f = os.path.join(AUD, f'{ci:02d}_{li:02d}.mp3')
            if key in meta and os.path.exists(f) and os.path.getsize(f) > 2000: continue
            tasks.append((ci, li))
    print(f'待生成 {len(tasks)} 条（已有 {len(meta)}）| {args.voice}', flush=True)
    sem = asyncio.Semaphore(args.concurrency); done = [0]
    async def one(ci, li):
        async with sem:
            units = DATA['courses'][ci]['lectures'][li]['units']
            try: r = await asyncio.wait_for(synth(ci, li, units, args.voice), timeout=90)
            except Exception as e: print(f'  失败 {ci}_{li}: {e}', flush=True); return
            if r: meta[f'{ci}_{li}'] = r
            done[0] += 1
            if done[0] % 10 == 0 or done[0] == len(tasks):
                print(f'  {done[0]}/{len(tasks)}', flush=True)
                tmp = mp+'.tmp'
                json.dump({'voice': args.voice, 'rate': RATE, 'items': dict(meta)}, open(tmp,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
                os.replace(tmp, mp)
    await asyncio.gather(*[one(ci,li) for ci,li in tasks])
    json.dump({'voice': args.voice, 'rate': RATE, 'items': dict(meta)}, open(mp,'w',encoding='utf-8'), ensure_ascii=False, separators=(',',':'))
    print('写出', mp, '条目', len(meta), flush=True)

asyncio.run(main())
