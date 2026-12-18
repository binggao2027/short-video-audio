#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
short-video-audio — 短视频分享链接 -> 原声音频（MP3）
================================================================

支持平台：
  - 抖音（v.douyin.com / www.douyin.com / iesdouyin.com）
  - 快手（v.kuaishou.com / www.kuaishou.com）
  - TikTok（vm.tiktok.com / vt.tiktok.com / www.tiktok.com）

用法（命令行）：
  python scripts/extract_audio.py "复制打开抖音… https://v.douyin.com/xxxx/"
  python scripts/extract_audio.py "https://v.kuaishou.com/xxxx" -o bgm.mp3
  python scripts/extract_audio.py "https://v.douyin.com/xxxx/" --ringtone 30
  python scripts/extract_audio.py "https://v.douyin.com/xxxx/" --clip 12-42 --json

用法（Python）：
  from extract_audio import extract
  r = extract("https://v.douyin.com/xxxx/", out="bgm.mp3")
  if r["ok"]:
      print(r["path"], r["title"])

只依赖标准库；转码 / 裁剪需要 ffmpeg（推荐 `pip install imageio-ffmpeg`，
它会自带一个静态 ffmpeg，无需手工安装）。

接口地址全部可用环境变量覆盖，见 references/providers.md。
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

__version__ = "1.0.0"

# ---------------------------------------------------------------------------
# 配置（全部可用环境变量覆盖）
# ---------------------------------------------------------------------------

def _env(name, default=""):
    return (os.environ.get(name) or default).strip()


# 第三方解析服务（公开接口，可能有配额 / 风控，可替换成自建服务）
BUGPK_BASE = _env("SVA_BUGPK_BASE", "https://api.bugpk.com").rstrip("/")
TIKWM_BASE = _env("SVA_TIKWM_BASE", "https://www.tikwm.com").rstrip("/")
# layzz 需要 token 才启用；默认不启用，避免把任何凭证写进仓库
LAYZZ_ENDPOINT = _env("SVA_LAYZZ_ENDPOINT", "https://proxy.layzz.cn/lyz/getAnalyse")
LAYZZ_TOKEN = _env("SVA_LAYZZ_TOKEN", "")

# 缓存目录：默认用户缓存目录，可用 SVA_CACHE_DIR 覆盖
CACHE_DIR = _env("SVA_CACHE_DIR") or os.path.join(
    os.path.expanduser("~"), ".cache", "short-video-audio")

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
_UA_MOBILE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
              "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1")
_TIMEOUT = 60

_FFMPEG = ""


def _ffmpeg():
    """惰性定位 ffmpeg：优先 imageio-ffmpeg 自带的静态二进制，其次 PATH。"""
    global _FFMPEG
    if _FFMPEG:
        return _FFMPEG
    try:
        import imageio_ffmpeg
        _FFMPEG = imageio_ffmpeg.get_ffmpeg_exe() or ""
    except Exception:
        _FFMPEG = ""
    if not _FFMPEG:
        _FFMPEG = shutil.which("ffmpeg") or ""
    return _FFMPEG


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

def _http_get_bytes(url, headers=None, timeout=_TIMEOUT):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _http_get_text(url, headers=None, timeout=_TIMEOUT):
    return _http_get_bytes(url, headers, timeout).decode("utf-8", "ignore")


# ---------------------------------------------------------------------------
# 平台识别 / 链接提取
# ---------------------------------------------------------------------------

_SITE_HOST_RE = re.compile(
    r"(?:douyin\.com|iesdouyin\.com|tiktok\.com|kuaishou\.com|gifshow\.com|kwai\.com|chenzhongtech\.com)",
    re.I)
_URL_RE = re.compile(r'https?://[^\s，,、。！？；：)"\'【】\]]+')


