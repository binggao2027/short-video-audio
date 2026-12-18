# short-video-audio

> 把抖音 / 快手 / TikTok 的分享链接，变成一份干净的 MP3；还能顺手裁成 15~30 秒的手机铃声片段。

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-8A6CF6)](SKILL.md)
[![License](https://img.shields.io/badge/License-MIT-22c55e)](LICENSE)
[![Dependencies](https://img.shields.io/badge/deps-stdlib%20%2B%20ffmpeg-0ea5e9)](#安装)

很多人是在刷抖音、快手时听到一段特别好听的原声或博主翻唱，想存到自己手机里反复听、当铃声。
但通用的下载工具要么要装浏览器插件、怕 cookie 失效，要么下载的是带水印的整段视频，还要自己再找工具转音频。
这个项目只做一件事：**粘贴分享文案 → 得到可离线播放的 MP3 → 需要时直接裁好铃声片段**。

它同时是一个：

- 🛠️ **命令行工具 / Python 库**：`python scripts/extract_audio.py "<分享链接>"`
- 🤖 **Agent Skill**：放进 Claude Code / Codex / Cursor 等支持 `SKILL.md` 的 Agent，说一句话就能提取（还可直接剪好 30 秒铃声）

---

## 特性

- **多平台**：抖音、快手、TikTok 的分享文案 / 短链 / 完整链接自动识别（整段复制文案也能自动抠出链接）。
- **音质优先**：优先取平台「原声直链」；没有独立原声时才下载视频、用 ffmpeg 抽取 128kbps MP3。
- **多源回退**：抖音按「官方分享页 → bugpk → 可选的 layzz」依次尝试，任一源成功即返回，并给出每个源的诊断结果。
- **铃声裁剪**：`--ringtone 30` 取开头 30 秒，`--clip 12-42`（秒或 `mm:ss`）精确截取任意片段，一步得到可做铃声的 MP3。
- **结果缓存**：按链接 sha256 缓存，同一链接重复提取毫秒级复用；`--no-cache` 可强制重解析。
- **轻依赖**：核心只用 Python 标准库；ffmpeg 通过 `imageio-ffmpeg` 安装即可，无需配置系统环境。
- **接口可配置**：所有第三方解析地址用环境变量覆盖，不内置任何私有 token。

## 快速开始

```bash
git clone https://github.com/binggao2027/short-video-audio.git
cd short-video-audio
pip install -r requirements.txt   # 只为拿到自带 ffmpeg 的 imageio-ffmpeg；不装也能提取独立原声

# 粘贴整段分享文案也行
python scripts/extract_audio.py "8.88 复制打开抖音，看看【XXX 的作品】… https://v.douyin.com/xxxx/"

# 指定输出
python scripts/extract_audio.py "https://v.kuaishou.com/xxxx" -o bgm.mp3

# 直接裁成 30 秒铃声
python scripts/extract_audio.py "https://v.douyin.com/xxxx/" --ringtone 30 -o ring.mp3

# 精确截取第 12~42 秒
python scripts/extract_audio.py "https://v.douyin.com/xxxx/" --clip 12-42 -o ring.mp3

# 给脚本 / Agent 用：输出 JSON
python scripts/extract_audio.py "https://v.douyin.com/xxxx/" --json
```

成功输出示例：

```text
[成功] D:\Music\成都.mp3
  歌名：成都  /  赵雷
  时长：0:50
  大小：806.2 KB
  平台：douyin  来源：share
```

`--ringtone` / `--clip` 需要 ffmpeg（`pip install imageio-ffmpeg` 即可，脚本会自动找到它）。

## 作为 Agent Skill 使用

本仓库根目录的 [`SKILL.md`](SKILL.md) 就是技能定义，`scripts/extract_audio.py` 是它调用的脚本。

**Claude Code**：

```bash
git clone https://github.com/binggao2027/short-video-audio.git ~/.claude/skills/short-video-audio
```

**Codex / Cursor / 其他支持 Agent Skills 的客户端**：把整个仓库放到对应客户端的 skills 目录即可
（常见为 `~/.codex/skills/short-video-audio`、`~/.cursor/skills/short-video-audio`，以客户端文档为准）。

之后直接对 Agent 说：

> 帮我把这个抖音链接里的音乐提取出来存成 MP3：`https://v.douyin.com/xxxx/`

> 把这首快手原声做成 30 秒的来电铃声

Agent 会自动调用脚本、读取返回的 `path` / 歌名 / 歌手，并把结果告诉你。

## 作为 Python 库使用

```python
from scripts.extract_audio import extract

r = extract("复制打开抖音… https://v.douyin.com/xxxx/", out="bgm.mp3")
if r["ok"]:
    print(r["path"], r["songTitle"], r["songArtist"], r["duration"])
else:
    print(r["msg"], r.get("diag"))

# 只要铃声片段
r = extract("https://v.kuaishou.com/xxxx", out="ring.mp3", ringtone=30)
```

`extract()` 返回字段：`ok`、`path`、`title`、`songTitle`、`songArtist`、`author`、`caption`、
`platform`、`source`、`duration`（秒）、`size`（字节）、`cover`、`avatar`、`cached`、`diag`。

## 工作原理

```text
分享文案 / 链接
      │  _extract_url：优先抓平台域名链接，兼容裸短链
      ▼
平台识别（douyin / kuaishou / tiktok）
      │
      ├─ 抖音   ├─ 1. 官方分享页 _ROUTER_DATA（share）→ 视频直链 → ffmpeg 抽音轨
      │         ├─ 2. api.bugpk.com/api/douyin → 原声直链优先，否则视频直链
      │         └─ 3. layzz 备用源（设置 SVA_LAYZZ_TOKEN 后启用）
      │
      ├─ 快手   └─ api.bugpk.com/api/kuaishou → 原声(.m4a) 直链 → ffmpeg 转 MP3；否则视频抽音轨
      │
      └─ TikTok └─ tikwm（GET 失败重试 POST）→ 原声 mp3 直链优先，否则视频抽音轨
      ▼
下载到临时目录（按平台带 Referer） → 缓存 / 转码
      ▼
裁剪（--clip / --ringtone，ffmpeg）→ 最终 MP3 + 元数据
```

各解析源返回字段、配置项和排障方式见 [`references/providers.md`](references/providers.md)。

## 配置

| 环境变量 | 默认 | 说明 |
|---|---|---|
| `SVA_BUGPK_BASE` | `https://api.bugpk.com` | 抖音 / 快手解析服务根地址 |
| `SVA_TIKWM_BASE` | `https://www.tikwm.com` | TikTok 解析服务根地址 |
| `SVA_LAYZZ_ENDPOINT` | `https://proxy.layzz.cn/lyz/getAnalyse` | 抖音备用解析地址（需 token） |
| `SVA_LAYZZ_TOKEN` | 空 | 备用解析 token；为空时跳过该源 |
| `SVA_CACHE_DIR` | `~/.cache/short-video-audio` | 缓存目录 |

公开解析接口有频率限制且可能随时变更。被刷爆或失效时，把它们指向你自己的解析服务即可，
不需要改代码。

## 测试

```bash
python -m unittest discover -s tests -v
```

测试不访问外网：解析逻辑全部用固定 fixture + mock；转码 / 裁剪用例在本机有 ffmpeg 时自动执行，否则跳过。

## 已知限制

- **TikTok 依赖网络环境**：需要运行环境能访问 `tiktok.com` / `tikwm.com`。大陆网络或部分云服务器会超时 / 403；
  代码路径已支持，网络不通时会明确报错并尝试用官方 oEmbed 补视频标题。
- **公开解析源不稳定**：bugpk 等公开接口有额度与风控，高峰期可能偶发失败，重试一次或换用自建源通常可恢复。
- **抖音分享页风控**：`share` 源拿不到时会自动回退第三方源，不需要手动干预。
- **仅音频**：不提供去水印视频下载、账号批量抓取、歌词识别；一次处理一条链接。
- **铃声写入系统**：本仓库只负责产出 MP3（含裁剪好的铃声片段）；直接写入安卓系统来电 / 通知铃声
  需要原生 App 权限（见下方「配套产品」）。

## 合规与免责声明

- 本项目仅用于**个人学习与自用**，请勿用于批量抓取、二次分发、商业盗用或规避平台限制。
- 音频版权归原作者与平台所有；请尊重创作者权益，不要将提取的音频公开传播或用于商业用途。
- 项目不包含任何破解、绕过付费或私有凭证；解析依赖公开可访问的第三方服务，其可用性与合法性由使用者自行评估。
- 因使用本项目产生的任何纠纷或损失，作者不承担责任。

## 配套产品

如果你不想碰命令行，可以使用同一套解析能力的成品：

- **声屿（网页版，iPhone / 安卓浏览器均可）**：<https://tingjie-listen.app.workbuddy.host/?sharecode=MY3EEVPECV>
- **声屿安卓版（APK）**：在 App 曲库内一键扫描本机音乐、粘贴短视频链接提取音频、裁剪并直接写入系统来电 / 通知铃声。

## Roadmap

- [ ] 快手失败时的备用解析源
- [ ] 批量文本文件输入（每行一条链接）
- [ ] 封面 / 头像自动嵌入 MP3 ID3 标签
- [ ] 输出 WAV / M4A 可选格式
- [ ] 更多平台（小红书、B 站、微信视频号）调研与接入

欢迎 issue 反馈失效链接与解析源变化，或直接 PR。

## License

[MIT](LICENSE)
