import asyncio
import os
import json
import time
from src.audio.processor import split_and_optimize_audio
from src.services.deepgram_service import transcribe_deepgram
from src.services.groq_service import transcribe_whisper_groq
from src.utils.helpers import sec_to_timestamp
from src.utils.cleanup import cleanup_directory

async def test_pipeline(file_path):
    print(f"🚀 Testing pipeline with {file_path}")
    if not os.path.exists(file_path):
        print(f"❌ File {file_path} not found!")
        return

    CHUNK_DURATION_SEC = 600
    
    loop = asyncio.get_running_loop()
    print("⏳ Splitting audio using FFmpeg...")
    chunks = await loop.run_in_executor(None, split_and_optimize_audio, file_path, CHUNK_DURATION_SEC)
    print(f"✅ Generated {len(chunks)} chunk(s).")
    
    if not chunks:
        print("❌ Failed to process audio.")
        return

    full_transcript = []
    chunk_dir = os.path.dirname(chunks[0])
    
    try:
        for i, chunk in enumerate(chunks):
            print(f"▶️ Processing chunk {i+1}/{len(chunks)} with Deepgram...")
            segments = await loop.run_in_executor(None, transcribe_deepgram, chunk)
            
            if not segments:
                print("⚠️ Deepgram failed or returned empty, falling back to Groq...")
                segments = await loop.run_in_executor(None, transcribe_whisper_groq, chunk)
                
            if segments:
                print(f"✅ Retrieved {len(segments)} segments for chunk {i+1}.")
                time_offset = i * CHUNK_DURATION_SEC
                for item in segments:
                    try:
                        s = int(float(item.get("timestamp_start", "0"))) + time_offset
                        e = int(float(item.get("timestamp_end", "0"))) + time_offset
                    except ValueError:
                        s, e = time_offset, time_offset

                    full_transcript.append({
                        "speaker": item.get("speaker", "Unknown"), 
                        "text": item.get("text", ""),
                        "timestamp": f"{sec_to_timestamp(s)} - {sec_to_timestamp(e)}"
                    })
            else:
                print(f"❌ Both Deepgram and Groq failed for chunk {i+1}.")
                
        print("\n=== FINAL TRANSCRIPT PREVIEW (First 5 Segments) ===")
        for t in full_transcript[:5]:
            print(f"[{t['timestamp']}] {t['speaker']}: {t['text'][:80]}...")
            
        print("\n✅ Local Pipeline Test completed successfully!")
    
    finally:
        print(f"🧹 Cleaning up chunks directory: {chunk_dir}")
        cleanup_directory(chunk_dir)
        
if __name__ == "__main__":
    asyncio.run(test_pipeline("Voice 014.m4a"))
