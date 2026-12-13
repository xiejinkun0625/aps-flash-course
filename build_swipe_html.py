# -*- coding: utf-8 -*-
"""把 swipe_data.json 注入 swipe_template.html，生成单文件离线应用。"""
import os, json

HERE = os.path.dirname(__file__)
data = open(os.path.join(HERE, 'lecture_data.json'), encoding='utf-8').read().strip()
tpl = open(os.path.join(HERE, 'swipe_template.html'), encoding='utf-8').read()
assert '__SWIPE_DATA__' in tpl, '模板缺少占位符'
# 防止数据里的 </script> 破坏脚本
data = data.replace('</', '<\\/')
html = tpl.replace('__SWIPE_DATA__', data)
out = os.path.join(HERE, 'APS刷课短视频.html')
with open(out, 'w', encoding='utf-8') as fp:
    fp.write(html)
print('写出', out, '%.1f KB' % (os.path.getsize(out)/1024))
