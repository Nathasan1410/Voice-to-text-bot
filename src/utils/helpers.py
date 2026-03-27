import json
import re

def sec_to_timestamp(seconds: int) -> str:
    """Konversi detik ke format MM:SS atau HH:MM:SS"""
    if seconds < 0:
        return "00:00"
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"

def repair_json(json_str: str) -> str:
    """Simple JSON repair logic to handle common parsing errors"""
    # Menghapus trailing koma sebelum tutup array/object
    json_str = re.sub(r',\s*([\]}])', r'\1', json_str)
    return json_str
