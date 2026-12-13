# -*- coding: utf-8 -*-
"""补齐导览/总结/标题/问题/essence 等零散句子的译文（带日志，可断点续传）。"""
import os, json, re, sys, io, time
from concurrent.futures import ThreadPoolExecutor
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
import txlib

CACHE_F = os.path.join(HERE, 'en_cache_v2.json')
OLD = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))
cache = json.load(open(CACHE_F, encoding='utf-8'))


def split_cn(t):
    t = (t or '').strip()
    if not t:
        return []
    return [p.strip() for p in re.split(r'(?<=[。！？!?；;])', t) if p.strip()]


need = set()
for c in OLD['courses']:
    for typ in ('guide', 'recap'):
        for s in split_cn(c.get(f'{typ}_cn')):
            if s not in cache and txlib.has_cn(s):
                need.add(s)
    for q in c.get('questions', []):
        q = (q or '').strip()
        if q and txlib.has_cn(q) and q not in cache:
            need.add(q)
    ess = (c.get('essence') or '').strip()
    if ess and txlib.has_cn(ess) and ess not in cache:
        need.add(ess)
    for l in c['lectures']:
        t = (l.get('title_cn') or '').strip()
        if t and txlib.has_cn(t) and t not in cache:
            need.add(t)
        for u in l['units']:
            cn = (u.get('cn') or '').strip()
            if cn and txlib.has_cn(cn) and cn not in cache:
                need.add(cn)

need = sorted(s for s in need if len(s) > 1)
print('待补译', len(need), flush=True)
batches = [need[i:i + 8] for i in range(0, len(need), 8)]


def save():
    tmp = CACHE_F + '.tmp'
    json.dump(cache, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, CACHE_F)


cnt = {'ok': 0}


def work(b):
    r = txlib.batch(b)
    cache.update(r)
    cnt['ok'] += len(r)
    if cnt['ok'] % 80 < 8:
        save()
        print(f"  {cnt['ok']}/{len(need)} 例：{b[0][:18]} → {r.get(b[0], '(未译)')[:50]}", flush=True)


with ThreadPoolExecutor(max_workers=5) as ex:
    list(ex.map(work, batches))
save()
print(f'补译完成 {cnt["ok"]}/{len(need)}，缓存共 {len(cache)} 条', flush=True)
