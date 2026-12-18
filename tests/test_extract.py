# -*- coding: utf-8 -*-
"""单元测试：不依赖外网（网络请求全部 mock）。

运行：
  python -m unittest discover -s tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import extract_audio as ea  # noqa: E402


class UrlTest(unittest.TestCase):
    def test_extract_url_prefers_platform_link(self):
        text = "看看这个 https://example.com/a 复制打开抖音 https://v.douyin.com/B3R_Kr_-kS0/ 更多"
        self.assertEqual(ea._extract_url(text), "https://v.douyin.com/B3R_Kr_-kS0/")

    def test_extract_url_bare_short_links(self):
        self.assertEqual(ea._extract_url("v.douyin.com/abcDEF/"), "https://v.douyin.com/abcDEF/")
        self.assertEqual(ea._extract_url("复制此链接，打开TikTok https://vm.tiktok.com/ZSMraNf6d/"),
                         "https://vm.tiktok.com/ZSMraNf6d/")
        self.assertEqual(ea._extract_url("复制此消息，打开【快手】直接观看！https://v.kuaishou.com/5fkjkb"),
                         "https://v.kuaishou.com/5fkjkb")

    def test_empty(self):
        self.assertEqual(ea._extract_url(""), "")
        self.assertEqual(ea._extract_url("没有链接的一段话"), "")

    def test_platform_detection(self):
        self.assertEqual(ea._platform_code("https://v.douyin.com/abc/"), "douyin")
        self.assertEqual(ea._platform_code("https://www.kuaishou.com/short-video/3x88"), "kuaishou")
        self.assertEqual(ea._platform_code("https://v.kuaishou.com/5fkjkb"), "kuaishou")
        self.assertEqual(ea._platform_code("https://vm.tiktok.com/ZSMraNf6d/"), "tiktok")
        self.assertEqual(ea._platform("https://www.tiktok.com/@a/video/1"), "TikTok")
        self.assertEqual(ea._platform("https://v.kuaishou.com/x"), "快手")
        self.assertEqual(ea._platform("https://v.douyin.com/x"), "抖音")

    def test_reject_non_platform(self):
        r = ea.extract("https://example.com/video/123")
        self.assertFalse(r["ok"])
        self.assertIn("不是抖音", r["msg"])


class CleanTest(unittest.TestCase):
    def test_junk_names(self):
        self.assertEqual(ea._song_only("@某某创作的原声"), "")
        self.assertEqual(ea._song_only("原声"), "")
        self.assertEqual(ea._song_only("original sound - abc"), "")
        self.assertEqual(ea._song_only("成都"), "成都")
        self.assertEqual(ea._artist_only("抖音"), "")
        self.assertEqual(ea._artist_only("赵雷"), "赵雷")


class ClipTest(unittest.TestCase):
    def test_parse_clip(self):
        self.assertEqual(ea.parse_clip("12-42"), (12.0, 42.0))
        self.assertEqual(ea.parse_clip("00:12-00:42"), (12.0, 42.0))
        self.assertEqual(ea.parse_clip("1:00:00-1:00:30"), (3600.0, 3630.0))
        self.assertIsNone(ea.parse_clip(None))
        with self.assertRaises(ValueError):
            ea.parse_clip("42-12")
        with self.assertRaises(ValueError):
            ea.parse_clip("abc")


class ParseFixtureTest(unittest.TestCase):
    KS = {
        "code": 200, "msg": "success",
        "data": {
            "title": "晚风 #治愈", "author": "小王", "avatar": "https://p.kwimgs.com/avatar.jpg",
            "cover": "https://p.kwimgs.com/cover.jpg", "url": "https://v.kwimgs.com/v.mp4",
            "time": 1700000000000,
            "music": {"name": "晚风", "artist": "小王", "url": "https://v.kwimgs.com/m.m4a",
                      "cover": "https://p.kwimgs.com/m.jpg"},
        },
    }

    def test_kuaishou(self):
        with mock.patch.object(ea, "_http_get_text", return_value=json.dumps(self.KS)):
            info = ea._parse_kuaishou("https://v.kuaishou.com/5fkjkb")
        self.assertIsNotNone(info)
        self.assertEqual(info["music_url"], "https://v.kwimgs.com/m.m4a")
        self.assertEqual(info["title"], "晚风")
        self.assertEqual(info["song_artist"], "小王")
        self.assertEqual(info["duration"], 0)  # time 是发布时间，不是时长
        self.assertEqual(info["source"], "kuaishou")

    TT = {
        "code": 0, "msg": "success",
        "data": {
            "id": "6718335390845095173", "title": "Scramble up ur name", "duration": 10,
            "play": "https://v16m.tiktokcdn-us.com/x/video.mp4",
            "music": "https://v16-ies-music.tiktokcdn-us.com/x/audio.mp3",
            "cover": "https://p19-common-sign.tiktokcdn-us.com/x/cover.jpeg",
            "music_info": {"title": "original sound - tiffanie.yunque", "author": "tiffanie"},
            "author": {"unique_id": "scout2015", "nickname": "Scout",
                       "avatar": "https://p19-common-sign.tiktokcdn-us.com/tos/abc~tplv-tiktokx-cropcenter-q:300:300:q70.jpeg"},
        },
    }

    def test_tiktok(self):
        with mock.patch.object(ea, "_http_get_text", return_value=json.dumps(self.TT)):
            info = ea._parse_tiktok("https://www.tiktok.com/@scout2015/video/6718335390845095173")
        self.assertIsNotNone(info)
        self.assertEqual(info["music_url"], "https://v16-ies-music.tiktokcdn-us.com/x/audio.mp3")
        self.assertEqual(info["title"], "Scramble up ur name")
        self.assertEqual(info["author"], "Scout")
        self.assertIn(":1080:1080:", info["avatar"])
        self.assertEqual(info["source"], "tikwm")

    BUGPK = {
        "code": 200,
        "data": {
            "title": "今晚这首歌太治愈了", "cover": "https://p.douyinpic.com/c.jpg",
            "url": "https://v.douyinvod.com/v.mp4", "duration": 15000,
            "author": {"name": "博主A"},
            "music": {"title": "晚风", "author": "小王", "url": "https://sf.douyinvod.com/m.mp3"},
        },
    }

    def test_bugpk(self):
        with mock.patch.object(ea, "_http_get_text", return_value=json.dumps(self.BUGPK)):
            info = ea._parse_bugpk("https://v.douyin.com/abc/")
        self.assertIsNotNone(info)
        self.assertEqual(info["music_url"], "https://sf.douyinvod.com/m.mp3")
        self.assertEqual(info["title"], "晚风")
        self.assertEqual(info["song_artist"], "小王")
        self.assertEqual(info["duration"], 15000)

    ROUTER_HTML = (
        '<html><script>window._ROUTER_DATA = {"loaderData":{"video_(id)/page":{"videoInfoRes":'
        '{"item_list":[{"desc":"好听的原声","author":{"nickname":"博主A",'
        '"avatar_medium":{"url_list":["https://p.douyinpic.com/aweme/100x100/a.jpeg"]}},'
        '"music":{"title":"成都","author":"赵雷"},'
        '"video":{"play_addr":{"uri":"v0200f","url_list":["https://www.iesdouyin.com/x.mp4"]},"duration":30000,'
        '"cover":{"url_list":["https://p.douyinpic.com/cover.jpg"]}}}]}}}}; </script></html>'
    )

    def test_router_data(self):
        resp = mock.MagicMock()
        resp.geturl.return_value = "https://www.iesdouyin.com/share/video/1234567890/"
        resp.__enter__.return_value = resp
        with mock.patch("urllib.request.urlopen", return_value=resp), \
                mock.patch.object(ea, "_http_get_text", return_value=self.ROUTER_HTML):
            info = ea._parse_router_data("https://v.douyin.com/abc/")
        self.assertIsNotNone(info)
        self.assertIn("video_id=v0200f", info["play_url"])
        self.assertEqual(info["title"], "成都")
        self.assertEqual(info["song_artist"], "赵雷")
        self.assertEqual(info["duration"], 30)
        self.assertIn("/aweme/720x720/", info["avatar"])
        self.assertEqual(info["source"], "share")


@unittest.skipUnless(ea._ffmpeg(), "本机没有 ffmpeg，跳过转码/裁剪流程测试")
class ExtractFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sva-test-")
        cls.src = os.path.join(cls.tmp, "src.mp3")
        subprocess.run([ea._ffmpeg(), "-y", "-f", "lavfi", "-i",
                        "sine=frequency=440:duration=5", "-q:a", "6", cls.src],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="sva-case-")
        self.cache = os.path.join(self.work, "cache")
        self._old_cache = ea.CACHE_DIR
        ea.CACHE_DIR = self.cache
        self.info = {
            "music_url": "https://sf.douyinvod.com/m.mp3", "play_url": "",
            "cover": "", "avatar": "", "title": "测试歌", "song_title": "测试歌",
            "song_artist": "测试歌手", "caption": "文案", "author": "测试歌手",
            "duration": 5, "source": "bugpk",
        }

    def tearDown(self):
        ea.CACHE_DIR = self._old_cache
        shutil.rmtree(self.work, ignore_errors=True)

    def _fake_download(self, url, dest, referer=None, min_bytes=2000):
        shutil.copyfile(self.src, dest)
        return True

    def test_extract_and_cache(self):
        out = os.path.join(self.work, "out.mp3")
        with mock.patch.object(ea, "_resolve", return_value=(self.info, {"bugpk": "ok"})) as mres, \
                mock.patch.object(ea, "_download", side_effect=self._fake_download):
            r1 = ea.extract("https://v.douyin.com/abc/", out=out)
            self.assertTrue(r1["ok"], r1)
            self.assertTrue(os.path.isfile(out))
            self.assertFalse(r1["cached"])
            self.assertEqual(r1["platform"], "douyin")
            self.assertEqual(r1["songTitle"], "测试歌")
            r2 = ea.extract("复制打开抖音 https://v.douyin.com/abc/ 看看", out=out)
            self.assertTrue(r2["ok"], r2)
            self.assertTrue(r2["cached"])
        self.assertEqual(mres.call_count, 1)  # 第二次命中缓存，不再解析

    def test_ringtone_clip(self):
        out = os.path.join(self.work, "ring.mp3")
        with mock.patch.object(ea, "_resolve", return_value=(self.info, {"bugpk": "ok"})), \
                mock.patch.object(ea, "_download", side_effect=self._fake_download):
            r = ea.extract("https://v.douyin.com/abc/", out=out, ringtone=2, use_cache=False)
        self.assertTrue(r["ok"], r)
        self.assertTrue(os.path.isfile(out))
        self.assertEqual(r["clip"], {"start": 0.0, "end": 2.0})
        self.assertGreater(os.path.getsize(out), 1000)
        self.assertIn(r["duration"], (1, 2, 3))
        self.assertIsNotNone(subprocess.run([ea._ffmpeg(), "-v", "error", "-i", out, "-f", "null", "-"]).returncode)
        # 源音频 5 秒，裁剪后应明显更短
        dur_src = ea._probe_duration(self.src)
        dur_out = ea._probe_duration(out)
        self.assertGreater(dur_src, dur_out)


if __name__ == "__main__":
    unittest.main()
