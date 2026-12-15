"""
Telegram Bot entry point for the Pixel 10 Pro Google One Gemini Bot.

Commands:
  /start        – Show welcome message and available commands
  /login        – Begin credential capture flow (email → password)
  /check_offer  – Run Google One automation and look for Gemini Pro offer
  /get_link     – Show the last captured offer link
  /status       – Show current session status and device profile
  /logout       – Clear credentials and session data
  /cancel       – Abort the current login conversation
"""

import asyncio
import logging
import sys

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ConversationHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import config
from device_simulator import create_device_profile
from google_automation import GoogleAutomationError, check_gemini_offer

logging.basicConfig(level=config.LOG_LEVEL, format=config.LOG_FORMAT)
logger = logging.getLogger(__name__)

AWAIT_EMAIL, AWAIT_PASSWORD = range(2)

_processing_locks: dict[int, asyncio.Lock] = {}


def _get_session(chat_id: int) -> dict:
    return config.SESSION_STORE.setdefault(chat_id, {})


def _get_lock(chat_id: int) -> asyncio.Lock:
    lock = _processing_locks.get(chat_id)
    if lock is None:
        lock = asyncio.Lock()
        _processing_locks[chat_id] = lock
    return lock


def _escape_md(text: str) -> str:
    for ch in ("_", "*", "`", "["):
        text = text.replace(ch, "\\" + ch)
    return text


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🤖 *Pixel 10 Pro Google One Bot*\n\n"
        "This bot simulates a Google Pixel 10 Pro (Android 16) device, "
        "logs into your Google account, and retrieves the *12-month free "
        "Gemini Pro* offer link from Google One.\n\n"
        "📋 *Available Commands:*\n"
        "• /login – Enter your Gmail credentials\n"
        "• /check\\_offer – Detect the Gemini Pro offer\n"
        "• /get\\_link – Show the last captured offer link\n"
        "• /status – View current session & device info\n"
        "• /logout – Clear credentials and session data\n"
        "• /cancel – Abort the current login flow\n\n"
        "⚠️ *Privacy Note:* Credentials are held in memory only for the "
        "duration of the session and never stored persistently.",
        parse_mode=ParseMode.MARKDOWN,
    )


async def login_start(update: Update,
                      context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "📧 Please enter your Gmail address:\n"
        "_Send /cancel to abort._",
        parse_mode=ParseMode.MARKDOWN,
    )
    return AWAIT_EMAIL


async def login_email(update: Update,
                      context: ContextTypes.DEFAULT_TYPE) -> int:
    email = (update.message.text or "").strip()
    if "@" not in email:
        await update.message.reply_text(
            "❌ That doesn't look like an email address. "
            "Please try again (or /cancel):"
        )
        return AWAIT_EMAIL

    context.user_data["pending_email"] = email
    await update.message.reply_text(
        "✅ Email received.\n\n"
        "🔒 Now enter your password:\n"
        "_Your message will be deleted immediately after processing._",
        parse_mode=ParseMode.MARKDOWN,
    )
    return AWAIT_PASSWORD


async def login_password(update: Update,
                         context: ContextTypes.DEFAULT_TYPE) -> int:
    chat_id = update.effective_chat.id
    password = (update.message.text or "").strip()
    email = context.user_data.pop("pending_email", "")

    if not email:
        await update.message.reply_text(
            "⚠️ Session expired. Please use /login again."
        )
        return ConversationHandler.END

    try:
        await update.message.delete()
    except Exception:
        logger.debug("Could not delete password message for chat %s", chat_id)

    session = _get_session(chat_id)
    session["email"] = email
    session["password"] = password
    session["device"] = create_device_profile()
    session["offer_link"] = None

    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            "✅ *Credentials saved.* A new Pixel 10 Pro device profile has "
            "been created for this session.\n\n"
            + session["device"].summary()
            + "\n\nUse /check\\_offer to search for the Gemini Pro offer."
        ),
        parse_mode=ParseMode.MARKDOWN,
    )
    return ConversationHandler.END


