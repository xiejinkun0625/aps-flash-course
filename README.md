# APS 刷课播放器 · APS Flash Course

APS 审核面试备考用的「刷着听」播放器：**英语主持人语音主讲 + 逐句中文字幕**，一讲播完自动接下一讲，可随意切换科目/讲次、暂停续播、倍速、定时。

> 个人备考材料。

## 在线地址（GitHub Pages）

- 入口：<https://xiejinkun0625.github.io/aps-flash-course/>
- 直接打开播放器：<https://xiejinkun0625.github.io/aps-flash-course/APS%E5%88%B7%E8%AF%BE%E7%9F%AD%E8%A7%86%E9%A2%91.html>

手机上直接访问即可，首次进入点一次 ▶ 出声。音频按需分段加载，Wi-Fi 下更流畅。

## 直接使用（本地）

1. 把本仓库克隆/下载到本地，保证 `APS刷课短视频.html` 与 `en_audio/` 在同一目录。
2. 双击 `APS刷课短视频.html` 用 Chrome / Edge 打开即可（音频走本地相对路径 `en_audio/`）。

如需通过网址访问（例如手机），在本目录起一个静态服务：

```bash
python -m http.server 8000
# 浏览器打开 http://127.0.0.1:8000/APS刷课短视频.html
```

## 内容规模

| 项目 | 数量 |
| --- | --- |
| 课程 | 32 门（专业基础课 / 专业核心课 / 专业相关 / 公选 / 实习 / 毕业设计） |
| 讲次 | 291 讲 + 32 课程导览 + 32 全课总结 |
| 双语字幕句 | 3794 句（正课）+ 288 句（导览/总结） |
| 英语音频 | 355 个 mp3（en-US-AriaNeural，语速 -8%） |

每一句英文都配 **它自己那句中文的译文**，逐句一一对应（不是整段中文堆在一起）。

## 文件说明

| 文件 | 作用 |
| --- | --- |
| `APS刷课短视频.html` | **成品**，单文件播放器（数据已内嵌，只有音频外链） |
| `en_audio/*.mp3` | 英语语音 + 句级时间戳来源 |
| `final_audio_meta.json` | 每讲音频的句子边界与逐句起止时间（`doc` / `bounds`） |
| `final_bilingual_v2.json` | 双语语料：每个字幕单位的 `en` / `cn` / `section` |
| `bilingual_player_data.json` | 播放器最终注入的数据（音频 + 字幕合并） |
| `en_cache_v2.json` | 逐句中文→英文译文缓存（4661 条） |

### 生成链路（可复现）

```bash
python translate_v3.py        # 逐句翻译中文讲稿（换行批量提交，写入 en_cache_v2.json）
python build_v2.py            # 生成 final_bilingual_v2.json（en 与 cn 一一对应）
python regen_audio_v2.py      # 合成英语音频 + 句级时间戳，并做逐句对齐
python merge_bilingual_player.py
python build_final_html.py    # 产出 APS刷课短视频.html
```

- `align_units.py`：核心对齐算法——把 TTS 的句子边界文本在原文中按字符定位，建立「字符位置 → 时间」锚点，反算每个字幕单位的起止时间，保证音频、英文句、中文句三者严格同序同步。
- `txlib.py` / `translate_extra.py`：翻译工具与零散句补译。

## 依赖

- Python 3.12，`pip install edge-tts`（重新合成音频时需要）
- 播放端零依赖：纯 HTML + 原生 `<audio>`，无外链、无 CDN

## 备注

- 旧版中文主讲音频目录 `audio/`（142 MB）与本仓库无关，已在 `.gitignore` 中排除。
- 若浏览器拦截自动播放，点一次 ▶ 即可；无音频时会降级为浏览器英文 TTS 朗读。
