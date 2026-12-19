# -*- coding: utf-8 -*-
"""share_mode 相关纯函数的离线自测（不发送任何消息）"""
import server as s

fails = []


def ck(name, got, want):
    ok = got == want
    if not ok:
        fails.append(f"{name}: got={got!r} want={want!r}")
    print(("ok  " if ok else "FAIL") + f" {name} -> {got!r}")


ck("mode.global", s.resolve_share_mode({"share_mode": "album"}), "album")
ck("mode.target-override", s.resolve_share_mode({}, {"share_mode": "MEDIA"}), "album")
ck("mode.alias", s.resolve_share_mode({"share_mode": "gallery"}), "album")
ck("mode.unknown->link", s.resolve_share_mode({"share_mode": "bogus"}), "link")
ck("mode.default", s.resolve_share_mode({}), "link")

ck("convert.fixupx", s.convert_link("fixupx", "https://x.com/a/status/1"), "https://fixupx.com/a/status/1")
ck("convert.vxtwitter", s.convert_link("vxtwitter", "https://twitter.com/a/status/1"),
   "https://vxtwitter.com/a/status/1")
ck("convert.unknown-host", s.convert_link("fixupx", "https://example.com/a"), "https://example.com/a")

ck("official.fixupx", s.official_link("https://fixupx.com/a/status/1"), "https://x.com/a/status/1")
ck("official.vxtwitter", s.official_link("https://vxtwitter.com/a/status/1"),
   "https://twitter.com/a/status/1")
ck("official.keep-x", s.official_link("https://x.com/a/status/1"), "https://x.com/a/status/1")
ck("official.force", s.official_link("https://vxtwitter.com/a/status/1", "x.com"),
   "https://x.com/a/status/1")

ck("photo_orig.query", s.photo_orig("https://pbs.twimg.com/media/ABC?format=jpg&name=small"),
   "https://pbs.twimg.com/media/ABC?format=jpg&name=orig")
ck("photo_orig.noquery", s.photo_orig("https://pbs.twimg.com/media/ABC.jpg"),
   "https://pbs.twimg.com/media/ABC.jpg")
ck("photo_large", s.photo_large("https://pbs.twimg.com/media/ABC?format=jpg&name=orig"),
   "https://pbs.twimg.com/media/ABC?format=jpg&name=large")
ck("media_key", s.media_key("https://pbs.twimg.com/media/HR2rD3eagAAukv1?format=jpg&name=small"),
   "HR2rD3eagAAukv1")

ph = [s.Media("photo", f"https://pbs.twimg.com/media/K{i}?format=jpg&name=orig") for i in range(3)]
link = "https://x.com/u/status/999"
ck("plan.album", s.plan_media(ph, "album", link)[0], "album")
ck("plan.album.count", len(s.plan_media(ph, "album", link)[1]), 3)
ck("plan.mosaic.kind", s.plan_media(ph, "mosaic", link)[0], "photo")
ck("plan.mosaic.url", s.plan_media(ph, "mosaic", link)[1][0].url,
   "https://mosaic.fxtwitter.com/jpeg/999/K0/K1/K2")
ck("plan.photo.first", s.plan_media(ph, "photo", link)[1][0].url, ph[0].url)
ck("plan.single->photo", s.plan_media(ph[:1], "album", link)[0], "photo")
vid = [s.Media("video", "https://video.twimg.com/x.mp4", "v.mp4", thumb="https://pbs.twimg.com/t.jpg")]
ck("plan.video-priority", s.plan_media(ph + vid, "album", link)[0], "video")

# 多图推文（>10 张）绝不截断：全部保留，发送端按 Telegram 上限分多条相册
many = [s.Media("photo", f"https://pbs.twimg.com/media/M{i}?format=jpg&name=orig") for i in range(15)]
ck("plan.album.keep-all", len(s.plan_media(many, "album", link)[1]), 15)
ck("chunk.15->10+5", [len(c) for c in s.chunk_of(many, s.ALBUM_MAX)], [10, 5])
ck("chunk.exact10", [len(c) for c in s.chunk_of(many[:10], s.ALBUM_MAX)], [10])
ck("dom_media.keep-all", len(s.dom_media(
    {"photos": [f"https://pbs.twimg.com/media/D{i}?format=jpg" for i in range(15)]})), 15)
