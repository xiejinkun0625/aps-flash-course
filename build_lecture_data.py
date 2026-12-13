# -*- coding: utf-8 -*-
"""网课式重构：把 swipe_data.json 的讲稿卡片加工成有层次的小课。
每条卡片：标题(修复) / hook(引入问题) / script(讲解) / points(记忆点) / outro(收束) / bridge(过渡)
每门课：essence(一句话定位) / questions(高频追问) / recap(全课总结) / guide(导览台词)
输出 lecture_data.json
"""
import os, re, json

HERE = os.path.dirname(__file__)
swipe = json.load(open(os.path.join(HERE, 'swipe_data.json'), encoding='utf-8'))
play = json.load(open(os.path.join(HERE, 'course_playbook.json'), encoding='utf-8'))

NUM = re.compile(r'\d+(?:\.\d+)?\s*(?:字节|位|维|次|层|个|倍|%|秒|毫秒|KB|MB|GB|PB)?')
ENG = re.compile(r'\b[A-Za-z][A-Za-z0-9+\-]{1,}\b')
FORMULA = re.compile(r'[^。；，]{0,18}(?:=|≈|→|小于等于|大于等于|乘以|除以|的平方|的根)[^。；，]{0,30}')

def clean_title(raw, essence):
    """从段落首句提炼一个完整、不截断、有信息量的短标题。"""
    s = re.split(r'[。！？；]', raw)[0]
    s = re.sub(r'^(一开始|接下来|讲到|存好数据之后|说完|最后|然后|于是|比如|例如|我以|我们先|这时|这里|另外|此外|同时|不过|但是|所以|因此|首先|其次|再说|回到|上面|前面|下面|之所以|现在|可|但|而|拿)+[，,]?', '', s)
    # 找"就是/讲的是/核心是/关键是/指的是/要/得/靠"后面的核心名词短语
    m = re.search(r'(?:就是|讲的是|核心是|关键是|指的是|说的是|解决的是|研究的是|靠的?是|要|得|需要|用)([^，,：:。]{3,16})', s)
    core = None
    if m:
        core = m.group(1).strip()
    else:
        parts = [p.strip() for p in re.split(r'[，,：:]', s) if p.strip()]
        # 取信息量最足的一段（含专业词或数字，长度合适）
        cand = [p for p in parts if 4 <= len(p) <= 16]
        if cand: core = max(cand, key=len)
    # 明显半截的结尾字（动词/量词/介词悬空），视为截断
    BROKEN = ('的','是','在','把','和','与','了','一','得','就','都','也','而','为','从','对','向','往','成','到','上','中','下','之','以','及','或','被','让','使','给','跟','比','如','那','这','它','其','来','去','说','讲','看','想','要','会','能')
    def ok(t):
        return 3 <= len(t) <= 18 and not t.endswith(BROKEN)
    if core and ok(core):
        return core
    # 候选：所有分句里挑完整且信息量足的
    parts = [p.strip(' 的了是在，,。') for p in re.split(r'[，,：:]', s) if p.strip()]
    good = [p for p in parts if ok(p)]
    if good:
        return max(good, key=len)
    # 兜底：取首个分句，去掉尾部悬空字
    head = parts[0] if parts else essence[:14]
    while head and head[-1] in BROKEN:
        head = head[:-1]
    return head if len(head) >= 3 else essence[:14]

def make_hook(title, first_sent, ki, total):
    """引入：把知识点包装成'要解决什么问题'。"""
    t = title.strip('。')
    if ki == 0:
        return f'正式开始前，先想一个问题：{t}——这件事到底在讲什么，为什么绕不开它？带着这个问题往下听。'
    hooks = [
        f'接下来看第{ki+1}个要点：{t}。先弄明白它解决什么问题，再记住怎么做。',
        f'那么，{t}又是怎么回事？这一条把它拆开讲清楚。',
        f'继续往下，我们来看{t}。这里有个关键点要留意。',
        f'现在把注意力放到{t}上，它是整条主线里的一环。',
    ]
    return hooks[ki % len(hooks)]

def extract_points(full, sents):
    """从正文抽取值得板书的记忆点：数字/公式短句、成对英文术语。返回 2-4 条。"""
    pts = []
    STOP = {'the','and','for','with','this','that','from','are','but','not','you','its','was','has','have','can','all','more','than','they','them','then','when','what','which','will','into','about'}
    # 1) 含数字的关键短句（限制长度，取分句而非整句）
    for s in sents:
        for seg in re.split(r'[，,；;]', s):
            seg = seg.strip(' 。；，')
            if not re.search(r'\d', seg): continue
            if 6 <= len(seg) <= 30:
                pts.append(('数值', seg))
        if len(pts) >= 3: break
    # 2) 中文里夹带的英文术语（2-6字母，成对展示）
    engs = []
    for s in sents:
        for w in ENG.findall(s):
            wl = w.lower()
            if len(w) >= 2 and wl not in STOP and not wl.isdigit() and w not in engs:
                engs.append(w)
    engs = [w for w in engs if len(w) >= 3 or w.isupper()][:6]
    if len(engs) >= 2:
        pts.append(('术语', ' · '.join(engs)))
    # 去重、限量、截断过长
    seen = set(); out = []
    for tag, txt in pts:
        if txt in seen: continue
        seen.add(txt); out.append({'tag': tag, 'text': txt[:38]})
        if len(out) >= 4: break
    if not out:
        # 无数字/公式时，用正文里最"结论性"的一句做要点板书
        best = ''
        for s in sents:
            if re.search(r'(就是|核心|关键|本质|所以|记住|最重要|决定|原因|靠|通过|等于|相当于)', s) and 10 <= len(s) <= 42:
                best = s.rstrip('。；，、 '); break
        if not best:
            best = (sents[0].rstrip('。；，、 ')[:40] if sents else '').rstrip('。；，、 ')
        if best:
            out.append({'tag': '要点', 'text': best})
    return out

