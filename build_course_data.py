# -*- coding: utf-8 -*-
"""按科目把演讲稿拆成细颗粒知识点，生成 course_data.json。
每门课一个板块，含 4 类卡：
  concept 概念理解卡（句子级，问关键句填/选）
  number  数值公式卡（含数字的句子挖空）
  term    中英术语卡（中英配对）
  flow    主线流程卡（段落粗粒度，排序/概括）
数据源：中文版/_newtext/*.txt + 现有 game_data.json（quiz 术语与英文数值题）
"""
import os, re, json, glob, collections

HERE=os.path.dirname(__file__)
BASE=os.path.abspath(os.path.join(HERE,'..'))
TXT=os.path.join(BASE,'中文版','_newtext')
OLD=json.load(open(os.path.join(HERE,'game_data.json'),encoding='utf-8'))
OUT=os.path.join(HERE,'course_data.json')

CAT={'basic':'专业基础课','core':'专业核心课','related':'专业相关课','practice':'实践类','thesis':'毕业设计'}
NUM=re.compile(r'\d+(?:\.\d+)?')

def sentences(text):
    # 按中文句末标点切分，保留较长句
    return [s.strip() for s in re.split(r'[。！？；]',text) if len(s.strip())>=12]

def short(s,n=64):
    s=re.sub(r'\s+',' ',s).strip()
    return s[:n]+('…' if len(s)>n else '')

def keyify(s):
    # 抽取句子里的关键术语：英文词 + 中文引号内词 + 数字
    out=[]
    out+=re.findall(r'[A-Za-z][A-Za-z0-9+\-]{1,}',s)
    out+=re.findall(r'[“"]([^”"]{2,12})[”"]',s)
    out+=NUM.findall(s)
    return list(dict.fromkeys(out))[:5]

def make_concept(sent,idx,course):
    """概念卡：把关键术语从句子里真正挖掉，前后文保留原样"""
    k=keyify(sent)
    if not k: return None
    chosen=None
    for key in k:                       # 选一个位置足够靠后的 key，保证题干有上下文
        pos=sent.find(key)
        if pos>=8:
            chosen=(key,pos);break
    if not chosen: return None
    key,pos=chosen
    before=sent[:pos]
    after=sent[pos+len(key):]           # 答案从句子里剥离，不留在 after 里
    # 答案若在句中多次出现，全部挖掉，避免题干直接暴露答案
    before=before.replace(key,'')
    after=after.replace(key,'')
    before=re.sub(r'\s{2,}',' ',before).strip()
    after=re.sub(r'\s{2,}',' ',after).strip()
    return {'id':f'{course}:c{idx:03d}','kind':'concept','course':course,
            'before':short(before,70),'answer':short(key,30),'after':short(after,90),
            'full':short(sent,180),'keys':k}

def make_number(sent,idx,course):
    """数值卡：英文原句/中文句挖数"""
    nums=NUM.findall(sent)
    if not nums: return None
    val=nums[0]
    m=NUM.search(sent)
    before,after=sent[:m.start()],sent[m.end():]
    if len(before)<8 or len(after)<5: return None
    return {'id':f'{course}:n{idx:03d}','kind':'number','course':course,
            'before':short(before,90),'answer':val,'after':short(after,90),
            'full':short(sent,200),'allnums':nums}

def make_flow(paras,course):
    """流程卡：从段落中提取主线（按段落首句概括）"""
    out=[]
    for i,p in enumerate(paras):
        ss=sentences(p)
        if not ss: continue
        head=ss[0]
        out.append({'id':f'{course}:f{i:03d}','kind':'flow','course':course,
                    'order':i,'text':short(head,80),'full':short(p,220)})
    return out

courses=[]
for f in sorted(glob.glob(os.path.join(TXT,'*.txt'))):
    fn=os.path.basename(f)
    pre,name=fn.split('__',1)
    name=name[:-4]
    if name.endswith('毕业设计'): folder='毕业设计'
    else: folder=CAT.get(pre,'其他')
    text=open(f,encoding='utf-8').read()
    paras=[p.strip() for p in text.split('\n') if p.strip()]
    ss=sentences(text)

    concept=[];number=[]
    for i,s in enumerate(ss):
        c=make_concept(s,i,name)
        if c: concept.append(c)
        n=make_number(s,i,name)
        if n: number.append(n)

    # 术语：优先取该课程的分支/叶子英文名
    terms=[]
    for t in OLD['terms']:
        if t['course']==name: terms.append({'id':t['id'],'kind':'term','course':name,'cn':t['cn'],'en':t['en']})
    # 若术语不足，从该课英文句子里抽英文词组
    if len(terms)<6:
        enwords=[]
        for s in ss: enwords+=re.findall(r'[A-Za-z][A-Za-z0-9+\-]{2,}',s)
        for w in list(dict.fromkeys(enwords))[:8]:
            terms.append({'id':f'{name}:t{len(terms):03d}','kind':'term','course':name,
                          'cn':'（见课程讲解）','en':w})

    flow=make_flow(paras,name)
    # 英文数值题（来自英文版 docx）
    cloze=[{'id':c['id'],'kind':'cloze','course':name,
            'before':c['before'],'answer':c['answer'],'after':c['after'],
            'options':c['options'],'full':c['full']}
           for c in OLD['cloze'] if c['course']==name]

    courses.append({'name':name,'folder':folder,
                    'intro':short(paras[0],220) if paras else '',
                    'paras':[short(p,300) for p in paras],
                    'concept':concept,'number':number,'term':terms,'flow':flow,'cloze':cloze,
                    'counts':{k:len(v) for k,v in [('concept',concept),('number',number),('term',terms),('flow',flow),('cloze',cloze)]}})

out={'meta':{'n_courses':len(courses),
             'n_concept':sum(len(c['concept']) for c in courses),
             'n_number':sum(len(c['number']) for c in courses),
             'n_term':sum(len(c['term']) for c in courses),
             'n_flow':sum(len(c['flow']) for c in courses),
             'n_cloze':sum(len(c['cloze']) for c in courses)},
     'courses':courses}
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print('写出',OUT,'大小 %.1f KB'%(os.path.getsize(OUT)/1024))
print('课程',len(courses),'| 概念',out['meta']['n_concept'],'| 数值',out['meta']['n_number'],
      '| 术语',out['meta']['n_term'],'| 流程',out['meta']['n_flow'],'| 英文填空',out['meta']['n_cloze'])
print('\n各课统计（前8）:')
for c in courses[:8]: print(' ',c['name'],c['folder'],c['counts'])