# 分条相册的 caption：首条完整配文，后续条只带原版推文链接（不重复正文）
ck("album_captions.2", s.album_captions(2, "正文\n\nhttps://x.com/u/status/1", "https://x.com/u/status/1"),
   ["正文\n\nhttps://x.com/u/status/1", "https://x.com/u/status/1"])
ck("album_captions.3", s.album_captions(3, "C", "L"), ["C", "L", "L"])
ck("album_captions.no-extra", s.album_captions(2, "C"), ["C", None])
ck("album_captions.no-caption", s.album_captions(2, "", "L"), [None, "L"])

ck("dom_media", [m.url for m in s.dom_media({"photos": ["https://pbs.twimg.com/media/A?format=jpg&name=small"]})],
   ["https://pbs.twimg.com/media/A?format=jpg&name=orig"])
ck("dom_media.blob-video-ignored", len(s.dom_media({"photos": [], "video": "blob:https://x.com/x"})), 0)
ck("dom_media.http-video", len(s.dom_media({"video": "https://video.twimg.com/a.mp4"})), 1)
ck("dom_media.garbage", s.dom_media(None), [])

ck("tweet_re", bool(s.TWEET_RE.search("https://x.com/u/status/12345")), True)
ck("tweet_re.i", bool(s.TWEET_RE.search("https://twitter.com/i/status/12345")), True)
ck("text_template", s.build_text({"text_template": "[X] {link}"}, "https://x.com/a"),
   "[X] https://x.com/a")

# ---- 图片候选链（DOM 给的是 webp 缩略图时，应优先取 jpg 原图）----
ck("cand.webp-dom", s.photo_candidates("https://pbs.twimg.com/media/ABC?format=webp&name=large"),
   ["https://pbs.twimg.com/media/ABC?format=jpg&name=orig",
    "https://pbs.twimg.com/media/ABC?format=webp&name=large"])
ck("cand.keep-png", s.photo_candidates("https://pbs.twimg.com/media/ABC?format=png&name=large")[0],
   "https://pbs.twimg.com/media/ABC?format=png&name=orig")
ck("cand.api-url", s.photo_candidates("https://pbs.twimg.com/media/ABC.jpg?name=orig")[0],
   "https://pbs.twimg.com/media/ABC.jpg?format=jpg&name=orig")
ck("cand.keep-other-params", s.photo_candidates("https://pbs.twimg.com/media/A?format=jpg&name=small&foo=1")[0],
   "https://pbs.twimg.com/media/A?foo=1&format=jpg&name=orig")
ck("curl-retry-tail", s.photo_candidates("https://pbs.twimg.com/media/A?format=webp&name=large")[-1],
   "https://pbs.twimg.com/media/A?format=webp&name=large")
ck("sniff.jpg", s.sniff_image(b"\xff\xd8\xff\xe0rest"), (".jpg", "image/jpeg"))
ck("sniff.png", s.sniff_image(b"\x89PNG" + b"\r\n\x1a\n"), (".png", "image/png"))
ck("sniff.webp", s.sniff_image(b"RIFF\x00\x00\x00\x00WEBPVP8 "), (".webp", "image/webp"))

# ---- api_media 两种 schema 的解析（fxtwitter / vxtwitter 回退）----
fx = {"text": "hi", "media": {"photos": [{"url": "https://pbs.twimg.com/media/A?name=orig"},
                                       {"url": "https://pbs.twimg.com/media/B?name=orig"}],
                              "videos": [{"thumbnail_url": "https://pbs.twimg.com/t.jpg",
                                          "variants": [{"url": "https://video.twimg.com/v.mp4", "bitrate": 1},
                                                       {"url": "https://video.twimg.com/v.mp4", "bitrate": 9},
                                                       {"url": "https://video.twimg.com/x.m3u8", "bitrate": 99}]}]}}