def make_outro(title, last_sent, is_last, next_title):
    """一句话收束 + 到下一条的过渡。"""
    t = title.strip('。')
    if is_last:
        return f'这就是「{t}」的全部内容。到这里，这一门课的主线就走完了。'
    return f'这一条把「{t}」讲透了。记住这个结论，我们接着看下一个要点。'

courses = []
for c in swipe['courses']:
    name = c['name']
    pb = play.get(name, {})
    cards = []
    n = len(c['cards'])
    for k in c['cards']:
        title = clean_title(k['title'], pb.get('essence', name))
        # 字幕级温和切分：只对超过34字的长句在中点断一次，控制每讲句数不过多
        raw_sents = k['sents']
        sents = []
        for s in raw_sents:
            if len(s) <= 34:
                sents.append(s); continue
            parts = [p.strip() for p in re.split(r'[，,；;]', s) if p.strip()]
            if len(parts) < 2:
                sents.append(s); continue
            # 尽量均分成两段
            half = len(s) // 2
            best = 0; acc = 0
            for j, p in enumerate(parts[:-1]):
                acc += len(p)
                if acc >= half:
                    best = j; break
            a = '，'.join(parts[:best+1]); b = '，'.join(parts[best+1:])
            # 补回原句末尾标点
            if not b.endswith(('。','！','？','；')): b += '。'
            sents.extend([a, b])
        if not sents: sents = raw_sents
        first = sents[0] if sents else ''
        last = sents[-1] if sents else ''
        nxt = clean_title(c['cards'][k['idx']+1]['title'], pb.get('essence', name)) if k['idx']+1 < n else ''
        cards.append({
            'id': k['id'],
            'idx': k['idx'],
            'title': title,
            'hook': make_hook(title, first, k['idx'], n),
            'script': k['full'],
            'sents': sents,
            'points': extract_points(k['full'], sents),
            'outro': make_outro(title, last, k['idx'] == n-1, nxt),
            'next': nxt,
            'chars': k['chars'],
        })
    # 导览台词：一句话定位 + 三个高频问题 + 路线
    qs = pb.get('questions', [])
    qline = '等几个问题，都是这门课会回答的。' if qs else '这些问题，都是这门课会回答的。'
    guide = (f'这门课叫{name}。一句话说清它是什么：{pb.get("essence", "")}'
             f'整门课我会沿着一条主线讲{n}个部分，'
             f'围绕「{qs[0] if qs else "它是什么"}」「{qs[1] if len(qs)>1 else "怎么做"}」'
             f'「{qs[2] if len(qs)>2 else "怎么用"}」{qline}'
             f'听的时候跟着主线走，遇到数字和公式我会单独点出来。')
    courses.append({
        'name': name, 'short': c['short'], 'folder': c['folder'],
        'essence': pb.get('essence', ''),
        'questions': qs,
        'recap': pb.get('recap', ''),
        'guide': guide,
        'cards': cards,
    })

data = {'meta': {
    'n_courses': len(courses),
    'n_cards': sum(len(c['cards']) for c in courses),
    'n_points': sum(len(k['points']) for c in courses for k in c['cards']),
}, 'courses': courses}
out = os.path.join(HERE, 'lecture_data.json')
json.dump(data, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('写出', out, '%.1f KB' % (os.path.getsize(out)/1024))
print('课程', data['meta']['n_courses'], '小课', data['meta']['n_cards'], '记忆点', data['meta']['n_points'])
print('\n=== 标题修复对比（机器学习前6条）===')
c = next(x for x in courses if x['name'] == '机器学习与深度学习')
old = next(x for x in swipe['courses'] if x['name'] == '机器学习与深度学习')
for i in range(min(6, len(c['cards']))):
    print(f"旧: {old['cards'][i]['title'][:26]}")
    print(f"新: {c['cards'][i]['title']}")
print('\n=== 样例小课（机器学习第3条）===')
k = c['cards'][2]
print('引入:', k['hook'])
print('记忆点:', [(p['tag'], p['text'][:40]) for p in k['points']])
print('收束:', k['outro'])
