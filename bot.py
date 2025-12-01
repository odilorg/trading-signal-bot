import asyncio
import logging
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)
from config import TELEGRAM_BOT_TOKEN, ALLOWED_USER_IDS
from analyzer import analyze_charts, format_signal_message

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Store for collecting media group images
media_groups: dict[str, dict] = {}


def is_user_allowed(user_id: int) -> bool:
    """Check if user is allowed to use the bot."""
    if not ALLOWED_USER_IDS:
        return True  # Allow all if list is empty
    return user_id in ALLOWED_USER_IDS


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    if not is_user_allowed(update.effective_user.id):
        await update.message.reply_text("You are not authorized to use this bot.")
        return

    welcome_message = """
🤖 *Trading Signal Bot*

Send me chart images (1-10 images in a single message) and I'll analyze them using SMC/ICT methodology.

*How to use:*
1. Take screenshots of your charts (multiple timeframes recommended)
2. Send all images in ONE message
3. Add a caption with your question or context (e.g., "BTCUSDT - is this a good entry?" or "What do you see on gold?")
4. Wait for analysis

*Commands:*
/start - Show this message
/help - Show help

_Powered by GPT-4o Vision + ICT/SMC Strategy_
    """
    await update.message.reply_text(welcome_message, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command."""
    if not is_user_allowed(update.effective_user.id):
        return

    help_text = """
*Trading Signal Bot Help*

*Sending Charts:*
- Send 1-10 chart images in a single message
- Include multiple timeframes (Daily, H4, H1, M15, M5)
- Add asset name in caption for context

*Signal Types:*
🟢 LONG - Buy signal with entry, SL, TP levels
🔴 SHORT - Sell signal with entry, SL, TP levels
⚪ NO TRADE - Conditions not met for A+ setup

*Strategy:*
The bot uses SMC/ICT methodology:
- Multi-timeframe analysis
- Liquidity sweeps
- Market Structure Shifts
- Order Blocks & Fair Value Gaps
- OTE (Optimal Trade Entry) zones
    """
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def process_media_group(
    context: ContextTypes.DEFAULT_TYPE,
    chat_id: int,
    media_group_id: str
) -> None:
    """Process collected media group images after delay."""
    # Wait for all images to arrive
    await asyncio.sleep(2)

    if media_group_id not in media_groups:
        return

    group_data = media_groups.pop(media_group_id)
    images = group_data["images"]
    user_message = group_data.get("caption", "")

    if not images:
        return

    # Send processing message
    processing_msg = await context.bot.send_message(
        chat_id=chat_id,
        text=f"📈 Analyzing {len(images)} chart(s)... Please wait."
    )

    try:
        # Analyze charts
        analysis = analyze_charts(images, user_message)

        # Format and send response
        response = format_signal_message(analysis)
        await context.bot.send_message(
            chat_id=chat_id,
            text=response,
            parse_mode="Markdown"
        )
    except Exception as e:
        logger.error(f"Error analyzing charts: {e}")
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"❌ Error analyzing charts: {str(e)}"
        )
    finally:
        # Delete processing message
        await processing_msg.delete()


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle incoming photos (single or media group)."""
    if not is_user_allowed(update.effective_user.id):
        await update.message.reply_text("You are not authorized to use this bot.")
        return

    message = update.message
    media_group_id = message.media_group_id

    # Get the highest resolution photo
    photo = message.photo[-1]
    file = await context.bot.get_file(photo.file_id)
    image_bytes = await file.download_as_bytearray()

    if media_group_id:
        # Part of a media group - collect images
        if media_group_id not in media_groups:
            media_groups[media_group_id] = {
                "images": [],
                "caption": message.caption or ""
            }
            # Schedule processing after delay
            asyncio.create_task(
                process_media_group(context, message.chat_id, media_group_id)
            )

        media_groups[media_group_id]["images"].append(bytes(image_bytes))

        # Update caption if this message has one
        if message.caption:
            media_groups[media_group_id]["caption"] = message.caption
    else:
        # Single image - process immediately
        processing_msg = await message.reply_text("📈 Analyzing chart... Please wait.")

        try:
            user_message = message.caption or ""
            analysis = analyze_charts([bytes(image_bytes)], user_message)
            response = format_signal_message(analysis)
            await message.reply_text(response, parse_mode="Markdown")
        except Exception as e:
            logger.error(f"Error analyzing chart: {e}")
            await message.reply_text(f"❌ Error analyzing chart: {str(e)}")
        finally:
            await processing_msg.delete()


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle documents (images sent as files)."""
    if not is_user_allowed(update.effective_user.id):
        return

    document = update.message.document

    # Check if it's an image
    if document.mime_type and document.mime_type.startswith("image/"):
        file = await context.bot.get_file(document.file_id)
        image_bytes = await file.download_as_bytearray()

        processing_msg = await update.message.reply_text("📈 Analyzing chart... Please wait.")

        try:
            user_message = update.message.caption or ""
            analysis = analyze_charts([bytes(image_bytes)], user_message)
            response = format_signal_message(analysis)
            await update.message.reply_text(response, parse_mode="Markdown")
        except Exception as e:
            logger.error(f"Error analyzing chart: {e}")
            await update.message.reply_text(f"❌ Error analyzing chart: {str(e)}")
        finally:
            await processing_msg.delete()


def main() -> None:
    """Start the bot."""
    # Create application
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    # Start polling
    logger.info("Bot started. Polling for updates...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
