# -*- coding: utf-8 -*-
"""polish_questions.py —— 导览卡片英文表达优化。

依据 _APS英文内容.pdf「APS 英文常见问答」的 E/M/H 三档考官问法，
把中式英语的预习问题改成完整考官问句；课程一句话介绍改用人工精校英文稿 opening。
只影响 info-card 显示，不改动逐句字幕与音频。
"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(HERE, 'final_bilingual_v3.json')
D = json.load(open(F, encoding='utf-8'))
E = {x['name']: x for x in json.load(open(os.path.join(HERE, 'en_from_docx.json'), encoding='utf-8'))['courses']}
V2 = {c['name']: c.get('questions_en') or []
      for c in json.load(open(os.path.join(HERE, 'final_bilingual_v2.json'), encoding='utf-8'))['courses']}


def examiner(q):
    """轻量规范化为 _APS英文内容 的 E/M 档直接考官问句（保持简单、语法正确）。"""
    s = (q or '').strip().rstrip('?？').strip()
    # 中式 "How to ..." → 完整问句
    m = re.match(r'^How to (.+)$', s, re.I)
    if m:
        return 'How would you ' + m.group(1)[0].lower() + m.group(1)[1:] + '?'
    # 对比类统一为材料里的标准问法
    m = re.match(r'^What is the (?:difference|relationship) between (.+?) and (.+?)\??$', s, re.I)
    if m:
        return f'What are the main differences between {m.group(1)} and {m.group(2)}?'
    if re.search(r'\bdifference between\b', s, re.I):
        return s.replace('What is the difference between', 'What are the main differences between').rstrip('?') + '?'
    if 'declared type first' in s:
        return 'Why does a variable have to declare its type first?'
    return s + ('?' if not s.endswith('?') else '')


changed_q = changed_e = 0
for c in D['courses']:
    qs = V2.get(c['name']) or c.get('questions_en') or []
    new = []
    for q in qs:
        x = examiner(q)
        if x:
            changed_q += 1
        new.append(x or q)
    c['questions_en'] = new

    e = E.get(c['name'])
    if e and e.get('opening'):
        op = re.sub(r'\s+', ' ', e['opening']).strip()
        sents = re.split(r'(?<=[.!?])\s+', op)
        pick = ''
        for s in sents:
            if not pick:
                pick = s
            elif len(pick) < 90:
                pick += ' ' + s
            else:
                break
        if 30 < len(pick) <= 240:
            c['essence_en'] = pick
            changed_e += 1

json.dump(D, open(F, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('改写考官问法', changed_q, '条 | 替换课程介绍', changed_e, '门')
for c in D['courses'][:2] + D['courses'][11:12]:
    print(' ', c['name'], '\n   Q:', c['questions_en'], '\n   E:', c['essence_en'][:170])
