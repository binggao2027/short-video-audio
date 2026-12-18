# short-video-audio

> 把抖音 / 快手 / TikTok 的分享链接，变成一份干净的 MP3；还能顺手裁成 15~30 秒的手机铃声片段。

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-Claude%20Code%20%7C%20Codex%20%7C%20Cursor-8A6CF6)](SKILL.md)
[![License](https://img.shields.io/badge/License-MIT-22c55e)](LICENSE)
[![Dependencies](https://img.shields.io/badge/deps-stdlib%20%2B%20ffmpeg-0ea5e9)](#快速开始)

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

## 命令行界面（CLI）参考

```text
用法：python scripts/extract_audio.py "<分享文案或链接>" [选项]
```

| 参数 | 说明 |
|---|---|
| `share` | 必填。分享链接或整段分享文案（可含空格、多个词，会自动拼接并抠出链接）；整段口令、裸短链 `v.douyin.com/xxx` 都支持 |
| `-o, --output PATH` | 输出路径：可以是文件（如 `bgm.mp3`）或已存在的目录（按歌名自动命名）；不填则保存到当前目录，按歌名命名并自动去重（`歌名 (2).mp3`） |
| `--clip START-END` | 只输出这一段，单位秒或 `mm:ss` / `h:mm:ss`，如 `12-42`、`00:12-00:42`；需要 ffmpeg |
| `--ringtone [SEC]` | 铃声模式：取开头 `SEC` 秒（不写数字默认 30，如 `--ringtone`、`--ringtone 20`）；等价于 `--clip 0-SEC`，需要 ffmpeg |
| `--no-cache` | 忽略缓存，重新解析下载 |
| `--json` | 输出机器可读 JSON（便于脚本 / Agent 调用）；不加则输出中文可读结果 |
| `--version` | 打印版本号 |
| `-h, --help` | 查看帮助与示例 |

**退出码**

| 退出码 | 含义 |
|---|---|
| `0` | 成功（JSON 中 `ok: true`） |
| `1` | 失败（JSON 中 `ok: false`）：非平台链接、解析失败、下载或转码失败、裁剪失败、缺 ffmpeg 等，详见 `msg` 与 `diag`，提示语为中文 |
| `2` | 命令行参数错误（argparse 用法错误）：缺链接、`--clip` 格式不对、`--ringtone` ≤ 0 等 |
| `130` | 用户按 Ctrl+C 取消 |

**`--json` 输出字段**

| 字段 | 类型 | 说明 |
|---|---|---|
| `ok` | bool | 是否成功；失败时给出 `msg`（中文原因），可能附带 `diag` |
| `msg` | string | 仅失败时出现，中文错误说明 |
| `path` | string | 成功时出现，最终 MP3 的**绝对路径** |
| `title` | string | 歌曲名或视频文案（最多 60 字） |
| `songTitle` | string | 识别到的歌名（可能为空串） |
| `songArtist` | string | 识别到的歌手（可能为空串） |
| `author` | string | 作者 / 博主昵称 |
| `caption` | string | 视频文案（最多 120 字） |
| `platform` | string | `douyin` / `kuaishou` / `tiktok` |
| `source` | string | 命中的解析源：抖音 `share` / `bugpk` / `layzz`，快手 `kuaishou`，TikTok `tikwm` |
| `duration` | number | 音频时长（秒）；裁剪后为裁剪片的时长 |
| `size` | number | 输出文件大小（字节） |
| `cover` | string | 封面图 URL（可能为空） |
| `avatar` | string | 作者头像 URL（可能为空） |
| `cached` | bool | 是否复用缓存（`--no-cache` 时为 `false`） |
| `clip` | object | 仅裁剪时出现：`{"start": 12.0, "end": 42.0}` |
| `diag` | object | 各解析源状态，如 `{"share": "fail", "bugpk": "ok"}`；缓存命中时为空对象 |

**失败示例**

```text
$ python scripts/extract_audio.py "https://example.com/abc"
[失败] 这不是抖音 / 快手 / TikTok 链接
退出码 1
```

```json
{
  "ok": false,
  "msg": "解析失败：抖音 风控或解析接口繁忙，请稍后重试一次",
  "diag": {"share": "fail", "bugpk": "fail: ...", "layzz": "skip"}
}
```

> 输出文件名会过滤 `\/:*?"<>|` 等非法字符，最长 60 字符；同名已存在时自动追加序号，不会覆盖已有文件。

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
  需要原生 App 权限（见下方「配套成品：声屿 App」）。

## 合规与免责声明

- 本项目仅用于**个人学习与自用**，请勿用于批量抓取、二次分发、商业盗用或规避平台限制。
- 音频版权归原作者与平台所有；请尊重创作者权益，不要将提取的音频公开传播或用于商业用途。
- 项目不包含任何破解、绕过付费或私有凭证；解析依赖公开可访问的第三方服务，其可用性与合法性由使用者自行评估。
- 因使用本项目产生的任何纠纷或损失，作者不承担责任。

## 配套成品：声屿 App（功能与界面）

如果你不想碰命令行，可以使用同一套解析能力做成的现成产品「声屿」——一个纯本地音乐播放器：
**把短视频里的博主原声收进手机曲库，离线听、看歌词、裁片段，安卓版还能一键设成来电 / 通知铃声。**
完整的功能清单、界面线框图与每个弹窗的步骤说明见 **[docs/shengyu-app.md](docs/shengyu-app.md)**，下面是速览。

### 两种形态

| | 网页版（PWA） | 安卓版（APK · v40） |
|---|---|---|
| 入门方式 | 手机浏览器访问 <https://tingjie-listen.app.workbuddy.host/?sharecode=MY3EEVPECV>，可「添加到主屏幕」 | 安装 `shengyu-v40.apk`（向作者获取；WebView 壳加载同一线上页面） |
| iPhone | ✅ 浏览器直接用，可添加到主屏幕 | — |
| 短视频链接提取 MP3 | ✅ 抖音 / 快手 / TikTok | ✅ |
| 导入本地音乐 | 文件选择（多选 / 文件夹） | ✅ **一键扫描本机音乐**，勾选即导入，不需找文件夹 |
| 歌词自动识别 | ✅ 歌名匹配 + 按唱的内容听写 | ✅ |
| 裁剪片段 | ✅ 波形 + 起止滑块 + 试听 | ✅ |
| 设为系统铃声 | 导出文件 + 系统分享 / 分步图文引导 | ✅ **一步写入**：来电铃声 / 通知铃声 |

> iPhone 受系统限制无法由网页直接改铃声：导出音频后存到「文件」，用库乐队 GarageBand 转为电话铃声（App 内有分步指引）。

### 界面结构

单页应用，固定四层：**顶栏**（品牌 + 全局搜索）→ **页面内容**（底部悬浮 dock 三个页签：音乐 / 曲库 / 我的）→ **迷你播放条**（封面、歌名、当前歌词、播放 / 下一首、进度线）→ **全屏播放页**（从底部滑出，覆盖 dock）。

```text
┌──────────────────────────────────┐
│ 声屿                         🔍  │  顶栏
├──────────────────────────────────┤
│           当前页面内容            │  音乐 / 曲库 / 我的
├──────────────────────────────────┤
│ ▁▁▁▁ 封面  歌名 / 歌手   ▶  ⏭  │  迷你播放条
├──────────────────────────────────┤
│     🎵 音乐    📁 曲库    👤 我的  │  底部悬浮 dock
└──────────────────────────────────┘
```

| 页面 | 主要元素 | 能做什么 |
|---|---|---|
| **音乐**（首页） | 时段问候、「继续收听」卡、「把喜欢的歌收进来」两张卡（导入本地音乐 / 导入整个文件夹）、「粘贴抖音 / 快手 / TikTok 链接」卡、「最近加入」最多 3 首 | 粘贴链接提取音轨 → 保存并播放；导入本机音频；继续上次播放 |
| **曲库** | 统计（首数 / 占用 / 带歌词数）、筛选（全部 / 收藏 / 有歌词 / 片段 / 链接）、排序（最新 / 名称 / 时长）、快捷导入按钮、歌曲列表 | 点行播放；行右侧 ▤ 裁剪片段、🔔 设为铃声、🗑 删除；链接型条目只可删除 |
| **我的** | 个人信息与统计、收藏 / 历史切换、**6 套皮肤**（极夜极光 / 深海潮汐 / 落日琥珀 / 樱粉物语 / 薄荷晴空 / 燕麦拿铁）、歌词字幕（显示开关、字号 小 / 标准 / 大、自动识别说明）、播放（倍速、4 种播放模式、睡眠定时）、其他（安装到桌面、清空收听历史） | 换肤、调歌词、锁屏续播模式、收藏与历史 |
| **全屏播放页** | 收起 / 收藏 ♥、旋转封面、逐行滚动歌词（当前句高亮，点句跳转）、歌名歌手、可拖动进度条、↺15 / ⏮ / ▶⏸ / ⏭ / ↻15、循环模式芯片、「歌词不对」 | 播控、拖进度、换歌词（候选 / 按唱的内容重新听写）、收藏、锁屏媒体控制 |
| **搜索层** | 搜索框、热词（夜航 / 通勤 / 睡前 / 纯音乐 / 抖音 / 片段）、最近收听、结果列表 | 按歌名 / 歌手 / 专辑实时搜全曲库 |

### 核心流程

1. **粘贴链接 → 存进曲库**：粘贴整段分享文案 → 「解析并提取音频」→ 成功页显示博主头像、歌名 / 歌手 / 时长 / 文案 → 「保存到曲库并播放」→ 自动跳回音乐页播放并在后台识别歌词；失败页可「再试一次 / 打开原视频 / 导入本地音频」。
2. **一键导入本机音乐（安卓 APK）**：首页点「导入本地音乐」→ 授权「音乐和音频」→ 列出本机音乐（含搜索、全选、清空，默认全选）→ 「导入选中」→ 逐首显示进度 → 跳回首页；被拒 / 失败 / 没找到都可「改用文件选择」。
3. **裁剪片段**：曲库行 ▤ → 波形 + 起点 / 终点滑块（默认开头 30 秒）→ 「试听片段」→ 「保存到曲库」，生成「原歌名 · 起-止 片段」，专辑记为「片段剪辑」。
4. **设为手机铃声**：安卓 APK 曲库行 🔔 → 选「设为来电铃声」或「设为通知铃声」→ 首次会跳系统「允许修改系统设置」，允许后返回自动完成并写入系统默认铃声；网页版走系统分享「设为铃声」或自动下载 + Android / iPhone 分步引导。
5. **歌词**：播放即自动识别，无需手动加字幕 —— 先按歌名 / 歌手 / 时长匹配歌词库，不命中就把音频按唱的内容听写；听写认出了原曲会顺手把视频文案标题换成真实歌名、歌手并补专辑封面。

### 数据与权限

- 曲库音频、歌词、收藏、历史、皮肤全部保存在本机（IndexedDB / localStorage），不上传、无账号；只有链接解析、歌词查询、内容听写会经过服务器。
- 安卓权限：读取本机音乐（Android 13+ 为「音乐和音频」，12 及以下为存储读取）、允许修改系统设置（仅设铃声时）、写入「音乐 / 声屿铃声」目录。
- 当前版本 **v40**，网页端与 APK 版本号同步，由 `python build-release.py vNN` 统一升级并打包。

## Roadmap

- [ ] 快手失败时的备用解析源
- [ ] 批量文本文件输入（每行一条链接）
- [ ] 封面 / 头像自动嵌入 MP3 ID3 标签
- [ ] 输出 WAV / M4A 可选格式
- [ ] 更多平台（小红书、B 站、微信视频号）调研与接入

欢迎 issue 反馈失效链接与解析源变化，或直接 PR。

## License

[MIT](LICENSE)
