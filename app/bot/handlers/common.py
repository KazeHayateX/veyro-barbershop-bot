from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards import back_to_menu_keyboard, contacts_keyboard
from app.services.catalog import get_business

router = Router(name="common")


@router.callback_query(F.data == "menu:contacts")
async def contacts(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer()
    business = await get_business(session)
    lines = [f"<b>{business.name}</b>"]
    if business.address:
        lines.append(f"📍 Адрес: {business.address}")
    if business.phone:
        lines.append(f"📞 Телефон: {business.phone}")
    lines.append(f"🕓 Часовой пояс: {business.timezone}")
    await callback.message.edit_text(
        "\n".join(lines),
        reply_markup=contacts_keyboard(business),
    )


@router.callback_query(F.data == "menu:help")
async def help_callback(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.edit_text(
        "Как пользоваться ботом:\n\n"
        "1. Нажмите «Записаться».\n"
        "2. Выберите услугу, мастера, дату и время.\n"
        "3. Подтвердите запись.\n\n"
        "Свои записи можно посмотреть в разделе «Мои записи».",
        reply_markup=back_to_menu_keyboard(),
    )


@router.message(Command("help"))
async def help_message(message: Message) -> None:
    await message.answer(
        "Как пользоваться ботом:\n\n"
        "1. Нажмите «Записаться».\n"
        "2. Выберите услугу, мастера, дату и время.\n"
        "3. Подтвердите запись.\n\n"
        "Свои записи можно посмотреть в разделе «Мои записи».",
    )