mp, txt = s.parse_fx_tweet(fx)
ck("parse_fx.count", len(mp), 3)
ck("parse_fx.photo", (mp[0].kind, mp[0].url), ("photo", "https://pbs.twimg.com/media/A?name=orig"))
ck("parse_fx.video", (mp[2].kind, mp[2].url, mp[2].thumb),
   ("video", "https://video.twimg.com/v.mp4", "https://pbs.twimg.com/t.jpg"))
ck("parse_fx.text", txt, "hi")
ck("parse_fx.empty", s.parse_fx_tweet({}), ([], ""))
vx = {"text": "yo", "media_extended": [
    {"type": "image", "url": "https://pbs.twimg.com/media/C.jpg"},
    {"type": "image", "url": "https://pbs.twimg.com/media/D.jpg?name=small"},
    {"type": "video", "url": "https://video.twimg.com/v.mp4", "thumbnail_url": "https://pbs.twimg.com/t.jpg"},
    {"type": "gif", "url": "https://video.twimg.com/g.mp4", "thumbnail_url": "https://pbs.twimg.com/g.jpg"}]}
mp2, txt2 = s.parse_vx_tweet(vx)
ck("parse_vx.count", len(mp2), 4)
ck("parse_vx.photo", (mp2[0].kind, mp2[0].url), ("photo", "https://pbs.twimg.com/media/C.jpg"))
ck("parse_vx.video", (mp2[2].kind, mp2[2].url), ("video", "https://video.twimg.com/v.mp4"))
ck("parse_vx.gif", (mp2[3].kind, mp2[3].url), ("video", "https://video.twimg.com/g.mp4"))
ck("parse_vx.text", txt2, "yo")
ck("parse_vx.empty", s.parse_vx_tweet(None), ([], ""))
ck("api_hosts.fallback", s.API_MEDIA_HOSTS[0], "https://api.fxtwitter.com")

# ---- 媒体模式配文 ----
ck("caption.text+link", s.build_caption({}, {}, "https://x.com/u/status/1", "正文"),
   "正文\n\nhttps://x.com/u/status/1")
ck("caption.no-text->template", s.build_caption({"text_template": "📌 {link}"}, {},
                                                "https://x.com/u/status/1", ""),
   "📌 https://x.com/u/status/1")
ck("caption.custom", s.build_caption({"caption_template": "{text} / {link}"}, {},
                                     "https://x.com/u/status/1", "hi"),
   "hi / https://x.com/u/status/1")

# ---- 配文是否带推文正文（caption_text）----
ck("caption_text.default", s.resolve_caption_text({}), "auto")
ck("caption_text.always", s.resolve_caption_text({"caption_text": "always"}), "always")
ck("caption_text.target", s.resolve_caption_text({}, {"caption_text": "NEVER"}), "never")
ck("caption_text.bool", s.resolve_caption_text({"caption_text": True}), "always")
ck("caption_text.bool-false", s.resolve_caption_text({"caption_text": "false"}), "never")
ck("caption_text.bogus", s.resolve_caption_text({"caption_text": "xyz"}), "auto")
ck("caption_text.target-over-global",
   s.resolve_caption_text({"caption_text": "never"}, {"caption_text": "always"}), "always")
ck("caption.never.keeps-link", s.build_caption({"caption_text": "never"}, {}, "https://x.com/u/status/1", "正文"),
   "https://x.com/u/status/1")
ck("caption.never.text_template", s.build_caption({"caption_text": "never", "text_template": "📌 {link}"}, {},
                                                 "https://x.com/u/status/1", "正文"),
   "📌 https://x.com/u/status/1")
ck("caption.always.text", s.build_caption({"caption_text": "always"}, {}, "https://x.com/u/status/1", "正文"),
   "正文\n\nhttps://x.com/u/status/1")
ck("caption.target-never", s.build_caption({}, {"caption_text": "never"}, "https://x.com/u/status/1", "正文"),
   "https://x.com/u/status/1")

print("\n" + ("ALL PASS" if not fails else "FAILURES:\n" + "\n".join(fails)))
raise SystemExit(1 if fails else 0)
