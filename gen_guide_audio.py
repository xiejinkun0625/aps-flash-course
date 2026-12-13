# -*- coding: utf-8 -*-
"""为32门课生成导览/总结英语音频（key = ci_guide / ci_recap）。"""
import os, json, asyncio, re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import edge_tts

HERE = os.path.dirname(__file__)
AUD = os.path.join(HERE, 'en_audio')
DATA = json.load(open(os.path.join(HERE, 'final_bilingual.json'), encoding='utf-8'))
MP = os.path.join(HERE, 'final_audio_meta.json')
meta = json.load(open(MP, encoding='utf-8')) if os.path.exists(MP) else {'items': {}}
VOICE = 'en-US-AriaNeural'; RATE = '-8%'

async def synth(key, units, tag):
    full = ' '.join(u['en'] for u in units if u.get('en'))
    out = os.path.join(AUD, f'{tag}.mp3')
    c = edge_tts.Communicate(full, VOICE, rate=RATE)
    bounds = []
    with open(out, 'wb') as f:
        async for ch in c.stream():
            if ch['type']=='audio': f.write(ch['data'])
            elif ch['type']=='SentenceBoundary':
                bounds.append({'start':ch['offset']/1e7,'end':(ch['offset']+ch['duration'])/1e7,'text':ch['text'].strip()})
    if not bounds: return None
    doc=[]
    for i,b in enumerate(bounds):
        ui=round(i/max(1,len(bounds)-1)*(len(units)-1)) if len(bounds)>1 else 0
        u=units[ui]
        doc.append({'en':b['text'],'cn':u.get('cn',''),'section':tag.split('_')[1],
                    'start':round(b['start'],3),'end':round(b['end'],3)})
    return {'audio':os.path.basename(out),'duration':round(max(b['end'] for b in bounds),2),'doc':doc}

async def main():
    tasks=[]
    for ci,c in enumerate(DATA['courses']):
        for typ,en,cn in [('guide',c.get('guide_en',''),c.get('guide_cn','')),
                          ('recap',c.get('recap_en',''),c.get('recap_cn',''))]:
            key=f'{ci}_{typ}'
            if key in meta['items']: continue
            units=[{'en':e,'cn':cn[:60] if cn else '','section':typ}
                   for e in re.split(r'(?<=[.!?])\s+',en) if e.strip()]
            if units: tasks.append((key,units,f'{ci:02d}_{typ}'))
    print('待生成导览/总结',len(tasks),flush=True)
    sem=asyncio.Semaphore(6);done=[0]
    async def one(key,units,tag):
        async with sem:
            try: r=await asyncio.wait_for(synth(key,units,tag),timeout=90)
            except Exception as e: print('失败',key,e,flush=True);return
            if r: meta['items'][key]=r
            done[0]+=1
            if done[0]%5==0:
                tmp=MP+'.tmp';json.dump(meta,open(tmp,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'));os.replace(tmp,MP)
    await asyncio.gather(*[one(*t) for t in tasks])
    json.dump(meta,open(MP,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
    print('完成，总条目',len(meta['items']),flush=True)
asyncio.run(main())
