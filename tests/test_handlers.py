"""插件集成测试"""

from pathlib import Path
from unittest.mock import AsyncMock, create_autospec

import pytest
from nonebot import get_adapter
from nonebot.adapters.onebot.v11 import Adapter, Bot, Message
from nonebug import App

from .fake import make_group_message_event


def test_plugin_metadata():
    """测试插件元数据加载是否正常"""
    from nonebot import require

    assert require("nonebot_plugin_peek")

    from nonebot_plugin_peek import __plugin_meta__

    assert __plugin_meta__.name == "nonebot-plugin-peek"
    assert __plugin_meta__.description == "让群友视奸你的电脑"
    assert __plugin_meta__.type == "application"


def test_handlers_loaded():
    """测试命令处理器加载是否正常"""
    from nonebot import require

    require("nonebot_plugin_peek")

    from nonebot_plugin_peek.handlers import peek, peep

    assert peek.handlers
    assert peep.handlers


@pytest.mark.parametrize(
    ("stem", "audio", "filename"),
    [
        ("401", False, "401.jpg"),
        ("403", False, "403.jpg"),
        ("403", True, "403.wav"),
        ("error", False, "error.jpg"),
        ("error", True, "error.mp3"),
    ],
)
def test_fallback_assets(stem: str, audio: bool, filename: str):
    """插件能在隔离的 localstore 数据目录中找到实际回退资源。"""
    from nonebot_plugin_peek.const import AUDIO_EXTENSIONS, IMAGE_EXTENSIONS
    from nonebot_plugin_peek.dependencies import plugin_data_dir
    from nonebot_plugin_peek.utils import find_fallback

    extensions = AUDIO_EXTENSIONS if audio else IMAGE_EXTENSIONS
    assert (
        find_fallback(plugin_data_dir, stem, extensions) == plugin_data_dir / filename
    )


@pytest.mark.parametrize(
    ("command", "client_method", "fallback"),
    [
        ("peek", "get_screenshot", "error.jpg"),
        ("peep", "get_recording", "error.mp3"),
    ],
)
async def test_notify_uses_triggering_bot(
    app: App,
    monkeypatch: pytest.MonkeyPatch,
    command: str,
    client_method: str,
    fallback: str,
):
    """通知应固定使用触发命令的 Bot"""
    from nonebot_plugin_alconna.uniseg import Image, UniMessage, Voice

    from nonebot_plugin_peek.config import plugin_config
    from nonebot_plugin_peek.dependencies import plugin_data_dir
    from nonebot_plugin_peek.handlers import peek, peep
    from nonebot_plugin_peek.service import APIResponse, PeekAPIClient, StatusCode

    monkeypatch.setattr(plugin_config, "peek_notify_group", "123456789")
    monkeypatch.setattr(plugin_config, "peek_notify_user", None)

    request = AsyncMock(return_value=APIResponse(status=StatusCode.ERROR))
    monkeypatch.setattr(PeekAPIClient, client_method, request)
    send = create_autospec(UniMessage.send, return_value=None)
    monkeypatch.setattr(UniMessage, "send", send)

    matcher = peek if command == "peek" else peep
    async with app.test_matcher(matcher) as ctx:
        adapter = get_adapter(Adapter)
        ctx.patch_adapter(monkeypatch, adapter)
        bot = ctx.create_bot(base=Bot, adapter=adapter, self_id="123456")
        event = make_group_message_event(message=Message(command))
        ctx.receive_event(bot, event)
        ctx.should_finished(matcher)

    request.assert_awaited_once()
    notification_calls = [
        call for call in send.await_args_list if "target" in call.kwargs
    ]
    assert len(notification_calls) == 2
    for call in notification_calls:
        assert call.kwargs["bot"] is bot
        assert call.kwargs["target"].id == "123456789"

    forwarded = notification_calls[1].args[0]
    media_type = Image if command == "peek" else Voice
    paths = [
        Path(segment.path)
        for segment in forwarded
        if isinstance(segment, media_type) and segment.path
    ]
    assert paths == [plugin_data_dir / fallback]
