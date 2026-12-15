# -*- coding: utf-8 -*-
"""按 APS 框架从人工精校英文稿(en_from_docx.json)抽取「六要点/应用/对比」增强句，
英译中后按讲次挂到各课程，输出 aps_enrich.json。

框架依据：
- 辅导材料 v1.0.1「复习标准」：专业课每个概念覆盖 公式/字母/图像/图像细节/参数变化/计算应用
- 第三次面辅纪要：补现实应用案例、串联课程关系、英文口语化简单句
- 第一次面辅纪要：缩写/常数/数值/范围/边界 必须能解释、越界影响
- _APS英文内容.pdf：英文答题话术（structure / formula / graph / applications / advantage / limitation）
"""
import json, os, re, time, random, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0 Safari/537.36')


def api(text, sl, tl):
    q = urllib.parse.quote(text)
    url = ('https://translate.googleapis.com/translate_a/single'
           f'?client=gtx&sl={sl}&tl={tl}&dt=t&q={q}')
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    d = json.loads(urllib.request.urlopen(req, timeout=20).read().decode('utf-8'))
    return ''.join(seg[0] for seg in d[0] if seg and isinstance(seg[0], str)).strip()


def en2cn_batch(items):
    text = '\n'.join(x.replace('\n', ' ') for x in items)
    for attempt in range(3):
        if attempt:
            time.sleep([0, 1.5, 5][attempt] * random.uniform(.8, 1.2))
        try:
            out = api(text, 'en', 'zh-CN')
        except Exception:
            continue
        lines = [x.strip() for x in out.split('\n')]
        if len(lines) == len(items) and all(lines):
            return {a: b for a, b in zip(items, lines)}
    res = {}
    for s in items:
        for a in range(3):
            try:
                b = api(s, 'en', 'zh-CN')
                if b:
                    res[s] = b
                    break
            except Exception:
                time.sleep(1.5)
        time.sleep(.2)
    return res


# ---------- 六要点分类打分 ----------
LETTER = re.compile(r'\b(is|are|stands for|means|denotes|refers to) (the|a|an|my|our) |'
                    r'\b[A-Za-z_]+ is the \b|\bis the (weight|bias|mean|input|output|slope|intercept|number|probability|chance|value|index|kernel|sample|label|center|width|constant)\b', re.I)
GRAPH = re.compile(r'\b(curve|graph|axis|inflection|bell-shaped|S-shaped|S shape|coordinate|plot|diagram|area under|symmetric|peak|slope of the curve)\b', re.I)
CHANGE = re.compile(r'\b(gets bigger|gets smaller|gets steeper|gets closer|when .* (larger|smaller|bigger|higher|lower)|increases|decreases|too (large|small|high|low)|threshold|exceed|overflow|explodes|vanish|boundary|out of range|if .* is too|the larger .* the |the higher .* the )', re.I)
CALC = re.compile(r'\b(example|suppose|we collect|first,? we|then we|for every sample|take the|let us|assume|is a full example|typical)\b', re.I) 
APPLY = re.compile(r'\b(in AI|in practice|typical|scene|is used in|used for|used to|application|real-world|face unlock|self-driving|medical|project|system|in my thesis|in the course design|recommend|sentiment|detection|predicting|recogniz|classif|we collect|first,? we|then we|is a full example|for example|suppose|example of)\b', re.I)
COMPARE = re.compile(r'\b(advantage|limitation|disadvantage|but |while |compared|more suitable|simple, but|better than|worse|trade-off|only .* but|on the other hand|instead of|rather than)\b', re.I)


def kind_of(p):
    score = {
        'letter': len(LETTER.findall(p)) * 2 + (2 if re.search(r'\b(is|are)\b.*\b(is|are)\b', p) else 0),
        'graph': len(GRAPH.findall(p)) * 3,
        'change': len(CHANGE.findall(p)) * 3,
        'calc': len(CALC.findall(p)) * 2 + (1 if re.search(r'\d', p) else 0),
        'apply': len(APPLY.findall(p)) * 3,
        'compare': len(COMPARE.findall(p)) * 2,
    }
    k = max(score, key=score.get)
    return k if score[k] > 0 else 'detail'


def clean_en(p):
    p = re.sub(r'\s+', ' ', (p or '')).strip()
    # 纯公式行不念（口述用文字描述），跳过
    if len(p) < 25 or re.fullmatch(r'[\w\d\s\-\+\*/\(\)\[\]=\.,;:\^]+', p) and not re.search(r'\b(the|is|are|we|this|it|when|for)\b', p, re.I):
        return None
    if not re.search(r'[a-zA-Z]{3}', p):
        return None
    return p


