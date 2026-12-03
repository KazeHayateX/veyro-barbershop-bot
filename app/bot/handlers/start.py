from pathlib import Path

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import main_menu_keyboard
from app.bot.texts import banner_caption, main_menu_text
from app.db.models import Business
from app.services.catalog import get_business

router = Router(name="start")

BANNER_PATH = Path(__file__).resolve().parent.parent / "assets" / "banner.png"


async def _send_welcome(message: Message, business: Business) -> None:
    if BANNER_PATH.exists():
        try:
            await message.answer_photo(
                FSInputFile(BANNER_PATH),
                caption=banner_caption(business),
            )
        except TelegramBadRequest:
            pass
    await message.answer(
        main_menu_text(business),
        reply_markup=main_menu_keyboard(),
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    business = await get_business(session)
    await _send_welcome(message, business)


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext, session: AsyncSession) -> None:
    await state.clear()
    business = await get_business(session)
    await _send_welcome(message, business)


@router.callback_query(F.data == "menu:main")
async def menu_main(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    await state.clear()
    business = await get_business(session)
    await callback.message.edit_text(
        main_menu_text(business),
        reply_markup=main_menu_keyboard(),
    )
