# -*- coding: utf-8 -*-
"""把 TTS 的句子边界（SentenceBoundary）精确映射回字幕单位（unit）。

根因：一次讲稿是 ' '.join(unit.en) 合成，TTS 会按标点自行切句，
边界条数 ≠ unit 条数，旧做法用"位置比例"分配中文，
导致多条英文共用同一句中文、或整段中文错位（用户所谓"中文放一坨"）。

做法：
1) 把 written = ' '.join(unit.en) 的每个 unit 记下字符区间；
2) 归一化（去掉空白与标点）后，把每条边界文本按顺序在 written 中"定位"，
   得到该边界覆盖的字符区间；
3) 以 (字符位置 → 时间) 为锚点做分段线性插值 T(char)；
4) 每个 unit 的起止时间 = T(unit 起始字符) / T(unit 末字符)。
这样 unit 与中文严格一一对应，且同一 unit 内多句英文不会被拆成多条中文。
"""
import re


def _norm_map(text, keep_apos=True):
    """返回 (归一化字符串, 归一化下标→原字符串下标 的映射表)"""
    out = []
    idx = []
    for i, ch in enumerate(text):
        c = ch.lower()
        if c.isalnum() or (keep_apos and c in "'’"):
            out.append(c)
            idx.append(i)
    return ''.join(out), idx


def _interp_time(anchors, x):
    """anchors=[(char_pos, time)] 已按 char_pos 升序；对 x 做分段线性插值/外推"""
    if not anchors:
        return 0.0
    if x <= anchors[0][0]:
        return anchors[0][1]
    if x >= anchors[-1][0]:
        # 尾部外推：用最后一段斜率
        if len(anchors) >= 2:
            (x0, t0), (x1, t1) = anchors[-2], anchors[-1]
            if x1 > x0:
                return t1 + (x - x1) * (t1 - t0) / (x1 - x0)
        return anchors[-1][1]
    lo, hi = 0, len(anchors) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if anchors[mid][0] <= x:
            lo = mid
        else:
            hi = mid
    (x0, t0), (x1, t1) = anchors[lo], anchors[hi]
    if x1 <= x0:
        return t1
    return t0 + (x - x0) * (t1 - t0) / (x1 - x0)


def align_units(bounds, units):
    """bounds: [{'text','start','end'}]  units: [{'en','cn','section'}]
    返回 (doc, report)：doc 与 units 等长、逐条对应。
    """
    written = ' '.join(u.get('en') or '' for u in units)
    ranges = []
    pos = 0
    for u in units:
        t = u.get('en') or ''
        ranges.append((pos, pos + len(t)))
        pos += len(t) + 1

    nw, nmap = _norm_map(written)
    anchors = []
    cursor = 0
    miss = 0
    spans = []           # (char_a, char_b, start, end)
    for b in bounds:
        nt, _ = _norm_map(b.get('text') or '')
        if not nt:
            continue
        j = nw.find(nt, cursor)
        if j < 0:                       # 兜底1：全串搜
            j = nw.find(nt)
        if j < 0:                       # 兜底2：用较长前缀定位
            for L in (max(10, len(nt) // 2), 10, 6):
                if len(nt) >= L:
                    j = nw.find(nt[:L], cursor)
                    if j >= 0:
                        nt = nt[:L]
                        break
        if j < 0:
            miss += 1
            continue
        a = nmap[j]
        bch = nmap[min(j + len(nt), len(nw)) - 1]
        cursor = j + len(nt)
        spans.append((a, bch, b['start'], b['end']))
        anchors.append((a, b['start']))
        anchors.append((bch, b['end']))

    if not anchors:
        # 完全无法定位：按时长均分，保证仍有时间轴
        total = bounds[-1]['end'] if bounds else 0
        n = max(1, len(units))
        return ([{'en': u.get('en'), 'cn': u.get('cn'), 'section': u.get('section'),
                  'start': round(total * i / n, 3), 'end': round(total * (i + 1) / n, 3)}
                 for i, u in enumerate(units)],
                {'miss': miss, 'anchors': 0})

    doc = []
    prev_start = -1.0
    for i, u in enumerate(units):
        s, e = ranges[i]
        st = _interp_time(anchors, s)
        en_t = _interp_time(anchors, e)
        if en_t <= st:
            en_t = st + 0.35
        if st < prev_start:             # 保证单调
            st = prev_start
        if en_t <= st:
            en_t = st + 0.3
        prev_start = st
        doc.append({'en': u.get('en'), 'cn': u.get('cn'), 'section': u.get('section'),
                    'start': round(st, 3), 'end': round(en_t, 3)})

    # 用下一条的起点收一下尾部，避免重叠
    for i in range(len(doc) - 1):
        if doc[i]['end'] > doc[i + 1]['start']:
            doc[i]['end'] = max(doc[i]['start'] + 0.25, doc[i + 1]['start'])
    return doc, {'miss': miss, 'anchors': len(anchors), 'spans': len(spans)}


if __name__ == '__main__':
    import os, json, sys, io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    HERE = os.path.dirname(os.path.abspath(__file__))
    DATA = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))
    META = json.load(open(os.path.join(HERE, 'final_audio_meta.json'), encoding='utf-8'))
    bad = 0
    tot_miss = 0
    for ci, c in enumerate(DATA['courses']):
        for li, lec in enumerate(c['lectures']):
            key = f'{ci}_{li}'
            it = META['items'].get(key)
            if not it:
                continue
            bounds = [{'text': d['en'], 'start': d['start'], 'end': d['end']} for d in it['doc']]
            doc, rep = align_units(bounds, lec['units'])
            tot_miss += rep['miss']
            # 重复中文检测
            dups = sum(1 for i in range(1, len(doc)) if doc[i]['cn'] == doc[i - 1]['cn'])
            if dups:
                bad += 1
            it['doc'] = doc
    print('对齐完成：边界未定位总数', tot_miss, '| 仍有连续重复中文的讲数', bad)
