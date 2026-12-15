# -*- coding: utf-8 -*-
"""合并 final_bilingual_v3.json + final_audio_meta.json -> bilingual_player_data.json"""
import os, json, re
HERE = os.path.dirname(__file__)
b = json.load(open(os.path.join(HERE, 'final_bilingual_v3.json'), encoding='utf-8'))
mp = os.path.join(HERE, 'final_audio_meta.json')
am = json.load(open(mp, encoding='utf-8')) if os.path.exists(mp) else {'items': {}}
items = am.get('items', {})

LEAD = re.compile(r'^[」「』『"“”\'\s、，。]+')


def tidy(doc):
    """去掉中文句首多余的引号/标点（切句时残留）"""
    for d in doc:
        d['cn'] = LEAD.sub('', (d.get('cn') or '').strip())
    return doc

courses = []
for ci, c in enumerate(b['courses']):
    n = len(c['lectures'])
    lectures = []
    for li, lec in enumerate(c['lectures']):
        a = items.get(f'{ci}_{li}')
        lectures.append({
            'title_cn': lec['title_cn'], 'title_en': lec['title_en'],
            'audio': ({'file': a['audio'], 'duration': a['duration'], 'doc': tidy(a['doc'])} if a else None),
            'units': lec['units'],
        })
    # 导览/总结音频
    guide = items.get(f'{ci}_guide'); recap = items.get(f'{ci}_recap')
    courses.append({
        'name': c['name'], 'short': c['short'], 'folder': c['folder'],
        'essence': c['essence'], 'essence_en': c['essence_en'],
        'questions': c['questions'], 'questions_en': c['questions_en'],
        'guide_cn': c['guide_cn'],
        'guide_en': ' '.join(u['en'] for u in c['guide_units'] if u.get('en')),
        'recap_cn': c['recap_cn'],
        'recap_en': ' '.join(u['en'] for u in c['recap_units'] if u.get('en')),
        'guide_audio': ({'file': guide['audio'],'duration':guide['duration'],'doc':tidy(guide['doc'])} if guide else None),
        'recap_audio': ({'file': recap['audio'],'duration':recap['duration'],'doc':tidy(recap['doc'])} if recap else None),
        'lectures': lectures,
    })
out = os.path.join(HERE, 'bilingual_player_data.json')
json.dump({'voice': am.get('voice',''), 'courses': courses},
          open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('写出', out, '%.1f KB' % (os.path.getsize(out)/1024))
have = sum(1 for c in courses for l in c['lectures'] if l['audio'])
print('音频覆盖', have, '/', sum(len(c['lectures']) for c in courses))
