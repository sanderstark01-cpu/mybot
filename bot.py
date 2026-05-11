# bot.py

import asyncio
import sqlite3

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    LabeledPrice,
    PreCheckoutQuery
)

from aiogram.filters import CommandStart

from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

from config import TOKEN, ADMIN_IDS, CHANNEL_LINK

# =========================
# BOT
# =========================

bot = Bot(
    token=TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

dp = Dispatcher(storage=MemoryStorage())

# =========================
# DATABASE
# =========================

db = sqlite3.connect("database.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    refs INTEGER DEFAULT 0,
    referred_by INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    project TEXT,
    payment TEXT
)
""")

db.commit()

# =========================
# STATES
# =========================

class BuyProject(StatesGroup):
    waiting_project = State()

class EnterReferral(StatesGroup):
    waiting_ref = State()

class GiveRefs(StatesGroup):
    waiting_username = State()
    waiting_amount = State()

# =========================
# KEYBOARDS
# =========================

def main_menu(user_id):

    buttons = [
        [
            InlineKeyboardButton(
                text="🛒 Товары",
                callback_data="products"
            )
        ],

        [
            InlineKeyboardButton(
                text="👤 Профиль",
                callback_data="profile"
            )
        ],

        [
            InlineKeyboardButton(
                text="👥 Рефералы",
                callback_data="refs"
            )
        ],

        [
            InlineKeyboardButton(
                text="📚 Туториал",
                callback_data="tutorial"
            )
        ]
    ]

    if user_id in ADMIN_IDS:

        buttons.append([
            InlineKeyboardButton(
                text="📦 Заказы",
                callback_data="orders"
            ),

            InlineKeyboardButton(
                text="🎁 Выдать рефералки",
                callback_data="give_refs"
            )
        ])

    return InlineKeyboardMarkup(
        inline_keyboard=buttons
    )

def back_menu():

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🔙 Назад",
                    callback_data="back"
                )
            ]
        ]
    )

# =========================
# START
# =========================

@dp.message(CommandStart())
async def start(message: Message):

    user = cursor.execute(
        "SELECT * FROM users WHERE user_id=?",
        (message.from_user.id,)
    ).fetchone()

    if not user:

        cursor.execute(
            "INSERT INTO users(user_id, username) VALUES(?, ?)",
            (
                message.from_user.id,
                message.from_user.username
            )
        )

        db.commit()

    text = f"""
👋 Добро пожаловать в <b>SANDER STARK</b>

🚀 Здесь можно:
• Заказывать проекты
• Получать туториалы
• Копить рефералки
• Покупать через Telegram Stars

👇 Выберите раздел:
"""

    await message.answer(
        text,
        reply_markup=main_menu(message.from_user.id)
    )

# =========================
# BACK
# =========================

@dp.callback_query(F.data == "back")
async def back(callback: CallbackQuery):

    await callback.message.edit_text(
        "🏠 Главное меню",
        reply_markup=main_menu(callback.from_user.id)
    )

# =========================
# PROFILE
# =========================

@dp.callback_query(F.data == "profile")
async def profile(callback: CallbackQuery):

    refs = cursor.execute(
        "SELECT refs FROM users WHERE user_id=?",
        (callback.from_user.id,)
    ).fetchone()[0]

    status = "Администратор" if callback.from_user.id in ADMIN_IDS else "Пользователь"

    text = f"""
👤 <b>Профиль</b>

🆔 Username: @{callback.from_user.username}

⭐ Статус: {status}

👥 Рефералок: {refs}
"""

    await callback.message.edit_text(
        text,
        reply_markup=back_menu()
    )

# =========================
# PRODUCTS
# =========================

@dp.callback_query(F.data == "products")
async def products(callback: CallbackQuery):

    text = """
🛒 <b>Товары</b>

💎 Можно заказать проект:

⭐ За 50 Telegram Stars
или
👥 За 10 рефералок

👇 Выберите оплату:
"""

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[

            [
                InlineKeyboardButton(
                    text="⭐ За 50 Stars",
                    callback_data="buy_stars"
                )
            ],

            [
                InlineKeyboardButton(
                    text="👥 За 10 рефералок",
                    callback_data="buy_refs"
                )
            ],

            [
                InlineKeyboardButton(
                    text="🔙 Назад",
                    callback_data="back"
                )
            ]
        ]
    )

    await callback.message.edit_text(
        text,
        reply_markup=keyboard
    )

# =========================
# BUY PROJECT FOR REFS
# =========================

@dp.callback_query(F.data == "buy_refs")
async def buy_refs(callback: CallbackQuery, state: FSMContext):

    refs = cursor.execute(
        "SELECT refs FROM users WHERE user_id=?",
        (callback.from_user.id,)
    ).fetchone()[0]

    if refs < 10:

        await callback.answer(
            "❌ У вас меньше 10 рефералок",
            show_alert=True
        )

        return

    await state.update_data(payment="Рефералками")

    await callback.message.edit_text(
        "✏️ Напишите название проекта:",
        reply_markup=back_menu()
    )

    await state.set_state(BuyProject.waiting_project)

# =========================
# BUY PROJECT FOR STARS
# =========================

@dp.callback_query(F.data == "buy_stars")
async def buy_stars(callback: CallbackQuery):

    prices = [
        LabeledPrice(
            label="Проект",
            amount=50
        )
    ]

    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="SANDER STARK",
        description="Покупка проекта",
        payload="buy_project",
        provider_token="",
        currency="XTR",
        prices=prices
    )

# =========================
# PRE CHECKOUT
# =========================

@dp.pre_checkout_query()
async def pre_checkout(pre_checkout_q: PreCheckoutQuery):

    await bot.answer_pre_checkout_query(
        pre_checkout_q.id,
        ok=True
    )

# =========================
# SUCCESS PAYMENT
# =========================

@dp.message(F.successful_payment)
async def successful_payment(message: Message, state: FSMContext):

    payload = message.successful_payment.invoice_payload

    # PROJECT

    if payload == "buy_project":

        await state.update_data(payment="Stars")

        await message.answer(
            "✅ Оплата прошла успешно!\n\n✏️ Напишите название проекта:"
        )

        await state.set_state(BuyProject.waiting_project)

    # 5 REFS

    elif payload == "buy_5_refs":

        cursor.execute(
            "UPDATE users SET refs = refs + 5 WHERE user_id=?",
            (message.from_user.id,)
        )

        db.commit()

        await message.answer(
            "✅ Вы успешно купили 5 рефералок!",
            reply_markup=main_menu(message.from_user.id)
        )

    # 10 REFS

    elif payload == "buy_10_refs":

        cursor.execute(
            "UPDATE users SET refs = refs + 10 WHERE user_id=?",
            (message.from_user.id,)
        )

        db.commit()

        await message.answer(
            "✅ Вы успешно купили 10 рефералок!",
            reply_markup=main_menu(message.from_user.id)
        )

# =========================
# PROJECT NAME
# =========================

@dp.message(BuyProject.waiting_project)
async def project_name(message: Message, state: FSMContext):

    data = await state.get_data()

    payment = data["payment"]

    if payment == "Рефералками":

        cursor.execute(
            "UPDATE users SET refs = refs - 10 WHERE user_id=?",
            (message.from_user.id,)
        )

    cursor.execute(
        "INSERT INTO orders(username, project, payment) VALUES(?, ?, ?)",
        (
            message.from_user.username,
            message.text,
            payment
        )
    )

    db.commit()

    await message.answer(
        f"""
✅ Проект успешно заказан!

📦 Проект: {message.text}

💳 Оплата: {payment}
""",
        reply_markup=main_menu(message.from_user.id)
    )

    await state.clear()

# =========================
# REFERRALS
# =========================

@dp.callback_query(F.data == "refs")
async def refs(callback: CallbackQuery):

    bot_info = await bot.get_me()

    ref_link = f"https://t.me/{bot_info.username}?start={callback.from_user.id}"

    text = f"""
👥 <b>Рефералы</b>

📨 Отправляйте ссылку друзьям!

🎁 За каждого друга:
+1 рефералка

💎 10 рефералок = бесплатный проект

🔗 Ваша ссылка:
{ref_link}
"""

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[

            [
                InlineKeyboardButton(
                    text="✍️ Ввести реферал",
                    callback_data="enter_ref"
                )
            ],

            [
                InlineKeyboardButton(
                    text="⭐ Купить 5 рефералок",
                    callback_data="buy5refs"
                )
            ],

            [
                InlineKeyboardButton(
                    text="⭐ Купить 10 рефералок",
                    callback_data="buy10refs"
                )
            ],

            [
                InlineKeyboardButton(
                    text="🔙 Назад",
                    callback_data="back"
                )
            ]
        ]
    )

    await callback.message.edit_text(
        text,
        reply_markup=keyboard
    )

# =========================
# ENTER REFERRAL
# =========================

@dp.callback_query(F.data == "enter_ref")
async def enter_ref(callback: CallbackQuery, state: FSMContext):

    await callback.message.edit_text(
        """
✍️ Отправьте ID человека.

❌ Нельзя свою ссылку
❌ Только 1 раз
""",
        reply_markup=back_menu()
    )

    await state.set_state(EnterReferral.waiting_ref)

# =========================
# CHECK REFERRAL
# =========================

@dp.message(EnterReferral.waiting_ref)
async def check_ref(message: Message, state: FSMContext):

    try:
        ref_id = int(message.text)

    except:

        await message.answer(
            "❌ Нужно отправить только ID."
        )

        return

    if ref_id == message.from_user.id:

        await message.answer(
            "❌ Нельзя использовать свою ссылку."
        )

        return

    user = cursor.execute(
        "SELECT referred_by FROM users WHERE user_id=?",
        (message.from_user.id,)
    ).fetchone()

    if user[0] != 0:

        await message.answer(
            "❌ Вы уже использовали реферал."
        )

        return

    ref_user = cursor.execute(
        "SELECT * FROM users WHERE user_id=?",
        (ref_id,)
    ).fetchone()

    if not ref_user:

        await message.answer(
            "❌ Пользователь не найден."
        )

        return

    cursor.execute(
        "UPDATE users SET referred_by=? WHERE user_id=?",
        (
            ref_id,
            message.from_user.id
        )
    )

    cursor.execute(
        "UPDATE users SET refs = refs + 1 WHERE user_id=?",
        (ref_id,)
    )

    db.commit()

    await message.answer(
        "✅ Реферал успешно активирован!",
        reply_markup=main_menu(message.from_user.id)
    )

    await state.clear()

# =========================
# BUY 5 REFS
# =========================

@dp.callback_query(F.data == "buy5refs")
async def buy5refs(callback: CallbackQuery):

    prices = [
        LabeledPrice(
            label="5 рефералок",
            amount=20
        )
    ]

    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="Покупка 5 рефералок",
        description="Вы покупаете 5 рефералок",
        payload="buy_5_refs",
        provider_token="",
        currency="XTR",
        prices=prices
    )

# =========================
# BUY 10 REFS
# =========================

@dp.callback_query(F.data == "buy10refs")
async def buy10refs(callback: CallbackQuery):

    prices = [
        LabeledPrice(
            label="10 рефералок",
            amount=40
        )
    ]

    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="Покупка 10 рефералок",
        description="Вы покупаете 10 рефералок",
        payload="buy_10_refs",
        provider_token="",
        currency="XTR",
        prices=prices
    )

# =========================
# TUTORIAL
# =========================

@dp.callback_query(F.data == "tutorial")
async def tutorial(callback: CallbackQuery):

    for admin in ADMIN_IDS:

        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="✅ Одобрить",
                        callback_data=f"approve_{callback.from_user.id}"
                    ),

                    InlineKeyboardButton(
                        text="❌ Отказать",
                        callback_data=f"deny_{callback.from_user.id}"
                    )
                ]
            ]
        )

        await bot.send_message(
            admin,
            f"""
📚 Заявка на туториал

👤 @{callback.from_user.username}
""",
            reply_markup=keyboard
        )

    await callback.answer(
        "✅ Заявка отправлена!"
    )

# =========================
# APPROVE
# =========================

@dp.callback_query(F.data.startswith("approve_"))
async def approve(callback: CallbackQuery):

    user_id = int(callback.data.split("_")[1])

    await bot.send_message(
        user_id,
        f"""
✅ Вам одобрили доступ!

📚 Ссылка:
{CHANNEL_LINK}

🚀 Вступите в канал.
"""
    )

    await callback.message.edit_text(
        "✅ Одобрено"
    )

# =========================
# DENY
# =========================

@dp.callback_query(F.data.startswith("deny_"))
async def deny(callback: CallbackQuery):

    user_id = int(callback.data.split("_")[1])

    await bot.send_message(
        user_id,
        "❌ Вам отказали."
    )

    await callback.message.edit_text(
        "❌ Отказано"
    )

# =========================
# ADMIN ORDERS
# =========================

@dp.callback_query(F.data == "orders")
async def orders(callback: CallbackQuery):

    if callback.from_user.id not in ADMIN_IDS:
        return

    orders = cursor.execute(
        "SELECT * FROM orders"
    ).fetchall()

    if not orders:

        await callback.message.edit_text(
            "❌ Заказов нет.",
            reply_markup=back_menu()
        )

        return

    text = "📦 <b>Заказы:</b>\n\n"

    for order in orders:

        text += f"""
🆔 #{order[0]}
👤 @{order[1]}
📦 {order[2]}
💳 {order[3]}

"""

    await callback.message.edit_text(
        text,
        reply_markup=back_menu()
    )

# =========================
# GIVE REFS
# =========================

@dp.callback_query(F.data == "give_refs")
async def give_refs(callback: CallbackQuery, state: FSMContext):

    if callback.from_user.id not in ADMIN_IDS:
        return

    await callback.message.edit_text(
        "✏️ Напишите username пользователя:"
    )

    await state.set_state(GiveRefs.waiting_username)

# USERNAME

@dp.message(GiveRefs.waiting_username)
async def give_refs_username(message: Message, state: FSMContext):

    username = message.text.replace("@", "")

    await state.update_data(username=username)

    await message.answer(
        "✏️ Сколько выдать рефералок?"
    )

    await state.set_state(GiveRefs.waiting_amount)

# AMOUNT

@dp.message(GiveRefs.waiting_amount)
async def give_refs_amount(message: Message, state: FSMContext):

    try:
        amount = int(message.text)

    except:

        await message.answer(
            "❌ Нужно отправить число."
        )

        return

    data = await state.get_data()

    username = data["username"]

    cursor.execute(
        "UPDATE users SET refs = refs + ? WHERE username=?",
        (
            amount,
            username
        )
    )

    db.commit()

    await message.answer(
        "✅ Рефералки успешно выданы!",
        reply_markup=main_menu(message.from_user.id)
    )

    await state.clear()

# =========================
# RUN
# =========================

async def main():

    print("SANDER STARK STARTED")

    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())