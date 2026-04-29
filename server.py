"""
Простой HTTP-сервер который принимает уведомления с сайта
и отправляет их в Telegram боту.

Сайт делает POST запрос на /notify-payment
Сервер шлёт уведомление админу в Telegram
"""

import asyncio
import logging
import os
import json
from aiohttp import web
from bot import bot, sb, send_payment_notification, ADMIN_TG_ID

log = logging.getLogger(__name__)

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "jobic_secret_2024")

async def handle_payment_notify(request: web.Request) -> web.Response:
    # Проверяем секрет
    secret = request.headers.get("X-Secret", "")
    if secret != WEBHOOK_SECRET:
        return web.json_response({"error": "Unauthorized"}, status=401)

    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)

    request_id   = data.get("request_id", "")
    username     = data.get("username", "unknown")
    tg_user_id   = data.get("tg_user_id", "")
    tariff       = data.get("tariff", "")
    amount       = data.get("amount", "0")
    screenshot_url = data.get("screenshot_url")

    try:
        await send_payment_notification(
            request_id=request_id,
            username=username,
            tg_user_id=tg_user_id,
            tariff=tariff,
            amount=amount,
            screenshot_url=screenshot_url
        )
        return web.json_response({"ok": True})
    except Exception as e:
        log.error(f"Notify error: {e}")
        return web.json_response({"error": str(e)}, status=500)

async def handle_health(request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})

def create_app():
    app = web.Application()
    app.router.add_post("/notify-payment", handle_payment_notify)
    app.router.add_get("/health", handle_health)
    return app
