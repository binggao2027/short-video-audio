# 解析源与配置

脚本默认使用公开解析服务，不包含任何私有凭证。所有地址都可以通过环境变量覆盖，
方便换成自建服务，或在某个源失效时热切换。

## 环境变量

| 变量 | 默认值 | 说明 |
|---|---|---|
| `SVA_BUGPK_BASE` | `https://api.bugpk.com` | 抖音 `{base}/api/douyin?url=...` 与快手 `{base}/api/kuaishou?url=...` 的解析服务根地址 |
| `SVA_TIKWM_BASE` | `https://www.tikwm.com` | TikTok 解析服务根地址（`{base}/api/?url=...`） |
| `SVA_LAYZZ_ENDPOINT` | `https://proxy.layzz.cn/lyz/getAnalyse` | 抖音备用解析地址（只有设置了 token 才会调用） |
| `SVA_LAYZZ_TOKEN` | 空 | 备用解析服务 token；**不设置则不启用**，仓库里不内置任何 token |
| `SVA_CACHE_DIR` | `~/.cache/short-video-audio` | 解析结果与 MP3 缓存目录（按链接 sha256 复用） |

示例（bash / zsh）：

```bash
export SVA_BUGPK_BASE="https://your-own-parser.example.com"
export SVA_LAYZZ_TOKEN="your-token"
python scripts/extract_audio.py "https://v.douyin.com/xxxx/"
```

Windows PowerShell：

```powershell
$env:SVA_BUGPK_BASE = "https://your-own-parser.example.com"
python scripts/extract_audio.py "https://v.douyin.com/xxxx/"
```

## 各平台解析顺序

| 平台 | 顺序 | 拿到什么 | 备注 |
|---|---|---|---|
| 抖音 | 1. 官方分享页 `_ROUTER_DATA`（`share`） | 视频直链；下载后 ffmpeg 抽音轨 | 不耗第三方额度，但页面受风控时可能拿不到 |
| 抖音 | 2. `bugpk`（`/api/douyin`） | 优先 `music.url` 原声直链；否则 `url` 视频 | 原声直链优先，速度更快、更干净 |
| 抖音 | 3. `layzz`（`/lyz/getAnalyse`） | 视频 `playAddr` | 仅在 `SVA_LAYZZ_TOKEN` 已设置时启用 |
| 快手 | `bugpk`（`/api/kuaishou`） | `music.url`（通常是 `.m4a` 原声）+ `url` 视频 + 作者头像 | 非 mp3 原声会用 ffmpeg 转成 mp3 |
| TikTok | `tikwm`（`/api/?url=`，GET 失败重试 POST） | `music`（mp3 原声）/ `play` / `hdplay` + 作者头像 | 需服务器网络能访问 `tiktok.com` 与 `tikwm.com`；失败时用官方 oEmbed 只补标题提示 |

## 解析源返回结构速查

- `bugpk /api/douyin`：`{code: 200, data: {title, cover, url, duration(毫秒), author: {name}, music: {title, author, url}}}`
- `bugpk /api/kuaishou`：`{code: 200, data: {title, author, avatar, cover, url, time(发布时间戳), music: {name, artist, url, cover}}}`
  - 注意 `time` 是发布时间，**不是**时长。
- `tikwm /api/`：`{code: 0, data: {title, duration, play, hdplay, music, cover, music_info: {title, author, cover}, author: {avatar, nickname, unique_id}}}`
- `layzz`：`{code: "0001", data: {playAddr, cover, desc}}`

## 常见问题

- **解析失败 / 空结果**：公开接口有频率限制和风控，稍等几秒重试一次；仍失败时换链接或换解析源
  （设置自己的 `SVA_BUGPK_BASE`）。
- **TikTok 解析失败**：先确认运行环境能直连 `www.tikwm.com`（很多云服务器/大陆网络访问不了，
  会返回 403 或超时）。
- **没有 ffmpeg**：`pip install imageio-ffmpeg` 后脚本会自动使用它自带的静态 ffmpeg；
  也可安装系统 ffmpeg 并确保在 `PATH` 中。
- **缓存位置**：`~/.cache/short-video-audio`，删除其中对应 `<hash>.mp3/.json` 即可强制重下；
  命令行加 `--no-cache` 可完全绕过缓存。
