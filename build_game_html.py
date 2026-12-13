# -*- coding: utf-8 -*-
"""把 game_data.json 内嵌进模板，产出单文件离线游戏 HTML"""
import os, json
HERE = os.path.dirname(__file__)
tpl = open(os.path.join(HERE, 'game_template.html'), encoding='utf-8').read()
data = json.load(open(os.path.join(HERE, 'game_data.json'), encoding='utf-8'))
raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
assert tpl.count('__DATA__') == 1, '模板占位符数量异常'
html = tpl.replace('__DATA__', raw)
out = os.path.join(HERE, 'APS冲刺战.html')
open(out, 'w', encoding='utf-8').write(html)
print('写出', out)
print('大小 %.1f KB' % (os.path.getsize(out)/1024))
print('内嵌题目: 知识点 %d / 术语 %d / 数值 %d' % (data['meta']['n_knowledge'], data['meta']['n_terms'], data['meta']['n_cloze']))
