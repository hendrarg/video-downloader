import json

from app.models.schemas import MediaType, Platform
from app.services.extractors.facebook import parse_facebook_opengraph
from app.services.extractors.instagram import parse_instagram_html
from app.services.extractors.tiktok import parse_tiktok_slideshow_html, parse_tikwm_response
from app.services.extractors.x import parse_fxtwitter_response
from app.services.extractors.youtube import parse_youtube_community_post
from app.services.extractors.ytdlp_helper import build_video_formats


def test_parse_tiktok_slideshow_html() -> None:
    payload = {
        "__DEFAULT_SCOPE__": {
            "webapp.video-detail": {
                "itemInfo": {
                    "itemStruct": {
                        "id": "7300001",
                        "desc": "Sunset gallery #bali",
                        "author": {"nickname": "Traveler", "uniqueId": "traveler"},
                        "imagePost": {
                            "images": [
                                {"imageURL": {"urlList": ["https://p16-sign.tiktokcdn.com/slide1.jpg"]}},
                                {"imageURL": {"urlList": ["https://p16-sign.tiktokcdn.com/slide2.jpg"]}},
                            ]
                        },
                        "music": {"title": "Chill Wave", "playUrl": "https://sf16.muscdn.com/audio.mp3"},
                    }
                }
            }
        }
    }
    html = f'<html><script id="__UNIVERSAL_DATA_FOR_REHYDRATION__" type="application/json">{json.dumps(payload)}</script></html>'

    res = parse_tiktok_slideshow_html(html, "https://vt.tiktok.com/abc", "https://www.tiktok.com/@traveler/photo/7300001", "id1")
    assert res is not None
    assert res.platform == Platform.TIKTOK
    assert res.author == "Traveler"
    assert len(res.items) == 3
    assert res.items[0].type == MediaType.PHOTO
    assert res.items[1].direct_url == "https://p16-sign.tiktokcdn.com/slide2.jpg"
    assert res.items[2].type == MediaType.AUDIO


def test_parse_fxtwitter_response_multi_photo_and_video() -> None:
    payload = {
        "tweet": {
            "url": "https://x.com/demo/status/999",
            "text": "Sample tweet with media",
            "author": {"name": "Demo User", "screen_name": "demo", "avatar_url": "https://pbs.twimg.com/avatar.jpg"},
            "media": {
                "videos": [
                    {
                        "type": "video",
                        "url": "https://video.twimg.com/vid_hd.mp4",
                        "thumbnail_url": "https://pbs.twimg.com/thumb.jpg",
                        "width": 1280,
                        "height": 720,
                        "duration": 14.5,
                        "variants": [
                            {"content_type": "video/mp4", "bitrate": 832000, "url": "https://video.twimg.com/med.mp4"},
                            {"content_type": "video/mp4", "bitrate": 2176000, "url": "https://video.twimg.com/hd.mp4"},
                        ],
                    }
                ],
                "photos": [
                    {"url": "https://pbs.twimg.com/media/one.jpg", "width": 1200, "height": 800},
                    {"url": "https://pbs.twimg.com/media/two.jpg", "width": 1200, "height": 800},
                ],
            },
        }
    }

    res = parse_fxtwitter_response(payload, "https://x.com/demo/status/999", "https://x.com/demo/status/999", "id2")
    assert res is not None
    assert res.platform == Platform.X
    assert len(res.items) == 3
    assert res.items[0].type == MediaType.VIDEO
    assert res.items[0].formats[0].direct_url == "https://video.twimg.com/hd.mp4"
    assert res.items[0].formats[-1].is_audio_only is True
    assert res.items[1].type == MediaType.PHOTO
    assert res.items[2].direct_url == "https://pbs.twimg.com/media/two.jpg"


def test_parse_instagram_carousel_and_og_html() -> None:
    payload = {
        "data": {
            "xdt_shortcode_media": {
                "owner": {"username": "creator", "profile_pic_url": "https://scontent.cdninstagram.com/av.jpg"},
                "edge_media_to_caption": {"edges": [{"node": {"text": "Mixed carousel"}}]},
                "edge_sidecar_to_children": {
                    "edges": [
                        {
                            "node": {
                                "is_video": False,
                                "display_url": "https://scontent.cdninstagram.com/full.jpg",
                                "dimensions": {"width": 1080, "height": 1350},
                            }
                        },
                        {
                            "node": {
                                "is_video": True,
                                "display_url": "https://scontent.cdninstagram.com/vthumb.jpg",
                                "video_url": "https://scontent.cdninstagram.com/vid.mp4",
                                "dimensions": {"width": 720, "height": 1280},
                            }
                        },
                    ]
                },
            }
        }
    }
    html = f'<html><script type="application/json">{json.dumps(payload)}</script></html>'

    res = parse_instagram_html(html, "https://www.instagram.com/p/abc/", "https://www.instagram.com/p/abc/", "id3")
    assert res is not None
    assert res.platform == Platform.INSTAGRAM
    assert res.author == "creator"
    assert len(res.items) == 2
    assert res.items[0].type == MediaType.PHOTO
    assert res.items[0].direct_url == "https://scontent.cdninstagram.com/full.jpg"
    assert res.items[1].type == MediaType.VIDEO
    assert res.items[1].direct_url == "https://scontent.cdninstagram.com/vid.mp4"