def _extract_url(text):
    """从分享文案里抠出链接：优先含平台域名的 http 链接，其次任意 http 链接，最后裸短链。"""
    if not text:
        return ""
    text = str(text).strip()
    for m in _URL_RE.finditer(text):
        u = m.group(0).rstrip(".,;")
        if _SITE_HOST_RE.search(u):
            return u
    m = _URL_RE.search(text)
    if m:
        cand = m.group(0).rstrip(".,;")
        if _known_host(_host(cand)):
            return cand
    m = re.search(
        r'(?:https?://)?(?:v\.douyin\.com|vm\.tiktok\.com|vt\.tiktok\.com|v\.kuaishou\.com)/[A-Za-z0-9_-]+/?',
        text)
    if m:
        return m.group(0) if m.group(0).startswith("http") else "https://" + m.group(0)
    return ""


def _host(link):
    try:
        h = urllib.parse.urlparse(link if "://" in link else "https://" + link).netloc.lower()
        return h.split("@")[-1].split(":")[0]
    except Exception:
        return (link or "").lower()


def _host_is(host, domain):
    return host == domain or host.endswith("." + domain)


def _known_host(host):
    if not host:
        return False
    return any(_host_is(host, d) for d in (
        "douyin.com", "iesdouyin.com", "tiktok.com",
        "kuaishou.com", "gifshow.com", "kwai.com", "chenzhongtech.com"))


def _is_tiktok(link):
    host = _host(link)
    return _host_is(host, "tiktok.com")


def _is_kuaishou(link):
    host = _host(link)
    return any(_host_is(host, d) for d in ("kuaishou.com", "gifshow.com", "kwai.com", "chenzhongtech.com"))


def _platform(link):
    if _is_tiktok(link):
        return "TikTok"
    if _is_kuaishou(link):
        return "快手"
    return "抖音"


def _platform_code(link):
    if _is_tiktok(link):
        return "tiktok"
    if _is_kuaishou(link):
        return "kuaishou"
    return "douyin"


# ---------------------------------------------------------------------------
# 元数据清洗
# ---------------------------------------------------------------------------

_DEFAULT_TITLE = "短视频音频"

# 平台占位名：「原声」「抖音」这类不是真正的歌名
_JUNK_SONG = re.compile(
    r'^(抖音|douyin|快手|kuaishou|热门|原声|背景音乐|BGM|bgm|纯音乐|'
    r'original\s*(sound|audio)|tiktok)', re.I)
_JUNK_ARTIST = re.compile(
    r'^(抖音|douyin|快手|kuaishou|未知|原声|original\s*(sound|audio)|tiktok)', re.I)


def _clean_title(t):
    t = re.sub(r"\s+", " ", (t or "")).strip()
    return t[:120] or _DEFAULT_TITLE


def _song_only(t):
    t = re.sub(r"\s+", " ", (t or "")).strip()
    t = re.sub(r"^@", "", t)
    if (not t or _JUNK_SONG.search(t) or re.search(r"原声$", t)
            or "创作的原声" in t or "original sound" in t.lower()):
        return ""
    return t[:60]


def _artist_only(a):
    a = re.sub(r"\s+", " ", (a or "")).strip()
    a = re.sub(r"^@", "", a)
    if not a or _JUNK_ARTIST.search(a):
        return ""
    return a[:40]


# ---------------------------------------------------------------------------
# 解析源
# ---------------------------------------------------------------------------

def _parse_bugpk(link):
    """抖音：api.bugpk.com 返回 music.url(原声) 与 url(视频)，失败返回 None。"""
    if not BUGPK_BASE:
        return None
    api = "%s/api/douyin?url=%s" % (BUGPK_BASE, urllib.parse.quote(link, safe=""))
    try:
        d = json.loads(_http_get_text(api, {"User-Agent": _UA}, 30))
        if str(d.get("code")) != "200" or not d.get("data"):
            return None
        data = d["data"]
        music = data.get("music") if isinstance(data.get("music"), dict) else {}
        play = data.get("url") or ""
        music_url = music.get("url") or ""
        if not music_url and not play:
            return None
        author = data.get("author") if isinstance(data.get("author"), dict) else {}
        mt = music.get("title") or ""
        ma = music.get("author") or ""
        song_title = _song_only(mt)
        song_artist = _artist_only(ma)
        caption = _clean_title(data.get("title") or data.get("desc") or "")
        return {
            "music_url": music_url,
            "play_url": play,
            "cover": data.get("cover") or "",
            "title": song_title or caption,
            "song_title": song_title,
            "song_artist": song_artist,
            "caption": caption,
            "author": song_artist or (author.get("name") or ""),
            "duration": int(float(data.get("duration") or 0)),
            "source": "bugpk",
        }
    except Exception:
        return None


