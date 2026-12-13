# -*- coding: utf-8 -*-
"""合并 en_data.json + en_audio_meta.json -> bilingual_data.json。
每讲 doc = [{en,cn,section,start,end}]，英文主文+中文小字幕逐句对齐。
音频用 en_audio/，无音频讲 start/end 为 null。
"""
import os, json, re

HERE = os.path.dirname(__file__)
en = json.load(open(os.path.join(HERE, 'en_data.json'), encoding='utf-8'))
amp = os.path.join(HERE, 'en_audio_meta.json')
ameta = json.load(open(amp, encoding='utf-8')) if os.path.exists(amp) else {'items': {}}
items = ameta.get('items', {})

def split_en(text):
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+', text or '') if s.strip()]

def split_cn(text):
    return [s.strip() for s in re.split(r'(?<=[。！？])', text or '') if s.strip()]

courses = []
for ci, c in enumerate(en['courses']):
    n = len(c['cards'])
    audios = {}
    for ki in range(n+2):
        card = c['cards'][ki-1] if 1 <= ki <= n else None
        # 构造 doc：(en, cn, section)
        if ki == 0:
            ens, cns = split_en(c['guide_en']), split_cn(c['guide_cn'])
            base = [(e, '', 'guide') for e in ens]
        elif ki == n+1:
            ens, cns = split_en(c['recap_en']), split_cn(c['recap_cn'])
            base = [(e, '', 'recap') for e in ens]
        else:
            base = [(card['hook_en'], card['hook_cn'], 'hook')]
            base += [(e, cn, 'body') for e, cn in zip(card['sents_en'], card['sents_cn'])]
            base += [(p['en'], p['cn'], 'points') for p in card['points']]
            base.append((card['outro_en'], card['outro_cn'], 'outro'))
        a = items.get(f'{ci}_{ki}')
        if a:
            # 音频用TTS的英文句；中文按比例对应
            sents = a['sents']
            doc = []
            for i, s in enumerate(sents):
                frac = i/max(1,len(sents))
                di = min(len(base)-1, int(frac*len(base)))
                cn = base[di][1] if base else ''
                sec = s.get('section') or (base[di][2] if base else 'body')
                doc.append({'en': s['en'], 'cn': cn, 'section': sec,
                            'start': s['start'], 'end': s['end']})
            audios[str(ki)] = {'file': a['audio'], 'duration': a['duration'], 'doc': doc}
        else:
            audios[str(ki)] = None
    courses.append({
        'name': c['name'], 'short': c['short'], 'folder': c['folder'],
        'essence': c['essence'], 'essence_en': c['essence_en'],
        'questions': c['questions'], 'questions_en': c['questions_en'],
        'titles': [x['title_en'] for x in c['cards']],
        'titles_cn': [x['title'] for x in c['cards']],
        'audio': audios,
    })

out = os.path.join(HERE, 'bilingual_data.json')
json.dump({'voice': ameta.get('voice',''), 'courses': courses},
          open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('写出', out, '%.1f KB' % (os.path.getsize(out)/1024))
print('音频覆盖', sum(1 for c in courses for k in c['audio'] if c['audio'][k]), '/', sum(len(c['audio']) for c in courses))
