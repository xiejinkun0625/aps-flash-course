# -*- coding: utf-8 -*-
"""逐句翻译 v3：换行分隔批量提交（每次 8 句）+ 5 并发 + 断点续传。

目标：每条中文字幕都有自己独立、语义对应的英文，不再用无关英文稿顶替。
输出 en_cache_v2.json：{中文句: 英文句}
"""
import os, json, re, time, random, threading, io, sys
import urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'en_cache_v2.json')
DATA = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')
BATCH = 8


def has_cn(s):
    return bool(re.search(r'[\u4e00-\u9fff]', s or ''))


def collect():
    out = []
    for c in DATA['courses']:
        for l in c['lectures']:
            for u in l['units']:
                out.append(u['cn'])
        for typ in ('guide', 'recap'):
            t = (c.get(f'{typ}_cn') or '').strip()
            if t:
                out += [p.strip() for p in re.split(r'(?<=[。！？!?；;，,、：:])', t) if p.strip()]
    seen = {}
    for s in out:
        s = (s or '').strip().replace('\n', ' ')
        if s and has_cn(s):
            seen.setdefault(s, None)
    return list(seen)


def api(text):
    q = urllib.parse.quote(text)
    url = ('https://translate.googleapis.com/translate_a/single'
           f'?client=gtx&sl=zh-CN&tl=en&dt=t&q={q}')
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    d = json.loads(urllib.request.urlopen(req, timeout=25).read().decode('utf-8'))
    return ''.join(seg[0] for seg in d[0] if seg and seg and isinstance(seg[0], str))


def translate_batch(items):
    """批量翻译；返回 {cn: en}，失败项不在结果里。"""
    text = '\n'.join(items)
    for attempt in range(4):
        if attempt:
            time.sleep([0, 1.5, 5, 15][attempt] * random.uniform(.8, 1.3))
        try:
            out = api(text)
        except Exception:
            continue
        lines = [x.strip() for x in out.split('\n')]
        # 末尾可能少一个换行，导致行数少 1
        if len(lines) < len(items):
            lines = [x.strip() for x in out.split('\n') if x.strip()]
        if len(lines) == len(items):
            res = {}
            for a, b in zip(items, lines):
                b = b.strip()
                if b and not has_cn(b):
                    res[a] = b
            if len(res) == len(items):
                return res
        # 行数对不上：逐条重试
        break
    res = {}
    for s in items:
        try:
            b = api(s).strip()
            if b and not has_cn(b):
                res[s] = b
        except Exception:
            pass
        time.sleep(random.uniform(.2, .5))
    return res


lock = threading.Lock()
counter = {'ok': 0, 'fail': 0}
cache = {}
if os.path.exists(CACHE):
    try:
        cache = json.load(open(CACHE, encoding='utf-8'))
    except Exception:
        cache = {}

uniq = collect()
todo = [s for s in uniq if s not in cache or not cache[s].strip() or has_cn(cache[s])]
print(f'总句 {len(uniq)}，已译 {len(uniq)-len(todo)}，待译 {len(todo)}', flush=True)


def save():
    tmp = CACHE + '.tmp'
    json.dump(cache, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    os.replace(tmp, CACHE)


batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]


def work(b):
    r = translate_batch(b)
    with lock:
        cache.update(r)
        counter['ok'] += len(r)
        counter['fail'] += len(b) - len(r)
        if counter['ok'] % 200 < BATCH:
            save()
            print(f"  {counter['ok']}/{len(todo)} 失败 {counter['fail']} 例：{b[0][:16]} → "
                  f"{r.get(b[0], '')[:56]}", flush=True)


with ThreadPoolExecutor(max_workers=5) as ex:
    list(ex.map(work, batches))

save()
print(f'完成：缓存 {len(cache)} 条，本轮成功 {counter["ok"]}，失败 {counter["fail"]}', flush=True)