def _parse_kuaishou(link):
    """快手：api.bugpk.com/api/kuaishou 返回 music.url(.m4a 原声) 与 url(视频直链)。"""
    if not BUGPK_BASE:
        return None
    api = "%s/api/kuaishou?url=%s" % (BUGPK_BASE, urllib.parse.quote(link, safe=""))
    try:
        d = json.loads(_http_get_text(api, {"User-Agent": _UA}, 35))
        if str(d.get("code")) != "200" or not isinstance(d.get("data"), dict):
            return None
        data = d["data"]
        music = data.get("music") if isinstance(data.get("music"), dict) else {}
        music_url = music.get("url") or ""
        play_url = data.get("url") or ""
        if not music_url and not play_url:
            return None
        nickname = (data.get("author") or "").strip()
        mt = music.get("name") or ""
        ma = music.get("artist") or ""
        song_title = _song_only(mt)
        song_artist = _artist_only(ma)
        if not song_artist and nickname and song_title:
            song_artist = _artist_only(nickname)
        caption = _clean_title(data.get("title") or "")
        # 注意：接口的 time 字段是发布时间戳（毫秒），不是时长，不要当 duration 用
        return {
            "music_url": music_url,
            "play_url": play_url,
            "cover": data.get("cover") or "",
            "avatar": data.get("avatar") or music.get("cover") or data.get("cover") or "",
            "title": song_title or caption,
            "song_title": song_title,
            "song_artist": song_artist,
            "caption": caption,
            "author": song_artist or nickname or "",
            "duration": 0,
            "source": "kuaishou",
        }
    except Exception:
        return None


def _parse_layzz(link):
    """备用解析源 proxy.layzz.cn（需 SVA_LAYZZ_TOKEN）；只返回视频地址，稍后抽音轨。"""
    if not LAYZZ_TOKEN:
        return None
    api = "%s?token=%s&link=%s" % (
        LAYZZ_ENDPOINT, urllib.parse.quote(LAYZZ_TOKEN, safe=""),
        urllib.parse.quote(link, safe=""))
    try:
        d = json.loads(_http_get_text(api, {"User-Agent": _UA}, 30))
        if str(d.get("code")) != "0001" or not d.get("data"):
            return None
        data = d["data"]
        play = data.get("playAddr") or ""
        if not play:
            return None
        return {
            "music_url": "",
            "play_url": play,
            "cover": data.get("cover") or "",
            "title": _clean_title(data.get("desc")),
            "author": "",
            "duration": 0,
            "source": "layzz",
        }
    except Exception:
        return None


