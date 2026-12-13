# -*- coding: utf-8 -*-
"""注入双语数据到最终模板，生成单文件播放器。"""
import os
HERE = os.path.dirname(__file__)
data = open(os.path.join(HERE, 'bilingual_player_data.json'), encoding='utf-8').read().strip().replace('</','<\\/')
tpl = open(os.path.join(HERE, 'final_player_template.html'), encoding='utf-8').read()
assert '__DATA__' in tpl
out = os.path.join(HERE, 'APS刷课短视频.html')
open(out,'w',encoding='utf-8').write(tpl.replace('__DATA__', data))
print('写出', out, '%.1f KB' % (os.path.getsize(out)/1024))
