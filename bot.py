import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    WebAppInfo, KeyboardButton, ReplyKeyboardMarkup
)
from aiogram.filters import CommandStart, Command
from aiogram.fsm.storage.memory import MemoryStorage
from supabase import create_client, Client

# ── CONFIG ──────────────────────────────────────────
BOT_TOKEN   = os.getenv("BOT_TOKEN")
ADMIN_TG_ID = int(os.getenv("ADMIN_TG_ID", "534663313"))
WEBAPP_URL  = os.getenv("WEBAPP_URL", "https://YOUR_SITE_URL")  # замени на свой URL сайта

SUPABASE_URL  = os.getenv("SUPABASE_URL")
SUPABASE_KEY  = os.getenv("SUPABASE_KEY")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp  = Dispatcher(storage=MemoryStorage())
sb: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ── HELPERS ─────────────────────────────────────────
def main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🚀 Открыть Jobic", web_app=WebAppInfo(url=WEBAPP_URL))],
            [KeyboardButton(text="💰 Мой баланс"), KeyboardButton(text="📋 Мои заявки")],
            [KeyboardButton(text="💬 Поддержка")]
        ],
        resize_keyboard=True
    )

def approve_keyboard(request_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Одобрить", callback_data=f"approve:{request_id}"),
        InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject:{request_id}")
    ]])

# ── /start ───────────────────────────────────────────
@dp.message(CommandStart())
async def cmd_start(msg: Message):
    user = msg.from_user

    # Регистрируем/обновляем пользователя в Supabase
    try:
        sb.table("users").upsert({
            "tg_user_id": str(user.id),
            "username": user.username or "",
            "first_name": user.first_name or "",
            "last_name": user.last_name or ""
        }, on_conflict="tg_user_id").execute()
    except Exception as e:
        log.error(f"User upsert error: {e}")

    name = user.first_name or user.username or "Пользователь"
    await msg.answer(
        f"👋 Привет, <b>{name}</b>!\n\n"
        f"Добро пожаловать в <b>Jobic</b> — платформу для поиска работы.\n\n"
        f"Нажми кнопку ниже чтобы открыть приложение 👇",
        parse_mode="HTML",
        reply_markup=main_keyboard()
    )

# ── Мой баланс ───────────────────────────────────────
@dp.message(F.text == "💰 Мой баланс")
async def my_balance(msg: Message):
    try:
        res = sb.table("user_balances").select("balance").eq("tg_user_id", str(msg.from_user.id)).execute()
        balance = res.data[0]["balance"] if res.data else 0
        await msg.answer(f"💰 Ваш баланс: <b>{balance} ₽</b>", parse_mode="HTML")
    except Exception as e:
        log.error(f"Balance error: {e}")
        await msg.answer("❌ Не удалось получить баланс. Попробуйте позже.")

# ── Мои заявки ───────────────────────────────────────
@dp.message(F.text == "📋 Мои заявки")
async def my_requests(msg: Message):
    try:
        res = sb.table("payment_requests").select("*").eq("tg_user_id", str(msg.from_user.id)).order("created_at", desc=True).limit(5).execute()
        if not res.data:
            await msg.answer("📋 У вас пока нет заявок на оплату.")
            return

        status_map = {"pending": "⏳ Ожидает", "approved": "✅ Одобрена", "rejected": "❌ Отклонена"}
        text = "📋 <b>Ваши последние заявки:</b>\n\n"
        for r in res.data:
            status = status_map.get(r["status"], r["status"])
            text += f"• {r['tariff']} · {r['amount']} ₽ — {status}\n"
        await msg.answer(text, parse_mode="HTML")
    except Exception as e:
        log.error(f"Requests error: {e}")
        await msg.answer("❌ Не удалось загрузить заявки.")

# ── Поддержка ────────────────────────────────────────
@dp.message(F.text == "💬 Поддержка")
async def support(msg: Message):
    await msg.answer(
        "💬 <b>Поддержка Jobic</b>\n\n"
        "По любым вопросам пишите: @sapgos\n"
        "Среднее время ответа — 30 минут.",
        parse_mode="HTML"
    )

# ── Уведомление об оплате (вызывается с сайта через API) ──
@dp.message(Command("notify_payment"))
async def notify_payment_cmd(msg: Message):
    # Эта команда только для внутреннего использования
    if msg.from_user.id != ADMIN_TG_ID:
        return