def _parse_tiktok(link):
    """TikTok：tikwm 返回原声直链 music 与视频直链 play/hdplay。"""
    hdr = {"User-Agent": _UA, "Accept": "application/json, text/plain, */*",
           "Referer": TIKWM_BASE + "/", "Origin": TIKWM_BASE}
    api = TIKWM_BASE + "/api/?url=" + urllib.parse.quote(link, safe="")
    raw = ""
    try:
        raw = _http_get_text(api, hdr, 25)
    except Exception:
        raw = ""
    if not raw or not raw.lstrip().startswith("{"):
        # 部分网络下 GET 会被拦，换 POST 再试一次
        try:
            body = urllib.parse.urlencode({"url": link}).encode("utf-8")
            req = urllib.request.Request(TIKWM_BASE + "/api/", data=body, headers=hdr)
            with urllib.request.urlopen(req, timeout=25) as r:
                raw = r.read().decode("utf-8", "ignore")
        except Exception:
            return None
    try:
        d = json.loads(raw)
    except Exception:
        return None
    if str(d.get("code")) != "0" or not isinstance(d.get("data"), dict):
        return None
    data = d["data"]
    mi = data.get("music_info") if isinstance(data.get("music_info"), dict) else {}
    au = data.get("author") if isinstance(data.get("author"), dict) else {}
    music_url = data.get("music") or mi.get("play") or ""
    play_url = data.get("hdplay") or data.get("play") or data.get("wmplay") or ""
    if not music_url and not play_url:
        return None
    mt = mi.get("title") or ""
    ma = mi.get("author") or ""
    song_title = _song_only(mt)
    song_artist = _artist_only(ma) if song_title else ""
    caption = _clean_title(data.get("title") or "")
    avatar = au.get("avatar") or ""
    if avatar:
        # 300x300 头像放大，避免全屏播放器发糊
        avatar = re.sub(r":\d+:\d+:", ":1080:1080:", avatar)
    cover = data.get("cover") or data.get("origin_cover") or mi.get("cover") or ""
    return {
        "music_url": music_url,
        "play_url": play_url,
        "cover": cover,
        "avatar": avatar or cover,
        "title": song_title or caption,
        "song_title": song_title,
        "song_artist": song_artist,
        "caption": caption,
        "author": song_artist or au.get("nickname") or au.get("unique_id") or ma or "",
        "duration": int(float(data.get("duration") or 0)),
        "source": "tikwm",
    }


def _tiktok_oembed(link):
    """官方 oEmbed 兜底：只拿标题 / 作者用于报错提示，不含音频地址。"""
    try:
        u = "https://www.tiktok.com/oembed?url=" + urllib.parse.quote(link, safe="")
        d = json.loads(_http_get_text(u, {"User-Agent": _UA}, 15))
        return {"title": _clean_title(d.get("title")),
                "author": _clean_title(d.get("author_name")),
                "cover": d.get("thumbnail_url") or ""}
    except Exception:
        return None


def _json_after(text, marker):
    """从 HTML 中 marker 之后截出第一个完整 JSON 对象（自动处理嵌套花括号）。"""
    i = text.find(marker)
    if i < 0:
        return None
    j = text.find("{", i + len(marker))
    if j < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[j:])
        return obj
    except Exception:
        return None


def _first_url(v):
    if isinstance(v, dict):
        for u in (v.get("url_list") or []):
            if isinstance(u, str) and u.startswith("http"):
                return u
    return ""