async def login_cancel(update: Update,
                       context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data.pop("pending_email", None)
    await update.message.reply_text("❌ Login cancelled.")
    return ConversationHandler.END


async def check_offer(update: Update,
                      context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    session = _get_session(chat_id)

    if not session.get("email") or not session.get("password"):
        await update.message.reply_text(
            "⚠️ No credentials found. Please use /login first."
        )
        return

    device = session.get("device")
    if not device:
        device = create_device_profile()
        session["device"] = device

    lock = _get_lock(chat_id)
    if lock.locked():
        await update.message.reply_text(
            "⏳ An automation is already running for this chat. "
            "Please wait for it to finish."
        )
        return

    await update.message.reply_text(
        "⏳ Launching Pixel 10 Pro device simulator and logging in…\n"
        "This may take up to 60 seconds."
    )

    async with lock:
        try:
            offer_link = await asyncio.to_thread(
                check_gemini_offer,
                session["email"],
                session["password"],
                device,
            )
        except GoogleAutomationError as exc:
            await update.message.reply_text(
                f"❌ *Error:* {_escape_md(str(exc))}",
                parse_mode=ParseMode.MARKDOWN,
            )
            return
        except Exception as exc:
            logger.exception(
                "Unexpected error in check_offer for chat %s", chat_id
            )
            await update.message.reply_text(
                f"❌ An unexpected error occurred:\n`{exc}`",
                parse_mode=ParseMode.MARKDOWN,
            )
            return

    if offer_link:
        session["offer_link"] = offer_link
        await update.message.reply_text(
            "🎉 *Gemini Pro Offer Found!*\n\n"
            "Click the link below to activate your 12-month free Gemini Pro:\n\n"
            f"🔗 `{offer_link}`\n\n"
            "_Use /get\\_link to retrieve this link again._",
            parse_mode=ParseMode.MARKDOWN,
            disable_web_page_preview=False,
        )
    else:
        await update.message.reply_text(
            "😔 No active Gemini Pro offer was detected on your Google One "
            "account at this time.\n\n"
            "The offer may not be available for your account region or may "
            "have already been activated. Try again later."
        )


async def get_link(update: Update,
                   context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    session = _get_session(chat_id)
    link = session.get("offer_link")

    if link:
        await update.message.reply_text(
            f"🔗 *Last captured offer link:*\n\n`{link}`",
            parse_mode=ParseMode.MARKDOWN,
        )
    else:
        await update.message.reply_text(
            "ℹ️ No offer link has been captured yet. "
            "Use /check\\_offer to search for the Gemini Pro offer.",
            parse_mode=ParseMode.MARKDOWN,
        )


async def status(update: Update,
                 context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    session = _get_session(chat_id)

    if not session:
        await update.message.reply_text(
            "ℹ️ No active session. Use /login to get started."
        )
        return

    email = session.get("email", "—")
    has_creds = bool(session.get("email") and session.get("password"))
    offer_link = session.get("offer_link")
    device = session.get("device")

    lines = [
        "📊 *Session Status*\n",
        f"Account: `{_escape_md(email)}`",
        f"Credentials loaded: {'✅' if has_creds else '❌'}",
        f"Offer link captured: {'✅' if offer_link else '❌'}",
    ]

    if device:
        lines.append("\n" + device.summary())

    await update.message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.MARKDOWN,
    )


async def logout(update: Update,
                 context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    if chat_id in config.SESSION_STORE:
        config.SESSION_STORE.pop(chat_id, None)
        await update.message.reply_text(
            "✅ Session cleared. Credentials and device profile removed "
            "from memory."
        )
    else:
        await update.message.reply_text("ℹ️ No session to clear.")


async def help_cmd(update: Update,
                   context: ContextTypes.DEFAULT_TYPE) -> None:
    await start(update, context)


def main() -> None:
    token = config.TELEGRAM_BOT_TOKEN
    if not token:
        logger.error(
            "TELEGRAM_BOT_TOKEN environment variable is not set. "
            "Set it in Railway Variables (or Replit Secrets) and restart."
        )
        sys.exit(1)

    app = Application.builder().token(token).build()

    login_conv = ConversationHandler(
        entry_points=[CommandHandler("login", login_start)],
        states={
            AWAIT_EMAIL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, login_email)
            ],
            AWAIT_PASSWORD: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, login_password)
            ],
        },
        fallbacks=[
            CommandHandler("cancel", login_cancel),
            CommandHandler("start", start),
        ],
        conversation_timeout=600,
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(login_conv)
    app.add_handler(CommandHandler("check_offer", check_offer))
    app.add_handler(CommandHandler("get_link", get_link))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("logout", logout))

    logger.info("Bot is running. Press Ctrl-C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
