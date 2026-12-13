# -*- coding: utf-8 -*-
"""重新合成音频 v2：只重做"英文文本变了"的讲，以及全部导览/总结。

合成后立刻用 align_units 把句子边界精确挂到字幕单位上（保留原始 bounds 便于复用）。
"""
import os, json, asyncio, sys, io, re
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
import edge_tts
HERE = os.path.dirname(os.path.abspath(__file__))
from align_units import align_units

AUD = os.path.join(HERE, 'en_audio')
os.makedirs(AUD, exist_ok=True)
DATA = json.load(open(os.path.join(HERE, 'final_bilingual_v2.json'), encoding='utf-8'))
CHG = json.load(open(os.path.join(HERE, 'v2_change_report.json'), encoding='utf-8'))
MP = os.path.join(HERE, 'final_audio_meta.json')
META = json.load(open(MP, encoding='utf-8'))
VOICE = META.get('voice') or 'en-US-AriaNeural'
RATE = META.get('rate') or '-8%'
items = META['items']

TERM = ('.', '!', '?', ':', ';', '。', '！', '？')


def join_text(units):
    out = []
    for u in units:
        t = (u.get('en') or '').strip()
        if not t:
            continue
        if not re.search(r'[A-Za-z]', t):
            continue
        if not t.endswith(TERM):
            t += '.'
        out.append(t)
    return ' '.join(out)


async def synth(units, path):
    text = join_text(units)
    if not text:
        return None
    comm = edge_tts.Communicate(text, VOICE, rate=RATE)
    bounds = []
    with open(path, 'wb') as f:
        async for ch in comm.stream():
            if ch['type'] == 'audio':
                f.write(ch['data'])
            elif ch['type'] == 'SentenceBoundary':
                bounds.append({'start': round(ch['offset'] / 1e7, 3),
                               'end': round((ch['offset'] + ch['duration']) / 1e7, 3),
                               'text': ch['text'].strip()})
    if not bounds:
        return None
    return {'audio': os.path.basename(path),
            'duration': round(max(b['end'] for b in bounds), 2),
            'bounds': bounds}


tasks = []
for t in CHG:
    ci, li = (int(x) for x in t['key'].split('_'))
    c = DATA['courses'][ci]
    tasks.append((t['key'], c['lectures'][li]['units'], f'{ci:02d}_{li:02d}.mp3', 'lecture'))
for ci, c in enumerate(DATA['courses']):
    tasks.append((f'{ci}_guide', c['guide_units'], f'{ci:02d}_guide.mp3', 'guide'))
    tasks.append((f'{ci}_recap', c['recap_units'], f'{ci:02d}_recap.mp3', 'recap'))

print(f'待合成 {len(tasks)} 条（重做讲 {len(CHG)} + 导览/总结 64）| {VOICE} {RATE}', flush=True)

sem = asyncio.Semaphore(6)
done = [0]
fail = []


def save():
    tmp = MP + '.tmp'
    json.dump(META, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, MP)


async def one(key, units, name, kind):
    async with sem:
        path = os.path.join(AUD, name)
        try:
            r = await asyncio.wait_for(synth(units, path), timeout=300)
        except Exception as e:
            print(f'  失败 {key}: {type(e).__name__} {e}', flush=True)
            fail.append(key)
            return
        if not r:
            fail.append(key)
            return
        doc, rep = align_units(r['bounds'], units)
        r['doc'] = doc
        r['align_miss'] = rep['miss']
        items[key] = r
        done[0] += 1
        if done[0] % 10 == 0 or done[0] == len(tasks):
            save()
            print(f'  {done[0]}/{len(tasks)} {key} {r["duration"]}s 句{len(doc)}/{len(units)} 未定位{rep["miss"]}', flush=True)


async def main():
    await asyncio.gather(*[one(*t) for t in tasks])
    save()
    print('完成：总条目', len(items), '失败', len(fail), fail[:5], flush=True)

asyncio.run(main())