# ── Функция отправки уведомления админу ──────────────
async def send_payment_notification(
    request_id: str,
    username: str,
    tg_user_id: str,
    tariff: str,
    amount: str,
    screenshot_url: str | None
):
    text = (
        f"🔔 <b>Новая заявка на оплату!</b>\n\n"
        f"👤 Пользователь: @{username} (<code>{tg_user_id}</code>)\n"
        f"📦 Тариф: <b>{tariff}</b>\n"
        f"💳 Сумма: <b>{amount} ₽</b>\n\n"
        f"Подтвердите или отклоните платёж:"
    )
    kb = approve_keyboard(request_id)

    if screenshot_url:
        try:
            await bot.send_photo(
                chat_id=ADMIN_TG_ID,
                photo=screenshot_url,
                caption=text,
                parse_mode="HTML",
                reply_markup=kb
            )
            return
        except Exception as e:
            log.error(f"Photo send error: {e}")

    await bot.send_message(
        chat_id=ADMIN_TG_ID,
        text=text,
        parse_mode="HTML",
        reply_markup=kb
    )

# ── Одобрить платёж ──────────────────────────────────
@dp.callback_query(F.data.startswith("approve:"))
async def approve_payment(call: CallbackQuery):
    if call.from_user.id != ADMIN_TG_ID:
        await call.answer("⛔ Нет доступа", show_alert=True)
        return

    request_id = call.data.split(":")[1]
    try:
        # Получаем заявку
        res = sb.table("payment_requests").select("*").eq("id", request_id).execute()
        if not res.data:
            await call.answer("❌ Заявка не найдена", show_alert=True)
            return

        req = res.data[0]
        tg_user_id = req["tg_user_id"]
        username   = req["username"]
        amount     = int(str(req["amount"]).replace(" ", "").replace("₽", "").strip() or 0)

        # Получаем текущий баланс
        bal_res = sb.table("user_balances").select("balance").eq("tg_user_id", tg_user_id).execute()
        current = bal_res.data[0]["balance"] if bal_res.data else 0
        new_balance = current + amount

        # Начисляем баланс
        sb.table("user_balances").upsert({
            "tg_user_id": tg_user_id,
            "username": username,
            "balance": new_balance
        }, on_conflict="tg_user_id").execute()

        # Обновляем статус заявки
        sb.table("payment_requests").update({"status": "approved"}).eq("id", request_id).execute()

        # Уведомляем пользователя
        try:
            await bot.send_message(
                chat_id=int(tg_user_id),
                text=(
                    f"✅ <b>Оплата подтверждена!</b>\n\n"
                    f"На ваш кошелёк зачислено <b>{amount} ₽</b>\n"
                    f"Текущий баланс: <b>{new_balance} ₽</b>\n\n"
                    f"Можете размещать вакансии 🚀"
                ),
                parse_mode="HTML",
                reply_markup=main_keyboard()
            )
        except Exception as e:
            log.error(f"User notify error: {e}")

        # Обновляем сообщение у админа
        await call.message.edit_caption(
            caption=call.message.caption + f"\n\n✅ <b>Одобрено!</b> Начислено {amount} ₽ → @{username}",
            parse_mode="HTML"
        ) if call.message.caption else await call.message.edit_text(
            call.message.text + f"\n\n✅ <b>Одобрено!</b> Начислено {amount} ₽ → @{username}",
            parse_mode="HTML"
        )
        await call.answer("✅ Баланс начислен!")

    except Exception as e:
        log.error(f"Approve error: {e}")
        await call.answer("❌ Ошибка при одобрении", show_alert=True)

# ── Отклонить платёж ─────────────────────────────────
@dp.callback_query(F.data.startswith("reject:"))
async def reject_payment(call: CallbackQuery):
    if call.from_user.id != ADMIN_TG_ID:
        await call.answer("⛔ Нет доступа", show_alert=True)
        return

    request_id = call.data.split(":")[1]
    try:
        res = sb.table("payment_requests").select("*").eq("id", request_id).execute()
        if not res.data:
            await call.answer("❌ Заявка не найдена", show_alert=True)
            return

        req = res.data[0]
        sb.table("payment_requests").update({"status": "rejected"}).eq("id", request_id).execute()

        # Уведомляем пользователя
        try:
            await bot.send_message(
                chat_id=int(req["tg_user_id"]),
                text=(
                    f"❌ <b>Оплата отклонена</b>\n\n"
                    f"Ваша заявка на тариф «{req['tariff']}» была отклонена.\n"
                    f"Если вы считаете это ошибкой — напишите в поддержку @sapgos"
                ),
                parse_mode="HTML"
            )
        except Exception as e:
            log.error(f"User reject notify error: {e}")

        await call.message.edit_caption(
            caption=call.message.caption + f"\n\n❌ <b>Отклонено</b>",
            parse_mode="HTML"
        ) if call.message.caption else await call.message.edit_text(
            call.message.text + f"\n\n❌ <b>Отклонено</b>",
            parse_mode="HTML"
        )
        await call.answer("❌ Заявка отклонена")

    except Exception as e:
        log.error(f"Reject error: {e}")
        await call.answer("❌ Ошибка", show_alert=True)

# ── СТАРТ ────────────────────────────────────────────
async def main():
    log.info("Bot starting...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
