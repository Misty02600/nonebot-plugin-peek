import pytest
from pydantic import ValidationError


def test_loaded_config_defaults():
    from nonebot_plugin_peek.config import plugin_config

    assert plugin_config.peek_hosts == ["127.0.0.1:1920"]
    assert plugin_config.peek_default_radius == 5
    assert plugin_config.peek_timeout == 15.0
    assert plugin_config.peek_retries == 1


def test_negative_retries_are_rejected():
    from nonebot_plugin_peek.config import Config

    with pytest.raises(ValidationError, match="peek_retries"):
        Config(peek_retries=-1)


@pytest.mark.parametrize(
    ("hosts", "expected"),
    [([], ["127.0.0.1:1920"]), (["a:1920", "b:1920"], ["a:1920", "b:1920"])],
)
def test_configured_hosts(hosts: list[str], expected: list[str]):
    from nonebot_plugin_peek.config import Config

    assert Config(peek_hosts=hosts).peek_hosts == expected
