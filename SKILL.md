---
name: short-video-audio
description: 从抖音、快手、TikTok 的分享链接或分享文案中提取原声音频（MP3），可裁剪成 15~30 秒手机铃声片段。当用户给出短视频分享链接/复制口令、想保存视频里的背景音乐或博主原声、把抖音/快手/TikTok 的歌变成音频文件、或制作来电铃声时使用。
---

# short-video-audio

把抖音 / 快手 / TikTok 的分享链接变成一份本地 MP3，并可裁剪成铃声片段。

## 何时使用

- 用户粘贴了短视频分享文案或链接（`v.douyin.com`、`v.kuaishou.com`、`vm.tiktok.com`、`www.tiktok.com/@.../video/...` 等），想要其中的音乐 / 原声 / BGM。
- 用户想把视频里的声音保存成 MP3、离线收听、做手机铃声。
- 用户提到「提取音频」「提取背景音乐」「抖音歌曲下载」「短视频转 MP3」「制作铃声」。

不适用：下载完整视频、去水印、批量爬取账号主页、识别歌词（本技能只负责音频）。

## 前置检查

1. Python 3.9+。
2. 需要转码或裁剪时要有 ffmpeg：优先检测 `python -c "import imageio_ffmpeg"`，缺失则执行
   `python -m pip install imageio-ffmpeg`（静态二进制，无需系统安装）。
3. 在技能目录下运行脚本（即本文件所在目录）。

## 使用方法

从用户消息里取分享文案或链接，执行：

```bash
python scripts/extract_audio.py "<分享文案或链接>" --json
```

成功时返回 JSON：

```json
{
  "ok": true,
  "path": "/abs/path/歌名.mp3",
  "title": "歌名或视频文案",
  "songTitle": "识别到的歌名（可能为空）",
  "songArtist": "识别到的歌手（可能为空）",
  "author": "作者",
  "caption": "视频文案",
  "platform": "douyin | kuaishou | tiktok",
  "source": "share | bugpk | layzz | kuaishou | tikwm",
  "duration": 50,
  "size": 806123,
  "cover": "封面 URL",
  "avatar": "作者头像 URL",
  "cached": false,
  "diag": {"share": "fail", "bugpk": "ok"}
}
```

常用参数：

| 场景 | 命令 |
|---|---|
| 指定输出文件 | `python scripts/extract_audio.py "<链接>" -o bgm.mp3` |
| 裁剪片段 `12s~42s` | `python scripts/extract_audio.py "<链接>" --clip 12-42 -o ring.mp3` |
| 做成铃声（取开头 30 秒） | `python scripts/extract_audio.py "<链接>" --ringtone 30 -o ring.mp3` |
| 做成铃声（自定义 20 秒） | `python scripts/extract_audio.py "<链接>" --ringtone 20` |
| 忽略缓存重新解析 | 加 `--no-cache` |
| 人类可读输出 | 去掉 `--json` |

同一链接的解析结果会缓存在 `~/.cache/short-video-audio`，重复提取几乎瞬时完成。
也可用 `SVA_CACHE_DIR` 改缓存位置。

## 推荐流程

1. **先提取完整音频**（不加裁剪），把 `path`、`songTitle`/`title`、`songArtist`/`author`、`duration` 告诉用户。
2. **如果用户目标是铃声**：默认给 30 秒版本 `--ringtone 30`；曲目较短时可取整首。
   用户指定了时间段就用 `--clip 开始-结束`（支持秒或 `mm:ss`）。
   铃声建议 15~30 秒，起点最好避开前奏，可提示用户如效果不满意可换 `--clip` 区间。
3. 返回的文件路径必须是脚本输出的绝对路径，不要自己拼路径。

## 失败处理

- 返回 `{"ok": false, "msg": ...}` 时，把 `msg` 和 `diag` 里的源状态简要告诉用户。
- 公开解析接口有风控和频率限制：**间隔几秒重试一次**通常能成功；不要连续狂刷。
- TikTok 在部分网络（尤其大陆云服务器）无法访问 `tikwm.com`，会直接失败——如实说明是网络原因，不要谎称成功。
- 解析失败但用户只是想要音乐：可建议用户换一条有效分享链接，或让对方用「文件选择」导入已有音频。
- 退出码：`0` 成功；`1` 业务失败（非平台链接、解析 / 下载 / 转码失败等，见 `msg` / `diag`）；`2` 命令行参数错误（如 `--clip` 格式不对、`--ringtone 0`）。失败时把 `msg` 原样转述给用户即可。

## 环境变量与自建解析源

接口地址全部可配置，详见 `references/providers.md`：

- `SVA_BUGPK_BASE`：抖音 / 快手解析服务根地址
- `SVA_TIKWM_BASE`：TikTok 解析服务根地址
- `SVA_LAYZZ_TOKEN` + `SVA_LAYZZ_ENDPOINT`：可选的抖音备用源（不设置则不启用）
- `SVA_CACHE_DIR`：缓存目录

## 合规提示

