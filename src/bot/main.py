import os
import logging
import asyncio
import time
import json
import shutil
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, 
    ContextTypes, 
    MessageHandler, 
    filters, 
    CommandHandler
)

from src.audio.processor import split_and_optimize_audio
from src.services.groq_service import transcribe_whisper_groq
from src.services.deepgram_service import transcribe_deepgram
from src.utils.helpers import sec_to_timestamp, repair_json
from src.utils.cleanup import cleanup_files, cleanup_directory

# Token from env
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
# Local API configuration (Internal Docker URLs)
LOCAL_API_URL = os.getenv("LOCAL_API_URL", "http://telegram-api:8081/bot")
LOCAL_FILE_URL = os.getenv("LOCAL_FILE_URL", "http://telegram-api:8081/file/bot")

CHUNK_DURATION_SEC = 600

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TEMP_DIR = "temp"
os.makedirs(TEMP_DIR, exist_ok=True)

async def process_audio_task(update: Update, context: ContextTypes.DEFAULT_TYPE, file_path: str):
    chat_id = update.message.chat_id
    status_msg = await context.bot.send_message(
        chat_id=chat_id, 
        text="⏳ *Status:* Audio received. Splitting and processing...", 
        parse_mode="Markdown"
    )

    loop = asyncio.get_running_loop()
    chunks = []
    chunk_dir = ""
    json_filename = ""
    txt_filename = ""
    
    try:
        chunks = await loop.run_in_executor(None, split_and_optimize_audio, file_path, CHUNK_DURATION_SEC)
        
        if not chunks:
            await status_msg.edit_text("❌ Failed to process audio. Corrupted or FFmpeg error.")
            return

        chunk_dir = os.path.dirname(chunks[0])
        full_transcript = []
        total_chunks = len(chunks)
        
        await status_msg.edit_text(f"🚀 *Status:* Processing {total_chunks} chunk(s) using Deepgram & Groq...", parse_mode="Markdown")

        for i, chunk_path in enumerate(chunks):
            try:
                # Primary Transcription: Deepgram (Includes Diarization)
                segments = await loop.run_in_executor(None, transcribe_deepgram, chunk_path)
                
                # Fallback: Groq Whisper
                if not segments:
                    logger.warning(f"Deepgram failed for chunk {i+1}, falling back to Groq...")
                    segments = await loop.run_in_executor(None, transcribe_whisper_groq, chunk_path)

                if segments:
                    time_offset = i * CHUNK_DURATION_SEC
                    for item in segments:
                        text_part = item.get("text", "").strip()
                        if text_part:
                            full_transcript.append(text_part)
                    
                    if (i + 1) % 2 == 0 or (i + 1) == total_chunks:
                        await context.bot.send_message(
                            chat_id, 
                            text=f"✅ Finished Part {i+1}/{total_chunks}", 
                            parse_mode="Markdown"
                        )
                await asyncio.sleep(1) # Small cooldown
            except Exception as e:
                logger.error(f"Error in chunk {i+1}: {e}")
                continue

        await status_msg.edit_text("📊 *Status:* Compiling Final Report...", parse_mode="Markdown")

        final_text = " ".join(full_transcript).strip()
        
        if not final_text:
            final_text = "No speech detected."
            
        # Telegram has a 4096 character limit per message.
        if len(final_text) > 4000:
            # Send as a .txt file if too long
            timestamp_str = str(int(time.time()))
            base_name = os.path.splitext(os.path.basename(file_path))[0]
            txt_filename = os.path.join(TEMP_DIR, f"TRANSCRIPT_{timestamp_str}_{base_name}.txt")
            
            with open(txt_filename, "w", encoding='utf-8') as f:
                f.write(final_text)
            
            with open(txt_filename, "rb") as doc:
                await context.bot.send_document(
                    chat_id=chat_id, 
                    document=doc, 
                    caption="📝 Teks terlalu panjang, dikirim sebagai file."
                )
            cleanup_files(txt_filename)
        else:
            await context.bot.send_message(chat_id=chat_id, text=final_text)
            
        await status_msg.edit_text("🎉 **Job Completed!**", parse_mode="Markdown")

    except Exception as e:
        logger.error(f"Fatal Worker Error: {e}", exc_info=True)
        await status_msg.edit_text(f"❌ System error occurred: {str(e)}")

    finally:
        cleanup_files(file_path)
        cleanup_directory(chunk_dir)

async def handle_audio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    file_obj = None
    original_name = "audio_unknown"

    if msg.audio:
        file_obj = await msg.audio.get_file()
        original_name = msg.audio.file_name or "audio.mp3"
    elif msg.voice:
        file_obj = await msg.voice.get_file()
        original_name = "voice_note.ogg"
    elif msg.document and 'audio' in msg.document.mime_type:
        file_obj = await msg.document.get_file()
        original_name = msg.document.file_name
    else:
        return

    status_wait = await msg.reply_text("📥 Queuing file...")

    safe_name = "".join([c for c in original_name if c.isalpha() or c.isdigit() or c in "._-"]).rstrip()
    save_path = os.path.join(TEMP_DIR, f"{int(time.time())}_{safe_name}")

    try:
        # Check if the local API server has already 'downloaded' it to the shared volume
        if file_obj.file_path and os.path.exists(file_obj.file_path):
            logger.info(f"Local API volume access: {file_obj.file_path}")
            shutil.copy(file_obj.file_path, save_path)
            # Remove from local API server data folder to save space
            cleanup_files(file_obj.file_path)
        else:
            logger.info("Standard Download (Local API fallback or Network)...")
            await file_obj.download_to_drive(save_path)
            
        await status_wait.edit_text("✅ File acquired. Starting processing...")
        asyncio.create_task(process_audio_task(update, context, save_path))
        
    except Exception as e:
        logger.error(f"Download failed: {e}")
        await status_wait.edit_text("❌ Download failed.")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("👋 **Voice-to-Text Bot** (Deepgram + Groq) Started.")

if __name__ == '__main__':
    # Startup Cleanup
    cleanup_directory(TEMP_DIR)
    os.makedirs(TEMP_DIR, exist_ok=True)
    
    builder = ApplicationBuilder().token(TELEGRAM_TOKEN)
    
    # Check for LOCAL_API_URL presence
    if os.getenv("LOCAL_API_URL"):
        builder.base_url(LOCAL_API_URL)
        builder.base_file_url(LOCAL_FILE_URL)
    
    application = builder.build()

    application.add_handler(CommandHandler("start", start))
    audio_filter = filters.AUDIO | filters.VOICE | filters.Document.AUDIO
    application.add_handler(MessageHandler(audio_filter, handle_audio))

    async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logger.warning(f"Handled background exception: {context.error}")

    application.add_error_handler(error_handler)
    application.run_polling()
