# -*- coding: utf-8 -*-
"""构建 v2 双语数据：每句英文都是它自己那句中文的译文（严格一一对应）。

- 正课 unit：en = 逐句译文（缓存），只有代码/公式片段（无中文）才沿用原文
- 导览/总结：改为"中文一句 ↔ 英文一句"，不再整段共用同一句中文
- 顺带把课程名、讲标题、essence、问题列表也逐条译出
产出：final_bilingual_v2.json + v2_change_report.json（哪些讲需要重新合成音频）
"""
import os, json, re, sys, io, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_F = os.path.join(HERE, 'en_cache_v2.json')
OLD = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))
cache = json.load(open(CACHE_F, encoding='utf-8'))
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')


def has_cn(s):
    return bool(re.search(r'[\u4e00-\u9fff]', s or ''))


def split_cn(t):
    t = (t or '').strip()
    if not t:
        return []
    return [p.strip() for p in re.split(r'(?<=[。！？!?；;])', t) if p.strip()]


def api(text):
    q = urllib.parse.quote(text.replace('\n', ' '))
    url = ('https://translate.googleapis.com/translate_a/single'
           f'?client=gtx&sl=zh-CN&tl=en&dt=t&q={q}')
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    d = json.loads(urllib.request.urlopen(req, timeout=25).read().decode('utf-8'))
    return ''.join(seg[0] for seg in d[0] if seg and isinstance(seg[0], str)).strip()


def translate_batch(items):
    text = '\n'.join(items)
    for attempt in range(3):
        if attempt:
            time.sleep([0, 1.5, 5][attempt])
        try:
            out = api(text)
        except Exception:
            continue
        lines = [x.strip() for x in out.split('\n')]
        if len(lines) == len(items):
            res = {a: b for a, b in zip(items, lines) if b and not has_cn(b)}
            if len(res) == len(items):
                return res
    res = {}
    for s in items:
        try:
            b = api(s)
            if b and not has_cn(b):
                res[s] = b
        except Exception:
            pass
    return res


# ---------- 1. 收集还需要翻译的句子 ----------
need = set()
for c in OLD['courses']:
    for typ in ('guide', 'recap'):
        for s in split_cn(c.get(f'{typ}_cn')):
            if s not in cache and has_cn(s):
                need.add(s)
    for q in c.get('questions', []):
        q = (q or '').strip()
        if q and has_cn(q) and q not in cache:
            need.add(q)
    ess = (c.get('essence') or '').strip()
    if ess and has_cn(ess) and ess not in cache:
        need.add(ess)
    for l in c['lectures']:
        t = (l.get('title_cn') or '').strip()
        if t and has_cn(t) and t not in cache:
            need.add(t)
        for u in l['units']:
            cn = (u.get('cn') or '').strip()
            if cn and has_cn(cn) and cn not in cache:
                need.add(cn)

need = [s for s in need if len(s) > 1]
print('缓存未覆盖的句子（由 translate_extra.py 处理）', len(need), flush=True)
if need:
    import txlib
    batches = [need[i:i + 8] for i in range(0, len(need), 8)]
    got = {}
    def w(b):
        got.update(txlib.batch(b))
        if len(got) % 80 < 8:
            print('  ', len(got), '/', len(need), flush=True)
    with ThreadPoolExecutor(max_workers=5) as ex:
        list(ex.map(w, batches))
    cache.update(got)
    tmp = CACHE_F + '.tmp'
    json.dump(cache, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, CACHE_F)
    print('  补译成功', len(got), '/', len(need), flush=True)


def en(cn, fallback=''):
    cn = (cn or '').strip()
    if not cn:
        return fallback
    if not has_cn(cn):
        return cn            # 代码/公式片段，本身即英文
    return cache.get(cn) or fallback or cn


# ---------- 2. 重建结构 ----------
changed = []
courses = []
for ci, c in enumerate(OLD['courses']):
    lectures = []
    for li, l in enumerate(c['lectures']):
        units = []
        for u in l['units']:
            cn = (u.get('cn') or '').strip()
            new_en = en(cn, u.get('en') or '')
            units.append({'en': new_en, 'cn': cn, 'section': u.get('section')})
        diff = sum(1 for a, b in zip(l['units'], units)
                   if (a.get('en') or '').strip().lower() != (b['en'] or '').strip().lower())
        if diff:
            changed.append({'key': f'{ci}_{li}', 'course': c['name'],
                            'title': l.get('title_cn'), 'changed': diff, 'total': len(units)})
        lectures.append({'title_cn': l['title_cn'], 'title_en': en(l['title_cn'], l.get('title_en') or ''),
                         'units': units})

    def build_flow(cn_text, tag):
        us = []
        for s in split_cn(cn_text):
            us.append({'en': en(s), 'cn': s, 'section': tag})
        return us

    g_units = build_flow(c['guide_cn'], 'guide')
    r_units = build_flow(c['recap_cn'], 'recap')
    courses.append({
        'name': c['name'], 'short': c['short'], 'folder': c['folder'],
        'essence': c['essence'], 'essence_en': en(c['essence'], c.get('essence_en') or ''),
        'questions': c['questions'],
        'questions_en': [en(q) for q in c['questions']],
        'guide_cn': c['guide_cn'], 'guide_en': ' '.join(u['en'] for u in g_units),
        'recap_cn': c['recap_cn'], 'recap_en': ' '.join(u['en'] for u in r_units),
        'guide_units': g_units,
        'recap_units': r_units,
        'lectures': lectures,
    })

out = os.path.join(HERE, 'final_bilingual_v2.json')
json.dump({'courses': courses}, open(out, 'w', encoding='utf-8'),
          ensure_ascii=False, separators=(',', ':'))
json.dump(changed, open(os.path.join(HERE, 'v2_change_report.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)

n_units = sum(len(l['units']) for c in courses for l in c['lectures'])
n_cn_left = sum(1 for c in courses for l in c['lectures'] for u in l['units'] if has_cn(u['en']))
print('写出', out, '%.1f KB' % (os.path.getsize(out) / 1024))
print('课程', len(courses), '讲', sum(len(c['lectures']) for c in courses), '句', n_units)
print('英文位残留中文的句数', n_cn_left)
print('需要重新合成音频的讲数', len(changed), '/', sum(len(c['lectures']) for c in courses))
print('导览句', sum(len(c['guide_units']) for c in courses), '总结句', sum(len(c['recap_units']) for c in courses))