本技能仅用于个人学习与自用场景，请勿用于批量抓取、二次分发或侵犯版权 / 平台权益的用途。
音频版权归原作者与平台所有；公开服务部署者需自行评估并承担合规责任。
---
name: short-video-audio
description: 从抖音、快手、TikTok 的分享链接或分享文案中提取原声音频（MP3），可裁剪成 15~30 秒手机铃声片段。当用户给出短视频分享链接/复制口令、想保存视频里的背景音乐或博主原声、把抖音/快手/TikTok 的歌变成音频文件、或制作来电铃声时使用。
---

# short-video-audio

把抖音 / 快手 / TikTok 的分享链接变成一份本地 MP3，并可裁剪成铃声片段。

## 何时使用

- 用户粘贴了短视频分享文案或链接（`v.douyin.com`、`v.kuaishou.com`、`vm.tiktok.com`、`www.tiktok.com/@.../video/...` 等），想要其中的音乐 / 原声 / BGM。
- 用户想把视频里的声音保存成 MP3、离线收听、做手机铃声。
- 用户提到「提取音频」「提取背景音乐」「抖音歌曲下载」「短视频转 MP3」「制作铃声」。

不适用：下载完整视频、去水印、批量爬取账号主页、识别歌词（本技能只负责音频）。

## 前置检查

1. Python 3.9+。
2. 需要转码或裁剪时要有 ffmpeg：优先检测 `python -c "import imageio_ffmpeg"`，缺失则执行
   `python -m pip install imageio-ffmpeg`（静态二进制，无需系统安装）。
3. 在技能目录下运行脚本（即本文件所在目录）。

## 使用方法

从用户消息里取分享文案或链接，执行：

```bash
python scripts/extract_audio.py "<分享文案或链接>" --json
```

成功时返回 JSON：

```json
{
  "ok": true,
  "path": "/abs/path/歌名.mp3",
  "title": "歌名或视频文案",
  "songTitle": "识别到的歌名（可能为空）",
  "songArtist": "识别到的歌手（可能为空）",
  "author": "作者",
  "caption": "视频文案",
  "platform": "douyin | kuaishou | tiktok",
  "source": "share | bugpk | layzz | kuaishou | tikwm",
  "duration": 50,
  "size": 806123,
  "cover": "封面 URL",
  "avatar": "作者头像 URL",
  "cached": false,
  "diag": {"share": "fail", "bugpk": "ok"}
}
```

常用参数：

| 场景 | 命令 |
|---|---|
| 指定输出文件 | `python scripts/extract_audio.py "<链接>" -o bgm.mp3` |
| 裁剪片段 `12s~42s` | `python scripts/extract_audio.py "<链接>" --clip 12-42 -o ring.mp3` |
| 做成铃声（取开头 30 秒） | `python scripts/extract_audio.py "<链接>" --ringtone 30 -o ring.mp3` |
| 做成铃声（自定义 20 秒） | `python scripts/extract_audio.py "<链接>" --ringtone 20` |
| 忽略缓存重新解析 | 加 `--no-cache` |
| 人类可读输出 | 去掉 `--json` |

同一链接的解析结果会缓存在 `~/.cache/short-video-audio`，重复提取几乎瞬时完成。
也可用 `SVA_CACHE_DIR` 改缓存位置。

## 推荐流程

1. **先提取完整音频**（不加裁剪），把 `path`、`songTitle`/`title`、`songArtist`/`author`、`duration` 告诉用户。
2. **如果用户目标是铃声**：默认给 30 秒版本 `--ringtone 30`；曲目较短时可取整首。
   用户指定了时间段就用 `--clip 开始-结束`（支持秒或 `mm:ss`）。
   铃声建议 15~30 秒，起点最好避开前奏，可提示用户如效果不满意可换 `--clip` 区间。
3. 返回的文件路径必须是脚本输出的绝对路径，不要自己拼路径。

## 失败处理

- 返回 `{"ok": false, "msg": ...}` 时，把 `msg` 和 `diag` 里的源状态简要告诉用户。
- 公开解析接口有风控和频率限制：**间隔几秒重试一次**通常能成功；不要连续狂刷。
- TikTok 在部分网络（尤其大陆云服务器）无法访问 `tikwm.com`，会直接失败——如实说明是网络原因，不要谎称成功。
- 解析失败但用户只是想要音乐：可建议用户换一条有效分享链接，或让对方用「文件选择」导入已有音频。
- 参数错误（`--clip` 格式、非平台链接）会以退出码 1 返回，把提示原样转述。

## 环境变量与自建解析源

接口地址全部可配置，详见 `references/providers.md`：

- `SVA_BUGPK_BASE`：抖音 / 快手解析服务根地址
- `SVA_TIKWM_BASE`：TikTok 解析服务根地址
- `SVA_LAYZZ_TOKEN` + `SVA_LAYZZ_ENDPOINT`：可选的抖音备用源（不设置则不启用）
- `SVA_CACHE_DIR`：缓存目录

## 合规提示

本技能仅用于个人学习与自用场景，请勿用于批量抓取、二次分发或侵犯版权 / 平台权益的用途。
音频版权归原作者与平台所有；公开服务部署者需自行评估并承担合规责任。
