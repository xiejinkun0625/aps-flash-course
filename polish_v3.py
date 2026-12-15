# -*- coding: utf-8 -*-
"""polish_v3.py —— 按 APS 面辅框架把刷课内容改写成「考生向考官讲述」的表达。

诊断出的差距（对照 3794 句 v2 数据）：
  元话语 389 句 / 同讲近似重复 365 句 / points 复述 body 378 处
  图像描述 1.2% / 参数与边界 0.9% / 应用案例 5.8%

改造后每讲四层（对应材料框架）：
  hook   → 课程结构定位 + Why（"这门课的第N部分是…"，呼应 _APS英文内容 的 explain the structure）
  body   → What + 六要点：原文去网课口吻，末尾注入「公式/字母/图像/参数变化/数值算例」
  points → 具体应用案例（替换掉原来复述 body 的句子）
  outro  → 跨课联系 / 对比与适用条件（第三次面辅「串联课程关系」+ 第三类提问「对比」）
"""
import json, os, re, difflib, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from txlib import batch as cn2en_batch

CACHE_F = os.path.join(HERE, 'en_cache_v2.json')
V2 = os.path.join(HERE, 'final_bilingual_v2.json')
OUT = os.path.join(HERE, 'final_bilingual_v3.json')
ENRICH = os.path.join(HERE, 'aps_enrich.json')

# ---------- 中文表达改写规则 ----------
META_HOOK = [
    re.compile(r'^接下来看第(\d+)个要点[：:](.+?)。先弄明白它解决什么问题，再记住怎么做。$'),
    re.compile(r'^那么，(?:写一个)?(.+?)又是怎么回事[？?]这一条把它拆开讲清楚。$'),
]
META_OUTRO = re.compile(r'^这一条把「.+?」讲透了。记住这个结论，我们接着看下一个要点。$')
META_BODY = [
    (re.compile(r'^接下来'), ''),
    (re.compile(r'^那么，'), ''),
    (re.compile(r'^这一条把'), '这一部分是'),
    (re.compile(r'讲透了'), '讲清楚'),
    (re.compile(r'我们接着看下一个要点'), ''),
    (re.compile(r'听的时候跟着主线走，'), ''),
    (re.compile(r'遇到数字和公式我会单独点出来'), '数字和公式我会单独说明'),
]
# 明显的机翻/网课腔在中文层的清理
BAD_CN = [
    (re.compile(r'先弄明白它解决什么问题，再记住怎么做'), '先说它解决什么问题，再说怎么做'),
    (re.compile(r'又是怎么回事[？?]'), '是什么意思。'),
]


def clean_cn(s, section):
    s = (s or '').strip()
    for a, b in META_BODY:
        s = a.sub(b, s)
    for a, b in BAD_CN:
        s = a.sub(b, s)
    s = re.sub(r'\s+', '', s)
    return s


def short(t, n=42):
    t = re.sub(r'[「」『』]', '', t or '').strip('。？?！! ,，')
    if len(t) > n:
        t = re.split(r'[，,、；;]', t)[0][:n]
    return t


def hook_pair(li, title, title_en):
    """考生口吻的课程结构定位 + Why（直接采用 _APS英文内容.pdf 的答题话术）。"""
    cn = (f'这门课可以分成几个主要部分，第{li + 1}部分是其中一个知识点。'
          '我先说它解决什么问题，再说它的原理和应用。')
    en = (f'This course has several main parts. In part {li + 1}, I studied one knowledge point. '
          'I will explain its purpose, its principle and its application.')
    return cn, en


def expand_enrich(x, section):
    """把精校稿的长段切成「英文一句 ↔ 中文一句」的短句，便于背诵且严格逐句对应。"""
    en = re.sub(r'\s+', ' ', x['en']).strip()
    cn = x['cn'].strip()
    es = [s.strip() for s in re.split(r'(?<=[.!?])\s+', en) if s.strip()]
    cs = [s.strip() for s in re.split(r'(?<=[。！？])', cn) if s.strip()]
    pairs = None
    if len(es) >= 2 and len(es) == len(cs):
        pairs = list(zip(cs, es))
    elif len(es) >= 2 and len(cs) > len(es):
        g = []
        for i, e in enumerate(es):
            a, b = round(i * len(cs) / len(es)), round((i + 1) * len(cs) / len(es))
            g.append((''.join(cs[a:b]), e))
        if all(a for a, _ in g) and max(len(a) for a, _ in g) < 130:
            pairs = g
    if not pairs:
        pairs = [(cn, en)]
    return [{'cn': a, 'en': b, 'section': section, '_fixed': True}
            for a, b in pairs if a and b and len(a) > 1]


