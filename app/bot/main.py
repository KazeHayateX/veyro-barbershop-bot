import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramNetworkError
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import (
    BotCommand,
    MenuButtonWebApp,
    WebAppInfo,
)

from app.bot.handlers import booking, common, my_bookings, start
from app.bot.middlewares import DbSessionMiddleware
from app.config import get_settings
from app.db.session import SessionLocal
from app.logging import logger, setup_logging


async def main() -> None:
    setup_logging()
    settings = get_settings()
    if not settings.bot_token_configured:
        raise RuntimeError(
            "BOT_TOKEN is not configured. Open .env and put a real token from @BotFather."
        )

    session = (
        AiohttpSession(proxy=settings.bot_proxy_url)
        if settings.bot_proxy_url
        else None
    )
    if session is not None:
        logger.info("Telegram API requests will go through the configured proxy")
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        session=session,
    )
    storage = RedisStorage.from_url(settings.redis_url)
    dp = Dispatcher(storage=storage)

    db_middleware = DbSessionMiddleware(SessionLocal)
    dp.message.middleware(db_middleware)
    dp.callback_query.middleware(db_middleware)

    dp.include_routers(
        start.router,
        booking.router,
        my_bookings.router,
        common.router,
    )

    try:
        try:
            await bot.set_my_commands(
                [
                    BotCommand(command="start", description="Главное меню"),
                    BotCommand(command="book", description="Записаться"),
                    BotCommand(command="menu", description="Показать меню"),
                    BotCommand(command="help", description="Помощь"),
                ]
            )
        except TelegramNetworkError as exc:
            logger.warning("Could not set bot commands yet: {}", exc)

        if settings.miniapp_url:
            try:
                await bot.set_chat_menu_button(
                    menu_button=MenuButtonWebApp(
                        text="Записаться",
                        web_app=WebAppInfo(url=settings.miniapp_url),
                    )
                )
            except TelegramNetworkError as exc:
                logger.warning("Could not set chat menu button yet: {}", exc)

        logger.info("Starting bot polling")
        try:
            await bot.delete_webhook(drop_pending_updates=True)
        except TelegramNetworkError as exc:
            logger.warning("Could not delete webhook yet: {}", exc)

        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped")
    except RuntimeError as exc:
        logger.error("{}", exc)
        raise SystemExit(1) from exc
