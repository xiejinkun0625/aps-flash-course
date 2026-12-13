# -*- coding: utf-8 -*-
"""从 APS 中文版题库 + 英文版课程文档构建游戏题库 game_data.json（只读源，生成新文件）"""
import os, re, json, glob, random, collections
from docx import Document
from docx.oxml.ns import qn

random.seed(42)
BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
CN = os.path.join(BASE, '中文版', 'quiz_data.json')
EN_ROOT = os.path.join(BASE, '英文版')
OUT = os.path.join(os.path.dirname(__file__), 'game_data.json')

# ---------- 1. 中文知识点 ----------
src = json.load(open(CN, encoding='utf-8'))
courses = src['courses']
knowledge = []
for ci, c in enumerate(courses):
    for ii, it in enumerate(c['items']):
        leaf = (it.get('leaf') or '').strip()
        branch = (it.get('branch') or '').strip()
        label = leaf or branch
        ans = (it.get('a') or '').strip()
        if not label or not ans:
            continue
        # 题干：给答案摘要，选对应知识点
        txt = re.sub(r'（[^）]*）|\([^)]*\)', '', ans)
        txt = re.sub(r'\s+', ' ', txt).strip()
        stem = txt[:78] + ('…' if len(txt) > 78 else '')
        knowledge.append({
            'id': 'k%04d' % len(knowledge),
            'course': c['name'], 'folder': c['folder'],
            'branch': branch, 'leaf': leaf, 'label': label,
            'stem': stem, 'correct': label, 'full': ans,
            'path': it.get('q', ''),
            'type': it.get('type', ''),
        })

# ---------- 2. 中英术语对 ----------
TERM_RE = re.compile(r'^(.*?[\u4e00-\u9fff）\)】])\s+([A-Za-z][A-Za-z0-9\'’\-/&(),.+\s]*)$')
terms_map = {}
for c in courses:
    for it in c['items']:
        for key in ('branch_full', 'leaf_full'):
            v = (it.get(key) or '').strip()
            if not v: continue
            m = TERM_RE.match(v)
            if not m: continue
            cn, en = m.group(1).strip(), re.sub(r'\s+', ' ', m.group(2)).strip()
            if len(cn) < 2 or len(en) < 2 or len(en) > 55: continue
            k = cn.lower() + '|' + en.lower()
            if k not in terms_map:
                terms_map[k] = {'id': 't%04d' % len(terms_map), 'cn': cn, 'en': en,
                                'course': c['name'], 'folder': c['folder']}
terms = list(terms_map.values())

# ---------- 3. 英文数值填空 ----------
NUM = re.compile(r'\b\d+(?:\.\d+)?\b')
en_files = []
for rel in sorted(glob.glob(os.path.join(EN_ROOT, '**', '*.docx'), recursive=True)):
    r = os.path.relpath(rel, EN_ROOT).replace('\\', '/')
    if r.startswith('_英文工具') or r.startswith('_英文课程备份'): continue
    if not os.path.isdir(os.path.join(EN_ROOT, os.path.dirname(r))): continue
    en_files.append((r, rel))

cloze = []
course_nums = collections.defaultdict(set)
for rel, path in en_files:
    d = Document(path)
    for p in d.paragraphs:
        if any(c.tag in (qn('m:oMath'), qn('m:oMathPara')) for c in p._p): continue
        if '├──' in p.text or '└──' in p.text: continue
        course_nums[rel].update(NUM.findall(p.text))

for rel, path in en_files:
    d = Document(path)
    cname = os.path.splitext(os.path.basename(rel))[0]
    folder = os.path.dirname(rel) or '根目录'
    seen = set()
    for p in d.paragraphs:
        if any(c.tag in (qn('m:oMath'), qn('m:oMathPara')) for c in p._p): continue
        if '├──' in p.text or '└──' in p.text: continue
        for s in re.split(r'(?<=[.!?])\s+', re.sub(r'\s+', ' ', p.text)):
            s = s.strip()
            if not (35 <= len(s) <= 230): continue
            if re.match(r'^[IVXLCDM]+\.\s', s): continue
            found = NUM.findall(s)
            if not found: continue
            # 跳过纯编号/年份型
            cand = [x for x in found if not re.fullmatch(r'(19|20)\d{2}', x)]
            if not cand: continue
            ans = cand[0]
            if ans in ('1','2','3','0'): continue
            m = NUM.search(s, s.find(ans))
            if not m: continue
            before, after = s[:m.start()], s[m.end():]
            if len(before) < 12 or len(after) < 8: continue
            key = before[-40:] + ans + after[:40]
            if key in seen: continue
            seen.add(key)
            pool = [x for x in course_nums[rel] if x != ans and x not in ('1','2','3','0')]
            if len(pool) < 3: continue
            distract = random.sample(pool, 3)
            opts = [ans] + distract
            random.shuffle(opts)
            cloze.append({
                'id': 'c%04d' % len(cloze), 'course': cname, 'folder': folder,
                'before': before[-150:], 'after': after[:150],
                'answer': ans, 'options': opts,
                'full': before + '[' + ans + ']' + after,
            })

# ---------- 4. 输出 ----------
by_course = collections.defaultdict(lambda: {'knowledge': 0, 'terms': 0, 'cloze': 0})
for x in knowledge: by_course[x['course']]['knowledge'] += 1
for x in terms: by_course[x['course']]['terms'] += 1
for x in cloze: by_course[x['course']]['cloze'] += 1

out = {
    'meta': {
        'source_cn': '中文版/quiz_data.json',
        'source_en': '英文版/（48 份课程 docx）',
        'n_knowledge': len(knowledge), 'n_terms': len(terms), 'n_cloze': len(cloze),
        'n_courses': len(courses),
        'folders': sorted(set(c['folder'] for c in courses)),
    },
    'courses': [{'name': c['name'], 'folder': c['folder'], **by_course[c['name']]} for c in courses],
    'knowledge': knowledge,
    'terms': terms,
    'cloze': cloze,
}
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('写出', OUT)
print('大小 %.1f KB' % (os.path.getsize(OUT)/1024))
print('知识点', len(knowledge), '| 中英术语', len(terms), '| 数值填空', len(cloze), '| 课程', len(courses))
print('\n各分类填空数:', collections.Counter(x['folder'] for x in cloze))
print('\n样例填空:')
for x in cloze[:3]:
    print(' ', x['course'], '|', x['before'][-60:], '[', x['answer'], ']', x['after'][:60], '| 选项', x['options'])
