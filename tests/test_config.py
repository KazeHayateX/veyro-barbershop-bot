from app.config import PLACEHOLDER_BOT_TOKEN, Settings


def test_placeholder_bot_token_is_not_configured() -> None:
    settings = Settings(BOT_TOKEN=PLACEHOLDER_BOT_TOKEN)
    assert settings.bot_token_configured is False


def test_real_bot_token_is_configured() -> None:
    settings = Settings(BOT_TOKEN="123456:real-token")
    assert settings.bot_token_configured is True


def test_docker_escaped_password_hash_is_unescaped() -> None:
    settings = Settings(ADMIN_PASSWORD_HASH="$$argon2id$$v=19$$hash")
    assert settings.admin_password_hash == "$argon2id$v=19$hash"


def test_empty_proxy_becomes_none() -> None:
    settings = Settings(BOT_PROXY_URL="")
    assert settings.bot_proxy_url is None


def test_proxy_value_is_kept() -> None:
    settings = Settings(BOT_PROXY_URL="socks5://127.0.0.1:1080")
    assert settings.bot_proxy_url == "socks5://127.0.0.1:1080"


def test_empty_miniapp_url_becomes_none() -> None:
    settings = Settings(MINIAPP_URL="")
    assert settings.miniapp_url is None


def test_miniapp_url_is_kept() -> None:
    settings = Settings(MINIAPP_URL="https://example.com/app")
    assert settings.miniapp_url == "https://example.com/app"
