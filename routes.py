# ===== ТЕСТОВЫЙ БОТ ===== #

import asyncio
import logging
from html import escape
from aiogram.enums import parse_mode
import aiohttp
from aiogram import F, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

router = Router()

API_URL = 'https://fakestoreapi.com/products'
TIMEOUT = aiohttp.ClientTimeout(total=10)


def get_main_inline_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='🔍 Найти товар', callback_data='find_product')],
            [InlineKeyboardButton(text='ℹ️ Помощь', callback_data='help')],
        ]
    )


async def get_product(session, product_id):
    async with session.get(f'{API_URL}/{product_id}') as resp:
        if resp.status == 404:
            return None

        resp.raise_for_status()


        if not await resp.text():
            return None

        return await resp.json()


async def get_image(session, url):
    async with session.get(url) as resp:
        resp.raise_for_status()
        return BufferedInputFile(await resp.read(), filename='product.jpg')


def format_product(product, max_description):
    description = str(product.get('description', 'Без описания'))
    if len(description) > max_description:
        description = description[:max_description] + '...'

    return (
        f"<b>{escape(str(product.get('title', 'Без названия')))}</b>\n\n"
        f"Цена: ${escape(str(product.get('price', '-')))}\n"
        f"Категория: {escape(str(product.get('category', 'Без категории')))}\n"
        f"Описание: {escape(description)}"
    )


@router.message(CommandStart())
async def start(message: Message):
    await message.answer(
        f'Привет, {escape(message.from_user.first_name)}!\n'
        'Вас приветствует интернет-бот магазина "Олухи". '
        'Я помогу подобрать товар под ваш вкус.\n\n'
        'Для поиска товара введите команду /product ID (ID товара может быть от 1 до 20).\n'
        'Пример: /product 1-20\n\n'
        'Если нужна помощь, напишите /help или воспользуйтесь меню ниже!',
        parse_mode=ParseMode.HTML,
        reply_markup=get_main_inline_keyboard(),
    )


@router.message(Command('help'))
async def get_help(message: Message):
    await message.answer(
        '<b>Доступные команды:</b>\n'
        '<b>/start</b> - <i>главное меню</i>\n'
        '<b>/help</b> - <i>помощь</i>\n'
        '<b>/product ID</b> - <i>показать товар, например: /product 5</i>',
        parse_mode=ParseMode.HTML,
    )


@router.callback_query(F.data == 'help')
async def help_button(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer(
        '<b>Доступные команды:</b>\n'
        '<b>/start</b> - <i>главное меню</i>\n'
        '<b>/help</b> - <i>помощь</i>\n'
        '<b>/product ID</b> - <i>показать товар, например: /product 5</i>',
        parse_mode=ParseMode.HTML,
    )


@router.callback_query(F.data == 'find_product')
async def find_product_button(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer('Отправьте команду с ID товара, например: /product 5')


@router.message(Command('product'))
async def show_product(message: Message, command: CommandObject):
    product_id = (command.args or '').strip()

    if not product_id:
        await message.answer('Укажите ID, например: /product 1')
        return

    if not product_id.isdecimal():
        await message.answer('ID товара должен быть числом, например: /product 1')
        return

    await message.answer(f'Ищу товар с ID: {product_id}...')

    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        try:
            product = await get_product(session, int(product_id))
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            logging.exception('Ошибка при запросе товара')
            await message.answer('Не удалось получить данные с сервера. Попробуйте позже.')
            return

        if not product:
            await message.answer('Товар не найден')
            return


        if product.get('image'):
            try:
                photo = await get_image(session, product['image'])
                await message.answer_photo(
                    photo=photo,
                    caption=format_product(product, 600),
                    parse_mode=ParseMode.HTML,
                )
                return
            except Exception:
                logging.exception('Ошибка при отправке фото')

    await message.answer(format_product(product, 3000), parse_mode=ParseMode.HTML)
