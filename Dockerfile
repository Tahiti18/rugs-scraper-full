FROM mcr.microsoft.com/playwright/python:v1.45.0-jammy

ENV PIP_NO_CACHE_DIR=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src/ ./src/

# Default: run scraper + health server together
CMD ["python", "-m", "src.start"]