def test_parse_youtube_community_and_format_dedup() -> None:
    yt_data = {
        "contents": {
            "backstagePostThreadRenderer": {
                "post": {
                    "backstagePostRenderer": {
                        "backstageAttachment": {
                            "postMultiImageRenderer": {
                                "images": [
                                    {
                                        "backstageImageRenderer": {
                                            "image": {
                                                "thumbnails": [
                                                    {"url": "https://yt3.ggpht.com/s400.jpg", "width": 400},
                                                    {"url": "https://yt3.ggpht.com/s1200.jpg", "width": 1200},
                                                ]
                                            }
                                        }
                                    }
                                ]
                            }
                        }
                    }
                }
            }
        }
    }
    html = f"<script>var ytInitialData = {json.dumps(yt_data)};</script>"
    comm = parse_youtube_community_post(html, "https://www.youtube.com/post/Ugkx123", "id4")
    assert comm is not None
    assert len(comm.items) == 1
    assert comm.items[0].direct_url == "https://yt3.ggpht.com/s1200.jpg"

    formats = build_video_formats(
        {
            "duration": 60,
            "formats": [
                {"vcodec": "avc1", "acodec": "none", "height": 1080, "ext": "mp4", "tbr": 2500},
                {"vcodec": "vp9", "acodec": "none", "height": 1080, "ext": "webm", "tbr": 2200},
                {"vcodec": "avc1", "acodec": "mp4a", "height": 720, "ext": "mp4", "tbr": 1200, "url": "https://cdn/720.mp4"},
                {"vcodec": "none", "acodec": "mp4a", "ext": "m4a", "filesize": 1_000_000},
            ],
        }
    )
    labels = [f.label for f in formats]
    assert labels == ["1080p MP4", "720p MP4", "Audio Only (MP3)"]


def test_parse_facebook_opengraph_fallback() -> None:
    html = """
    <html><head>
      <meta property="og:title" content="Public FB Photo" />
      <meta property="og:image" content="https://scontent.fbcdn.net/photo.jpg" />
    </head></html>
    """
    res = parse_facebook_opengraph(html, "https://www.facebook.com/photo?fbid=1", "https://www.facebook.com/photo?fbid=1", "id5")
    assert res is not None
    assert res.platform == Platform.FACEBOOK
    assert len(res.items) == 1
    assert res.items[0].direct_url == "https://scontent.fbcdn.net/photo.jpg"


def test_build_video_formats_does_not_mislabel_audio_only() -> None:
    formats = build_video_formats(
        {
            "url": "https://cdn.example.com/sound.mp3",
            "ext": "mp3",
            "vcodec": "none",
            "acodec": "mp3",
            "formats": [
                {"format_id": "audio", "ext": "mp3", "vcodec": "none", "acodec": "mp3", "url": "https://cdn.example.com/sound.mp3"}
            ],
        }
    )
    assert all(f.has_video is False for f in formats)
    assert [f.format_id for f in formats] == ["audio:mp3"]


def test_parse_tikwm_response_video_and_slideshow() -> None:
    vid_payload = {
        "code": 0,
        "data": {
            "title": "Charger review",
            "duration": 52,
            "hdplay": "https://www.tikwm.com/video/media/hdplay/123.mp4",
            "play": "https://www.tikwm.com/video/media/play/123.mp4",
            "hd_size": 5200000,
            "size": 2400000,
            "music": "https://www.tikwm.com/video/music/123.mp3",
            "origin_cover": "https://www.tikwm.com/video/cover/123.jpg",
            "author": {"nickname": "Mediotech", "avatar": "/avatar/1.jpg"},
        },
    }
    vid_res = parse_tikwm_response(vid_payload, "https://tiktok.com/@m/video/123", "https://tiktok.com/@m/video/123", "tw1")
    assert vid_res is not None
    assert vid_res.source_engine == "tikwm"
    assert vid_res.items[0].type == MediaType.VIDEO
    assert [f.format_id for f in vid_res.items[0].formats] == ["tikwm-hd", "tikwm-sd", "audio:mp3"]
    assert vid_res.items[1].type == MediaType.PHOTO

    slide_payload = {
        "code": 0,
        "data": {
            "title": "Photo carousel",
            "images": ["https://p16.tiktokcdn.com/1.jpg", "https://p16.tiktokcdn.com/2.jpg"],
            "music": "https://www.tikwm.com/video/music/456.mp3",
            "author": {"nickname": "Snapper"},
        },
    }
    slide_res = parse_tikwm_response(slide_payload, "https://tiktok.com/@s/photo/456", "https://tiktok.com/@s/photo/456", "tw2")
    assert slide_res is not None
    assert len(slide_res.items) == 3
    assert slide_res.items[0].type == MediaType.PHOTO
    assert slide_res.items[2].type == MediaType.AUDIO
