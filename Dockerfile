FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y ffmpeg && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create necessary directories
RUN mkdir -p /app/temp /app/src/bot /app/src/audio /app/src/services /app/src/utils

# Copy application files
COPY src/ /app/src/
COPY .env* ./

ENV PYTHONPATH=/app

CMD ["python", "src/bot/main.py"]
