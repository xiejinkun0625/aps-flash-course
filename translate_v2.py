# -*- coding: utf-8 -*-
"""逐句翻译：把每一条中文字幕翻成对应的英文，保证 en/cn 严格一一对应。
输出 en_cache_v2.json（可断点续传），并保证每次落盘是原子写。
"""
import os, json, re, time, random, threading, io, sys
import urllib.parse, urllib.request

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'en_cache_v2.json')
DATA = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))

def has_cn(s):
    return bool(re.search(r'[\u4e00-\u9fff]', s or ''))

cns = []
for c in DATA['courses']:
    for l in c['lectures']:
        for u in l['units']:
            cn = u['cn'].strip()
            if cn and has_cn(cn):
                cns.append(cn)
uniq = list(dict.fromkeys(cns))

cache = {}
if os.path.exists(CACHE):
    try:
        cache = json.load(open(CACHE, encoding='utf-8'))
    except Exception:
        cache = {}
todo = [s for s in uniq if s not in cache or has_cn(cache[s]) or not cache[s].strip()]
print(f'总计 {len(uniq)} 句，已译 {len(uniq)-len(todo)}，待译 {len(todo)}', flush=True)

lock = threading.Lock()
counter = {'ok': 0}

def save():
    tmp = CACHE + '.tmp'
    json.dump(cache, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, CACHE)

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    r = urllib.request.urlopen(req, timeout=15)
    return json.loads(r.read().decode('utf-8'))

def translate(text):
    q = urllib.parse.quote(text)
    url = ('https://translate.googleapis.com/translate_a/single'
           f'?client=gtx&sl=zh-CN&tl=en&dt=t&q={q}')
    backoff = [1.5, 4, 9, 20, 45]
    for i, wait in enumerate([0] + backoff):
        if wait:
            time.sleep(wait * random.uniform(.8, 1.3))
        try:
            d = fetch(url)
            out = ''.join(seg[0] for seg in d[0] if seg and seg[0])
            out = out.strip()
            if out and not has_cn(out):
                return out
        except Exception as e:
            code = getattr(e, 'code', None)
            if i == len(backoff) and code != 429:
                raise
    # 兜底：chrome 端点
    try:
        d = fetch('https://translate.googleapis.com/translate_a/single'
                  f'?client=chrome&sl=zh-CN&tl=en&dt=t&q={q}')
        out = ''.join(seg[0] for seg in d[0] if seg and seg[0]).strip()
        if out and not has_cn(out):
            return out
    except Exception:
        pass
    return None

from concurrent.futures import ThreadPoolExecutor

def work(s):
    en = translate(s)
    if en:
        with lock:
            cache[s] = en
            counter['ok'] += 1
            if counter['ok'] % 25 == 0:
                save()
                print(f"  {counter['ok']}/{len(todo)} 例：{s[:14]} → {en[:60]}", flush=True)
    else:
        print('  跳过（多轮重试失败）:', s[:30], flush=True)

# 并发 2：实测 3 并发容易触发 429，2 并发单条约 1.2s
with ThreadPoolExecutor(max_workers=2) as ex:
    list(ex.map(lambda s: (time.sleep(random.uniform(0, .3)), work(s)), todo))

save()
print(f'完成：已缓存 {len(cache)} 条，本轮新增 {counter["ok"]} 条', flush=True)
