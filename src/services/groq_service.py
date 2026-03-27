import os
import time
import logging
from groq import Groq

logger = logging.getLogger(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
groq_client = Groq(api_key=GROQ_API_KEY)

def transcribe_whisper_groq(file_path: str) -> list:
    """
    Transcribe audio chunk utilizing Groq's fast Whisper.
    Returns segments with text and timestamps.
    """
    try:
        time.sleep(1) # Simple rate limit mitigation
        with open(file_path, "rb") as audio_file:
            response = groq_client.audio.transcriptions.create(
                file=(os.path.basename(file_path), audio_file.read()),
                model="whisper-large-v3-turbo",
                response_format="verbose_json"
            )

        # Parse the structured response
        segments = response.segments
        results = []
        for seg in segments:
            results.append({
                "timestamp_start": str(seg.start),
                "timestamp_end": str(seg.end),
                "speaker": "Speaker 1",
                "text": seg.text.strip()
            })
        
        return results

    except Exception as e:
        logger.error(f"Whisper Groq API Error: {e}")
        return []
