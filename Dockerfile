FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 downloader \
    && mkdir -p /app/downloads && chown downloader:downloader /app/downloads
COPY downloader.py drive_downloader.py .
USER downloader
ENTRYPOINT ["python", "/app/downloader.py"]
