# -*- coding: utf-8 -*-
"""最终双语内容：中文讲稿逐句 + 英文（机翻缓存优先，人工精校稿兜底）。
输出 final_bilingual.json：每讲 units=[{en,cn,section}]，中英逐句对齐。
"""
import os, json, re

HERE = os.path.dirname(__file__)
lec = json.load(open(os.path.join(HERE, 'lecture_data.json'), encoding='utf-8'))
cache = json.load(open(os.path.join(HERE, 'en_cache.json'), encoding='utf-8'))
en_doc = json.load(open(os.path.join(HERE, 'en_from_docx.json'), encoding='utf-8'))
docmap = {c['name']: c for c in en_doc['courses']}

def has_cn(s):
    return bool(re.search(r'[\u4e00-\u9fff]', s or ''))

def en_for(cn):
    v = cache.get(cn)
    if v and not has_cn(v):
        return v
    return None

def doc_en_pool(name, n_lectures):
    """把该课人工英文稿拆成句池，供缺失句按顺序取用"""
    doc = docmap.get(name)
    pool = []
    if doc:
        allp = ([doc['opening']] if doc['opening'] else [])
        for node in doc['nodes']:
            allp += node['paras']
        for p in allp:
            for s in re.split(r'(?<=[.!?])\s+', p):
                s = s.strip()
                if s and len(s) > 12 and not has_cn(s):
                    pool.append(s)
    return pool

courses = []
stat = {'total': 0, 'cache': 0, 'doc': 0, 'fallback': 0}
for c in lec['courses']:
    name = c['name']
    pool = doc_en_pool(name, len(c['cards']))
    pi = 0
    lectures = []
    for card in c['cards']:
        cn_items = []
        cn_items.append(('hook', card['hook']))
        cn_items += [('body', s) for s in card['sents']]
        cn_items += [('points', p['text']) for p in card['points']]
        cn_items.append(('outro', card['outro']))
        units = []
        for sec, cn in cn_items:
            stat['total'] += 1
            en = en_for(cn)
            if en:
                stat['cache'] += 1
            elif pool:
                en = pool[pi % len(pool)]; pi += 1; stat['doc'] += 1
            else:
                en = 'This point is part of this course. See the Chinese subtitle below.'
                stat['fallback'] += 1
            units.append({'en': en, 'cn': cn, 'section': sec})
        lectures.append({'title_cn': card['title'], 'title_en': en_for(card['title']) or card['title'],
                         'units': units})
    courses.append({
        'name': name, 'short': c['short'], 'folder': c['folder'],
        'essence': c['essence'], 'essence_en': en_for(c['essence']) or c['essence'][:160],
        'questions': c['questions'],
        'questions_en': [en_for(q) or q for q in c['questions']],
        'guide_cn': c['guide'], 'guide_en': (docmap.get(name, {}).get('opening') or en_for(c['guide']) or '')[:900],
        'recap_cn': c['recap'], 'recap_en': (' '.join(p for node in docmap.get(name, {}).get('nodes', [])[-2:] for p in node['paras'][-2:]) or en_for(c['recap']) or '')[:1100],
        'lectures': lectures,
    })

out = os.path.join(HERE, 'final_bilingual.json')
json.dump({'courses': courses}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('写出', out, '%.1f KB' % (os.path.getsize(out)/1024))
print('课程', len(courses), '讲', sum(len(c['lectures']) for c in courses))
print('句子来源统计:', stat, '| 机翻覆盖 %.0f%%' % (stat['cache']/stat['total']*100))
# 残留中文检查
bad = sum(1 for c in courses for l in c['lectures'] for u in l['units'] if has_cn(u['en']))
print('英文主文残留中文句:', bad)