def similar(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio()


def main():
    D = json.load(open(V2, encoding='utf-8'))
    EN = json.load(open(ENRICH, encoding='utf-8')) if os.path.exists(ENRICH) else {}
    cache = json.load(open(CACHE_F, encoding='utf-8'))
    PB = json.load(open(os.path.join(HERE, 'course_playbook.json'), encoding='utf-8'))

    stats = {'hook': 0, 'outro': 0, 'points_replaced': 0, 'dup_dropped': 0,
             'six_added': 0, 'apply_added': 0, 'link_added': 0, 'kept': 0}
    new_cn = set()   # 需要新译的中文
    for ci, c in enumerate(D['courses']):
        cname = c['name']
        for li, lec in enumerate(c['lectures']):
            us = lec['units']
            enrich = EN.get(f'{ci}_{li}', [])
            get = lambda slot: next((x for x in enrich if x['slot'] == slot), None)
            six, apply_, link = get('six'), get('apply'), get('link')

            body = [u for u in us if u['section'] == 'body']
            pts = [u for u in us if u['section'] == 'points']
            hook = next((u for u in us if u['section'] == 'hook'), None)
            outro = next((u for u in us if u['section'] == 'outro'), None)

            # --- 1. hook：结构定位 ---
            title = lec.get('title_cn', '')
            if hook:
                hc, he = hook_pair(li, title, lec.get('title_en', ''))
                hook['cn'], hook['en'] = hc, he
                hook['_fixed'] = True
                stats['hook'] += 1

            # --- 2. body：去元话语、去同讲重复，末尾注入六要点 ---
            seen = []
            nb = []
            for u in body:
                s = clean_cn(u['cn'], 'body')
                if not s or len(s) < 4:
                    stats['dup_dropped'] += 1
                    continue
                if any(similar(s, x) >= 0.82 for x in seen):
                    stats['dup_dropped'] += 1
                    continue
                if s != u['cn']:
                    new_cn.add(s)
                u['cn'] = s
                u.pop('en', None)      # 统一在最后按中文重取英文
                seen.append(s)
                nb.append(u)
            if six:
                ex = expand_enrich(six, 'body')
                nb.extend(ex)
                stats['six_added'] += len(ex)
            else:
                stats['kept'] += 0

            # --- 3. points：替换为应用案例（原来多为 body 复述） ---
            np_ = []
            for u in pts:
                s = clean_cn(u['cn'], 'points')
                if any(similar(s, x) >= 0.70 for x in seen):
                    stats['points_replaced'] += 1
                    continue
                if s != u['cn']:
                    new_cn.add(s)
                u['cn'] = s
                u.pop('en', None)
                np_.append(u)
            if apply_:
                ex = expand_enrich(apply_, 'points')
                np_.extend(ex)
                stats['apply_added'] += len(ex)
            if not np_:
                # 至少给一条板书要点：从 body 里挑含数字/术语的一句
                cand = next((x for x in nb if re.search(r'\d', x['cn'])), nb[0] if nb else None)
                if cand:
                    np_.append({'cn': cand['cn'], 'en': '', 'section': 'points'})

            # --- 4. outro：跨课联系 / 对比与适用条件 ---
            no = []
            if link:
                ex = expand_enrich(link, 'outro')
                no.extend(ex)
                stats['link_added'] += len(ex)
            elif outro:
                s = clean_cn(outro['cn'], 'outro')
                if not META_OUTRO.match(outro['cn'] or ''):
                    no.append({'cn': s, 'section': 'outro'})
                    if s != outro['cn']:
                        new_cn.add(s)
            if not no:
                rec = PB.get(cname, {}).get('recap', '')
                tail = re.split(r'[。]', rec)[-2] if '。' in rec else rec[:60]
                no.append({'cn': f'这部分与后面的内容是连着的：{tail}。', 'section': 'outro'})
            if outro:
                stats['outro'] += 1

            lec['units'] = ([hook] if hook else []) + nb + np_ + no

    # ---------- 导览 / 总结：去元话语、去引号碎片 ----------
    def rebuild_flow(cn_text, sec):
        s = (cn_text or '').strip()
        s = s.replace('听的时候跟着主线走，', '')
        s = s.replace('遇到数字和公式我会单独点出来', '数字和公式我会单独说明')
        # 问句列表在导览卡片里已单独展示，正文不重复列举，避免引号碎片
        s = re.sub(r'围绕.+?等几个问题，都是这门课会回答的。',
                   '围绕几个核心问题展开，都是这门课要回答的。', s)
        s = re.sub(r'[「」『』]|/  /|//', '', s)
        parts = [x.strip() for x in re.split(r'(?<=[。！？])', s) if x.strip()]
        parts = [p for p in parts if len(p) > 3 and re.search(r'[\u4e00-\u9fff]', p)]
        return [{'cn': p, 'en': '', 'section': sec} for p in parts]

    for c in D['courses']:
        c['guide_units'] = rebuild_flow(c['guide_cn'], 'guide')
        c['recap_units'] = rebuild_flow(c['recap_cn'], 'recap')
        c['guide_cn'] = ''.join(x['cn'] for x in c['guide_units'])
        c['recap_cn'] = ''.join(x['cn'] for x in c['recap_units'])

    # ---------- 英文：缓存复用 + 新增批量翻译 ----------
    all_units = []
    for c in D['courses']:
        all_units += c['guide_units'] + c['recap_units']
        for l in c['lectures']:
            all_units += l['units']
    todo = [u for u in all_units if not u.get('_fixed')]
    missing = list(dict.fromkeys(u['cn'] for u in todo if u['cn'] not in cache))
    print('总句', len(all_units), '| 精校英文固定', len(all_units) - len(todo),
          '| 需新译', len(missing), flush=True)
    if missing:
        bs = [missing[i:i + 8] for i in range(0, len(missing), 8)]
        got = {}
        def w(b):
            got.update(cn2en_batch(b))
        with ThreadPoolExecutor(max_workers=5) as ex:
            list(ex.map(w, bs))
        cache.update(got)
        print('  译出', len(got), '/', len(missing), flush=True)
        tmp = CACHE_F + '.tmp'
        json.dump(cache, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, CACHE_F)

    # 英文 APS 话术后编辑
    FIX = [
        (re.compile(r"^Next,? let'?s look at "), 'In this part, we studied '),
        (re.compile(r"^Next,? "), ''),
        (re.compile(r"^So,? "), ''),
        (re.compile(r"^Well,? "), ''),
        (re.compile(r"\bThis article explains thoroughly\b"), 'This part explains'),
        (re.compile(r"\bRemember this conclusion\b"), 'This is the conclusion'),
        (re.compile(r"\bWhen listening, follow the main line\b"), 'The course follows one main line'),
        (re.compile(r"\blet'?s move on to the next point\b"), 'we move to the next part'),
        (re.compile(r"\bFirst figure out what problem it solves\b"), 'The main purpose is to solve a problem'),
        (re.compile(r"\binstead of the guest\b"), 'directly'),
    ]
    for u in todo:
        e = cache.get(u['cn'], '')
        if not e:
            e = u.get('en', '')
        for a, b in FIX:
            e = a.sub(b, e)
        u['en'] = re.sub(r'\s+', ' ', e).strip()
    for u in all_units:
        u.pop('_fixed', None)

    json.dump(D, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('改写统计', stats, flush=True)
    print('输出', OUT, os.path.getsize(OUT), 'bytes', flush=True)

    # 覆盖率校验
    tot = dup = meta = 0
    cov = {'图像': 0, '参数边界': 0, '应用': 0, '数字': 0, '缩写': 0}
    P = {'图像': r'图像|曲线|坐标轴|钟形|横轴|纵轴|拐点|面积|图形',
         '参数边界': r'变大|变小|增大|减小|越界|边界|超过|阈值|溢出|上限|越大|越高',
         '应用': r'应用|实际|例如|比如|项目|系统|场景|案例|用于|检测|识别',
         '数字': r'\d', '缩写': r'[A-Z]{2,}'}
    for c in D['courses']:
        for l in c['lectures']:
            us = l['units']; prev = ''
            for u in us:
                tot += 1; cn = u['cn']
                if prev and similar(cn, prev) >= 0.82: dup += 1
                prev = cn
                if any(p in cn for p in ['接下来看第', '记住这个结论', '讲透了', '这一条把', '听的时候']): meta += 1
                for k, pat in P.items():
                    if re.search(pat, u.get('en', '') if k == '缩写' else cn): cov[k] += 1
    print('校验：总句', tot, '| 相邻近似重复', dup, '| 元话语', meta)
    print('覆盖率', {k: f'{v/tot*100:.1f}%' for k, v in cov.items()})


if __name__ == '__main__':
    main()