def _parse_router_data(link):
    """抖音官方分享页：短链展开后读取页面内 _ROUTER_DATA（优先源，不耗第三方额度）。"""
    try:
        req = urllib.request.Request(link, headers={"User-Agent": _UA_MOBILE})
        with urllib.request.urlopen(req, timeout=20) as r:
            final = r.geturl()
        m_id = re.search(r"/(?:video|note)/(\d+)", final)
        if not m_id and _host(final) != "www.iesdouyin.com":
            # 链接未带 /video/<id> 时，尝试从跳转结果里的 modal_id 等参数找
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(final).query)
            m_id = re.search(r"(\d+)", (qs.get("modal_id") or [""])[0])
        if not m_id:
            return None
        share_id = m_id.group(1)
        cands = [final]
        if "iesdouyin.com/share/" not in final:
            cands.append("https://www.iesdouyin.com/share/video/%s/" % share_id)
        html = ""
        for u in cands:
            for ua in (_UA_MOBILE, _UA):
                try:
                    t = _http_get_text(u, {"User-Agent": ua, "Referer": "https://www.douyin.com/"}, 20)
                except Exception:
                    t = ""
                if "_ROUTER_DATA" in t:
                    html = t
                    break
            if html:
                break
        if not html:
            return None
        data = _json_after(html, "_ROUTER_DATA")
        if not isinstance(data, dict):
            return None
        items = []
        for page in (data.get("loaderData") or {}).values():
            if not isinstance(page, dict):
                continue
            vir = page.get("videoInfoRes")
            if isinstance(vir, dict) and (vir.get("item_list") or []):
                items = vir["item_list"]
                break
        if not items or not isinstance(items[0], dict):
            return None
        it = items[0]
        video = it.get("video") or {}
        music = it.get("music") or {}
        play_uri = ((video.get("play_addr") or {}).get("uri") or "")
        play_url = ""
        if play_uri:
            play_url = ("https://aweme.snssdk.com/aweme/v1/play/?video_id=%s&ratio=720p&line=0"
                        % play_uri)
        if not play_url:
            raw = _first_url(video.get("play_addr"))
            if raw:
                play_url = raw.replace("playwm", "play")
        if not play_url:
            return None
        cover = (_first_url(video.get("cover"))
                 or _first_url(music.get("cover_medium"))
                 or _first_url(music.get("cover_large")))
        author_obj = it.get("author") if isinstance(it.get("author"), dict) else {}
        nickname = author_obj.get("nickname") or ""
        avatar = (_first_url(author_obj.get("avatar_medium"))
                  or _first_url(author_obj.get("avatar_thumb")) or "")
        # 抖音头像默认 100x100，换大图
        avatar = re.sub(r"/aweme/\d+x\d+/", "/aweme/720x720/", avatar)
        mt = music.get("title") or ""
        ma = music.get("author") or ""
        song_title = _song_only(mt)
        song_artist = _artist_only(ma)
        caption = _clean_title(it.get("desc") or "")
        dur = 0
        try:
            raw_dur = float((video.get("duration") or 0) or (music.get("duration") or 0) or 0)
            dur = int(raw_dur / 1000 if raw_dur > 10000 else raw_dur)
        except Exception:
            dur = 0
        return {
            "music_url": "",
            "play_url": play_url,
            "cover": cover,
            "avatar": avatar,
            "title": song_title or caption,
            "song_title": song_title,
            "song_artist": song_artist,
            "caption": caption,
            "author": song_artist or nickname or "",
            "duration": dur,
            "source": "share",
        }
    except Exception:
        return None


_LAST_DIAG = {}


def _resolve(link):
    """按平台选择解析源，返回 (info, diag)。"""
    diag = {}
    if _is_tiktok(link):
        info = _parse_tiktok(link)
        diag["tikwm"] = "ok" if info else "fail"
        return info, diag
    if _is_kuaishou(link):
        info = _parse_kuaishou(link)
        diag["kuaishou"] = "ok" if info else "fail"
        return info, diag
    for name, fn in (("share", _parse_router_data), ("bugpk", _parse_bugpk), ("layzz", _parse_layzz)):
        info = fn(link)
        diag[name] = "ok" if info else "fail"
        if info:
            return info, diag
    return None, diag


# ---------------------------------------------------------------------------
# 下载与转码
# ---------------------------------------------------------------------------

def _download(url, dest, referer=None, min_bytes=2000):
    if not referer:
        low = url.lower()
        if "tiktokcdn" in low or "tiktok" in low:
            referer = "https://www.tiktok.com/"
        elif "kwimgs" in low or "yximgs" in low or "kuaishou" in low:
            referer = "https://www.kuaishou.com/"
        else:
            referer = "https://www.douyin.com/"
    data = _http_get_bytes(url, {"User-Agent": _UA, "Referer": referer}, _TIMEOUT)
    if not data or len(data) < min_bytes:
        return False
    with open(dest, "wb") as f:
        f.write(data)
    return True


def _probe_duration(path):
    exe = _ffmpeg()
    if not exe:
        return 0
    try:
        r = subprocess.run([exe, "-i", path], timeout=30,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out = (r.stderr or b"").decode("utf-8", "ignore")
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+)", out)
        if m:
            h, mi, s = map(int, m.groups())
            return h * 3600 + mi * 60 + s
    except Exception:
        pass
    return 0


def _run_ffmpeg(vid, mp3, timeout=180, clip=None):
    """视频 / 任意音频 -> MP3；clip=(start, end) 秒时同时裁剪。"""
    exe = _ffmpeg()
    if not exe:
        return False, "未找到 ffmpeg，请先安装：pip install imageio-ffmpeg"
    cmd = [exe, "-y", "-i", vid]
    if clip:
        cmd += ["-ss", str(clip[0]), "-to", str(clip[1])]
    cmd += ["-vn", "-acodec", "libmp3lame", "-b:a", "128k", mp3]
    try:
        subprocess.run(cmd, timeout=timeout, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, check=True)
        return True, ""
    except subprocess.CalledProcessError as e:
        return False, "转码失败：" + ((e.stderr or b"")[:200].decode("utf-8", "ignore"))
    except Exception as e:
        return False, "转码异常：" + str(e)[:80]


