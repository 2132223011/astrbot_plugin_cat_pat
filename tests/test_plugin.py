"""Run with the AstrBot interpreter. No live QQ connection is required."""

import base64
import importlib
import json
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageSequence
from astrbot.api import AstrBotConfig
from astrbot.api.message_components import At, Plain
from astrbot.api.platform import AstrBotMessage, MessageMember, MessageType, PlatformMetadata
from astrbot.core.platform.sources.aiocqhttp.aiocqhttp_message_event import (
    AiocqhttpMessageEvent,
)
from astrbot.core.star.star_handler import star_handlers_registry

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root.parent))
plugin = importlib.import_module(f"{root.name}.main")


def make_event(command="拍", *, platform="aiocqhttp", kind=MessageType.GROUP_MESSAGE):
    msg = AstrBotMessage()
    msg.type = kind
    msg.sender = MessageMember("11111", "测试用户")
    msg.message = [Plain(command), At(qq="123456"), Plain(" ")]
    msg.self_id = "22222"
    msg.group_id = "33333"
    meta = PlatformMetadata(platform, "test", "test")
    return AiocqhttpMessageEvent(command, msg, meta, "33333", None)


class PluginTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.addCleanup(setattr, plugin.PatFilter, "plugin_config", None)

    def test_whitelist_config_roundtrip(self):
        schema = json.loads((root / "_conf_schema.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "plugin_config.json")
            config = AstrBotConfig(config_path=path, schema=schema)
            self.assertEqual(config["qq_whitelist"], ["2132223011"])
            parts = [Plain("拍"), At(qq=2132223011)]
            self.assertIsNone(plugin.target_qq(parts, config))
            config.save_config({"qq_whitelist": []})
            reloaded = AstrBotConfig(config_path=path, schema=schema)
            self.assertEqual(plugin.target_qq(parts, reloaded), "2132223011")

    async def test_whitelist_in_filter_and_handler(self):
        config = {"qq_whitelist": [" 123456 ", 234567, "123456"]}
        bot = plugin.CatPat(None, config)
        handler, = star_handlers_registry.get_handlers_by_module_name(plugin.__name__)
        event = make_event()

        def matches(target):
            event.message_obj.message = [Plain("拍 "), At(qq=target)]
            return all(f.filter(event, {}) for f in handler.event_filters)

        with patch.object(plugin, "fetch_avatar") as fetch:
            for target in (123456, "234567"):
                self.assertFalse(matches(target))
                self.assertEqual([r async for r in bot.pat(event)], [])
            fetch.assert_not_awaited()
        self.assertTrue(matches("2132223011"))
        self.assertTrue(matches("1234567"))
        config["qq_whitelist"] = []
        self.assertTrue(matches("123456"))
        with patch.object(plugin, "fetch_avatar", side_effect=TimeoutError) as fetch:
            result, = [r async for r in bot.pat(event)]
        self.assertTrue(result.is_stopped())
        fetch.assert_awaited_once_with("123456")

    def test_mentions(self):
        for text in ["拍", "拍 ", "  拍　"]:
            self.assertEqual(plugin.target_qq([Plain(text), At(qq=123456)]), "123456")
        for parts in [
            [], [Plain("拍")], [Plain("拍@小明")], [Plain("拍"), At(qq="all")],
            [Plain("拍"), At(qq="12345&")], [At(qq=123456), Plain("拍")],
            [Plain("拍"), At(qq=123456), At(qq=234567)],
            [Plain("拍"), At(qq=123456), Plain("再来")],
            [Plain("拍照"), At(qq=123456)], [Plain("抽"), At(qq=123456)],
        ]:
            with self.subTest(parts=parts):
                self.assertIsNone(plugin.target_qq(parts))

    def test_registered_filters(self):
        handler, = star_handlers_registry.get_handlers_by_module_name(plugin.__name__)

        def matches(event):
            return all(f.filter(event, {}) for f in handler.event_filters)

        self.assertTrue(matches(make_event()))
        self.assertTrue(matches(make_event("拍 ")))
        self.assertFalse(matches(make_event("抽")))
        self.assertFalse(matches(make_event(platform="telegram")))
        self.assertFalse(matches(make_event(kind=MessageType.FRIEND_MESSAGE)))

    async def test_whip_command_is_untouched(self):
        event = make_event("抽")
        with patch.object(plugin, "fetch_avatar") as fetch:
            results = [r async for r in plugin.CatPat(None).pat(event)]
        fetch.assert_not_awaited()
        self.assertEqual(results, [])

    async def test_onebot_image(self):
        data = BytesIO()
        Image.new("RGB", (320, 160), "blue").save(data, "PNG")
        event = make_event()
        with patch.object(plugin, "fetch_avatar", return_value=data.getvalue()) as fetch:
            result, = [r async for r in plugin.CatPat(None).pat(event)]
        fetch.assert_awaited_once_with("123456")
        self.assertTrue(result.is_stopped())
        segment, = await event._parse_onebot_json(result)
        self.assertEqual(segment["type"], "image")
        encoded = segment["data"]["file"]
        self.assertTrue(encoded.startswith("base64://"))
        with Image.open(BytesIO(base64.b64decode(encoded[9:]))) as gif:
            self.assertEqual(gif.format, "GIF")
            self.assertEqual(gif.size, (480, 480))
            self.assertEqual(gif.info["loop"], 0)
            self.assertEqual(gif.n_frames, 16)
            red, green, blue = gif.convert("RGB").getpixel((87, 240))
            self.assertLess(max(red, green), 30)
            self.assertGreater(blue, 220)
            timings = [f.info["duration"] for f in ImageSequence.Iterator(gif)]
            self.assertEqual(timings, [80, 90, 80] * 5 + [80])

    async def test_timeout(self):
        with patch.object(plugin, "fetch_avatar", side_effect=TimeoutError):
            result, = [r async for r in plugin.CatPat(None).pat(make_event())]
        self.assertIn("头像", result.chain[0].text)

    def test_animation_layers(self):
        data = BytesIO()
        Image.new("RGBA", (160, 240), "blue").save(data, "PNG")
        with Image.open(root / "template.gif") as original, Image.open(
            BytesIO(plugin.render_gif(data.getvalue()))
        ) as result:
            for i in range(16):
                with self.subTest(frame=i):
                    result.seek(i)
                    original.seek(i)
                    src, out = original.convert("RGB"), result.convert("RGB")
                    # The full right side stays pixel-identical, even at impact.
                    right = (200, 0, 480, 480)
                    self.assertEqual(src.crop(right).tobytes(), out.crop(right).tobytes())
                    if i in (3, 5, 7, 9, 11):
                        paddle = (89, 332, 131, 352)
                        self.assertEqual(src.crop(paddle).tobytes(), out.crop(paddle).tobytes())
                        self.assertEqual(out.getpixel((106, 377)), (0, 0, 255))
                    if i in (4, 6, 8, 10):
                        self.assertEqual(out.getpixel((106, 332)), (0, 0, 255))
                    if i >= 12:
                        self.assertEqual(out.getpixel((117, 318)), src.getpixel((117, 318)))

    async def test_busy(self):
        bot = plugin.CatPat(None)
        with patch.object(plugin, "fetch_avatar") as fetch:
            async with bot.slots, bot.slots:
                result, = [r async for r in bot.pat(make_event())]
        fetch.assert_not_awaited()
        self.assertIn("忙", result.chain[0].text)

    def test_invalid_avatar(self):
        with self.assertRaises((OSError, ValueError)):
            plugin.render_gif(b"<html>error</html>")
