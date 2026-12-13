# -*- coding: utf-8 -*-
"""合并 lecture_data.json + audio_meta.json -> player_data.json（提词器播放器数据）。
语音尚未生成的讲，audio 为 null，前端降级到浏览器朗读。"""
import os, json

HERE = os.path.dirname(__file__)
lec = json.load(open(os.path.join(HERE, 'lecture_data.json'), encoding='utf-8'))
ameta_path = os.path.join(HERE, 'audio_meta.json')
ameta = json.load(open(ameta_path, encoding='utf-8')) if os.path.exists(ameta_path) else {'items': {}}
items = ameta.get('items', {})

for ci, c in enumerate(lec['courses']):
    n = len(c['cards'])
    for ki in range(n + 2):
        key = f'{ci}_{ki}'
        a = items.get(key)
        c.setdefault('audio', {})[str(ki)] = ({
            'file': a['audio'], 'duration': a['duration'], 'sents': a['sents']
        } if a else None)

out = os.path.join(HERE, 'player_data.json')
json.dump({'voice': ameta.get('voice', ''), 'rate': ameta.get('rate', ''),
           'courses': lec['courses']}, open(out, 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))
print('写出', out, '%.1f KB' % (os.path.getsize(out)/1024))
total = sum(len(c['cards'])+2 for c in lec['courses'])
have = sum(1 for c in lec['courses'] for k in c['audio'] if c['audio'][k])
print('音频覆盖 %d / %d' % (have, total))
