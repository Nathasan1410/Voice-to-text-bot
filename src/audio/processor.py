import os
import subprocess
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

def split_and_optimize_audio(input_path: str, chunk_duration_sec: int) -> list:
    """
    Split the audio into multiple chunks using FFmpeg.
    Optimization includes converting to 16kHz mono audio.
    """
    input_path = Path(input_path)
    if not input_path.exists():
        logger.error(f"File not found: {input_path}")
        return []

    # Create a unique output directory for chunks based on the input file
    base = input_path.stem
    chunk_dir = input_path.parent / f"chunks_{base}"
    chunk_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Get duration
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", 
             "-of", "json", str(input_path)],
            capture_output=True, text=True, check=True
        )
        duration = float(json.loads(probe.stdout)["format"]["duration"])
        num_chunks = int(duration // chunk_duration_sec) + 1

        chunks = []
        for i in range(num_chunks):
            out_file = chunk_dir / f"chunk_{i:03d}.mp3"
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", str(i * chunk_duration_sec), "-t", str(chunk_duration_sec),
                "-i", str(input_path), "-vn", "-ar", "16000", "-ac", "1", "-b:a", "64k",
                str(out_file)
            ]
            
            result = subprocess.run(cmd)
            if result.returncode == 0 and out_file.exists() and out_file.stat().st_size > 0:
                chunks.append(str(out_file))
            else:
                logger.error(f"Failed to extract chunk {i}")

        return chunks

    except Exception as e:
        logger.error(f"FFmpeg splitting error: {e}")
        return []