def main():
    D = json.load(open(os.path.join(HERE, 'final_bilingual_v2.json'), encoding='utf-8'))
    E = json.load(open(os.path.join(HERE, 'en_from_docx.json'), encoding='utf-8'))
    EM = {x['name']: x for x in E['courses']}
    PB = json.load(open(os.path.join(HERE, 'course_playbook.json'), encoding='utf-8'))

    picked = []   # (ci, li, slot, en)
    meta = {}
    for ci, c in enumerate(D['courses']):
        e = EM.get(c['name'])
        if not e:
            continue
        nodes = e['nodes']
        # 每门课的全部候选段，按 六要点 / 应用 / 对比 分池
        pools = {'six': [], 'apply': [], 'compare': [], 'detail': []}
        for n in nodes:
            for p in n['paras']:
                p = clean_en(p)
                if not p:
                    continue
                k = kind_of(p)
                if k == 'apply':
                    pools['apply'].append((n['title'], p))
                elif k == 'compare':
                    pools['compare'].append((n['title'], p))
                elif k in ('letter', 'graph', 'change', 'calc'):
                    pools['six'].append((n['title'], p, k))
                else:
                    pools['detail'].append((n['title'], p))
        # opening 里的「In AI / In practice」句 → 跨课串联
        op = re.sub(r'\s+', ' ', e.get('opening') or '')
        for s in re.split(r'(?<=[.!?])\s+', op):
            if len(s) > 45 and (APPLY.search(s) or re.search(r'\bIn AI\b', s)):
                pools['compare'].append(('Course link', s.strip()))
        meta[c['name']] = {k: len(v) for k, v in pools.items()}

        nlec = len(c['lectures'])
        for li in range(nlec):
            # 讲次 i 对应思维导图第 i 个节点（循环），从该节点优先取
            node = nodes[li % len(nodes)]['title'] if nodes else ''
            def take(pool, prefer_node=True, consume=True):
                cand = [x for x in pool if (x[0] == node)] if prefer_node else []
                cand = cand or list(pool)
                if not cand:
                    return None
                # 按讲次错开，避免同一句被多讲复用；用稳定轮换
                x = cand[(li * 3 + ci * 2) % len(cand)]
                if consume:
                    try:
                        pool.remove(x)
                    except ValueError:
                        pass
                return x[1]          # 统一取句子（six 池为三元组，其余为二元组）

            # 跨课/专业体系联系句（opening 里的 In AI / In practice）优先给 outro
            linkcand = [x for x in pools['compare'] if x[0] == 'Course link']
            a = take(pools['six']) or take(pools['detail'])
            b = take(pools['apply']) or take(pools['six'], consume=False) or take(pools['detail'])
            d = ((linkcand[(li + ci) % len(linkcand)][1] if linkcand else None)
                 or take(pools['compare']) or take(pools['apply'], consume=False)
                 or take(pools['detail']))
            for slot, val in (('six', a), ('apply', b), ('link', d)):
                if val and val not in [p[3] for p in picked if p[0] == ci and p[1] == li]:
                    picked.append((ci, li, slot, val))

    print('候选池统计：', json.dumps(meta, ensure_ascii=False)[:600])
    print('抽取增强句', len(picked), '条，开始英译中…', flush=True)
    ens = list(dict.fromkeys(x[3] for x in picked))
    batches = [ens[i:i + 8] for i in range(0, len(ens), 8)]
    cnmap = {}
    def w(b):
        cnmap.update(en2cn_batch(b))
    with ThreadPoolExecutor(max_workers=5) as ex:
        list(ex.map(w, batches))
    print('  译出', len(cnmap), '/', len(ens), flush=True)

    out = {}
    for ci, li, slot, en in picked:
        cn = cnmap.get(en, '')
        if not cn:
            continue
        cn = re.sub(r'\s+', '', cn)
        # 中文里残留英文专名/缩写没关系（APS 术语保留英文缩写是材料要求）
        out.setdefault(f'{ci}_{li}', []).append({'slot': slot, 'en': en, 'cn': cn})
    json.dump(out, open(os.path.join(HERE, 'aps_enrich.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('输出 aps_enrich.json：覆盖', len(out), '讲', flush=True)
    k = '11_0'
    for x in out.get(k, []):
        print(' ', x['slot'], '|', x['cn'][:70], '||', x['en'][:100])


if __name__ == '__main__':
    main()
