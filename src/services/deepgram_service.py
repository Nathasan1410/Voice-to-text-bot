import os
import logging
import re
from deepgram import DeepgramClient

logger = logging.getLogger(__name__)

DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
dg_client = DeepgramClient(api_key=DEEPGRAM_API_KEY)

# Removed manual text normalization to let Deepgram handle smart formatting natively

def transcribe_deepgram(file_path: str) -> list:
    """
    Transcribe audio using Deepgram v5.3.2.
    Supports diarization (speaker detection).
    """
    try:
        with open(file_path, "rb") as f:
            audio_bytes = f.read()

        response = dg_client.listen.v1.media.transcribe_file(
            request=audio_bytes,
            model="nova-3",
            detect_language=True,
            smart_format=True,
            diarize=True,
            utterances=True,
            punctuate=True,
        )
        
        segments = []
        if response and response.results:
            utterances = response.results.utterances
            if utterances:
                for utt in utterances:
                    speaker = f"Speaker {utt.speaker}" if hasattr(utt, 'speaker') else "Unknown"
                    
                    # Ensure timestamp mapping
                    start = getattr(utt, 'start', 0)
                    end = getattr(utt, 'end', 0)
                        
                    segments.append({
                        "timestamp_start": str(start),
                        "timestamp_end": str(end),
                        "speaker": speaker,
                        "text": utt.transcript.strip()
                    })
            elif response.results.channels:
                alts = response.results.channels[0].alternatives
                if alts:
                    text = alts[0].transcript
                    segments.append({
                        "timestamp_start": "0",
                        "timestamp_end": "0",
                        "speaker": "Unknown",
                        "text": text
                    })

        return segments

    except Exception as e:
        logger.error(f"Deepgram API Error: {e}")
        return []
