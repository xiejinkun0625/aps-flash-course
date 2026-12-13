# -*- coding: utf-8 -*-
"""翻译小工具：换行分隔批量提交 + 逐条兜底。"""
import json, re, time, random, urllib.parse, urllib.request

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')


def has_cn(s):
    return bool(re.search(r'[\u4e00-\u9fff]', s or ''))


def api(text):
    q = urllib.parse.quote(text)
    url = ('https://translate.googleapis.com/translate_a/single'
           f'?client=gtx&sl=zh-CN&tl=en&dt=t&q={q}')
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    d = json.loads(urllib.request.urlopen(req, timeout=20).read().decode('utf-8'))
    return ''.join(seg[0] for seg in d[0] if seg and isinstance(seg[0], str)).strip()


def one(s):
    for attempt in range(3):
        if attempt:
            time.sleep([0, 1.2, 4][attempt])
        try:
            b = api(s).strip()
            if b and not has_cn(b):
                return b
        except Exception:
            continue
    return None


def batch(items):
    """返回 {cn: en}；行数不匹配时退回逐条。"""
    text = '\n'.join(x.replace('\n', ' ') for x in items)
    for attempt in range(3):
        if attempt:
            time.sleep([0, 1.5, 5][attempt] * random.uniform(.8, 1.2))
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
        b = one(s)
        if b:
            res[s] = b
        time.sleep(random.uniform(.15, .35))
    return res
