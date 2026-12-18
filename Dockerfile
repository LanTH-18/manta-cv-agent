# Image used by docker-compose. Personal files (.env, master_cv.md) are mounted at runtime.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# WeasyPrint + Chromium (crawl4ai) system libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    libatomic1 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf2.0-0 \
    libffi-dev \
    shared-mime-info \
    fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium

COPY agent.py cli.py discord_bot.py schemas.py ./
COPY tools ./tools
COPY skills ./skills

# Default: Discord bot (override for one-off CLI runs)
CMD ["python", "discord_bot.py"]