# ---------------------------------------------------------------------------
# 输出路径 / 裁剪参数
# ---------------------------------------------------------------------------

def _safe_name(name):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", str(name or "")).strip(" ._")
    name = re.sub(r"\s+", " ", name)
    return name[:60] or _DEFAULT_TITLE


def _unique_path(path):
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    for i in range(2, 1000):
        p = "%s (%d)%s" % (stem, i, ext)
        if not os.path.exists(p):
            return p
    return path


def _parse_ts(s):
    """'12' / '12.5' / '01:02' / '1:02:03' -> 秒（float）。"""
    s = str(s).strip()
    if not s:
        raise ValueError("空时间")
    parts = s.split(":")
    try:
        nums = [float(p) for p in parts]
    except Exception:
        raise ValueError("时间格式不对：%s" % s)
    if len(nums) == 1:
        return nums[0]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    raise ValueError("时间格式不对：%s" % s)


def parse_clip(expr):
    """'START-END'（秒或 mm:ss）-> (start, end)；允许 START 省略为 0-30。"""
    if expr is None:
        return None
    s = str(expr).strip()
    m = re.match(r"^\s*([0-9:.]+)\s*-\s*([0-9:.]+)\s*$", s)
    if not m:
        raise ValueError("裁剪格式应为 开始-结束，例如 12-42 或 00:12-00:42")
    start, end = _parse_ts(m.group(1)), _parse_ts(m.group(2))
    if end <= start:
        raise ValueError("裁剪结束时间必须大于开始时间")
    return (start, end)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def _cache_key(link):
    return hashlib.sha256(link.encode("utf-8")).hexdigest()[:24]


def _finalize(src_mp3, meta, out, clip):
    """把缓存 / 临时 MP3 变成最终输出：裁剪（可选）并复制到 out 路径。"""
    exe = _ffmpeg()
    if clip and not exe:
        return {"ok": False, "msg": "裁剪需要 ffmpeg，请先安装：pip install imageio-ffmpeg"}
    title = meta.get("songTitle") or meta.get("title") or _DEFAULT_TITLE
    if out:
        out = os.path.abspath(os.path.expanduser(out))
        if os.path.isdir(out):
            out = os.path.join(out, _safe_name(title) + ".mp3")
    else:
        out = os.path.abspath(_unique_path(os.path.join(os.getcwd(), _safe_name(title) + ".mp3")))
    parent = os.path.dirname(out)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)

    if clip:
        ok, em = _run_ffmpeg(src_mp3, out, clip=clip)
        if not ok:
            return {"ok": False, "msg": em}
    else:
        shutil.copyfile(src_mp3, out)

    meta = dict(meta)
    meta["ok"] = True
    meta["path"] = out
    meta["size"] = os.path.getsize(out) if os.path.isfile(out) else 0
    if clip:
        meta["clip"] = {"start": clip[0], "end": clip[1]}
        meta["duration"] = _probe_duration(out)
    elif not meta.get("duration"):
        meta["duration"] = _probe_duration(out)
    return meta


