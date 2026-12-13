# -*- coding: utf-8 -*-
"""把 中文版/_newtext/*.txt 的完整讲稿切成"竖屏短视频卡片"数据。
每张卡片 = 一个自然段（约200-300字，朗读约40-60秒，正好一条短视频）。
段内按句切分，供逐句高亮跟读。
输出 swipe_data.json。
"""
import os, re, json, glob, hashlib

HERE = os.path.dirname(__file__)
BASE = os.path.abspath(os.path.join(HERE, '..'))
TXT = os.path.join(BASE, '中文版', '_newtext')
OUT = os.path.join(HERE, 'swipe_data.json')

CAT = {'basic': '专业基础课', 'core': '专业核心课', 'related': '专业相关课',
       'practice': '实践类', 'thesis': '毕业设计'}
ORDER = {'专业基础课': 0, '专业核心课': 1, '专业相关课': 2, '实践类': 3, '毕业设计': 4}
SHORT = {
    'C语言程序设计': 'C语言', '数据结构与算法分析': '数据结构', '计算机基础与大数据分析': '计基与大数据',
    '计算机组成原理': '计组', 'Linux操作系统': 'Linux', '人工智能导论': 'AI导论',
    '操作系统': '操作系统', '数字语音处理': '语音处理', '数据分析与可视化': '数据可视化',
    '数据库原理': '数据库', '智能计算': '智能计算', '机器学习与深度学习': '机器学习',
    '自然语言处理': 'NLP', '计算机网络原理': '计网', '计算机视觉': '计算机视觉',
    '面向对象程序设计': 'OOP', 'C语言程序设计实验': 'C语言实验', '人工智能专业实习': '专业实习',
    '人工智能市场调研': '市场调研', '商务智能系统综合设计': '商务智能', '大学物理实验': '大物实验',
    '智能机器人综合设计': '机器人设计', '毕业实习': '毕业实习', '大学物理1': '大学物理1',
    '大学物理2': '大学物理2', '工程制图与计算机绘图': '工程制图', '数学建模与MATLAB': '数学建模',
    '概率论与数理统计': '概率统计', '线性代数': '线代', '高等数学1': '高数1',
    '高等数学2': '高数2', '毕业设计': '毕业设计',
}

# 句子切分：中文句末标点；过长句再按逗号/破折号细分
END_PUNCT = '。！？!?；;…'
def split_sentences(para, maxlen=64):
    # 先按句末标点切，标点归属前句
    tmp = re.split(r'([。！？!?；;…]+)', para)
    raw = []
    buf = ''
    for i in range(0, len(tmp), 2):
        seg = tmp[i].strip()
        punct = tmp[i+1] if i+1 < len(tmp) else ''
        if seg:
            buf += seg + (punct or '。')
            raw.append(buf)
            buf = ''
    if buf.strip():
        raw.append(buf.strip())
    if not raw and para.strip():
        raw = [para.strip()]
    # 过长句再按逗号切
    out = []
    for s in raw:
        if len(s) <= maxlen:
            out.append(s); continue
        parts = re.split(r'([，,、：:])', s)
        cur = ''
        for j in range(0, len(parts), 2):
            seg = parts[j]
            pm = parts[j+1] if j+1 < len(parts) else ''
            piece = seg + pm
            if len(cur) + len(piece) > maxlen and cur:
                out.append(cur); cur = piece
            else:
                cur += piece
        if cur.strip(): out.append(cur)
    return [s.strip() for s in out if s.strip()]

def make_title(para, idx):
    first = split_sentences(para, 999)[0] if para else ''
    s = re.sub(r'^(一开始|接下来|讲到|存好|说完|最后|然后|于是|比如|例如|我以|我们先|这时|这里|另外|此外|同时|不过|但是|所以|因此|首先|其次|再说|回到|上面|前面|下面)+[，,]?', '', first)
    s = re.sub(r'^(我|我们|这|那|它|其)(是|就|要|会|在|把|用|通过|从|和|跟|也|还|可以|需要)', '', s)
    s = s.strip('，,。：:  ')
    s = s[:20]
    return s if len(s) >= 4 else f'第{idx+1}段讲解'

courses = []
for f in sorted(glob.glob(os.path.join(TXT, '*.txt'))):
    fn = os.path.basename(f)
    pre, name = fn.split('__', 1)
    name = name[:-4]
    folder = '毕业设计' if name.endswith('毕业设计') else CAT.get(pre, '实践类')
    text = open(f, encoding='utf-8').read()
    paras = [p.strip() for p in text.split('\n') if p.strip()]
    cards = []
    for i, p in enumerate(paras):
        sents = split_sentences(p)
        if not sents:
            continue
        cards.append({
            'id': f'{name}#{i:02d}',
            'idx': i,
            'title': make_title(p, i),
            'full': p.strip(),
            'sents': sents,
            'chars': len(p.strip()),
        })
    courses.append({
        'name': name,
        'short': SHORT.get(name, name[:8]),
        'folder': folder,
        'cards': cards,
    })

courses.sort(key=lambda c: (ORDER.get(c['folder'], 9), c['name']))
data = {
    'meta': {
        'n_courses': len(courses),
        'n_cards': sum(len(c['cards']) for c in courses),
        'n_sents': sum(len(k['sents']) for c in courses for k in c['cards']),
        'total_chars': sum(k['chars'] for c in courses for k in c['cards']),
    },
    'courses': courses,
}
with open(OUT, 'w', encoding='utf-8') as fp:
    json.dump(data, fp, ensure_ascii=False, separators=(',', ':'))
print('写出', OUT, '%.1f KB' % (os.path.getsize(OUT)/1024))
print('课程', data['meta']['n_courses'], '卡片', data['meta']['n_cards'],
      '句子', data['meta']['n_sents'], '总字数', data['meta']['total_chars'])
print('\n各课卡片数:')
for c in courses:
    print(' ', c['folder'], c['short'], len(c['cards']))
print('\n=== 样例卡片（C语言前2张）===')
for k in courses[0]['cards'][:2]:
    print(' 标题:', k['title'], '| 字数', k['chars'], '| 句数', len(k['sents']))
    print('  句子:', k['sents'][:4])
