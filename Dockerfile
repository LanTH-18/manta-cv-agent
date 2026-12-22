# Personal data stays on the host (mounted at runtime). Do not COPY .env, master_cv.md, or outputs/.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# WeasyPrint + Chromium (crawl4ai). One apt layer, then browsers after pip.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    libatomic1 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf2.0-0 \
    libffi-dev \
    shared-mime-info \
    fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt \
    && python -m playwright install-deps chromium \
    && python -m playwright install chromium

COPY cli.py discord_bot.py pipeline.py schemas.py ./
COPY agent ./agent
COPY tools ./tools
COPY skills ./skills

CMD ["python", "discord_bot.py"]