def extract(text, out=None, clip=None, use_cache=True, ringtone=None):
    """
    从分享文案 / 链接提取 MP3。

    参数：
      text      分享文案或链接（可以是整段复制口令，会自动抠出链接）
      out       输出路径（文件或目录）；None 则保存到当前目录，按歌名命名
      clip      (start, end) 秒；只输出这一段（需要 ffmpeg）
      ringtone  数字秒数；等价于 clip=(0, ringtone)，如 30 表示取前 30 秒
      use_cache 是否使用缓存目录（默认开启，按链接 sha256 复用）

    返回 dict：ok / path / title / songTitle / songArtist / author / caption /
               platform / source / duration / size / cover / avatar / cached / diag
    """
    raw = (text or "").strip()
    if not raw:
        return {"ok": False, "msg": "缺少链接"}
    link = _extract_url(raw) or raw
    if not _known_host(_host(link)):
        return {"ok": False, "msg": "这不是抖音 / 快手 / TikTok 链接"}
    plat = _platform(link)
    plat_code = _platform_code(link)

    if clip is None and ringtone is not None:
        try:
            secs = float(ringtone)
        except Exception:
            return {"ok": False, "msg": "ringtone 时长应为秒数，例如 30"}
        if secs <= 0:
            return {"ok": False, "msg": "ringtone 时长必须大于 0"}
        clip = (0.0, secs)
    if clip is not None:
        clip = (float(clip[0]), float(clip[1]))
        if clip[1] <= clip[0]:
            return {"ok": False, "msg": "裁剪结束时间必须大于开始时间"}
        if not _ffmpeg():
            return {"ok": False, "msg": "裁剪需要 ffmpeg，请先安装：pip install imageio-ffmpeg"}

    os.makedirs(CACHE_DIR, exist_ok=True)
    key = _cache_key(link)
    cache_mp3 = os.path.join(CACHE_DIR, key + ".mp3")
    meta_path = os.path.join(CACHE_DIR, key + ".json")

    # ---- 缓存命中 ----
    if use_cache and os.path.isfile(cache_mp3) and os.path.isfile(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            meta.update({"platform": plat_code, "cached": True, "diag": {}})
            meta.pop("path", None)
            meta.pop("clip", None)
            return _finalize(cache_mp3, meta, out, clip)
        except Exception:
            pass

    # ---- 解析 ----
    info, diag = _resolve(link)
    if not info:
        msg = "解析失败：%s 风控或解析接口繁忙，请稍后重试一次" % plat
        if _is_tiktok(link):
            hint = _tiktok_oembed(link)
            if hint and hint.get("title"):
                msg += "；已识别视频：%s" % hint["title"][:40]
        return {"ok": False, "msg": msg, "diag": diag}

    if use_cache:
        work = tempfile.mkdtemp(prefix="sva-")
        target = cache_mp3
    else:
        work = tempfile.mkdtemp(prefix="sva-")
        target = os.path.join(work, "full.mp3")

    try:
        got = False
        dur = info.get("duration") or 0
        # 优先：原声直链（TikTok 是 mp3，快手是 m4a），非 mp3 需转码
        if info.get("music_url"):
            murl = info["music_url"]
            is_mp3 = ".mp3" in murl.lower().split("?")[0]
            m = os.path.join(work, "m" + (".mp3" if is_mp3 else ".m4a"))
            try:
                got = _download(murl, m, min_bytes=5000)
            except Exception:
                got = False
            if got:
                if is_mp3 or not _ffmpeg():
                    shutil.copyfile(m, target)
                else:
                    conv = os.path.join(work, "am.mp3")
                    ok, _ = _run_ffmpeg(m, conv)
                    if ok and os.path.isfile(conv) and os.path.getsize(conv) > 1000:
                        shutil.copyfile(conv, target)
                    else:
                        # 没有 ffmpeg 时直接把原声容器交出去（部分播放器可播 m4a）
                        shutil.copyfile(m, target)
                got = True

        # 其次：下载视频，抽音轨
        if not got:
            if not info.get("play_url"):
                return {"ok": False, "msg": "解析结果里没有可下载的地址，请重新复制%s分享链接" % plat}
            if not _ffmpeg():
                return {"ok": False, "msg": "该视频没有独立原声，抽音轨需要 ffmpeg：pip install imageio-ffmpeg"}
            vid = os.path.join(work, "v.mp4")
            a = os.path.join(work, "a.mp3")
            try:
                ok = _download(info["play_url"], vid, min_bytes=5000)
            except Exception:
                ok = False
            if not ok:
                return {"ok": False, "msg": "视频下载失败（链接可能已过期，请重新复制%s分享链接）" % plat}
            dur = dur or _probe_duration(vid)
            ok, em = _run_ffmpeg(vid, a)
            if not ok or not os.path.isfile(a) or os.path.getsize(a) < 1000:
                return {"ok": False, "msg": em or "音频生成失败"}
            shutil.copyfile(a, target)

        meta = {
            "ok": True,
            "title": (info.get("title") or _DEFAULT_TITLE)[:60],
            "songTitle": (info.get("song_title") or "")[:60],
            "songArtist": (info.get("song_artist") or "")[:40],
            "caption": (info.get("caption") or "")[:120],
            "author": info.get("author") or "",
            "platform": plat_code,
            "source": info.get("source") or "",
            "duration": dur,
            "cover": info.get("cover") or "",
            "avatar": info.get("avatar") or "",
            "diag": diag,
        }
        if use_cache:
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False)
        result = _finalize(target, meta, out, clip)
        result["cached"] = False
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


