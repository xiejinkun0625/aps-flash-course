# -*- coding: utf-8 -*-
"""第一遍（不需重合成音频）：把已有音频的句子边界精确重挂到字幕单位上。

- 正课：bounds -> units 精确对齐（align_units），彻底消除"多条英文共用一句中文"
- 导览/总结：原先每条英文都用同一个中文片段，改为按句把中文逐句配上去
产出：final_audio_meta.json（保留原始 bounds 以便后续复用）+ realign_report.json
"""
import os, json, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
from align_units import align_units

DATA = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))
MP = os.path.join(HERE, 'final_audio_meta.json')
META = json.load(open(MP, encoding='utf-8'))


def split_sents(t, target=0):
    """切中文句：先去按句号切，数量不足 target 时再按逗号/顿号/冒号切成小句。"""
    t = (t or '').strip()
    if not t:
        return []
    out = [p.strip() for p in re.split(r'(?<=[。！？!?；;])', t) if p.strip()]
    if target and len(out) < target:
        finer = []
        for s in out:
            finer += [p.strip() for p in re.split(r'(?<=[，,、：:])', s) if p.strip()]
        out = finer or out
    return out


def pair_cn(en_sents, cn_sents):
    """把 m 条中文句分配到 n 条英文句上：单调、尽量不重复、每句都给最接近的中文。"""
    n, m = len(en_sents), len(cn_sents)
    if m == 0:
        return [''] * n
    if n <= m:
        idx = [min(m - 1, round(i * (m - 1) / max(1, n - 1))) if n > 1 else 0 for i in range(n)]
        # 修掉跳号造成的重复（相邻两条取同一句）
        for i in range(1, n):
            if idx[i] <= idx[i - 1]:
                idx[i] = min(m - 1, idx[i - 1] + 1)
        return [cn_sents[j] for j in idx]
    # 英文句比中文句多：允许一组英文共享一句中文，但按比例分摊，不扎堆
    return [cn_sents[min(m - 1, int(i * m / n))] for i in range(n)]


rep = {'lectures': 0, 'miss': 0, 'dup_lecture': 0, 'guide_recap': 0, 'dup_gr': 0}
items = META['items']

for ci, c in enumerate(DATA['courses']):
    for li, lec in enumerate(c['lectures']):
        key = f'{ci}_{li}'
        it = items.get(key)
        if not it:
            continue
        bounds = it.get('bounds') or [{'text': d['en'], 'start': d['start'], 'end': d['end']}
                                      for d in it['doc']]
        doc, r = align_units(bounds, lec['units'])
        it['bounds'] = bounds
        it['doc'] = doc
        rep['lectures'] += 1
        rep['miss'] += r['miss']
        if any(doc[i]['cn'] == doc[i - 1]['cn'] for i in range(1, len(doc))):
            rep['dup_lecture'] += 1

    for typ in ('guide', 'recap'):
        key = f'{ci}_{typ}'
        it = items.get(key)
        if not it:
            continue
        bounds = it.get('bounds') or [{'text': d['en'], 'start': d['start'], 'end': d['end']}
                                      for d in it['doc']]
        cn_full = c.get(f'{typ}_cn', '') or ''
        cns = split_sents(cn_full, target=len(bounds))
        paired = pair_cn([b['text'] for b in bounds], cns)
        doc = []
        for b, cn in zip(bounds, paired):
            doc.append({'en': b['text'], 'cn': cn, 'section': typ,
                        'start': round(b['start'], 3), 'end': round(b['end'], 3)})
        it['bounds'] = bounds
        it['doc'] = doc
        rep['guide_recap'] += 1
        if any(doc[i]['cn'] == doc[i - 1]['cn'] for i in range(1, len(doc))):
            rep['dup_gr'] += 1

tmp = MP + '.tmp'
json.dump(META, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
os.replace(tmp, MP)
json.dump(rep, open(os.path.join(HERE, 'realign_report.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('重挂完成:', rep, flush=True)

# 抽查
for key in ('0_4', '25_0', '0_guide'):
    it = items.get(key)
    if not it:
        continue
    print(f'--- {key} doc={len(it["doc"])}')
    for d in it['doc'][:5]:
        print(f'  {d["start"]:6.2f} EN {d["en"][:60]}')
        print(f'          CN {d["cn"][:44]}')