# 兼容旧调用名
prefetch_browser = lambda: None  # noqa: E731


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _print_human(r):
    if not r.get("ok"):
        print("[失败] %s" % r.get("msg", "未知错误"))
        if r.get("diag"):
            print("诊断：%s" % json.dumps(r["diag"], ensure_ascii=False))
        return
    print("[成功] %s" % r.get("path"))
    title = r.get("songTitle") or r.get("title") or ""
    artist = r.get("songArtist") or r.get("author") or ""
    if title:
        print("  歌名：%s%s" % (title, ("  /  " + artist) if artist else ""))
    dur = r.get("duration") or 0
    if dur:
        print("  时长：%s" % ("%d:%02d" % (dur // 60, dur % 60)))
    if r.get("size"):
        print("  大小：%.1f KB" % (r["size"] / 1024.0))
    if r.get("clip"):
        print("  片段：%s ~ %s 秒" % (r["clip"]["start"], r["clip"]["end"]))
    print("  平台：%s  来源：%s%s" % (r.get("platform"), r.get("source"), "  (缓存)" if r.get("cached") else ""))


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        prog="extract_audio",
        description="从抖音 / 快手 / TikTok 分享链接提取原声音频（MP3），可裁剪成铃声片段。",
        epilog='示例：\n  extract_audio.py "8.88 复制打开抖音… https://v.douyin.com/xxxx/"\n  extract_audio.py "https://v.kuaishou.com/xxxx" -o bgm.mp3\n  extract_audio.py "https://v.douyin.com/xxxx/" --ringtone 30\n  extract_audio.py "https://v.douyin.com/xxxx/" --clip 12-42',
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("share", nargs="+", help="分享链接或整段分享文案（可含多个词，会自动拼接）")
    ap.add_argument("-o", "--output", help="输出 MP3 路径（文件或目录）；不填则保存到当前目录并按歌名命名")
    ap.add_argument("--clip", help="裁剪区间 START-END（秒或 mm:ss），例如 12-42 或 00:12-00:42")
    ap.add_argument("--ringtone", nargs="?", const=30, type=float, metavar="SEC",
                    help="裁剪成铃声：取开头 SEC 秒（默认 30）")
    ap.add_argument("--no-cache", action="store_true", help="忽略缓存，重新解析下载")
    ap.add_argument("--json", action="store_true", help="输出 JSON（便于脚本调用）")
    ap.add_argument("--version", action="version", version="short-video-audio " + __version__)
    args = ap.parse_args(argv)

    text = " ".join(args.share)
    try:
        clip = parse_clip(args.clip) if args.clip else None
    except ValueError as e:
        ap.error(str(e))
    if args.ringtone is not None and args.ringtone <= 0:
        ap.error("--ringtone 必须大于 0")
    try:
        r = extract(text, out=args.output, clip=clip, use_cache=not args.no_cache,
                    ringtone=(args.ringtone if clip is None else None))
    except KeyboardInterrupt:
        print("[失败] 已取消", file=sys.stderr)
        return 130
    except Exception as e:
        r = {"ok": False, "msg": "未预期错误：%s: %s" % (type(e).__name__, e)}
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        _print_human(r)
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
